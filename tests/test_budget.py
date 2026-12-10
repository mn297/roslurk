from roslurk.budget import STATUS_TYPE, Held, Request, admit, is_status_topic, tap_topics
from roslurk.messages import Budget
from roslurk.model import Action, Endpoint, Snapshot, Source, Topic
from roslurk.observer import TapReport, TapSpec, TapState

CAPS = Budget(msgs=100, bytes=4_000_000, readers=200)


def topic(name: str, type_name: str = "std_msgs/msg/String", writers: int = 1) -> Topic:
    pubs = tuple(Endpoint(f"{name}-w{i}", "p", None, type_name, "reliable", "volatile") for i in range(writers))
    return Topic(name, (type_name,), pubs, ())


def tap(hz: float | None, size: float = 24.0, opened_at: float = 0.0, matched: int = 1) -> TapState:
    return TapState(hz, (hz or 0.0) * size, size, 10 if hz else 0, matched, (), opened_at)


TOPICS = (
    topic("/sel"),
    topic("/image", "sensor_msgs/msg/Image"),
    topic("/fast"),
    topic("/slow_a"),
    topic("/slow_b"),
    topic("/big"),
    topic("/quiet"),
    topic("/nowriter", writers=0),
)


def test_f309_selected_first_outside_the_caps_and_greedy_window():
    requests = [Request("/sel", ("/image", "/fast", "/slow_a", "/slow_b", "/big", "/missing", "/nowriter", "/sel"))]
    # Round 1: nothing is measured yet, so every window topic counts as 0 and gets a tap.
    first = admit(requests, TOPICS, TapReport(0.0), Held(), CAPS, 0.0)
    assert list(first.wanted) == ["/sel", "/fast", "/slow_a", "/slow_b", "/big"]
    assert first.wanted["/sel"] == TapSpec("std_msgs/msg/String", selected=True)
    assert first.wanted["/fast"] == TapSpec("std_msgs/msg/String")
    assert first.states["/image"] == "large"
    assert first.states["/missing"] == first.states["/nowriter"] == "no_writer"
    assert first.states["/fast"] == "waiting"
    # Round 2: the selected topic runs at 500 Hz outside the cap of 100; /fast at 500 Hz does not fit,
    # the two 10 Hz topics after it do, and /big averages over 64 KiB.
    report = TapReport(1.0, {
        "/sel": tap(500.0, opened_at=0.0),
        "/fast": tap(500.0), "/slow_a": tap(10.0), "/slow_b": tap(10.0), "/big": tap(1.0, size=70_000),
    })
    second = admit(requests, TOPICS, report, first.held, CAPS, 1.0)
    assert second.states["/sel"] == "counting"
    assert second.states["/fast"] == "over_budget"
    assert second.states["/slow_a"] == second.states["/slow_b"] == "counting"
    assert second.states["/big"] == "large"
    assert list(second.wanted) == ["/sel", "/slow_a", "/slow_b"]
    assert second.used.msgs == 20.0 and second.used.bytes == 480
    # Round 3: /fast keeps its mark while it is asked, though its tap closed and reads nothing.
    report = TapReport(2.0, {"/sel": tap(500.0), "/slow_a": tap(10.0), "/slow_b": tap(10.0)})
    third = admit(requests, TOPICS, report, second.held, CAPS, 2.0)
    assert third.states["/fast"] == "over_budget" and third.states["/big"] == "large"
    assert "/fast" not in third.wanted
    # Round 4: no socket asks for /fast; the next time one does, it starts over.
    fourth = admit([Request("/sel", ("/slow_a",))], TOPICS, report, third.held, CAPS, 3.0)
    assert "/fast" not in fourth.states
    fifth = admit(requests, TOPICS, report, fourth.held, CAPS, 4.0)
    assert fifth.states["/fast"] == "waiting" and "/fast" in fifth.wanted


