import json
import time
from pathlib import Path

import pytest

from roslurk import cli
from roslurk.assemble import assemble
from roslurk.cli import main
from roslurk.model import Endpoint, Node, Participant, Snapshot, Topic, to_wire
from roslurk.query import index
from roslurk.scenario import FAKE_SOURCE, load_scenario
from tests.helpers import FIXTURES, SMALL_FILE, run_main


def ep(eid: str, node: str | None = "/n", rel: str = "reliable", dur: str = "volatile",
       type_: str = "std_msgs/msg/String", participant: str = "p1") -> Endpoint:
    return Endpoint(eid, participant, node, type_, rel, dur)


def topic(name: str, pubs=(), subs=()) -> Topic:
    types = tuple(sorted({e.type for e in (*pubs, *subs)}))
    return Topic(name, types, tuple(sorted(pubs, key=lambda e: e.id)), tuple(sorted(subs, key=lambda e: e.id)))


def snap(*topics: Topic, nodes=(), participants=()) -> Snapshot:
    return Snapshot(1, FAKE_SOURCE, tuple(participants), tuple(nodes), tuple(topics), (), ())


def subjects(findings) -> list[str]:
    return [f.subject for f in findings]


def doctor_snapshot() -> Snapshot:
    return assemble(load_scenario(FIXTURES / "scenario_doctor.json")[0][1], FAKE_SOURCE, 1)


def test_f501_check_list():
    from roslurk.doctor import CHECKS, DEFAULT_CHECKS, SEVERITIES, SEVERITY

    assert CHECKS == (
        "reliability", "durability", "types", "duplicate", "no-server", "unclaimed", "near-name", "dead-end")
    assert set(CHECKS) - set(DEFAULT_CHECKS) == {"dead-end"} and DEFAULT_CHECKS == CHECKS[:-1]
    assert SEVERITIES == ("error", "warning", "info")
    assert [c for c in CHECKS if SEVERITY[c] == "error"] == ["reliability", "durability", "types"]
    assert [c for c in CHECKS if SEVERITY[c] == "warning"] == ["duplicate", "no-server"]
    assert [c for c in CHECKS if SEVERITY[c] == "info"] == ["unclaimed", "near-name", "dead-end"]


def f502_topics() -> tuple[Topic, ...]:
    return (
        topic("/a", [ep("a.w", rel="best_effort")], [ep("a.r")]),
        topic("/b", [ep("b.w")], [ep("b.r", rel="best_effort")]),
        topic("/c", [ep("c.w")], [ep("c.r")]),
        topic("/d", [ep("d.w1", rel="best_effort"), ep("d.w2", rel="best_effort")],
              [ep("d.r1"), ep("d.r2", rel="best_effort")]),
    )


def f503_topics() -> tuple[Topic, ...]:
    return (
        topic("/a", [ep("a.w")], [ep("a.r", dur="transient_local")]),
        topic("/b", [ep("b.w", dur="transient_local")], [ep("b.r")]),
        topic("/c", [ep("c.w", dur="transient")], [ep("c.r", dur="persistent")]),
        topic("/d", [ep("d.w", dur="transient_local")], [ep("d.r", dur="transient_local")]),
        topic("/e", [ep("e.w1"), ep("e.w2", dur="transient_local")], [ep("e.r", dur="transient_local")]),
    )


def test_f502_reliability():
    from roslurk.doctor import check_reliability

    s = snap(*f502_topics())
    found = check_reliability(s)
    assert subjects(found) == ["/a", "/d"]
    assert all(f.check == "reliability" and f.severity == "error" for f in found)
    assert (found[1].writers, found[1].readers) == (("d.w1", "d.w2"), ("d.r1",))
    assert (found[1].related, found[1].participants) == ((), ())


def test_f503_durability():
    from roslurk.doctor import check_durability

    s = snap(*f503_topics())
    found = check_durability(s)
    assert subjects(found) == ["/a", "/c", "/e"]
    assert all(f.severity == "error" for f in found)
    assert (found[2].writers, found[2].readers) == (("e.w1",), ("e.r",))


def test_f504_types():
    from roslurk.doctor import check_types

    s = snap(
        topic("/a", [ep("a.w")], [ep("a.r", type_="std_msgs/msg/Int32"), ep("a.r2")]),
        topic("/b", [ep("b.w")], [ep("b.r")]),
    )
    found = check_types(s)
    assert subjects(found) == ["/a"]
    assert (found[0].severity, found[0].writers, found[0].readers) == ("error", ("a.w",), ("a.r", "a.r2"))


