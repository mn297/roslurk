import json
import re
import time
from dataclasses import replace

from roslurk.assemble import assemble
from roslurk.changes import Change, diff, folded, listed
from roslurk.messages import changes_json
from roslurk.model import Action, Endpoint, Node, Participant, RawGraph, Service, Snapshot, Source, Topic, to_wire
from roslurk.scenario import FAKE_SOURCE, load_scenario
from tests.helpers import FIXTURES

FRAMES = load_scenario(FIXTURES / "scenario_small.json")
FRAME_1, FRAME_2 = (assemble(raw, FAKE_SOURCE, seq) for seq, (_, raw) in enumerate(FRAMES, 1))
EMPTY = assemble(RawGraph(), FAKE_SOURCE, 0)
NEW_DETECTOR = Participant("010f00000000009900000000000001c1", "Fast DDS", "fake-host", 4567, "detector")


def detector_on(snapshot: Snapshot, *participants: Participant) -> Snapshot:
    """Give `/perception/detector` these participants, and drop the ones it had from the snapshot."""
    old = next(n for n in snapshot.nodes if n.id == "/perception/detector").participants
    kept = [p for p in snapshot.participants if p.id not in old]
    ids = tuple(sorted(p.id for p in participants))
    return replace(
        snapshot, participants=tuple(sorted((*kept, *participants), key=lambda p: p.id)),
        nodes=tuple(replace(n, participants=ids) if n.id == "/perception/detector" else n for n in snapshot.nodes))


def old_detector(snapshot: Snapshot) -> Participant:
    return next(p for p in snapshot.participants if p.process_name == "detector")


def rewire(snapshot: Snapshot) -> Snapshot:
    """Turn the writer of `/camera/image_raw` best_effort, and move the reader of `/detections` to a new topic."""
    topics = []
    for t in snapshot.topics:
        if t.name == "/camera/image_raw":
            t = replace(t, publishers=tuple(replace(e, reliability="best_effort") for e in t.publishers))
        if t.name == "/detections":
            topics.append(Topic("/detections_raw", t.types, (), t.subscribers))
            t = replace(t, subscribers=())
        topics.append(t)
    return replace(snapshot, topics=tuple(sorted(topics, key=lambda t: t.name)))


def end(number: int, node: str | None, reliability: str = "reliable", type_name: str = "T") -> Endpoint:
    return Endpoint(f"{number:032x}", f"{number:032x}", node, type_name, reliability, "volatile")


def node(name: str, *participants: str) -> Node:
    return Node(name, "/", name[1:], participants or (f"{name[1:]:f>32}",))


def graph(nodes=(), topics=(), services=(), actions=()) -> Snapshot:
    return Snapshot(1, Source("fake", None), (), tuple(nodes), tuple(topics), tuple(services), tuple(actions))


def test_f711_a_fact_has_one_key_of_names_and_one_value():
    ids = ("1" * 32, "2" * 32)
    snapshot = graph(
        [node("/a", ids[1], ids[0]), node("/b")],
        [Topic("/t", ("T",), (end(1, "/a"), end(2, "/a", "best_effort"), end(3, None)), (end(4, "/b"),))],
        [Service("/s", ("S",), ("/a",), ("/b",))],
        [Action("/act", ("A",), ("/b",), ("/a",))],
    )
    changes = diff(EMPTY, snapshot)
    assert {c.op for c in changes} == {"added"} and all(c.before == () for c in changes)
    assert [(c.key, c.after) for c in changes] == [
        ("node:/a", ids), ("node:/b", ("f" * 31 + "b",)),
        ("topic:/t", ("T",)),
        ("topic:/t:publisher:", ("T reliable volatile",)),
        ("topic:/t:publisher:/a", ("T best_effort volatile", "T reliable volatile")),
        ("topic:/t:subscriber:/b", ("T reliable volatile",)),
        ("service:/s", ("S",)), ("service:/s:server:/a", ()), ("service:/s:client:/b", ()),
        ("action:/act", ("A",)), ("action:/act:server:/b", ()), ("action:/act:client:/a", ()),
    ]
    assert not any(re.search("[0-9a-f]{32}", c.key) for c in changes)
    assert changes[3] == Change("added", "topic", "/t", "publisher", None, (), ("T reliable volatile",))


