"""Run roslurk's core checks on the nodes of the ROS 2 distribution that `ROSLURK_DISTRO` names.

`pixi run test-distro humble` runs them on Humble's nodes while roslurk runs from the default environment; with
the variable unset the nodes are the bench environment's own. `FACTS` holds what differs between the
distributions, each value measured on these nodes.
"""

import json
import os
import shlex
import socket
import time
from dataclasses import dataclass

import pytest

from roslurk.assemble import assemble
from roslurk.dds_config import pick_config
from roslurk.dds_observer import DdsObserver
from roslurk.observer import TapSpec
from roslurk.query import PARAMETER_SERVICES, is_infrastructure

from tests.slow.bench import B2_LO_XML, CYCLONE, FAST, Bench, ros_install
from tests.slow.helpers import (
    EXPECTED, Recorder, attach, definitions_of, free_port, has_nodes, node_names, ours, run_roslurk, start_pairs,
)

pytestmark = [pytest.mark.slow, pytest.mark.distro]

DOMAIN = 73
STD_STRING = ("std_msgs/msg/String", "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18")
EXAMPLE_STRING = ("example_interfaces/msg/String",
                  "RIHS01_5509d866a579951f2fc6c19577c32605ba16f308cae7b498341d79536d4eb06b")
OLD_FIBONACCI, FIBONACCI = "action_tutorials_interfaces/action/Fibonacci", "example_interfaces/action/Fibonacci"
RANGE = ("ROS_AUTOMATIC_DISCOVERY_RANGE", "LOCALHOST")
JOINT_STATE, TF = "sensor_msgs/msg/JointState", "tf2_msgs/msg/TFMessage"
JOINT_STATE_HASH = "RIHS01_a13ee3a330e346c9d87b5aa18d24e11690752bd33a0350f11c5882bc9179260e"
JOINTS = "{name: [hip, knee, ankle], position: [0.1, 0.2, 0.3]}"
TRANSFORMS = "{transforms: [{header: {frame_id: odom}, child_frame_id: base_link}]}"


@dataclass(frozen=True)
class Facts:
    """What the demo nodes of one ROS 2 distribution announce, where the distributions differ."""

    type_hash: bool  # every writer announces `typehash=RIHS01_...` in USER_DATA
    type_description: bool  # every node serves `get_type_description`
    fast_dds_process: bool  # a Fast DDS participant announces its host and its PID
    chatter: tuple[str, str]  # the type of the demo talker's `/chatter`, and that type's hash
    fibonacci: str  # the type of the action tutorial's `/fibonacci`
    localhost: tuple[str, str]  # the variable and value that keep a system's discovery on this host
    definitions: str  # where `serve` takes the definition of the Fast DDS talker's `/chatter` from, with no `--msgs`
    lo_reads: tuple[str, ...]  # the vendors an observer bound to `lo` reads of a system kept on localhost


HUMBLE_SET, MODERN_SET = "roslurk's built-in set (Humble)", "roslurk's built-in set (Jazzy, Kilted, Lyrical)"
BOTH = ("Cyclone DDS", "Fast DDS")
# A Cyclone DDS 11 node whose discovery range is LOCALHOST does not answer an observer bound to `lo`.
FAST_ONLY = ("Fast DDS",)
FACTS = {
    "humble": Facts(False, False, False, STD_STRING, OLD_FIBONACCI, ("ROS_LOCALHOST_ONLY", "1"), HUMBLE_SET, BOTH),
    "iron": Facts(True, True, True, STD_STRING, OLD_FIBONACCI, RANGE, MODERN_SET, BOTH),
    "jazzy": Facts(True, True, True, STD_STRING, OLD_FIBONACCI, RANGE, MODERN_SET, BOTH),
    "kilted": Facts(True, True, True, STD_STRING, FIBONACCI, RANGE, MODERN_SET, BOTH),
    "lyrical": Facts(True, True, True, EXAMPLE_STRING, FIBONACCI, RANGE, MODERN_SET, FAST_ONLY),
    "rolling": Facts(True, True, True, EXAMPLE_STRING, FIBONACCI, RANGE, MODERN_SET, FAST_ONLY),
}


@pytest.fixture(scope="module")
def facts() -> Facts:
    return FACTS[ros_install().distro]


def observe(predicate, timeout: float = 15):
    """Attach an observer to the bench domain until `predicate` holds for a snapshot, and return that snapshot."""
    observer, recorder = attach(DOMAIN)
    try:
        graph = recorder.wait(lambda g: predicate(assemble(g, observer.source, 1)), timeout)
    finally:
        observer.stop()
    assert graph is not None, f"nodes seen: {sorted(node_names(recorder.last))}"
    return assemble(graph, observer.source, 1)