def test_f505_duplicate():
    from roslurk.doctor import check_duplicate

    s = snap(nodes=[Node("/talker", "/", "talker", ("p2", "p1")), Node("/listener", "/", "listener", ("p3",))])
    found = check_duplicate(s)
    assert subjects(found) == ["/talker"]
    assert (found[0].severity, found[0].participants, found[0].writers, found[0].readers) == (
        "warning", ("p1", "p2"), (), ())


def test_f506_unclaimed():
    from roslurk.doctor import check_unclaimed, diagnose

    s = snap(
        topic("/x", [ep("x.w", node=None, participant="p9"), ep("x.w2")], [ep("x.r")]),
        topic("/rosout", [ep("o.w")], [ep("o.r", node=None, participant="p8")]),
        topic("/y", [ep("y.w")], [ep("y.r")]),
    )
    found = check_unclaimed(s)
    assert subjects(found) == ["/x", "/rosout"]
    assert (found[0].severity, found[0].writers, found[0].readers, found[0].participants) == (
        "info", ("x.w",), (), ("p9",))
    assert (found[1].writers, found[1].readers, found[1].participants) == ((), ("o.r",), ("p8",))
    report = diagnose(s)
    assert subjects(report.findings) == ["/x"] and report.hidden == 1


def test_f507_near_name(big):
    from roslurk.doctor import check_near_name

    js, tw = "sensor_msgs/msg/JointState", "geometry_msgs/msg/Twist"
    s = snap(
        topic("/joint_state", [], [ep("js.r", type_=js)]),
        topic("/joint_states", [ep("jss.w", type_=js)], []),
        topic("/robot1/cmd_vel", [], [ep("cv.r", type_=tw)]),
        topic("/cmd_vel", [ep("cv.w", type_=tw)], []),
        topic("/scan", [], [ep("s.r", type_="sensor_msgs/msg/LaserScan")]),
        topic("/scan2", [ep("s2.w", type_="sensor_msgs/msg/PointCloud2")], []),
        topic("/odom", [ep("o.w")], [ep("o.r")]),
        topic("/odom2", [ep("o2.w")], [ep("o2.r")]),
    )
    found = {f.subject: f for f in check_near_name(s)}
    assert sorted(found) == ["/joint_state", "/robot1/cmd_vel"]
    assert (found["/joint_state"].related, found["/joint_state"].writers, found["/joint_state"].readers) == (
        ("/joint_states",), ("jss.w",), ("js.r",))
    assert found["/robot1/cmd_vel"].related == ("/cmd_vel",)
    assert found["/joint_state"].severity == "info"
    assert check_near_name(big) == ()


def test_f508_dead_end(small, big):
    from roslurk.doctor import CHECKS, diagnose

    every = diagnose(big, checks=CHECKS)
    assert [f.check for f in every.findings] == ["dead-end"] * 74
    assert diagnose(big).findings == ()
    assert diagnose(small, checks=CHECKS).hidden == 1
    shown = diagnose(small, checks=CHECKS, show_hidden=True)
    assert "/rosout" in subjects(shown.findings) and shown.hidden == 0


def test_f509_diagnose():
    from roslurk.doctor import CHECKS, diagnose

    s = doctor_snapshot()
    assert (len(s.nodes), len(s.topics)) == (7, 4)
    report = diagnose(s, checks=CHECKS)
    assert [(f.check, f.subject) for f in report.findings] == [
        ("types", "/scan"), ("near-name", "/joint_state"), ("dead-end", "/joint_state"), ("dead-end", "/joint_states")]
    assert report.checks == CHECKS and report.source == FAKE_SOURCE and report.hidden == 0
    assert diagnose(s, checks=tuple(reversed(CHECKS))).checks == CHECKS
    assert [(f.check, f.subject) for f in diagnose(s, checks=CHECKS, pattern="joint").findings] == [
        ("near-name", "/joint_state"), ("dead-end", "/joint_state"), ("dead-end", "/joint_states")]
    assert diagnose(s, checks=CHECKS, pattern="/joint").findings == ()
    assert [(f.check, f.subject) for f in diagnose(s, checks=CHECKS, ignore=("/joint_states",)).findings] == [
        ("types", "/scan"), ("dead-end", "/joint_state")]
    with pytest.raises(ValueError, match="unknown check 'nosuch'"):
        diagnose(s, checks=("nosuch",))


