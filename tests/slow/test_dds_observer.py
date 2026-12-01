import json
import os
import signal
import subprocess
import sys
import time

import pytest

from roslurk.assemble import assemble
from roslurk.dds_config import interface_config
from roslurk.dds_observer import DdsObserver

from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import Recorder, attach, has_nodes, node_names, ros2

pytestmark = pytest.mark.slow


def talker_listener(bench: Bench):
    talker = bench.start("demo_nodes_cpp", "talker", FAST)
    listener = bench.start("demo_nodes_cpp", "listener", CYCLONE)
    return talker, listener


def test_s1_read_only():
    with Bench(71) as bench:
        talker_listener(bench)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_nodes("/talker", "/listener"), 10)
            nodes = ros2("node", "list", "--no-daemon", "--spin-time", "4", domain=71).split()
            info = ros2("topic", "info", "/chatter", "-v", "--no-daemon", "--spin-time", "4", domain=71)
        finally:
            observer.stop()
    assert sorted(nodes) == ["/listener", "/talker"]
    assert "Subscription count: 1" in info


def test_s2_graph_of_real_nodes():
    with Bench(71) as bench:
        talker, listener = talker_listener(bench)
        observer, recorder = attach(71)
        try:
            graph = recorder.wait(has_nodes("/talker", "/listener"), 10)
        finally:
            observer.stop()
    assert graph is not None
    snap = assemble(graph, observer.source, 1)
    nodes = {n.id: n for n in snap.nodes}
    assert {"/talker", "/listener"} <= set(nodes)
    chatter = next(t for t in snap.topics if t.name == "/chatter")
    assert chatter.types == ("std_msgs/msg/String",)
    assert [e.node for e in chatter.publishers] == ["/talker"]
    assert [e.node for e in chatter.subscribers] == ["/listener"]
    for end in (*chatter.publishers, *chatter.subscribers):
        assert (end.reliability, end.durability) == ("reliable", "volatile")
    participants = {p.id: p for p in snap.participants}
    by_node = {name: participants[nodes[name].participants[0]] for name in ("/talker", "/listener")}
    assert by_node["/talker"].vendor == "Fast DDS" and by_node["/listener"].vendor == "Cyclone DDS"
    assert by_node["/talker"].pid == talker.pid and by_node["/listener"].pid == listener.pid
    assert observer.guid.hex() not in participants


def test_c2_tick_time(capsys):
    with Bench(71) as bench:
        talker_listener(bench)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_nodes("/talker", "/listener"), 10)
            start = time.perf_counter()
            for _ in range(50):
                observer._read_graph()
            mean_ms = (time.perf_counter() - start) / 50 * 1000
        finally:
            observer.stop()
    with capsys.disabled():
        print(f"\nC2: mean observer tick {mean_ms:.2f} ms over 50 ticks (2 nodes)")


def test_s3_sigint_removes_node():
    with Bench(71) as bench:
        talker, _ = talker_listener(bench)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_nodes("/talker", "/listener"), 10)
            bench.stop(talker, signal.SIGINT)
            assert recorder.wait(lambda g: "/talker" not in node_names(g), 5)
        finally:
            observer.stop()


def test_c1_sigkill_lease(capsys):
    with Bench(71) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_nodes("/talker"), 10)
            killed = time.monotonic()
            bench.stop(talker, signal.SIGKILL)
            gone = recorder.wait(lambda g: "/talker" not in node_names(g), 40)
            seconds = time.monotonic() - killed
        finally:
            observer.stop()
    with capsys.disabled():
        print(f"\nC1: SIGKILLed Fast DDS talker gone after {seconds:.1f} s" + ("" if gone else " (still there)"))


def test_s4_late_node_arrives():
    with Bench(72) as bench:
        observer, recorder = attach(72)
        try:
            time.sleep(1)
            bench.start("demo_nodes_cpp", "listener", CYCLONE)
            assert recorder.wait(has_nodes("/listener"), 10)
        finally:
            observer.stop()