def test_s1001_nodes_topic_type_qos_and_processes(facts):
    with Bench(DOMAIN) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        listener = bench.start("demo_nodes_cpp", "listener", CYCLONE)
        pids = bench.pid(talker), bench.pid(listener)
        snap = observe(lambda s: {"/talker", "/listener"} <= {n.id for n in s.nodes})
    nodes = {n.id: n for n in snap.nodes}
    chatter = next(t for t in snap.topics if t.name == "/chatter")
    assert chatter.types == (facts.chatter[0],)
    assert [e.node for e in chatter.publishers] == ["/talker"]
    assert [e.node for e in chatter.subscribers] == ["/listener"]
    for end in (*chatter.publishers, *chatter.subscribers):
        assert (end.reliability, end.durability) == ("reliable", "volatile")
    participants = {p.id: p for p in snap.participants}
    fast, cyclone = (participants[nodes[name].participants[0]] for name in ("/talker", "/listener"))
    host = socket.gethostname()
    named = (cyclone.vendor, cyclone.host, cyclone.pid, cyclone.process_name)
    assert named == ("Cyclone DDS", host, pids[1], "listener")
    announced = (host, pids[0]) if facts.fast_dds_process else (None, None)
    assert (fast.vendor, fast.host, fast.pid, fast.process_name) == ("Fast DDS", *announced, None)


@pytest.mark.parametrize("rmw", [FAST, CYCLONE])
def test_s1002_service_action_and_what_the_hide_rule_keeps(facts, rmw):
    ours_nodes = {"/add_two_ints_server", "/fibonacci_action_server"}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "add_two_ints_server", rmw)
        bench.start("action_tutorials_cpp", "fibonacci_action_server", rmw)
        # The snapshot must hold all that a node announces, so it waits for each node's own services too.
        own = PARAMETER_SERVICES if facts.type_description else PARAMETER_SERVICES - {"get_type_description"}
        wanted = {"/add_two_ints", *(f"{node}/{name}" for node in ours_nodes for name in own)}
        snap = observe(lambda s: any(a.servers for a in s.actions)
                       and wanted <= {v.name for v in s.services if v.servers}
                       and {"/parameter_events", "/rosout"} <= {t.name for t in s.topics})
    vendors = {p.id: p.vendor for p in snap.participants}
    served_by = {n.id: [vendors[p] for p in n.participants] for n in snap.nodes if n.id in ours_nodes}
    assert served_by == dict.fromkeys(ours_nodes, ["Fast DDS" if rmw == FAST else "Cyclone DDS"])
    (service,) = [s for s in snap.services if s.name == "/add_two_ints"]
    assert (service.types, service.servers) == (("example_interfaces/srv/AddTwoInts",), ("/add_two_ints_server",))
    (action,) = [a for a in snap.actions if a.name == "/fibonacci"]
    assert (action.types, action.servers) == ((facts.fibonacci,), ("/fibonacci_action_server",))
    services = {s.name for s in snap.services if ours_nodes & {*s.servers, *s.clients}}
    topics = {t.name for t in snap.topics if ours_nodes & {e.node for e in (*t.publishers, *t.subscribers)}}
    assert {name for name in services if not is_infrastructure("service", name)} == {"/add_two_ints"}
    assert {name for name in topics if not is_infrastructure("topic", name)} == set()
    hidden = {name.rpartition("/")[2] for name in services} - {"add_two_ints"}
    assert hidden <= PARAMETER_SERVICES
    assert ("get_type_description" in hidden) == facts.type_description
    assert topics == {"/parameter_events", "/rosout"}


def tap(topics: dict[str, str], seconds: float = 8):
    """Tap the named topics of the bench domain once each has a writer, and return the report after `seconds`."""
    observer, recorder = attach(DOMAIN)
    try:
        written = {"rt" + topic for topic in topics}
        assert recorder.wait(
            lambda g: written <= {e.dds_topic for e in g.endpoints if e.direction == "pub"}, 30), "no writers"
        observer.set_taps({topic: TapSpec(ros_type) for topic, ros_type in topics.items()})
        time.sleep(seconds)
        return observer.tap_report()
    finally:
        observer.stop()


# One test per vendor: beside Fast DDS publishers, Kilted's own Cyclone `ros2 topic pub` ends with SIGSEGV,
# with or without roslurk on the domain.
def sequences_and_hashes(facts: Facts, rmw: str, more: dict[str, str]):
    topics = {"/joint_states": JOINT_STATE, "/tf": TF, **more}
    with Bench(DOMAIN) as bench:
        if more:
            bench.start("demo_nodes_cpp", "talker", rmw)
        bench.pub("/joint_states", JOINT_STATE, JOINTS, 20, rmw)
        bench.pub("/tf", TF, TRANSFORMS, 20, rmw)
        report = tap(topics)
    read = {topic: (state.matched, state.received > 0) for topic, state in report.taps.items()}
    assert read == {topic: (1, True) for topic in topics}
    assert b"ankle" in report.newest["/joint_states"][1]
    assert b"base_link" in report.newest["/tf"][1]
    assert report.taps["/joint_states"].hz == pytest.approx(20, abs=2)
    assert report.definitions == {}  # A ROS writer's type is never fetched, also where it announces one.
    hashes = {topic: state.type_hashes for topic, state in report.taps.items()}
    if facts.type_hash:
        assert hashes["/joint_states"] == (JOINT_STATE_HASH,)
        assert all(len(found) == 1 for found in hashes.values()), hashes
    else:
        assert hashes == {topic: () for topic in topics}
    return report


