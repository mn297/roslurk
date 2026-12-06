"""Fake observers, page messages, socket reads and fixture data that more than one test file imports.

Fixtures that a test takes by name live in `tests/conftest.py`. This module holds what a test file imports: values
used at import time, such as in `parametrize`, and the helpers of the fast and the slow server tests.
"""

import asyncio
import base64
import json
import signal
import struct
import threading
import time
from pathlib import Path

import aiohttp

from roslurk.cli import main
from roslurk.model import RawGraph, RawParticipant, Source
from roslurk.observer import TapReport, TapSpec
from roslurk.scan import Sighting

FIXTURES = Path(__file__).parent / "fixtures"
SMALL_FILE = str(FIXTURES / "snapshot_small.json")  # the `small` fixture's file, as a `--from` argument
BIG_FILE = str(FIXTURES / "snapshot_300.json")  # the `big` fixture's file
# The variables of a ROS shell that change what roslurk reads: the definition folders, the domain, the discovery mode,
# the Cyclone config, the RMW vendor, and the Zenoh config that rmw_zenoh reads.
ROS_SHELL = ("AMENT_PREFIX_PATH", "ROS_DISCOVERY_SERVER", "ROS_DOMAIN_ID", "ROS_AUTOMATIC_DISCOVERY_RANGE",
             "ROS_LOCALHOST_ONLY", "CYCLONEDDS_URI", "RMW_IMPLEMENTATION", "ZENOH_CONFIG_OVERRIDE",
             "ZENOH_SESSION_CONFIG_URI")


def run_main(argv, capsys):
    code = main(argv)
    out, err = capsys.readouterr()
    return code, out, err


class ManualObserver:
    """Deliver raw graphs only when a test calls `report`."""

    source = Source("fake", None)

    def __init__(self):
        self.on_change = None
        self.stopped = False

    def start(self, on_change):
        self.on_change = on_change

    def stop(self):
        self.stopped = True

    def report(self, graph: RawGraph):
        self.on_change(graph)


class ScriptedObserver:
    """Deliver each raw graph at its delay after `start` from its own thread, then interrupt the main thread if asked.

    `script` is `(delay, raw graph)` pairs in time order, in seconds. The interrupt is the SIGINT of Ctrl-C.
    """

    source = Source("fake", None)

    def __init__(self, *script: tuple[float, RawGraph], interrupt_at: float | None = None):
        self._steps = [*script] + ([] if interrupt_at is None else [(interrupt_at, None)])
        self._cancel = threading.Event()
        self._thread: threading.Thread | None = None
        self.started = False
        self.stopped = False

    def start(self, on_change):
        self.started = True
        self._thread = threading.Thread(target=self._run, args=(on_change, time.monotonic()), daemon=True)
        self._thread.start()

    def stop(self):
        self._cancel.set()
        if self._thread is not None:
            self._thread.join()
        self.stopped = True

    def _run(self, on_change, start):
        for delay, graph in self._steps:
            if self._cancel.wait(max(0.0, start + delay - time.monotonic())):
                return
            if graph is not None:
                on_change(graph)
            else:
                # A signal sent to the main thread ends its lock wait at once; `_thread.interrupt_main` does not.
                signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)


class TapObserver(ManualObserver):
    """Record each `set_taps` call and give the tap report a test sets."""

    def __init__(self):
        super().__init__()
        self.calls: list[dict[str, TapSpec]] = []
        self.taps = TapReport(0.0)

    def set_taps(self, wanted):
        self.calls.append(dict(wanted))

    def tap_report(self):
        return self.taps


def watch(*topics: str) -> str:
    return json.dumps({"type": "watch", "schema": 1, "topics": list(topics)})


def inspect(topic: str | None) -> str:
    return json.dumps({"type": "inspect", "schema": 1, "topic": topic})


