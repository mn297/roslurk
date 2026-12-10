import math
import struct
from pathlib import Path

import pytest

from roslurk.observer import TapSample
from roslurk.tf import TF_MAX, FrameTree, Transform, decode, finding_text, tf_findings, tree_of

FIXTURES = Path(__file__).parent / "fixtures" / "tf"
STAMP = 1765263372.08
EKF, DRIVE, STATIC = "010f0000000000040000000000000103", "01100000000000050000000000000103", "010f0000000000060000000000000103"


def cdr(transforms, big=False) -> bytes:
    """Write a `TFMessage` as CDR by hand: header, count, then per transform its stamp, names, padding and values."""
    order = ">" if big else "<"
    body = bytearray(struct.pack(order + "I", len(transforms)))

    def align(n):
        body.extend(bytes(-len(body) % n))

    for parent, child, stamp, xyz, q in transforms:
        align(4)
        sec, part = divmod(round(stamp, 6), 1)  # to the microsecond, as the tests write their stamps
        body += struct.pack(order + "iI", int(sec), round(part * 1e6) * 1000)
        for name in (parent, child):
            align(4)
            raw = name.encode() + b"\0"
            body += struct.pack(order + "I", len(raw)) + raw
        align(8)
        body += struct.pack(order + "7d", *xyz, *q)
    return (b"\x00\x00" if big else b"\x00\x01") + b"\x00\x00" + bytes(body)


def test_f1244_decode_reads_a_jazzy_tf_and_tf_static_sample_and_a_big_endian_copy():
    (odom, base) = decode((FIXTURES / "jazzy_tf.cdr").read_bytes())
    assert (odom.parent, odom.child, odom.stamp, odom.xyz) == ("odom", "base_footprint", STAMP, (1.2, 0.4, 0.0))
    assert odom.q == (0.0, 0.0, 0.382683, 0.92388)
    assert (base.parent, base.child, base.xyz, base.q) == ("base_footprint", "base_link", (0.0, 0.0, 0.05),
                                                           (0.0, 0.0, 0.0, 1.0))
    (laser,) = decode((FIXTURES / "jazzy_tf_static.cdr").read_bytes())
    assert (laser.parent, laser.child, laser.xyz) == ("base_link", "laser", (0.1, 0.0, 0.2))
    assert laser.q == pytest.approx((0.0, 0.0, math.sqrt(0.5), math.sqrt(0.5)))
    assert laser.stamp > 1.7e9  # the writer's clock when it started
    # The hand-written little-endian bytes are the writer's, byte for byte; a big-endian copy reads the same.
    both = [("odom", "base_footprint", STAMP, (1.2, 0.4, 0.0), (0.0, 0.0, 0.382683, 0.92388)),
            ("base_footprint", "base_link", STAMP, (0.0, 0.0, 0.05), (0.0, 0.0, 0.0, 1.0))]
    assert cdr(both) == (FIXTURES / "jazzy_tf.cdr").read_bytes()
    assert decode(cdr(both, big=True)) == decode(cdr(both)) == tuple(Transform(*t) for t in both)
    assert decode((FIXTURES / "jazzy_tf.cdr").read_bytes() + b"\x00" * 7) == (odom, base)  # trailing bytes ignored
    assert decode(cdr([])) == ()


def test_f1245_decode_gives_none_for_each_bad_input_and_never_raises():
    good = (FIXTURES / "jazzy_tf.cdr").read_bytes()
    assert all(decode(good[:n]) is None for n in range(len(good))), "a truncation decoded"
    assert decode(b"\x00\x07\x00\x00" + good[4:]) is None  # XCDR2
    assert decode(b"\x00\x01\x00\x00" + struct.pack("<I", 2**32 - 1) + good[8:]) is None  # a count past the end
    one = cdr([("a", "b", 1.0, (0, 0, 0), (0, 0, 0, 1))])
    # The parent's length is at byte 16: header 4, count 4, stamp 8; "a" and its NUL follow at 20 and 21.
    assert one[16:22] == b"\x02\x00\x00\x00a\x00"
    assert decode(one[:16] + struct.pack("<I", 0) + one[20:]) is None  # a length of 0
    assert decode(one[:21] + b"x" + one[22:]) is None  # "a" with no NUL at its end
    assert decode(cdr([("é", "b", 1.0, (0, 0, 0), (0, 0, 0, 1))]).replace(b"\xc3\xa9", b"\xc3\x28")) is None
    assert decode(one[:16] + struct.pack("<I", 1000) + one[20:]) is None  # a string past the end
    assert decode(b"") is None and decode(b"\x00\x01") is None


def sample(transforms, seen, writer=None, sent=None) -> TapSample:
    return TapSample(cdr(transforms), sent, seen, writer)


def tf(parent, child, stamp=STAMP, xyz=(1.0, 2.0, 3.0)):
    return parent, child, stamp, xyz, (0.0, 0.0, 0.0, 1.0)


