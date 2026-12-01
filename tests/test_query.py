from roslurk.model import Action, Endpoint, Node, Service, Snapshot, Source, Topic
from roslurk.query import Counts, describe, index, select, summarize


def names(selection):
    return (
        [n.id for n in selection.nodes],
        [t.name for t in selection.topics],
        [s.name for s in selection.services],
        [a.name for a in selection.actions],
    )


def test_f110_hides_rosout(small):
    nodes, topics, _, _ = names(select(small))
    assert len(nodes) == 5 and len(topics) == 3 and "/rosout" not in topics
    assert len(select(small, show_hidden=True).topics) == 4


def test_f111_name_pattern(small):
    assert names(select(small, "/perception"))[:2] == (["/perception/detector", "/perception/tracker"], [])
    assert names(select(small, "/camera"))[:2] == (["/camera/driver"], ["/camera/image_raw"])
    assert names(select(small, "talk"))[:2] == (["/demo/talker"], [])
    assert names(select(small, "/demo/*er"))[:2] == (["/demo/listener", "/demo/talker"], [])
    assert names(select(small, "/chat")) == ([], [], [], [])


def test_f112_type_glob(small, big):
    assert names(select(small, type_glob="Image"))[:2] == ([], ["/camera/image_raw"])
    assert len(select(big, type_glob="PointCloud2").topics) == 204
    both = select(big, "/topic_1*", "PointCloud2")
    assert len(both.topics) == 25 and not both.nodes
    assert all(t.name.startswith("/topic_1") for t in both.topics)


def test_f113_infrastructure_rule():
    end = Endpoint("e1", "p1", "/_ros2cli_daemon_0_ab", "tf2_msgs/msg/TFMessage", "reliable", "volatile")
    snapshot = Snapshot(
        1, Source("fake", None), (),
        (Node("/_ros2cli_daemon_0_ab", "/", "_ros2cli_daemon_0_ab", ("p1",)),),
        (Topic("/tf", ("tf2_msgs/msg/TFMessage",), (end,), ()),),
        (
            Service("/add_two_ints", ("example_interfaces/srv/AddTwoInts",), (), ()),
            Service("/talker/get_parameters", ("rcl_interfaces/srv/GetParameters",), (), ()),
        ),
        (Action("/fibonacci", ("example_interfaces/action/Fibonacci",), (), ()),),
    )
    assert names(select(snapshot)) == ([], [], ["/add_two_ints"], ["/fibonacci"])
    assert names(select(snapshot, show_hidden=True)) == (
        ["/_ros2cli_daemon_0_ab"], ["/tf"], ["/add_two_ints", "/talker/get_parameters"], ["/fibonacci"],
    )


def test_f120_summarize_small(small):
    summary = summarize(small)
    assert summary.visible == Counts(5, 3, 0, 0) and summary.hidden == Counts(0, 1, 0, 0)
    assert (summary.processes, summary.hosts, summary.vendors) == (5, ("fake-host",), (("Fast DDS", 5),))
    assert summary.groups == (
        ("/", Counts(0, 2, 0, 0)), ("/camera", Counts(1, 1, 0, 0)),
        ("/demo", Counts(2, 0, 0, 0)), ("/perception", Counts(2, 0, 0, 0)),
    )


def test_f121_summarize_300(big):
    summary = summarize(big)
    assert (summary.visible.nodes, summary.visible.topics) == (300, 1000)
    assert summary.hidden == Counts(0, 0, 0, 0)
    groups = dict(summary.groups)
    assert len(groups) == 7
    assert (groups["/"].nodes, groups["/"].topics) == (0, 1000)
    assert (groups["/perception"].nodes, groups["/perception"].topics) == (60, 0)
    assert sum(c.nodes for c in groups.values()) == 300


def test_f125_describe(small):
    assert names(describe(index(small), "/perception/detector")) == (
        ["/perception/detector"], ["/camera/image_raw", "/detections"], [], [],
    )
    assert names(describe(index(small), "/chatter")) == ([], ["/chatter"], [], [])
    assert names(describe(index(small), "/rosout")) == ([], ["/rosout"], [], [])
    assert names(describe(index(small), "/demo/talker")) == (["/demo/talker"], ["/chatter"], [], [])
    assert names(describe(index(small), "/demo/talker", show_hidden=True)) == (["/demo/talker"], ["/chatter", "/rosout"], [], [])
    assert names(describe(index(small), "/nosuch")) == ([], [], [], [])
