"""`roslurk serve` children, socket reads, graph recorders and doctor bench pairs that more than one slow test uses."""

import asyncio
import json
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time

import aiohttp

from roslurk.dds_config import pick_config
from roslurk.dds_observer import DdsObserver
from roslurk.model import RawGraph
from tests.slow.bench import CYCLONE, FAST, Bench


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def connect(url: str, timeout: float) -> tuple[aiohttp.ClientSession, aiohttp.ClientWebSocketResponse]:
    """Open the WebSocket once the child server listens; retry until then."""
    session = aiohttp.ClientSession()
    deadline = time.monotonic() + timeout
    while True:
        try:
            return session, await session.ws_connect(url)
        except aiohttp.ClientConnectionError:
            if time.monotonic() > deadline:
                await session.close()
                raise
            await asyncio.sleep(0.1)


async def first_snapshot_with(ws, names: set[str], timeout: float) -> dict | None:
    """Read frames until a snapshot holds every node in `names`, or the time is up."""
    deadline = time.monotonic() + timeout
    while (left := deadline - time.monotonic()) > 0:
        try:
            message = await ws.receive(timeout=left)
        except asyncio.TimeoutError:
            return None
        if message.type != aiohttp.WSMsgType.TEXT:
            return None
        snapshot = json.loads(message.data)
        if snapshot["type"] == "snapshot" and names <= {n["id"] for n in snapshot["nodes"]}:
            return snapshot
    return None