def test_s9_late_node_arrives_on_lo():
    local = {"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST"}
    with Bench(73) as bench:
        observer = DdsObserver(73, interface_config(["lo"]))
        recorder = Recorder()
        observer.start(recorder)
        try:
            time.sleep(3)
            bench.start("demo_nodes_cpp", "talker", FAST, env=local)
            bench.start("demo_nodes_cpp", "listener", CYCLONE, env=local)
            assert recorder.wait(has_nodes("/talker", "/listener"), 10)
        finally:
            observer.stop()


def test_s5_dump_with_localhost_range():
    local = {"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST"}
    with Bench(72) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST, env=local)
        bench.start("demo_nodes_cpp", "listener", CYCLONE, env=local)
        env = {k: v for k, v in os.environ.items() if k not in ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY")} | local
        out = subprocess.run(
            [sys.executable, "-m", "roslurk.cli", "dump", "--on", "72", "--seconds", "6"],
            env=env, capture_output=True, text=True, timeout=60, check=True,
        ).stdout
    snap = json.loads(out)
    assert {"/talker", "/listener"} <= {n["id"] for n in snap["nodes"]}
    assert snap["source"] == {"transport": "dds", "domain": 72}


def test_s8_frozen_node_returns_with_its_claim():
    with Bench(72) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        observer, recorder = attach(72)
        try:
            graph = recorder.wait(has_nodes("/talker"), 10)
            assert graph
            (owner,) = {c.participant_guid for c in graph.node_claims if c.name == "talker"}
            talker.send_signal(signal.SIGSTOP)
            frozen = time.monotonic()
            time.sleep(30)
            talker.send_signal(signal.SIGCONT)
            woke = time.monotonic()
            during = [g for t, g in recorder.graphs if frozen < t < woke]
            assert any(owner not in {p.guid for p in g.participants} for g in during)
            back = recorder.wait(
                lambda g: owner in {p.guid for p in g.participants}
                and any(c.participant_guid == owner and c.name == "talker" for c in g.node_claims),
                10,
            )
            assert back
            assert observer._thread.is_alive()
        finally:
            observer.stop()


def test_s602_names_the_node_of_a_process_with_24_byte_gids():
    with Bench(72) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.humble_process()
        observer, recorder = attach(72)
        try:
            graph = recorder.wait(has_nodes("/talker", "/humble_talker"), 10)
        finally:
            observer.stop()
    assert graph is not None, f"nodes seen: {sorted(node_names(recorder.last))}"
    snap = assemble(graph, observer.source, 1)
    chatter = next(t for t in snap.topics if t.name == "/chatter")
    assert {e.node for e in chatter.publishers} == {"/talker", "/humble_talker"}


def test_s6_action_naming():
    with Bench(73) as bench:
        bench.start("action_tutorials_cpp", "fibonacci_action_server", CYCLONE)
        observer, recorder = attach(73)
        try:
            graph = recorder.wait(lambda g: any(a.name.endswith("fibonacci") for a in assemble(g, observer.source, 1).actions), 10)
        finally:
            observer.stop()
    assert graph is not None, f"no fibonacci action; topics seen: {sorted({e.dds_topic for e in recorder.last.endpoints})}"
    snap = assemble(graph, observer.source, 1)
    (action,) = [a for a in snap.actions if a.name.endswith("fibonacci")]
    assert len(action.servers) == 1
    assert any(t.endswith("/action/Fibonacci") for t in action.types), action.types
    assert not any("_action" in t.name for t in snap.topics)


def test_s1021_two_observers_of_one_domain_run_in_one_process():
    from roslurk.address import parse_address
    from roslurk.sources import open_observer

    address = parse_address("dds:71:lo")
    # The second observer runs under a spare Cyclone id and names domain 71 as the one on the wire.
    observers = [open_observer(address, {}), open_observer(address, {}, 233)]
    recorders = [Recorder(), Recorder()]
    with Bench(71) as bench:
        talker_listener(bench)
        try:
            for observer, recorder in zip(observers, recorders):
                observer.start(recorder)
            seen = [recorder.wait(has_nodes("/talker", "/listener"), 15) for recorder in recorders]
        finally:
            for observer in observers:
                observer.stop()
    assert all(graph is not None for graph in seen), [sorted(node_names(r.last)) for r in recorders]
    assert observers[0].guid != observers[1].guid