def test_c501_diagnose_time(big, budget_scale):
    from roslurk.doctor import CHECKS, diagnose

    diagnose(big, CHECKS, show_hidden=True)
    start = time.perf_counter()
    for _ in range(10):
        diagnose(big, CHECKS, show_hidden=True)
    mean_ms = (time.perf_counter() - start) * 100
    print(f"C501: diagnose with every check on the 300-node fixture: {mean_ms:.2f} ms, mean of 10")
    assert mean_ms < 50 * budget_scale


EXPECTED_TEXT = """\
fake  1 error  0 warnings  3 info  (7 nodes, 4 topics, 8 checks)
ERRORS 1
  types  /scan  sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam
INFO 3
  near-name  /joint_state   no writer; written: /joint_states (one edit apart)
  dead-end   /joint_state   - -> /robot/viz
  dead-end   /joint_states  /robot/state_publisher -> -"""

EXPECTED_MESSAGE = (
    '{"type":"doctor","schema":1,"source":{"transport":"fake","domain":null},"checks":["reliability","durability",'
    '"types","duplicate","no-server","unclaimed","near-name"],"counts":{"error":1,"warning":0,"info":1},"hidden":0,"findings":['
    '{"check":"types","severity":"error","subject":"/scan","related":[],"writers":["010f0000000000000000000000000103"],'
    '"readers":["010f0000000000020000000000000104","010f0000000000040000000000000104"],"participants":[],'
    '"detail":"sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam"},'
    '{"check":"near-name","severity":"info","subject":"/joint_state","related":["/joint_states"],'
    '"writers":["010f0000000000050000000000000103"],"readers":["010f0000000000060000000000000104"],"participants":[],'
    '"detail":"no writer; written: /joint_states (one edit apart)"}]}'
)


def test_f510_finding_detail_and_text(small):
    from roslurk.doctor import (
        CHECKS, check_duplicate, check_durability, check_reliability, check_unclaimed, diagnose, finding_detail,
    )
    from roslurk.text import doctor_text

    s = snap(topic("/scan", [ep("w", node="/robot/lidar", rel="best_effort")], [ep("r", node="/robot/slam")]))
    assert finding_detail(check_reliability(s)[0], index(s)) == "best_effort /robot/lidar -> reliable /robot/slam"
    s = snap(topic("/map", [ep("w", node="/map_server")], [ep("r", node="/rviz", dur="transient_local")]))
    assert finding_detail(check_durability(s)[0], index(s)) == "volatile /map_server -> transient_local /rviz"
    robot = [Participant(p, "eclipse", "robot", pid, "talker") for p, pid in (("p1", 11), ("p2", 12))]
    s = snap(nodes=[Node("/talker", "/", "talker", ("p2", "p1"))], participants=robot)
    assert finding_detail(check_duplicate(s)[0], index(s)) == "2 processes: talker[11] on robot, talker[12] on robot"
    s = snap(topic("/x", [ep("w", node=None, participant="p9")], []),
             participants=[Participant("p9", "eclipse", "robot", 492308, "python")])
    assert finding_detail(check_unclaimed(s)[0], index(s)) == "1 writer, 0 readers with no node, in python[492308] on robot"
    s = snap(topic("/x", [ep("w", node=None, participant="abcdef0123456789")], [ep("r", node=None, participant="p8")]))
    assert finding_detail(check_unclaimed(s)[0], index(s)) == "1 writer, 1 reader with no node, in abcdef01, p8"

    report = diagnose(doctor_snapshot(), checks=CHECKS)
    text = doctor_text(report, index(doctor_snapshot()))
    assert text.splitlines() == EXPECTED_TEXT.splitlines()
    assert text.isascii() and not any(line.endswith(" ") for line in text.splitlines())

    hidden = doctor_text(diagnose(small, checks=CHECKS), index(small))
    assert hidden.splitlines()[-1] == "hidden: 1 finding (--all shows them)"


def test_f511_doctor_message():
    from roslurk.doctor import diagnose, finding_detail
    from roslurk.messages import doctor_json

    s = doctor_snapshot()
    report = diagnose(s)
    text = doctor_json(report, index(s))
    assert text == EXPECTED_MESSAGE
    message = json.loads(text)
    assert list(message) == ["type", "schema", "source", "checks", "counts", "hidden", "findings"]
    assert [f["detail"] for f in message["findings"]] == [finding_detail(f, index(s)) for f in report.findings]


