import time

import pytest

from roslurk.model import RawGraph
from roslurk.observer import TapSpec

from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import attach, cpu_seconds, has_nodes, ros2

pytestmark = pytest.mark.slow

STRING = "std_msgs/msg/String"
JOINT_STATE = "sensor_msgs/msg/JointState"
JOINTS = "{name: [hip, knee, ankle], position: [0.1, 0.2, 0.3], velocity: [1.0, 2.0, 3.0]}"
IMU = "sensor_msgs/msg/Imu"
POSE_STAMPED = "geometry_msgs/msg/PoseStamped"
STAMP_SEC = 1795446452  # s; as the first four bytes of a message it is no valid sequence length
STAMPED = f"{{header: {{stamp: {{sec: {STAMP_SEC}, nanosec: 5}}, frame_id: %s}}}}"
STRING_HASH = "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18"
JOINT_STATE_HASH = "RIHS01_a13ee3a330e346c9d87b5aa18d24e11690752bd33a0350f11c5882bc9179260e"


def wait_for(predicate, timeout: float):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(0.05)
    return None


def has_writer(dds_topic: str):
    return lambda graph: any(e.dds_topic == dds_topic and e.direction == "pub" for e in graph.endpoints)


def cpu_percent(pid: int, seconds: float) -> float:
    start, wall = cpu_seconds(pid), time.monotonic()
    time.sleep(seconds)
    return 100 * (cpu_seconds(pid) - start) / (time.monotonic() - wall)


def topic_info(domain: int) -> str:
    return ros2("topic", "info", "/chatter", "-v", "--no-daemon", "--spin-time", "4", domain=domain)


def test_s301_a_tap_adds_one_best_effort_subscription_and_no_node():
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_nodes("/talker", "/listener"), 10)
            observer.set_taps({"/chatter": TapSpec(STRING)})
            assert wait_for(lambda: observer.tap_report().taps.get("/chatter"), 2)
            nodes = ros2("node", "list", "--no-daemon", "--spin-time", "4", domain=71).split()
            during = topic_info(71)
            observer.set_taps({})
            assert wait_for(lambda: not observer.tap_report().taps, 1)
            time.sleep(10)
            after = topic_info(71)
        finally:
            observer.stop()
    assert sorted(nodes) == ["/listener", "/talker"]
    assert "Subscription count: 2" in during, during
    tap = during.split("Node name: _CREATED_BY_BARE_DDS_APP_", 1)
    assert len(tap) == 2 and "BEST_EFFORT" in tap[1].split("Node name:", 1)[0], during
    assert "Subscription count: 1" in after, after


def test_s302_tap_report_rates_bytes_and_hashes(capsys):
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.pub("/joint_states", JOINT_STATE, JOINTS, 50, CYCLONE)
        observer, recorder = attach(71)
        try:
            assert recorder.wait(has_writer("rt/joint_states"), 15)
            observer.set_taps({"/chatter": TapSpec(STRING), "/joint_states": TapSpec(JOINT_STATE)})
            time.sleep(12)
            report = observer.tap_report()
        finally:
            observer.stop()
    joints, chatter = report.taps["/joint_states"], report.taps["/chatter"]
    with capsys.disabled():
        print(f"\nS302: /joint_states {joints.hz:.2f} Hz, {joints.mean_size:.0f} B, {joints.received} received; "
              f"/chatter {chatter.hz:.2f} Hz, {chatter.received} received")
    assert joints.hz == pytest.approx(50, abs=1)
    assert joints.mean_size == 120
    assert chatter.hz == pytest.approx(1.0, abs=0.1)
    assert b"Hello World: " in report.newest["/chatter"][1]
    assert (joints.matched, chatter.matched) == (1, 1)
    assert joints.type_hashes == (JOINT_STATE_HASH,)
    assert chatter.type_hashes == (STRING_HASH,)


def test_s307_a_tap_reads_messages_that_start_with_a_set_stamp(capfd):
    with Bench(72) as bench:
        bench.pub("/imu", IMU, STAMPED % "imu_link", 20, CYCLONE)
        bench.pub("/pose", POSE_STAMPED, STAMPED % "map", 20, FAST)
        observer, recorder = attach(72)
        try:
            assert recorder.wait(lambda graph: has_writer("rt/imu")(graph) and has_writer("rt/pose")(graph), 15)
            capfd.readouterr()
            observer.set_taps({"/imu": TapSpec(IMU), "/pose": TapSpec(POSE_STAMPED)})
            time.sleep(8)
            report = observer.tap_report()
        finally:
            observer.stop()
    errors = capfd.readouterr().err
    imu, pose = report.taps["/imu"], report.taps["/pose"]
    with capfd.disabled():
        print(f"\nS307: /imu {imu.received} received, /pose {pose.received} received, "
              f"{errors.count('deserialization')} deserialization lines")
    assert "deserialization" not in errors, errors[:400]
    assert (imu.matched, pose.matched) == (1, 1)
    assert imu.hz == pytest.approx(20, abs=1)
    assert pose.hz == pytest.approx(20, abs=1)
    for topic, size in (("/imu", 324), ("/pose", 76)):
        sample = report.newest[topic][1]
        assert len(sample) == size
        assert int.from_bytes(sample[4:8], "little") == STAMP_SEC


def test_s310_a_tap_reads_a_writer_that_announces_its_type(capfd):
    with Bench(72) as bench:
        observer, recorder = attach(72)
        try:
            # Asked for before the writer exists, the tap opens with no field, then reopens with the writer's type.
            observer.set_taps({"/typed": TapSpec(STRING)})
            time.sleep(0.5)
            bench.writer(["/typed"], "string", 10, size=8)
            graph: RawGraph | None = recorder.wait(has_writer("rt/typed"), 10)
            assert graph is not None, "the snapshot never listed the /typed writer"
            state = wait_for(lambda: (s := observer.tap_report().taps.get("/typed")) and s.received >= 10 and s, 10)
            report = observer.tap_report()
        finally:
            observer.stop()
    print(f"\nS310: /typed matched {state and state.matched}, received {state and state.received}")
    assert state is not None, "the tap read fewer than 10 messages of a writer that announces its type"
    assert state.matched == 1
    data = report.newest["/typed"][1]
    # A string of 8 bytes is its length 9, with the closing zero, then the 9 bytes; the writer pads to 4 bytes.
    assert data[4:17] == bytes([9, 0, 0, 0]) + b"xxxxxxxx\x00", "the tap did not keep the received bytes"
    assert report.definitions == {STRING: ((STRING, "string data\n"),)}
    assert "deserialization" not in capfd.readouterr().err


def test_c302_publisher_cpu_with_and_without_a_tap(capsys):
    with Bench(72) as bench:
        publisher = bench.pub("/joint_states", JOINT_STATE, JOINTS, 100, CYCLONE)
        observer, recorder = attach(72)
        try:
            assert recorder.wait(has_writer("rt/joint_states"), 15)
            without = cpu_percent(publisher.pid, 10)
            observer.set_taps({"/joint_states": TapSpec(JOINT_STATE)})
            time.sleep(1)
            with_tap = cpu_percent(publisher.pid, 10)
            received = observer.tap_report().taps["/joint_states"].received
        finally:
            observer.stop()
    with capsys.disabled():
        print(f"\nC302: ros2 topic pub at 100 Hz: {without:.1f}% of one core without a tap, "
              f"{with_tap:.1f}% with one ({received} received)")