def test_f309_states_of_a_tap():
    requests = [Request(None, ("/quiet", "/slow_a", "/fast"))]
    first = admit(requests, TOPICS, TapReport(0.0), Held(), CAPS, 0.0)
    report = TapReport(6.0, {"/quiet": tap(None, 0, 0.0), "/slow_a": tap(None, 0, 0.0, matched=0),
                             "/fast": tap(None, 0, 4.0)})
    later = admit(requests, TOPICS, report, first.held, CAPS, 6.0)
    assert later.states == {"/quiet": "silent", "/slow_a": "unmatched", "/fast": "waiting"}


def test_f309_tap_counts_new_taps_and_readers():
    many = tuple(topic(f"/t{i:03d}") for i in range(260))
    names = tuple(t.name for t in many)
    caps = Budget(msgs=5000, bytes=4_000_000, readers=200)
    first = admit([Request(None, names)], many, TapReport(0.0), Held(), caps, 0.0)
    assert len(first.wanted) == 50
    assert first.states["/t050"] == "waiting" and "/t050" not in first.wanted
    held, at = first.held, 0.0
    for _ in range(4):
        at += 1.0
        held = admit([Request(None, names)], many, TapReport(at), held, caps, at).held
    assert len(held.wanted) == 200
    after = admit([Request(None, names)], many, TapReport(at + 1), held, caps, at + 1)
    assert len(after.wanted) == 200
    assert after.states["/t199"] == "waiting" and after.states["/t200"] == "over_budget"


def test_f309_a_tap_no_socket_asks_for_lingers_5_s():
    requests = [Request(None, ("/slow_a", "/slow_b"))]
    first = admit(requests, TOPICS, TapReport(0.0), Held(), CAPS, 0.0)
    dropped = admit([Request(None, ("/slow_a",))], TOPICS, TapReport(1.0), first.held, CAPS, 1.0)
    assert "/slow_b" in dropped.wanted and "/slow_b" not in dropped.states
    still = admit([Request(None, ("/slow_a",))], TOPICS, TapReport(4.9), dropped.held, CAPS, 4.9)
    assert "/slow_b" in still.wanted
    gone = admit([Request(None, ("/slow_a",))], TOPICS, TapReport(5.1), still.held, CAPS, 5.1)
    assert list(gone.wanted) == ["/slow_a"]
    # A selected topic that no page asks for any more lingers as no page's selected topic.
    picked = admit([Request("/slow_a")], TOPICS, TapReport(0.0), Held(), CAPS, 0.0)
    left = admit([Request(None, ("/slow_b",))], TOPICS, TapReport(1.0), picked.held, CAPS, 1.0)
    assert left.wanted == {"/slow_b": TapSpec("std_msgs/msg/String"), "/slow_a": TapSpec("std_msgs/msg/String")}


def test_f309_caps_of_zero_and_no_subscribe():
    requests = [Request("/sel", ("/slow_a",)), Request("/slow_b", ("/sel", "/missing"))]
    zero = admit(requests, TOPICS, TapReport(0.0), Held(), Budget(0, 4_000_000, 200), 0.0)
    assert list(zero.wanted) == ["/sel", "/slow_b"]
    assert zero.states["/slow_a"] == "over_budget"
    off = admit(requests, TOPICS, TapReport(0.0), Held(), CAPS, 0.0, subscribe=False)
    assert off.wanted == {}
    assert off.states == {"/sel": "off", "/slow_b": "off", "/slow_a": "off", "/missing": "off"}