def test_f517_spec_names_every_finding_and_report_field():
    from dataclasses import fields

    from roslurk.doctor import Finding, Report

    text = (Path(__file__).parents[1] / "spec" / "SPEC-doctor.md").read_text()
    missing = [f"{cls.__name__}.{f.name}" for cls in (Finding, Report) for f in fields(cls) if f"`{f.name}`" not in text]
    assert not missing, f"spec/SPEC-doctor.md does not name these fields in backticks: {missing}"


def saved(tmp_path, name: str, snapshot: Snapshot) -> str:
    path = tmp_path / f"{name}.json"
    path.write_text(to_wire(snapshot))
    return str(path)


def test_f512_doctor_command(capsys, no_network):
    code, out, err = run_main(["doctor", "--from", SMALL_FILE], capsys)
    assert (code, out, err) == (0, "fake  0 errors  0 warnings  0 info  (5 nodes, 4 topics, 7 checks)\n", "")
    code, out, _ = run_main(["--from", SMALL_FILE, "doctor", "--json"], capsys)
    message = json.loads(out)
    assert code == 0 and out.count("\n") == 1
    assert (message["type"], message["findings"], message["counts"]) == (
        "doctor", [], {"error": 0, "warning": 0, "info": 0})
    code, out, _ = run_main(["doctor", "--check", "dead-end", "--all", "--from", SMALL_FILE], capsys)
    lines = out.splitlines()
    assert code == 0 and lines[1] == "INFO 1" and lines[2].split() == ["dead-end", "/rosout", "/demo/listener,",
                                                                     "/demo/talker", "->", "-"]


def test_f513_doctor_exit_codes(capsys, no_network, tmp_path):
    one = [Participant("p1", "eclipse", None, None, None)]
    error = saved(tmp_path, "error", snap(topic("/a", [ep("w", rel="best_effort")], [ep("r")]), participants=one))
    warning = saved(tmp_path, "warning", snap(nodes=[Node("/n", "/", "n", ("p1", "p2"))], participants=one))
    info = saved(tmp_path, "info", snap(topic("/a", [ep("w", node=None)], [ep("r")]), participants=one))
    for path, codes in ((error, [1, 1, 1]), (warning, [0, 1, 1]), (info, [0, 0, 1])):
        got = [run_main(["doctor", "--from", path, *flags], capsys)[0]
               for flags in ([], ["--fail-on", "warning"], ["--fail-on", "info"])]
        assert got == codes, path
    assert run_main(["doctor", "--from", error, "--skip", "reliability"], capsys)[0] == 0


def test_f514_doctor_option_errors(capsys, no_network):
    code, out, err = run_main(["doctor", "--check", "nosuch"], capsys)
    assert (code, out) == (2, "")
    assert err == ("roslurk: unknown check 'nosuch'; checks are reliability, durability, types, duplicate, "
                   "no-server, unclaimed, near-name, dead-end\n")
    code, out, err = run_main(["doctor", "--skip", "silent"], capsys)
    assert (code, out, err) == (2, "", "roslurk: the silent check runs only in the page of roslurk serve\n")
    with pytest.raises(SystemExit) as exit_info:
        main(["doctor", "--fail-on", "bad"])
    assert exit_info.value.code == 2


def test_f515_doctor_empty_graph(capsys, monkeypatch, tmp_path, empty_snapshot):
    empty = empty_snapshot(71)
    path = saved(tmp_path, "empty", empty)
    code, out, err = run_main(["doctor", "--from", path], capsys)
    assert (code, out) == (2, "") and "the snapshot is empty" in err
    monkeypatch.setattr(cli, "observe", lambda address, seconds, environ: empty)
    code, out, err = run_main(["doctor", "--on", "71", "--json"], capsys)
    message = json.loads(out)
    assert code == 2 and "nothing seen on dds:71 in 4 s" in err
    assert (message["type"], message["findings"], message["source"]) == (
        "doctor", [], {"transport": "dds", "domain": 71})