def test_f712_diff_lists_each_fact_that_differs(small):
    late = diff(FRAME_1, FRAME_2)
    assert [(c.op, c.key) for c in late] == [("added", "node:/demo/late_node"),
                                             ("added", "topic:/chatter:subscriber:/demo/late_node")]
    assert [(c.op, c.key) for c in diff(FRAME_2, FRAME_1)] == [("removed", c.key) for c in late]
    assert diff(small, small) == () and diff(FRAME_2, replace(FRAME_2, seq=9)) == ()

    restarted = detector_on(small, NEW_DETECTOR)
    old = old_detector(small)
    assert diff(small, restarted) == (
        Change("changed", "node", "/perception/detector", None, None, (old.id,), (NEW_DETECTOR.id,)),)
    assert diff(small, restarted, processes=False) == ()

    assert [(c.op, c.key) for c in diff(small, rewire(small), processes=False)] == [
        ("changed", "topic:/camera/image_raw:publisher:/camera/driver"),
        ("removed", "topic:/detections:subscriber:/perception/tracker"),
        ("added", "topic:/detections_raw"),
        ("added", "topic:/detections_raw:subscriber:/perception/tracker"),
    ]


def test_c703_diff_of_300_nodes_is_fast(big, budget_scale):
    gone = "/navigation/unit0/node_226"
    (participant,) = next(n for n in big.nodes if n.id == gone).participants
    after = replace(
        big, participants=tuple(p for p in big.participants if p.id != participant),
        nodes=tuple(n for n in big.nodes if n.id != gone),
        topics=tuple(replace(t, publishers=tuple(e for e in t.publishers if e.node != gone),
                             subscribers=tuple(e for e in t.subscribers if e.node != gone)) for t in big.topics))
    start = time.perf_counter()
    for _ in range(10):
        changes = diff(big, after)
    mean_ms = (time.perf_counter() - start) * 100  # 10 runs: seconds to mean milliseconds
    print(f"C703: diff of two 300-node snapshots took {mean_ms:.2f} ms, mean of 10")
    assert [(c.op, c.role) for c in changes if c.kind == "node"] == [("removed", None)]
    roles = [c.role for c in changes if c.kind == "topic"]
    assert len(changes) == 8 and {c.op for c in changes} == {"removed"}
    assert (roles.count("publisher"), roles.count("subscriber")) == (1, 6)
    assert mean_ms < 50 * budget_scale


def test_f713_listed_hides_infrastructure_and_folded_names_what_a_line_implies():
    old = graph([node("/y")], [Topic("/t", ("T",), (), ())])
    new = graph(
        [node("/_ros2cli_1"), node("/x"), node("/y")],
        [Topic("/rosout", ("L",), (end(1, "/x"),), ()),
         Topic("/t", ("T", "U"), (end(2, "/x"),), (end(3, "/_ros2cli_1"), end(4, "/y"))),
         Topic("/u", ("T",), (), ())],
    )
    changes = diff(old, new)
    shown = listed(changes)
    assert [c.key for c in shown] == ["node:/x", "topic:/t", "topic:/t:publisher:/x", "topic:/t:subscriber:/y",
                                      "topic:/u"]
    assert listed(changes, show_hidden=True) == changes
    assert [c.key for c in listed(changes, pattern="/x")] == ["node:/x", "topic:/t:publisher:/x"]
    assert [c.key for c in listed(changes, show_hidden=True, pattern="/x")] == [
        "node:/x", "topic:/rosout:publisher:/x", "topic:/t:publisher:/x"]
    assert [c.key for c in shown if c.op == "changed"] == ["topic:/t"]
    assert {c.key for c in folded(shown)} == {"topic:/t:publisher:/x", "topic:/u"}
    # A node whose processes changed stays, so its links keep their lines.
    restarted = graph([node("/y", "2" * 32)], [Topic("/t", ("T",), (end(1, "/y"),), ())])
    moved = diff(graph([node("/y", "1" * 32)]), restarted)
    assert {c.key for c in folded(moved)} == {"topic:/t"}