def test_f1200_a_selected_status_topic_of_an_action_with_a_server_gets_a_latched_tap():
    actions = (Action("/fibonacci", ("t/action/Fibonacci",), ("/server",), ("/client",)),
               Action("/orphan", ("t/action/Fibonacci",), (), ("/client",)))
    snapshot = Snapshot(1, Source("dds", 73), (), (), (topic("/chatter"),), (), actions)
    topics = tap_topics(snapshot)
    status = topics[-1]
    assert [t.name for t in topics] == ["/chatter", "/fibonacci/_action/status"]
    assert status.types == (STATUS_TYPE,) == ("action_msgs/msg/GoalStatusArray",)
    assert [(e.node, e.reliability, e.durability) for e in status.publishers] == [("/server", "reliable", "transient_local")]
    assert is_status_topic(status.name) and not is_status_topic("/chatter")

    requests = [Request("/fibonacci/_action/status", ("/chatter",)), Request("/orphan/_action/status")]
    admission = admit(requests, topics, TapReport(0.0), Held(), CAPS, 0.0)
    assert admission.wanted["/fibonacci/_action/status"] == TapSpec(STATUS_TYPE, selected=True, latched=True)
    assert admission.wanted["/chatter"] == TapSpec("std_msgs/msg/String")  # every other tap stays plain
    assert admission.states["/orphan/_action/status"] == "no_writer"
    # A lingering status tap is no page's selected topic, and stays latched.
    later = admit([], topics, TapReport(1.0), admission.held, CAPS, 1.0)
    assert later.wanted["/fibonacci/_action/status"] == TapSpec(STATUS_TYPE, latched=True)


def test_f1254_an_open_tf_view_taps_every_tf_topic_with_a_writer_outside_the_caps():
    tf_type = "tf2_msgs/msg/TFMessage"

    def tf_topic(name, *qos):
        return Topic(name, (tf_type,), tuple(Endpoint(f"{name}-w{i}", "p", None, tf_type, *pair)
                                             for i, pair in enumerate(qos)), ())

    topics = (
        topic("/chatter"),
        tf_topic("/tf", ("reliable", "volatile"), ("best_effort", "volatile")),
        tf_topic("/tf_static", ("reliable", "transient_local"), ("reliable", "volatile")),
        tf_topic("/robot1/tf_static", ("reliable", "transient_local"), ("best_effort", "transient_local")),
        tf_topic("/nobody/tf"),
    )
    none = Budget(msgs=0, bytes=0, readers=200)  # the caps leave nothing for a window topic
    requests = [Request("/chatter", ("/chatter",)), Request(None, ("/tf",), tf=True)]
    admission = admit(requests, topics, TapReport(0.0), Held(), none, 0.0)
    assert list(admission.wanted) == ["/chatter", "/tf", "/tf_static", "/robot1/tf_static"]
    assert admission.wanted["/chatter"] == TapSpec("std_msgs/msg/String", selected=True)
    assert admission.wanted["/tf"] == TapSpec(tf_type, every=True)
    # Latched only when every writer is reliable and one is transient local.
    assert admission.wanted["/tf_static"] == TapSpec(tf_type, latched=True, every=True)
    assert admission.wanted["/robot1/tf_static"] == TapSpec(tf_type, every=True)
    assert admission.states["/nobody/tf"] == "no_writer" and "/nobody/tf" not in admission.wanted
    assert admission.used.msgs == 0  # a TF tap counts against no cap

    # A TF topic that is also a page's selected topic keeps both marks; no open view, no TF tap.
    both = admit([Request("/tf", tf=True)], topics, TapReport(0.0), Held(), CAPS, 0.0)
    assert both.wanted["/tf"] == TapSpec(tf_type, selected=True, every=True)
    assert "/tf" not in admit([Request(None, ("/chatter",))], topics, TapReport(0.0), Held(), CAPS, 0.0).wanted
    off = admit(requests, topics, TapReport(0.0), Held(), CAPS, 0.0, subscribe=False)
    assert (off.wanted, off.states["/tf"], off.states["/tf_static"]) == ({}, "off", "off")
    # After the last view closes the TF taps linger 5 s, as every tap does.
    later = admit([], topics, TapReport(1.0), admission.held, CAPS, 4.9)
    assert later.wanted["/tf"] == TapSpec(tf_type, every=True)
    assert "/tf" not in admit([], topics, TapReport(5.0), later.held, CAPS, 5.1).wanted