def test_f516_readme_names_doctor():
    import re

    text = (Path(__file__).parents[1] / "README.md").read_text()
    from roslurk.doctor import CHECKS

    for needle in ("roslurk doctor --fail-on error", "--skip", "--ignore", *(f"`{c}`" for c in CHECKS)):
        assert needle in text, needle
    assert re.search(r"^\| *1[^|]*doctor[^|]*\|", text, re.MULTILINE), "no exit-code row for doctor"


def test_f1120_the_qos_checks_are_quiet_on_a_zenoh_snapshot_and_the_others_run(tmp_path, capsys):
    from dataclasses import replace

    from roslurk.doctor import check_durability, check_reliability, check_types
    from roslurk.model import Source

    zenoh, dds = Source("zenoh", 71), Source("dds", 71)
    reliability, durability = snap(*f502_topics()), snap(*f503_topics())
    assert check_reliability(replace(reliability, source=zenoh)) == ()
    assert check_durability(replace(durability, source=zenoh)) == ()
    assert subjects(check_reliability(replace(reliability, source=dds))) == ["/a", "/d"]
    assert subjects(check_durability(replace(durability, source=dds))) == ["/a", "/c", "/e"]
    two_types = snap(topic("/a", [ep("a.w")], [ep("a.r", type_="std_msgs/msg/Int32")]))
    assert subjects(check_types(replace(two_types, source=zenoh))) == ["/a"]

    node = (Node("/n", "/", "n", ("p1",)),)
    for source, code in ((zenoh, 0), (dds, 1)):  # the DDS file fails on its reliability errors
        path = tmp_path / f"{source.transport}.json"
        path.write_text(to_wire(replace(reliability, source=source, nodes=node)))
        assert run_main(["doctor", "--from", str(path)], capsys)[0] == code


def test_f1151_no_server_flags_a_service_or_an_action_that_only_clients_hold(tmp_path, capsys):
    from roslurk.doctor import SEVERITY, check_no_server, diagnose, finding_detail
    from roslurk.model import Action, Service

    snapshot = Snapshot(1, FAKE_SOURCE, (Participant("p1", "eclipse", None, None, None),), (), (), (
        Service("/markers/get", ("S",), (), ("/rviz", "/b")),
        Service("/served", ("S",), ("/a",), ("/b",)),
        Service("/unused", ("S",), (), ()),
        # Every node has clients of other nodes' parameter services while those nodes are down.
        Service("/gone/get_parameters", ("P",), (), ("/b",)),
        Service("/_hidden/call", ("S",), (), ("/b",)),
    ), (
        Action("/move", ("A",), (), ("/planner",)),
        Action("/dock", ("A",), ("/base",), ("/planner",)),
    ))
    found = check_no_server(snapshot)
    assert [(f.check, f.severity, f.subject, f.related) for f in found] == [
        ("no-server", "warning", "/markers/get", ("/b", "/rviz")), ("no-server", "warning", "/move", ("/planner",))]
    assert all((f.writers, f.readers, f.participants) == ((), (), ()) for f in found)
    assert SEVERITY["no-server"] == "warning"
    graph = index(snapshot)
    assert [finding_detail(f, graph) for f in found] == [
        "service with no server; clients: /b, /rviz", "action with no server; clients: /planner"]

    assert subjects(diagnose(snapshot).findings) == ["/markers/get", "/move"]  # it runs by default
    assert subjects(diagnose(snapshot, pattern="/rviz").findings) == ["/markers/get"]  # a client's name finds it
    assert subjects(diagnose(snapshot, ignore=("/move",)).findings) == ["/markers/get"]
    path = saved(tmp_path, "unserved", snapshot)
    assert [run_main(["doctor", "--from", path, *flags], capsys)[0]
            for flags in ([], ["--fail-on", "warning"], ["--skip", "no-server", "--fail-on", "warning"])] == [0, 1, 0]
    code, out, _ = run_main(["doctor", "--from", path], capsys)
    assert out.splitlines()[1:] == [
        "WARNINGS 2",
        "  no-server  /markers/get  service with no server; clients: /b, /rviz",
        "  no-server  /move         action with no server; clients: /planner"]


def test_f1253_doctor_refuses_a_tf_check_before_observing(capsys, no_network):
    line = "roslurk: the tf checks run only in the TF tab of roslurk serve\n"
    for flags in (["--check", "tf-stale"], ["--skip", "tf-roots"], ["--check", "tf-anything"]):
        assert run_main(["doctor", *flags], capsys) == (2, "", line), flags
