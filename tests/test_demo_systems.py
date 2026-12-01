"""Checks of the mock systems' tables and of the command's refusals; none starts a process or needs a ROS install."""

import re
from collections import Counter

import pytest

from tools.demo_systems import FAST, SERVER_PORT, child_env, main, systems

NAME = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")


def resolved(ns: str, name: str) -> str:
    return name if name.startswith("/") else f"{ns}/{name}"


def nodes_of(system):
    return [node for process in system.processes for node in process.nodes]


def types_by_topic(system) -> dict[str, set[str]]:
    found: dict[str, set[str]] = {}
    for node in nodes_of(system):
        for topic, type_name, *_ in (*node.pubs, *node.subs):
            found.setdefault(resolved(node.ns, topic), set()).add(type_name)
    return found


def test_f989_each_mock_system_is_a_graph_without_a_fault():
    for system in systems().values():
        nodes = nodes_of(system)
        assert [name for name, count in Counter(node.full_name for node in nodes).items() if count > 1] == []
        for node in nodes:
            assert all(NAME.match(part) for part in node.full_name.strip("/").split("/")), node.full_name
        assert {topic: types for topic, types in types_by_topic(system).items() if len(types) > 1} == {}
        sensors = {resolved(n.ns, t) for n in nodes for t, _, _, *q in n.pubs if q == ["sensor"]}
        assert [resolved(n.ns, t) for n in nodes for t, _, *q in n.subs if resolved(n.ns, t) in sensors and not q] == []
        if system.lo:  # the pendant calls a service of the cell, which it cannot reach
            continue
        for served, called in (("srvs", "clients"), ("servers", "goals")):
            offered = {(resolved(n.ns, name), kind) for n in nodes for name, kind in getattr(n, served)}
            assert {(resolved(n.ns, name), kind) for n in nodes for name, kind in getattr(n, called)} <= offered


def test_f989_faults_adds_one_fault_of_its_own_to_each_system():
    clean, faulty = systems(), systems(faults=True)
    assert "/scan_logger" in {node.full_name for node in nodes_of(faulty["amr"])} - {
        node.full_name for node in nodes_of(clean["amr"])}
    assert Counter(node.full_name for node in nodes_of(faulty["cell"]))["/object_detector"] == 2
    assert types_by_topic(faulty["fleet"])["/amr_03/odometry/filtered"] == {
        "nav_msgs/Odometry", "geometry_msgs/PoseStamped"}


def test_f989_the_command_lists_four_addresses_and_refuses_a_reserved_domain(capsys):
    assert main(["--list"]) == 0
    out = capsys.readouterr().out
    assert [line.split()[:2] for line in out.splitlines()[1:7]] == [
        ["amr", "dds:41"], ["cell", "dds:42"], ["fleet", "dds:43"], ["pendant", "dds:42:lo"], ["hil", "dds:44:lo"],
        ["sorter", "dds:45"]]
    assert "/amr_04/bt_navigator" in out and "component_container_isolated (rmw_fastrtps_cpp)" in out
    for argv, said in ((["--base-domain", "0"], "domain 0"), (["cell", "--base-domain", "71"], "domain 72"),
                       (["fleet", "--base-domain", "75"], "domain 77"), (["--base-domain", "231"], "not a DDS domain"),
                       (["sorter", "--base-domain", "67"], "domain 71"),
                       (["nope"], "no system named nope")):
        with pytest.raises(SystemExit):
            main(argv)
        assert said in capsys.readouterr().err


def test_f989_each_system_is_found_its_own_way(monkeypatch):
    settings = ("ROS_AUTOMATIC_DISCOVERY_RANGE", "ROS_DISCOVERY_SERVER", "CYCLONEDDS_URI")
    for name in ("ROS_DOMAIN_ID", *settings):
        monkeypatch.setenv(name, "from-the-shell")  # a child must get none of the calling shell's discovery settings
    known = systems()
    found = {}
    for system in known.values():
        envs = [child_env(system, process, 41 + system.offset) for process in system.processes]
        assert {env["ROS_DOMAIN_ID"] for env in envs} == {str(41 + system.offset)}
        (found[system.name],) = {tuple((key, env[key]) for key in settings if key in env) for env in envs}
    assert found["amr"] == found["cell"] == found["fleet"] == ()
    assert [key for key, _ in found["pendant"]] == ["CYCLONEDDS_URI"] and 'name="lo"' in found["pendant"][0][1]
    assert found["hil"] == (("ROS_AUTOMATIC_DISCOVERY_RANGE", "LOCALHOST"),)
    assert found["sorter"] == (("ROS_DISCOVERY_SERVER", f"127.0.0.1:{SERVER_PORT}"),)
    assert {process.rmw for process in known["sorter"].processes} == {FAST}
    assert len({process.rmw for process in known["hil"].processes}) == 2  # both vendors in one row of the scan
    assert sorted(system.offset for system in known.values()) == [0, 1, 1, 2, 3, 4]