def start_serve(domain: int, port: int, *options: str) -> subprocess.Popen:
    env = {k: v for k, v in os.environ.items() if k not in ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY")}
    return subprocess.Popen(
        [sys.executable, "-m", "roslurk.cli", "serve", "--on", str(domain), "--port", str(port), *options],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )


def definitions_of(topic: str, domain: int, port: int, *options: str, source: str | None = None) -> dict | None:
    """Serve `domain` with no `AMENT_PREFIX_PATH`, inspect `topic`, and return a `definitions` message the page gets.

    It is the first one, or with `source` the first one from that source. None when 10 s pass without it.
    """
    drop = ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY", "AMENT_PREFIX_PATH")
    env = {k: v for k, v in os.environ.items() if k not in drop}
    serve = subprocess.Popen(
        [sys.executable, "-m", "roslurk.cli", "serve", "--on", str(domain), "--port", str(port), *options],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )

    async def run():
        session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
        try:
            deadline = time.monotonic() + 15
            while (left := deadline - time.monotonic()) > 0:
                message = await ws.receive(timeout=left)
                if message.type == aiohttp.WSMsgType.TEXT and topic in {
                        t["name"] for t in json.loads(message.data).get("topics", ())}:
                    break
            await ws.send_str(json.dumps({"type": "inspect", "schema": 1, "topic": topic}))
            deadline = time.monotonic() + 10
            while (left := deadline - time.monotonic()) > 0:
                message = await ws.receive(timeout=left)
                if message.type != aiohttp.WSMsgType.TEXT:
                    continue
                found = json.loads(message.data)
                if found["type"] == "definitions" and source in (None, found["source"]):
                    return found
            return None
        except asyncio.TimeoutError:
            return None
        finally:
            await ws.close()
            await session.close()

    try:
        return asyncio.run(run())
    finally:
        stop_serve(serve)


def start_roslurk(*args: str) -> subprocess.Popen:
    """Start one `roslurk` command as a child process, with both output streams as text pipes."""
    env = {k: v for k, v in os.environ.items() if k not in ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY")}
    return subprocess.Popen([sys.executable, "-m", "roslurk.cli", *args], env=env, text=True,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE)


def run_roslurk(*args: str, timeout: float = 60.0) -> tuple[int, str, str]:
    """Run one `roslurk` command to its end, and return its exit code, standard output and standard error."""
    child = start_roslurk(*args)
    try:
        out, err = child.communicate(timeout=timeout)
    finally:
        child.kill()
    return child.returncode, out, err


class LineReader:
    """Read a child's standard output on a thread, one line at a time, with a time limit per read."""

    def __init__(self, child: subprocess.Popen):
        self._lines: queue.SimpleQueue[str] = queue.SimpleQueue()
        threading.Thread(target=self._read, args=(child.stdout,), daemon=True).start()

    def _read(self, stream) -> None:
        for line in stream:
            self._lines.put(line)

    def next(self, timeout: float) -> str | None:
        """Return the next line, or None when `timeout` seconds pass first."""
        try:
            return self._lines.get(timeout=timeout)
        except queue.Empty:
            return None


def stop_serve(serve: subprocess.Popen) -> str:
    serve.send_signal(signal.SIGINT)
    out, _ = serve.communicate(timeout=10)
    assert serve.returncode == 0, out
    return out


def ros2(*args: str, domain: int) -> str:
    env = {**os.environ, "ROS_DOMAIN_ID": str(domain)}
    return subprocess.run(["ros2", *args], env=env, capture_output=True, text=True, timeout=60, check=True).stdout


def cpu_seconds(pid: int) -> float:
    """Read a process's user and system CPU time from `/proc/<pid>/stat`."""
    with open(f"/proc/{pid}/stat") as f:
        fields = f.read().rpartition(")")[2].split()
    return (int(fields[11]) + int(fields[12])) / os.sysconf("SC_CLK_TCK")


class Recorder:
    """Collect every raw graph an observer delivers, with its arrival time."""

    def __init__(self):
        self.graphs: list[tuple[float, RawGraph]] = []

    def __call__(self, graph: RawGraph) -> None:
        self.graphs.append((time.monotonic(), graph))

    @property
    def last(self) -> RawGraph:
        return self.graphs[-1][1] if self.graphs else RawGraph()

    def wait(self, predicate, timeout: float) -> RawGraph | None:
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            if predicate(self.last):
                return self.last
            time.sleep(0.05)
        return None


def node_names(graph: RawGraph) -> set[str]:
    return {c.namespace.rstrip("/") + "/" + c.name for c in graph.node_claims}


def has_nodes(*names):
    return lambda g: set(names) <= node_names(g)


def attach(domain: int):
    observer = DdsObserver(domain, pick_config(os.environ))
    recorder = Recorder()
    observer.start(recorder)
    return observer, recorder


STRING = "std_msgs/msg/String"
BEST_EFFORT, RELIABLE = ("best_effort", "volatile"), ("reliable", "volatile")
TRANSIENT_LOCAL = ("reliable", "transient_local")
EXPECTED = [("error", "reliability", "/doctor_rel"), ("error", "durability", "/doctor_dur"),
            ("error", "types", "/doctor_types")]


def start_pairs(bench: Bench) -> None:
    """Start three writer and reader pairs that never deliver, and one that does, each side with explicit QoS."""
    bench.pub("/doctor_rel", STRING, "data: hi", 5, FAST, BEST_EFFORT)
    bench.echo("/doctor_rel", STRING, CYCLONE, RELIABLE)
    bench.pub("/doctor_dur", STRING, "data: hi", 5, CYCLONE, RELIABLE)
    bench.echo("/doctor_dur", STRING, FAST, TRANSIENT_LOCAL)
    bench.pub("/doctor_types", STRING, "data: hi", 5, CYCLONE, RELIABLE)
    bench.echo("/doctor_types", "std_msgs/msg/Int32", FAST, RELIABLE)
    bench.pub("/doctor_ok", STRING, "data: hi", 5, FAST, RELIABLE)
    bench.echo("/doctor_ok", STRING, CYCLONE, RELIABLE)


def ours(message: dict) -> list[tuple[str, str, str]]:
    return [(f["severity"], f["check"], f["subject"]) for f in message["findings"]
            if f["subject"].startswith("/doctor_")]