def test_s1003_taps_read_fast_dds_messages_with_sequences_and_the_type_hash(facts):
    report = sequences_and_hashes(facts, FAST, {"/chatter": facts.chatter[0]})
    assert b"Hello World: " in report.newest["/chatter"][1]
    if facts.type_hash:
        assert report.taps["/chatter"].type_hashes == (facts.chatter[1],)


def test_s1009_taps_read_cyclone_messages_with_sequences_and_the_type_hash(facts):
    sequences_and_hashes(facts, CYCLONE, {})


def test_s1004_doctor_flags_the_mismatched_pairs():
    with Bench(DOMAIN) as bench:
        start_pairs(bench)
        time.sleep(8)
        code, out, err = run_roslurk("doctor", "--on", str(DOMAIN), "--seconds", "6", "--json")
    assert code == 1, err
    assert ours(json.loads(out)) == EXPECTED


def test_s1005_scan_hears_both_vendors():
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        code, out, err = run_roslurk("scan", "--json", "--seconds", "10", "--passive", timeout=120)
    assert code == 0, err
    rows = [t for t in json.loads(out)["tranches"] if t["domain"] == DOMAIN]
    assert len(rows) == 1, out
    assert sorted(p["vendor"] for p in rows[0]["participants"]) == ["Cyclone DDS", "Fast DDS"]
    assert "multicast" in rows[0]["found_by"]


def test_s1006_a_system_kept_on_localhost_is_read_through_its_own_variable(facts):
    local = dict([facts.localhost])
    observer, recorder = DdsObserver(DOMAIN, pick_config(local)), Recorder()
    with Bench(DOMAIN) as bench:
        observer.start(recorder)
        try:
            time.sleep(3)  # The nodes start after the observer, which must keep pinging their ports.
            bench.start("demo_nodes_cpp", "talker", FAST, env=local)
            bench.start("demo_nodes_cpp", "listener", CYCLONE, env=local)
            graph = recorder.wait(has_nodes("/talker", "/listener"), 15)
        finally:
            observer.stop()
    assert graph is not None, f"nodes seen: {sorted(node_names(recorder.last))}"


def test_s1012_scan_finds_a_system_kept_on_localhost_and_its_lo_address_reads_it(facts):
    local = dict([facts.localhost])
    nodes = {"Fast DDS": "/talker", "Cyclone DDS": "/listener"}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST, env=local)
        bench.start("demo_nodes_cpp", "listener", CYCLONE, env=local)
        time.sleep(3)  # The scan reads the socket table once at its start, so the nodes hold their ports first.
        code, out, err = run_roslurk("scan", "--json", "--seconds", "6", timeout=120)
        assert code == 0, err
        rows = [t for t in json.loads(out)["tranches"] if t["domain"] == DOMAIN and "lo" in t["interfaces"]]
        assert len(rows) == 1, out
        assert sorted(p["vendor"] for p in rows[0]["participants"]) == sorted(facts.lo_reads)
        code, out, err = run_roslurk("ls", "--on", rows[0]["address"], "--seconds", "6", "--json")
    assert code == 0, err
    read = {n["id"] for n in json.loads(out)["nodes"]} & set(nodes.values())
    assert read == {nodes[vendor] for vendor in facts.lo_reads}


def test_s1007_the_env_lines_put_the_distros_own_ros2_on_a_system_bound_to_lo():
    bound = {"CYCLONEDDS_URI": B2_LO_XML}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", CYCLONE, env=bound)
        bench.start("demo_nodes_cpp", "listener", CYCLONE, env=bound)
        code, out, err = run_roslurk("env", f"{DOMAIN}:lo")
        assert code == 0, err
        exported = dict(shlex.split(line.removeprefix("export "))[0].split("=", 1) for line in out.splitlines())
        assert set(exported) == {"ROS_DOMAIN_ID", "CYCLONEDDS_URI"}
        listed = bench.ros2("node", "list", "--no-daemon", "--spin-time", "5", rmw=CYCLONE, env=exported)
    assert {"/talker", "/listener"} <= set(listed.split())


def test_s1010_serve_gives_the_definition_of_a_live_topic_with_no_msgs_folder(facts):
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        found = definitions_of("/chatter", DOMAIN, free_port(), source=facts.definitions)
    assert found is not None, f"no definitions from {facts.definitions}"
    assert found["ros_type"] == facts.chatter[0]
    fields = [line for line in found["texts"][facts.chatter[0]].splitlines() if line and not line.startswith("#")]
    assert fields == ["string data"]
    assert found["announced"] is False


def test_s1008_the_bench_leaves_no_process():
    install = ros_install()
    with Bench(DOMAIN) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        pid = bench.pid(talker)
        assert os.path.exists(f"/proc/{pid}")
    deadline = time.monotonic() + 5
    while os.path.exists(f"/proc/{pid}") and time.monotonic() < deadline:
        time.sleep(0.1)
    assert not os.path.exists(f"/proc/{pid}"), f"the {install.distro} talker {pid} still runs"
