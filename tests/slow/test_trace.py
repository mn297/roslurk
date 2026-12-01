import json
import re
import signal
import subprocess
import time

import pytest

from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import LineReader, run_roslurk, start_roslurk

pytestmark = pytest.mark.slow

LATE = ("--ros-args", "-r", "__node:=late")


@pytest.fixture
def bench():
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        yield bench


def start_late(bench: Bench) -> subprocess.Popen:
    return bench.start("demo_nodes_cpp", "talker", CYCLONE, LATE)


def kill_hard(node: subprocess.Popen) -> None:
    node.send_signal(signal.SIGKILL)
    node.wait(5)


def test_s701_graph_and_path_between_two_vendors(bench):
    code, out, err = run_roslurk("graph", "/talker", "--on", "71", "--seconds", "6", "--json")
    assert code == 0, err
    message = json.loads(out)
    assert message["type"] == "graph"
    found = [(link["source"], link["target"], link["name"]) for link in message["links"]]
    assert ("/talker", "/listener", "/chatter") in found
    code, out, err = run_roslurk("path", "/talker", "/listener", "--on", "71", "--seconds", "6")
    assert code == 0, err
    assert out.splitlines()[0] == "dds:71  /talker -> /listener  1 hop  1 path"
    code, out, err = run_roslurk("path", "/listener", "/talker", "--on", "71", "--seconds", "6")
    assert (code, out) == (1, "")
    assert err == "roslurk: no path from /listener to /talker. There is one from /talker to /listener.\n"


def test_s702_watch_sees_a_node_join_leave_and_restart(bench):
    watch = start_roslurk("watch", "--on", "71", "--seconds", "6", "--json")
    lines = LineReader(watch)

    def late_change(op: str, timeout: float, until=lambda change: True) -> tuple[dict, float]:
        """Read `changes` messages until one holds a change of `node:/late` that fits, and say how long it took."""
        start = time.monotonic()
        while (left := start + timeout - time.monotonic()) > 0 and (line := lines.next(left)) is not None:
            message = json.loads(line)
            assert message["type"] == "changes"
            for change in message["changes"]:
                if change["key"] == "node:/late" and change["op"] == op and until(change):
                    return change, time.monotonic() - start
        raise AssertionError(f"no {op} change of node:/late in {timeout} s")

    try:
        base = lines.next(20)
        assert base is not None, "watch printed no base snapshot"
        nodes = {n["id"] for n in json.loads(base)["nodes"]}
        assert {"/talker", "/listener"} <= nodes and "/late" not in nodes

        late = start_late(bench)
        _, joined = late_change("added", 10)
        late.send_signal(signal.SIGINT)
        _, left = late_change("removed", 5)
        late.wait(5)
        late = start_late(bench)
        late_change("added", 10)
        kill_hard(late)
        start_late(bench)
        second, doubled = late_change("changed", 5, lambda c: len(c["after"]) == 2)
        last, single = late_change("changed", 15, lambda c: len(c["after"]) == 1)
        assert set(last["after"]) < set(second["after"])
        print(f"S702: joined {joined:.1f} s, left {left:.1f} s, second process {doubled:.1f} s, "
              f"one again {single:.1f} s later")
    finally:
        watch.send_signal(signal.SIGINT)
        try:
            watch.wait(10)
        except subprocess.TimeoutExpired:
            watch.kill()
        err = watch.stderr.read()
    assert watch.returncode == -signal.SIGINT and "Traceback" not in err, err


def test_s703_wait_ends_when_a_node_starts_times_out_or_is_gone(bench):
    waiting = start_roslurk("wait", "/late", "--on", "71", "--timeout", "40")
    try:
        time.sleep(3)
        assert waiting.poll() is None
        late = start_late(bench)
        started = time.monotonic()
        out, err = waiting.communicate(timeout=15)
        answered = time.monotonic() - started
    finally:
        waiting.kill()
    assert waiting.returncode == 0 and re.fullmatch(r"there after \d+\.\d s\n", out), (out, err)

    code, out, err = run_roslurk("wait", "/nosuch", "--on", "71", "--timeout", "3")
    assert (code, out, err) == (1, "", "roslurk: still missing after 3.0 s: /nosuch\n")

    kill_hard(late)
    code, out, err = run_roslurk("wait", "/late", "--gone", "--on", "71", "--timeout", "40")
    assert code == 0 and re.fullmatch(r"gone after \d+\.\d s\n", out), (out, err)
    print(f"S703: there {answered:.1f} s after the start; {out.strip()} of the hard kill")
