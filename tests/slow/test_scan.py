import json
import os
import shlex
import subprocess
import sys
import threading
import time

import pytest

from roslurk.assemble import participant
from roslurk.scan import listen

from tests.slow.bench import B2_LO_XML, CYCLONE, FAST, Bench
from tests.slow.helpers import ros2

pytestmark = pytest.mark.slow


def scan_json(*args: str, env=None) -> dict:
    out = subprocess.run(
        [sys.executable, "-m", "roslurk.cli", "scan", "--json", *args],
        env=env, capture_output=True, text=True, timeout=120,
    ).stdout
    return json.loads(out)


def tranche(message: dict, domain: int) -> dict | None:
    return next((t for t in message["tranches"] if t["domain"] == domain), None)


def test_s101_scan_hears_the_bench():
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        message = scan_json("--seconds", "10", "--passive")
    row = tranche(message, 71)
    assert row is not None, message
    assert len(row["participants"]) == 2
    assert {p["vendor"] for p in row["participants"]} == {"Fast DDS", "Cyclone DDS"}
    assert len(row["interfaces"]) == 1
    assert "multicast" in row["found_by"]


def test_c102_first_sighting_per_vendor(capsys):
    first: dict[str, float] = {}
    start = {}
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        time.sleep(5)  # Past the startup burst, so the numbers show how fast a running system is heard.
        for sighting in listen(12, lambda interfaces, skipped: start.setdefault("t", time.monotonic())):
            if sighting.domain == 71:
                first.setdefault(participant(sighting.participant).vendor, time.monotonic() - start["t"])
    with capsys.disabled():
        found = ", ".join(f"{vendor} after {seconds:.1f} s" for vendor, seconds in sorted(first.items()))
        print(f"\nC102: first sighting on domain 71: {found or 'none'}")


LOCAL = {"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST"}


def localhost_bench(bench: Bench) -> None:
    bench.start("demo_nodes_cpp", "talker", FAST, env=LOCAL)
    bench.start("demo_nodes_cpp", "listener", CYCLONE, env=LOCAL)


def test_s102_probe_finds_localhost_bench():
    with Bench(72) as bench:
        localhost_bench(bench)
        passive = scan_json("--seconds", "6", "--passive")
        active = scan_json("--seconds", "6")
    assert tranche(passive, 72) is None
    row = tranche(active, 72)
    assert row is not None, active
    assert (row["address"], row["found_by"], len(row["participants"])) == ("dds:72:lo", ["probe"], 2)
    assert 72 in active["probed"]


def node_ids(argv, env) -> set[str]:
    out = subprocess.run([sys.executable, "-m", "roslurk.cli", *argv], env=env,
                         capture_output=True, text=True, timeout=60).stdout
    return {n["id"] for n in json.loads(out)["nodes"]}


def test_s103_env_and_on_reach_the_localhost_bench():
    clean = {k: v for k, v in os.environ.items()
             if k not in ("ROS_DOMAIN_ID", "CYCLONEDDS_URI", "ROS_AUTOMATIC_DISCOVERY_RANGE", "ROS_LOCALHOST_ONLY")}
    with Bench(72) as bench:
        localhost_bench(bench)
        lines = subprocess.run([sys.executable, "-m", "roslurk.cli", "env", "72:lo"], env=clean,
                               capture_output=True, text=True, timeout=30, check=True).stdout.splitlines()
        exported = dict(shlex.split(line.removeprefix("export "))[0].split("=", 1) for line in lines)
        via_env = node_ids(["ls", "--seconds", "6", "--json"], clean | exported)
        via_on = node_ids(["ls", "--on", "dds:72:lo", "--seconds", "6", "--json"], clean)
    assert set(exported) == {"ROS_DOMAIN_ID", "CYCLONEDDS_URI"}
    assert {"/talker", "/listener"} <= via_env
    assert {"/talker", "/listener"} <= via_on


def test_c103_scan_wall_time(capsys):
    with Bench(72) as bench:
        localhost_bench(bench)
        start = time.perf_counter()
        scan_json("--seconds", "6")
        seconds = time.perf_counter() - start
    with capsys.disabled():
        print(f"\nC103: scan --seconds 6 with probes took {seconds:.1f} s wall time")


def test_s401_one_row_per_reach_group():
    with Bench(72) as bench:
        bench.start("demo_nodes_cpp", "listener", CYCLONE, env={"CYCLONEDDS_URI": B2_LO_XML})
        bench.start("demo_nodes_cpp", "talker", CYCLONE)
        time.sleep(3)  # The scan reads the socket table once at its start, so the nodes hold their ports first.
        message = scan_json("--seconds", "8")
    rows = [t for t in message["tranches"] if t["domain"] == 72]
    names = {t["address"]: {p["process_name"] for p in t["participants"]} for t in rows}
    assert len(rows) == 2, message
    lo = next(t for t in rows if t["interfaces"] == ["lo"])
    other = next(t for t in rows if "lo" not in t["interfaces"])
    assert lo["found_by"] == ["probe"] and names[lo["address"]] == {"listener"}, message
    assert names[other["address"]] == {"talker"}, message


