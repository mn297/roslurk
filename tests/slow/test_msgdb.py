import asyncio
import gzip
import json
import re
import subprocess
import sys
from pathlib import Path

import pytest

from tests.helpers import next_text
from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import attach, connect, definitions_of, first_snapshot_with, free_port, start_serve, stop_serve

pytestmark = pytest.mark.slow

DOMAIN = 71
ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "src" / "roslurk" / "ros_msgs.json.gz"
MODERN = "roslurk's built-in set (Jazzy, Kilted, Lyrical)"
# The parts of the one service that Rolling has and no distribution of the database does.
ROLLING_ONLY = [f"rosbag2_interfaces/srv/GetSubscribedTopics_{part}" for part in ("Request", "Response")]
# The pixi environment that holds each distribution's message packages.
ENVIRONMENTS = {"humble": "msgdb-humble", "jazzy": "msgdb", "kilted": "msgdb-kilted", "lyrical": "msgdb-lyrical"}


def part(tmp_path: Path, distro: str, environment: str) -> Path:
    """Read one distribution's message packages in its own environment, as `pixi run msgdb` does."""
    out = tmp_path / f"{distro}.json"
    run = subprocess.run(["pixi", "run", "-e", environment, "python", "-I", "tools/build_msgdb.py", "part", distro,
                          str(out)], cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stdout + run.stderr
    return out


def test_s308_msgdb_task_writes_the_committed_file(tmp_path):
    parts = [str(part(tmp_path, distro, environment)) for distro, environment in ENVIRONMENTS.items()]
    out = tmp_path / "ros_msgs.json.gz"
    run = subprocess.run([sys.executable, "-I", "tools/build_msgdb.py", "merge", str(out), *parts],
                         cwd=ROOT, capture_output=True, text=True, timeout=600)
    assert run.returncode == 0, run.stdout + run.stderr
    assert out.read_bytes() == DATABASE.read_bytes()


def test_s1011_every_type_hash_of_rolling_is_one_the_database_holds(tmp_path, capsys):
    rolling = json.loads(part(tmp_path, "rolling", "msgdb-rolling").read_text(encoding="utf-8"))["types"]
    held = json.loads(gzip.decompress(DATABASE.read_bytes()))["types"]
    unknown = sorted(name for name, entry in rolling.items()
                     if entry["hash"] not in {h for variant in held.get(name, ()) for h in variant["in"].values()})
    with capsys.disabled():
        print(f"\nS1011: {len(rolling)} Rolling types, {len(unknown)} with a hash the database lacks")
    assert len(rolling) > 400 and unknown == ROLLING_ONLY


def test_s309_serve_finds_definitions_in_an_install_prefix_and_the_database():
    prefix = Path(sys.prefix)
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        from_prefix = definitions_of("/chatter", DOMAIN, free_port(), "--msgs", str(prefix))
        from_database = definitions_of("/chatter", DOMAIN, free_port(), source=MODERN)
    string = (prefix / "share" / "std_msgs" / "msg" / "String.msg").read_text(encoding="utf-8")
    assert from_prefix and from_prefix["ros_type"] == "std_msgs/msg/String"
    assert from_prefix["source"] == str(prefix / "share")
    assert from_database and from_database["source"] == MODERN
    assert from_database["texts"] == {"std_msgs/msg/String": string}


def test_s1040_a_define_gets_the_parts_by_the_hash_the_service_endpoints_announce():
    service, port = "rcl_interfaces/srv/DescribeParameters", free_port()
    nodes = {"/talker", "/fibonacci_action_server"}

    async def define():
        session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
        try:
            assert await first_snapshot_with(ws, nodes, 20)
            await ws.send_str(json.dumps({"type": "define", "schema": 1, "ros_type": service}))
            return [await next_text(ws, "definitions", timeout=10) for _ in range(2)]
        finally:
            await ws.close()
            await session.close()

    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("action_tutorials_cpp", "fibonacci_action_server", CYCLONE)
        serve = start_serve(DOMAIN, port)
        try:
            parts = asyncio.run(define())
        finally:
            stop_serve(serve)
        observer, recorder = attach(DOMAIN)
        try:
            graph = recorder.wait(lambda g: len({e.guid[:2] for e in g.endpoints if "/_action/" in e.dds_topic
                                                 or e.dds_topic.startswith("rq/")}) == 2, 20)
        finally:
            observer.stop()
    assert [p["ros_type"] for p in parts] == [service + "_Request", service + "_Response"]
    assert {p["source"] for p in parts} == {MODERN}
    ends = [e for e in graph.endpoints if "/_action/" in e.dds_topic or e.dds_topic.startswith(("rq/", "rr/"))]
    assert {e.guid[:2].hex() for e in ends} == {"010f", "0110"} and any("feedback" in e.dds_topic for e in ends)
    assert [e.dds_topic for e in ends if not re.fullmatch(r"RIHS01_[0-9a-f]{64}", e.type_hash or "")] == []
