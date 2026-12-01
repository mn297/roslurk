import gzip
import json
import subprocess
import sys
from pathlib import Path

import pytest

from tests.slow.bench import FAST, Bench
from tests.slow.helpers import definitions_of, free_port

pytestmark = pytest.mark.slow

DOMAIN = 71
ROOT = Path(__file__).resolve().parents[2]
DATABASE = ROOT / "src" / "roslurk" / "ros_msgs.json.gz"
MODERN = "roslurk's built-in set (Jazzy, Kilted, Lyrical)"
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
    assert len(rolling) > 400 and unknown == []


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