async def next_text(ws, kind: str, timeout: float = 2.0, until=lambda m: True) -> dict:
    """Read frames until a text message of `kind` that `until` accepts; skip every other frame."""
    deadline = asyncio.get_running_loop().time() + timeout
    while (left := deadline - asyncio.get_running_loop().time()) > 0:
        msg = await ws.receive(timeout=left)
        if msg.type == aiohttp.WSMsgType.TEXT:
            data = json.loads(msg.data)
            if data["type"] == kind and until(data):
                return data
    raise AssertionError(f"no {kind} message in {timeout} s")


ADD = "example_interfaces/srv/AddTwoInts"
REQUEST = b"\x00\x01\x00\x00" + bytes(16)  # two int64 of zero behind the CDR header


def call_text(number: int, service: str = "/add", ros_type: str = ADD, request: bytes = REQUEST) -> str:
    """Write the `call` message a page sends for one press of Call."""
    return json.dumps({"type": "call", "schema": 1, "id": number, "service": service, "ros_type": ros_type,
                       "request": base64.b64encode(request).decode()})


async def next_reply(ws, timeout: float = 2.0) -> tuple[dict, bytes]:
    """Read frames until a binary `reply` frame; give its header and its bytes."""
    deadline = asyncio.get_running_loop().time() + timeout
    while (left := deadline - asyncio.get_running_loop().time()) > 0:
        msg = await ws.receive(timeout=left)
        if msg.type == aiohttp.WSMsgType.BINARY:
            (length,) = struct.unpack(">I", msg.data[:4])
            header = json.loads(msg.data[4:4 + length])
            if header["type"] == "reply":
                return header, msg.data[4 + length:]
    raise AssertionError(f"no reply frame in {timeout} s")


def _raw(prefix_hex: str, name: str) -> RawParticipant:
    prefix = bytes.fromhex(prefix_hex)
    return RawParticipant(prefix + bytes(10) + bytes.fromhex("000001c1"),
                          (("__Hostname", "robot"), ("__Pid", "7"), ("__ProcessName", name)))


A, B, C = _raw("010f", "talker"), _raw("0110", "listener"), _raw("0110", "other")
F133_SIGHTINGS = (
    Sighting(71, A, "eno1", "multicast"),
    Sighting(71, A, "lo", "multicast"),
    Sighting(71, B, "eno1", "multicast"),
    Sighting(0, C, "eno1", "multicast"),
)


def ss_line(port: int, users: str = "") -> str:
    return f"UNCONN 0      0      0.0.0.0:{port} 0.0.0.0:* {users}".rstrip()


SS_TALKER = [ss_line(25162, 'users:(("talker",pid=11,fd=5))'), ss_line(25163, 'users:(("talker",pid=11,fd=6))')]
SS_LISTENER = [ss_line(port, f'users:(("listener",pid=12,fd={fd}))') for fd, port in enumerate((25150, 25160, 25161))]
SS_OTHERS = [
    ss_line(41641, 'users:(("tailscaled",pid=13,fd=3))'),
    ss_line(31920, 'users:(("a",pid=14,fd=3))'), ss_line(31921, 'users:(("b",pid=15,fd=3))'),
    ss_line(7410),
    ss_line(5353, 'users:(("mdns",pid=16,fd=3))'), ss_line(5354, 'users:(("mdns",pid=16,fd=4))'),
]
SS_TEXT = "\n".join(SS_TALKER + SS_LISTENER + SS_OTHERS) + "\n"

# `ip -o -4 addr show` on the owner's laptop with the Unitree B2 cable in: enp7s0 holds two subnets.
IP_TEXT = """\
1: lo    inet 127.0.0.1/8 scope host lo\\       valid_lft forever preferred_lft forever
2: enp7s0    inet 192.168.112.100/24 brd 192.168.112.255 scope global noprefixroute enp7s0\\       valid_lft forever
2: enp7s0    inet 192.168.123.222/24 brd 192.168.123.255 scope global noprefixroute enp7s0\\       valid_lft forever
3: wlp0s20f3    inet 10.36.21.9/16 brd 10.36.255.255 scope global dynamic noprefixroute wlp0s20f3\\       valid_lft 1
9: veth1@if8    inet 172.18.0.1/16 scope global veth1\\       valid_lft forever preferred_lft forever
"""