SERVER_PORT = 11871  # not the default 11811, so the test never meets a server the owner runs


def test_s402_unread_domain_and_discovery_servers():
    client = {"ROS_DISCOVERY_SERVER": f"127.0.0.1:{SERVER_PORT}"}
    with Bench(73) as bench:
        server = bench.discovery_server(SERVER_PORT)
        bench.start("demo_nodes_cpp", "talker", FAST, env=client)
        bench.start("demo_nodes_cpp", "listener", FAST, env=client)
        time.sleep(3)  # The scan reads the socket table once at its start, so the processes hold their ports first.
        message = scan_json("--seconds", "6", env={**os.environ, **client})
        started = list(bench.processes)
    assert all(process.poll() is not None for process in started), "a server or client is left"
    assert server.poll() is not None
    assert tranche(message, 73) is None, message
    unread = [u for u in message["unread"] if u["domain"] == 73]
    assert len(unread) == 1 and len(unread[0]["processes"]) == 2, message
    table = [s for s in message["servers"] if s["found_by"] == "socket table" and SERVER_PORT in s["ports"]]
    assert len(table) == 1 and table[0]["process_name"].startswith("fast-discovery-"), message
    assert {"found_by": "environment", "address": f"127.0.0.1:{SERVER_PORT}", "pid": None, "process_name": None,
            "ports": []} in message["servers"], message


def stream_scan(seconds: int, env: dict,
                *args: str) -> tuple[subprocess.Popen, list[tuple[float, dict]], threading.Thread]:
    """Start `roslurk scan --json --stream` as a child, and stamp each line it prints with the s since its start."""
    stamped: list[tuple[float, dict]] = []
    start = time.monotonic()
    child = subprocess.Popen(
        [sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds", str(seconds), *args],
        env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)

    def stamp() -> None:
        for line in child.stdout:
            stamped.append((time.monotonic() - start, json.loads(line)))

    reader = threading.Thread(target=stamp, daemon=True)
    reader.start()
    return child, stamped, reader


def rows_of(message: dict, domain: int) -> list[dict]:
    return [t for t in message["tranches"] if t["domain"] == domain]


def test_s1020_a_streamed_scan_prints_the_row_of_the_shells_domain_in_its_first_seconds(capsys):
    env = {**os.environ, "ROS_DOMAIN_ID": "71"}
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        time.sleep(5)  # Past the startup burst of announcements, so the first rows come from the probes.
        child, stamped, reader = stream_scan(8, env)
        try:
            assert child.wait(timeout=60) == 0, child.stderr.read()
            reader.join(timeout=10)
        finally:
            child.kill()
    with_row = [(at, message) for at, message in stamped if rows_of(message, 71)]
    assert with_row, stamped
    first_at, first = with_row[0]
    last_at, last = stamped[-1]
    assert first_at < 3 and first["done"] is False, (first_at, first)
    assert all("probe" in row["found_by"] for row in rows_of(first, 71)), first
    assert [message["done"] for _, message in stamped] == [False] * (len(stamped) - 1) + [True]
    assert last_at >= 8, last_at
    assert sum(len(row["participants"]) for row in rows_of(last, 71)) == 2, last
    assert last["quick"]["domain"] == 71 and "lo" in last["quick"]["interfaces"], last
    with capsys.disabled():
        print(f"\nC1020: first line with a row of dds:71 after {first_at:.2f} s; the last line after {last_at:.2f} s; "
              f"{len(stamped)} lines; probed {', '.join(last['quick']['interfaces'])}")


def test_s1023_the_quick_look_adds_no_node_and_no_subscription():
    env = {**os.environ, "ROS_DOMAIN_ID": "71"}
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        time.sleep(3)
        child, stamped, reader = stream_scan(16, env)
        try:
            time.sleep(2)  # The probes of the shell's domain run from the scan's first moment.
            nodes = ros2("node", "list", "--no-daemon", "--spin-time", "4", domain=71).split()
            info = ros2("topic", "info", "/chatter", "-v", "--no-daemon", "--spin-time", "4", domain=71)
            still_running = child.poll() is None
            assert child.wait(timeout=60) == 0, child.stderr.read()
            reader.join(timeout=10)
        finally:
            child.kill()
    assert still_running, "the scan ended before the ros2 commands had looked"
    assert len(stamped[-1][1]["quick"]["interfaces"]) >= 1 and rows_of(stamped[-1][1], 71), stamped[-1]
    assert sorted(nodes) == ["/listener", "/talker"]
    assert "Subscription count: 1" in info