def test_f713_a_node_with_a_second_process_folds_its_endpoint_counts():
    def doubled(*second: Endpoint) -> Snapshot:
        return graph([node("/y", *("1" * 32, "2" * 32)[:1 + bool(second)])],
                     [Topic("/t", ("T",), (end(1, "/y"), *second), ())])

    alike, other_qos = doubled(end(2, "/y")), doubled(end(2, "/y", "best_effort"))
    link = "topic:/t:publisher:/y"
    assert [c.key for c in diff(doubled(), alike)] == ["node:/y", link]
    assert {c.key for c in folded(diff(doubled(), alike))} == {link}
    assert {c.key for c in folded(diff(alike, doubled()))} == {link}
    assert folded(diff(doubled(), other_qos)) == frozenset()
    assert [c.key for c in diff(doubled(), alike, processes=False)] == [link]
    assert folded(diff(doubled(), alike, processes=False)) == frozenset()  # no node line says it


CHANGES_EXAMPLE = (
    '{"type":"changes","schema":1,"source":{"transport":"fake","domain":null},"seq":2,"time":1795456416.847,'
    '"counts":{"added":2,"removed":0,"changed":0},"hidden":0,"participants":[{"id":"010f00000000000100000000000001c1",'
    '"vendor":"Fast DDS","host":"fake-host","pid":1001,"process_name":"late_node"}],"changes":[{"op":"added",'
    '"kind":"node","name":"/demo/late_node","role":null,"node":null,"before":[],'
    '"after":["010f00000000000100000000000001c1"],"key":"node:/demo/late_node"},{"op":"added","kind":"topic",'
    '"name":"/chatter","role":"subscriber","node":"/demo/late_node","before":[],'
    '"after":["std_msgs/msg/String reliable volatile"],"key":"topic:/chatter:subscriber:/demo/late_node"}]}'
)


def test_f804_history_message_lists_each_entry_by_the_changes_rules():
    from roslurk.feed import History
    from roslurk.messages import entry_json, history_json

    history = History()
    history.add(FRAME_1, to_wire(FRAME_1), 1795456413.5)
    history.add(FRAME_2, to_wire(FRAME_2), 1795456416.847)
    message = json.loads(history_json(history, FRAME_2.source))
    assert list(message) == ["type", "schema", "source", "limit", "entries"]
    assert (message["type"], message["schema"], message["limit"]) == ("history", 1, 1000)
    first, second = message["entries"]
    assert list(first) == ["seq", "time", "counts", "participants", "changes"]
    assert (first["seq"], first["time"], first["changes"], first["participants"]) == (1, 1795456413.5, [], [])
    expected = json.loads(CHANGES_EXAMPLE)
    assert (second["seq"], second["time"]) == (2, expected["time"])
    assert [second[k] for k in ("counts", "participants", "changes")] == [
        expected[k] for k in ("counts", "participants", "changes")]
    assert entry_json(history.entries[1], FRAME_2.source) == CHANGES_EXAMPLE


def test_f823_folded_names_the_keys_of_the_parity_fixture(fixtures_dir):
    cases = json.loads((fixtures_dir / "changes_fold.json").read_text())["cases"]
    assert len(cases) == 6
    for case in cases:
        changes = tuple(Change(*(tuple(v) if isinstance(v, list) else v for k, v in c.items() if k != "key"))
                        for c in case["changes"])
        assert [c.key for c in changes] == [c["key"] for c in case["changes"]], case["name"]
        assert sorted(c.key for c in folded(changes)) == case["folded"], case["name"]


def test_f714_changes_message(small):
    changes = diff(FRAME_1, FRAME_2)
    assert changes_json(changes, FRAME_1, FRAME_2, 1795456416.847) == CHANGES_EXAMPLE
    assert json.loads(changes_json(changes, FRAME_1, FRAME_2, 1795456416.84712))["time"] == 1795456416.847
    text = changes_json(changes, FRAME_1, FRAME_2, hidden=3)
    assert '"time":null' in text and '"hidden":3' in text
    (late,) = json.loads(text)["participants"]
    assert late["process_name"] == "late_node"
    # A restart names both participants: the old one from the old snapshot, the new one from the new.
    restarted = detector_on(small, NEW_DETECTOR)
    message = json.loads(changes_json(diff(small, restarted), small, restarted))
    assert [p["pid"] for p in message["participants"]] == [1004, 4567]
    assert message["counts"] == {"added": 0, "removed": 0, "changed": 1}