def test_f1246_fold_keys_transforms_by_tree_parent_and_child_and_counts_what_it_cannot_take():
    assert tree_of("/tf") == ("/", False) and tree_of("/tf_static") == ("/", True)
    assert tree_of("/robot1/tf") == ("/robot1", False) and tree_of("/robot1/tf_static") == ("/robot1", True)
    assert tree_of("/odom_tf") == ("/odom_tf", False) and tree_of("/a/b/tf_static") == ("/a/b", True)

    tree = FrameTree()
    assert not tree.counted
    tree.fold("/tf", sample([tf("odom", "base")], 10.0, EKF, 9.99), [EKF, DRIVE])
    tree.fold("/robot1/tf", sample([tf("odom", "base")], 10.0), [DRIVE])  # one writer: the sample takes it
    tree.fold("/tf_static", sample([tf("base", "laser")], 10.0), [STATIC, EKF])  # two: it stays None
    tree.fold("/tf", sample([tf("odom", "base", xyz=(4.0, 5.0, 6.0))], 10.5, DRIVE, 10.49), [EKF, DRIVE])
    assert tree.counted
    assert set(tree.transforms) == {("/", "odom", "base"), ("/robot1", "odom", "base"), ("/", "base", "laser")}
    odom = tree.transforms["/", "odom", "base"]
    assert (odom.topic, odom.static, odom.xyz, odom.seen, odom.sent) == ("/tf", False, (4.0, 5.0, 6.0), 10.5, 10.49)
    assert set(odom.writers) == {EKF, DRIVE}
    assert set(tree.transforms["/robot1", "odom", "base"].writers) == {DRIVE}
    laser = tree.transforms["/", "base", "laser"]
    assert laser.static and set(laser.writers) == {None}
    assert tree.roots("/") == ["odom"] and tree.roots("/robot1") == ["odom"]

    tree.fold("/tf", TapSample(b"\x00\x07\x00\x00", None, 11.0, EKF), [EKF])
    assert tree.undecoded == 1
    many = FrameTree()
    for n in range(0, TF_MAX + 10, 500):
        many.fold("/tf", sample([tf("w", f"f{i}") for i in range(n, n + 500)], 1.0), [])
    assert len(many.transforms) == TF_MAX == 4000 and many.refused == 500  # 4500 keys came
    many.fold("/tf", sample([tf("w", "f1")], 2.0), [])  # a kept key still takes its samples
    assert many.transforms["/", "w", "f1"].seen == 2.0 and many.refused == 500
    many.dropped = 3
    many.clear()
    assert (many.transforms, many.undecoded, many.refused, many.dropped, many.counted) == ({}, 0, 0, 0, False)


def checked(tree, now):
    return [(f.check, f.severity, f.subject, f.related, f.writers) for f in tf_findings(tree, now)]


def test_f1249_two_writers_within_five_seconds_give_one_error():
    tree = FrameTree()
    for at in (10.0, 10.02, 10.04):
        tree.fold("/tf", sample([tf("odom", "base_footprint")], at, EKF), [EKF, DRIVE])
        tree.fold("/tf", sample([tf("odom", "base_footprint")], at + 0.01, DRIVE), [EKF, DRIVE])
    assert checked(tree, 10.1) == [("tf-two-writers", "error", "odom → base_footprint", (), (EKF, DRIVE))]
    (finding,) = tf_findings(tree, 10.1)
    nodes = {EKF: "/ekf_filter_node", DRIVE: "/diff_drive_controller"}
    assert finding_text(finding, tree, 10.1, nodes) == "written by /diff_drive_controller and /ekf_filter_node"
    # 5 s after its last sample a writer no longer counts; the other goes on.
    tree.fold("/tf", sample([tf("odom", "base_footprint")], 15.2, EKF), [EKF, DRIVE])
    assert [f.check for f in tf_findings(tree, 15.2)] == []
    # A writer of a static transform always counts; a tree other than / prefixes the subject.
    tree.fold("/r1/tf_static", sample([tf("base", "laser")], 15.0, EKF), [EKF, STATIC])
    tree.fold("/r1/tf_static", sample([tf("base", "laser")], 15.0, STATIC), [EKF, STATIC])
    assert checked(tree, 100.0)[0] == ("tf-two-writers", "error", "/r1: base → laser", (), (EKF, STATIC))


def test_f1250_a_frame_with_two_live_parents_gives_one_error():
    tree = FrameTree()
    tree.fold("/tf", sample([tf("odom", "base_footprint")], 10.0, EKF), [EKF, DRIVE])
    tree.fold("/tf", sample([tf("map", "base_footprint")], 10.0, DRIVE), [EKF, DRIVE])
    tree.fold("/tf", sample([tf("map", "odom")], 10.0, DRIVE), [EKF, DRIVE])
    found = [f for f in tf_findings(tree, 11.0) if f.check == "tf-two-parents"]
    assert [(f.severity, f.subject, f.related, f.writers) for f in found] == [
        ("error", "base_footprint", ("map", "odom"), (EKF, DRIVE))]
    assert finding_text(found[0], tree, 11.0, {}) == "child of map and odom"
    # A parent whose transform is no longer live no longer counts.
    tree.fold("/tf", sample([tf("odom", "base_footprint")], 16.0, EKF), [EKF, DRIVE])
    assert not [f for f in tf_findings(tree, 16.0) if f.check == "tf-two-parents"]


def test_f1251_three_roots_give_two_warnings_none_for_the_first():
    tree = FrameTree()
    tree.fold("/tf_static", sample([tf("map", "odom"), tf("odom", "base"), tf("base", "laser"), tf("world", "table"),
                                    tf("world", "cam"), tf("arm", "tool")], 10.0, STATIC), [STATIC])
    assert tree.roots("/") == ["map", "world", "arm"]  # largest subtree first, then by name
    found = [f for f in tf_findings(tree, 10.0) if f.check == "tf-roots"]
    assert [(f.severity, f.subject, f.related, f.writers) for f in found] == [
        ("warning", "arm", ("map",), ()), ("warning", "world", ("map",), ())]
    assert finding_text(found[1], tree, 10.0, {}) == "no transform joins its 3 frames to map"


def test_f1252_a_silent_dynamic_transform_is_stale_and_a_static_one_never_is():
    tree = FrameTree()
    for n in range(50):  # 50 Hz for 1 s
        tree.fold("/tf", sample([tf("odom", "base")], 10.0 + n / 50, EKF), [EKF])
    tree.fold("/tf_static", sample([tf("base", "laser")], 10.0, STATIC), [STATIC])
    last = 10.0 + 49 / 50
    assert not [f for f in tf_findings(tree, last + 0.9) if f.check == "tf-stale"]  # max(1 s, 5 x 20 ms)
    found = [f for f in tf_findings(tree, last + 1.1) if f.check == "tf-stale"]
    assert [(f.severity, f.subject, f.writers) for f in found] == [("warning", "odom → base", (EKF,))]
    assert finding_text(found[0], tree, last + 12.4, {}) == "no sample for 12.4 s, after 50 Hz"
    one = FrameTree()  # one sample gives no gap to judge by
    one.fold("/tf", sample([tf("odom", "base")], 10.0, EKF), [EKF])
    assert not [f for f in tf_findings(one, 100.0) if f.check == "tf-stale"]


def test_f1249_to_f1252_the_tf_scenario_holds_one_fault_of_each_check():
    """`scenario_tf.json` played 2.5 s through the fake observer: the four faults the page tests click on."""
    import time

    from roslurk.assemble import assemble
    from roslurk.fake_observer import FakeObserver
    from roslurk.observer import TapSpec
    from roslurk.scenario import FAKE_SOURCE

    class Clock:
        now = 100.0

        def __call__(self):
            return self.now

    clock, graphs = Clock(), []
    observer = FakeObserver(FIXTURES.parent / "scenario_tf.json", clock=clock)
    observer.start(graphs.append, thread=False)
    observer.poll()
    snapshot = assemble(graphs[-1], FAKE_SOURCE, 1)
    topics = {t.name: t for t in snapshot.topics if "tf2_msgs/msg/TFMessage" in t.types}
    assert sorted(topics) == ["/cell/tf", "/cell/tf_static", "/tf", "/tf_static"]
    observer.set_taps({name: TapSpec("tf2_msgs/msg/TFMessage", every=True) for name in topics})
    clock.now = 102.5
    tree = FrameTree()
    for topic, every in observer.take_every().items():
        for sample in every.samples:
            tree.fold(topic, sample, [e.id for e in topics[topic].publishers])
    now = time.time()
    nodes = {e.id: e.node for t in topics.values() for e in t.publishers}
    found = [(f.check, f.subject, finding_text(f, tree, now, nodes)) for f in tf_findings(tree, now)]
    assert found == [
        ("tf-two-writers", "odom → base_footprint", "written by /diff_drive_controller and /ekf_filter_node"),
        ("tf-two-parents", "/cell: gripper_base", "child of flange and tool0"),
        ("tf-roots", "/cell: camera_link", "no transform joins its 5 frames to world"),
        ("tf-stale", "map → odom", "no sample for 1.5 s, after 20 Hz"),
    ]
    amr = [k for k in tree.transforms.values() if k.tree == "/"]
    frames = {k.parent for k in amr} | {k.child for k in amr}
    writers = {w for k in amr for w in k.writers}  # /robot_state_publisher writes through two endpoints
    assert (len(frames), len(amr), len({nodes[w] for w in writers}), tree.roots("/")) == (12, 11, 4, ["map"])
    assert tree.undecoded == 0
    assert [len(tree.roots(name)) for name in tree.trees()] == [1, 2]
