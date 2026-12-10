"""Write `tests/fixtures/scenario_tf.json` and its `TFMessage` samples under `tests/fixtures/tf/`, by hand-written CDR.

`python -m tools.tf_scenario` writes them, then what the page tests read: `tf/snapshot_tf.json`, the scenario's
snapshot, and `tf/tf_amr.json` and `tf/tf_cell.json`, the `tf` message of each system's two topics after 2.5 s of
the fake observer, at the fixed wall clock `WALL`. The scenario holds two TF trees with one fault of each `tf-` check:

- tree `/`, the `amr` system: `odom → base_footprint` from `/ekf_filter_node` and `/diff_drive_controller`
  (`tf-two-writers`), and `map → odom` from `/amcl`, which stops 1 s after the tap opens (`tf-stale`). 12 frames,
  11 transforms, 4 writers; 8 nodes read `/tf`.
- tree `/cell`, the `cell` system under namespace `/cell`: the camera's frames joined to nothing (`tf-roots`), and
  `gripper_base` the child of `tool0` and of `flange` (`tf-two-parents`). 4 nodes read `/cell/tf`.
"""

import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
FIXTURES = ROOT / "tests" / "fixtures"
TF_DIR = FIXTURES / "tf"
TF = "tf2_msgs/msg/TFMessage"
STAMP = 1765263372.0  # the stamp every sample carries, s since 1970
WALL = STAMP + 2.5  # the wall clock of the page tests' `tf` messages, 2.5 s after the taps opened

DYNAMIC = {"type": TF, "reliability": "reliable", "durability": "volatile"}  # tf2's TransformBroadcaster
STATIC = {"type": TF, "reliability": "reliable", "durability": "transient_local"}  # its StaticTransformBroadcaster


def quaternion(roll: float, pitch: float, yaw: float) -> tuple[float, float, float, float]:
    """Give x, y, z, w of the rotation of roll, then pitch, then yaw about fixed axes, in degrees, as tf2's setRPY."""
    r, p, y = (math.radians(a) / 2 for a in (roll, pitch, yaw))
    cr, sr, cp, sp, cy, sy = math.cos(r), math.sin(r), math.cos(p), math.sin(p), math.cos(y), math.sin(y)
    return (sr * cp * cy - cr * sp * sy, cr * sp * cy + sr * cp * sy, cr * cp * sy - sr * sp * cy,
            cr * cp * cy + sr * sp * sy)


def tf_message(transforms: list[tuple[str, str, tuple[float, float, float], tuple[float, float, float]]]) -> bytes:
    """Write one little-endian `TFMessage` of `(parent, child, xyz in m, roll pitch yaw in degrees)`, at `STAMP`."""
    body = bytearray(struct.pack("<I", len(transforms)))

    def align(n: int) -> None:
        body.extend(bytes(-len(body) % n))

    for parent, child, xyz, rpy in transforms:
        align(4)
        body += struct.pack("<iI", int(STAMP), 0)
        for name in (parent, child):
            align(4)
            text = name.encode() + b"\0"
            body += struct.pack("<I", len(text)) + text
        align(8)
        body += struct.pack("<7d", *xyz, *quaternion(*rpy))
    return b"\x00\x01\x00\x00" + bytes(body)


ZERO = (0.0, 0.0, 0.0)
SAMPLES = {
    "amr_rsp.cdr": [("base_link", "left_wheel_link", (0, 0.235, 0), (-90, 0, 0)),
                    ("base_link", "right_wheel_link", (0, -0.235, 0), (90, 0, 0))],
    "amr_drive.cdr": [("odom", "base_footprint", (3.871, 1.022, 0), (0, 0, 41))],
    "amr_ekf.cdr": [("odom", "base_footprint", (3.866, 1.031, 0), (0, 0, 40.6))],
    "amr_amcl.cdr": [("map", "odom", (0.412, -1.204, 0), (0, 0, 12))],
    "amr_static.cdr": [("base_footprint", "base_link", (0, 0, 0.1), ZERO),
                       ("base_link", "caster_link", (-0.21, 0, -0.04), ZERO),
                       ("base_link", "laser_frame", (0.22, 0, 0.18), ZERO),
                       ("base_link", "imu_link", (0, 0, 0.05), ZERO),
                       ("base_link", "battery_link", (-0.05, 0, 0.08), ZERO),
                       ("base_link", "front_bumper_link", (0.27, 0, 0.03), ZERO),
                       ("base_link", "rear_bumper_link", (-0.27, 0, 0.03), (0, 0, 180))],
    "cell_rsp.cdr": [("base_link", "shoulder_link", (0, 0, 0.163), (0, 0, -34)),
                     ("shoulder_link", "upper_arm_link", ZERO, (90, 0, -62)),
                     ("upper_arm_link", "forearm_link", (-0.425, 0, 0), (0, 0, 88)),
                     ("forearm_link", "wrist_1_link", (-0.392, 0, 0.133), (0, 0, -112)),
                     ("wrist_1_link", "wrist_2_link", (0, -0.1, 0), (90, 0, -3)),
                     ("wrist_2_link", "wrist_3_link", (0, 0.1, 0), (-90, 0, 48)),
                     ("gripper_base", "left_finger", (0, 0.031, 0.124), ZERO),
                     ("gripper_base", "right_finger", (0, -0.031, 0.124), ZERO)],
    "cell_rsp_static.cdr": [("world", "base_link", ZERO, ZERO),
                            ("base_link", "base_link_inertia", ZERO, (0, 0, 180)),
                            ("wrist_3_link", "flange", ZERO, (0, -90, -90)),
                            ("flange", "tool0", ZERO, (90, 0, 90)),
                            ("tool0", "gripper_base", (0, 0, 0.012), ZERO)],
    "cell_camera_static.cdr": [("camera_link", "camera_depth_frame", ZERO, ZERO),
                               ("camera_depth_frame", "camera_depth_optical_frame", ZERO, (-90, 0, -90)),
                               ("camera_link", "camera_color_frame", (0, 0.015, 0), ZERO),
                               ("camera_color_frame", "camera_color_optical_frame", ZERO, (-90, 0, -90))],
    "cell_static_publisher.cdr": [("flange", "gripper_base", (0, 0, 0.02), (0, 0, 90))],
}

RSP, DRIVE, EKF, AMCL = "/robot_state_publisher", "/diff_drive_controller", "/ekf_filter_node", "/amcl"
# One round of `/tf` at 150 Hz: the state publisher and the wheel base at 50 Hz, the EKF at 30, AMCL at 20.
AMR_ROUND = [(RSP, "amr_rsp.cdr"), (DRIVE, "amr_drive.cdr"), (EKF, "amr_ekf.cdr"),
             (RSP, "amr_rsp.cdr"), (DRIVE, "amr_drive.cdr"), (AMCL, "amr_amcl.cdr"),
             (RSP, "amr_rsp.cdr"), (DRIVE, "amr_drive.cdr"), (EKF, "amr_ekf.cdr"),
             (RSP, "amr_rsp.cdr"), (DRIVE, "amr_drive.cdr"), (AMCL, "amr_amcl.cdr"),
             (RSP, "amr_rsp.cdr"), (DRIVE, "amr_drive.cdr"), (EKF, "amr_ekf.cdr")]
CELL_RSP, CAMERA, STP = "/cell/robot_state_publisher", "/cell/camera/camera", "/cell/static_transform_publisher_7c1e"


def node(name: str, pid: int, process: str, pubs: dict | None = None, subs: dict | None = None) -> dict:
    return {"name": name, "pid": pid, "process": process, "pubs": pubs or {}, "subs": subs or {}}


def tf_reader(name: str, pid: int, process: str, ns: str = "", subs: dict | None = None) -> dict:
    """A node with a tf2 listener: it reads the tree's `tf` and `tf_static`."""
    return node(name, pid, process, subs={f"{ns}/tf": DYNAMIC, f"{ns}/tf_static": STATIC, **(subs or {})})


def scenario() -> dict:
    """Build the scenario: one frame with both systems, and a tap on each TF topic."""
    odometry, imu = "nav_msgs/msg/Odometry", "sensor_msgs/msg/Imu"
    joints, twist = "sensor_msgs/msg/JointState", "geometry_msgs/msg/Twist"
    scan = {"type": "sensor_msgs/msg/LaserScan", "reliability": "best_effort", "durability": "volatile"}
    grid = {"type": "nav_msgs/msg/OccupancyGrid", "reliability": "reliable", "durability": "transient_local"}
    nodes = [
        node("/sick_scan", 1001, "sick_scan_xd", pubs={"/scan": scan}),
        node("/joint_state_broadcaster", 1002, "ros2_control_node", pubs={"/joint_states": joints}),
        node(DRIVE, 1002, "ros2_control_node", pubs={"/odom": odometry, "/tf": DYNAMIC}, subs={"/cmd_vel": twist}),
        node(RSP, 1003, "robot_state_publisher", pubs={"/tf": DYNAMIC, "/tf_static": STATIC},
             subs={"/joint_states": joints}),
        node("/imu_driver", 1004, "imu_driver", pubs={"/imu/data": imu}),
        {**tf_reader(EKF, 1005, "ekf_node", subs={"/odom": odometry, "/imu/data": imu}),
         "pubs": {"/odometry/filtered": odometry, "/tf": DYNAMIC}},
        node("/map_server", 1006, "map_server", pubs={"/map": grid}),
        {**tf_reader(AMCL, 1007, "component_container_isolated",
                     subs={"/scan": scan, "/map": grid, "/initialpose": "geometry_msgs/msg/PoseWithCovarianceStamped"}),
         "pubs": {"/tf": DYNAMIC, "/amcl_pose": "geometry_msgs/msg/PoseWithCovarianceStamped"}},
        tf_reader("/planner_server", 1007, "component_container_isolated"),
        {**tf_reader("/controller_server", 1007, "component_container_isolated"), "pubs": {"/cmd_vel_nav": twist}},
        tf_reader("/behavior_server", 1007, "component_container_isolated"),
        tf_reader("/bt_navigator", 1007, "component_container_isolated"),
        tf_reader("/local_costmap/local_costmap", 1007, "component_container_isolated", subs={"/scan": scan}),
        tf_reader("/global_costmap/global_costmap", 1007, "component_container_isolated", subs={"/map": grid}),
        node("/velocity_smoother", 1007, "component_container_isolated", pubs={"/cmd_vel": twist},
             subs={"/cmd_vel_nav": twist}),
        node("/cell/joint_state_broadcaster", 2001, "ros2_control_node", pubs={"/cell/joint_states": joints}),
        node(CELL_RSP, 2002, "robot_state_publisher", pubs={"/cell/tf": DYNAMIC, "/cell/tf_static": STATIC},
             subs={"/cell/joint_states": joints}),
        node(CAMERA, 2003, "realsense2_camera_node", pubs={"/cell/tf_static": STATIC}),
        node(STP, 2004, "static_transform_publisher", pubs={"/cell/tf_static": STATIC}),
        tf_reader("/cell/move_group", 2005, "move_group", "/cell", subs={"/cell/joint_states": joints}),
        tf_reader("/cell/object_detector", 2006, "object_detector", "/cell"),
        tf_reader("/cell/pick_place_task", 2007, "pick_place_task", "/cell"),
        tf_reader("/cell/gripper_controller", 2001, "ros2_control_node", "/cell"),
    ]
    taps = {
        "/tf": {"hz": 150, "files": [f"tf/{name}" for _, name in AMR_ROUND],
                "writers": [writer for writer, _ in AMR_ROUND], "until": {AMCL: 1.0}},
        "/tf_static": {"hz": 2, "files": ["tf/amr_static.cdr"], "writers": [RSP]},
        "/cell/tf": {"hz": 100, "files": ["tf/cell_rsp.cdr"], "writers": [CELL_RSP]},
        "/cell/tf_static": {"hz": 2, "files": ["tf/cell_rsp_static.cdr", "tf/cell_camera_static.cdr",
                                               "tf/cell_static_publisher.cdr"], "writers": [CELL_RSP, CAMERA, STP]},
    }
    return {"host": "tf-host", "loop_seconds": None, "frames": [{"at": 0, "nodes": nodes}], "taps": taps}


def page_fixtures() -> dict[str, str]:
    """Play the scenario through the fake observer: its snapshot, and each system's `tf` message after 2.5 s."""
    from types import SimpleNamespace
    from unittest import mock

    from roslurk import fake_observer
    from roslurk.assemble import assemble
    from roslurk.budget import tf_latched
    from roslurk.messages import TfTopic, tf_json
    from roslurk.model import to_wire
    from roslurk.observer import TapSpec
    from roslurk.scenario import FAKE_SOURCE
    from roslurk.tf import FrameTree, finding_text, tf_findings, tree_of

    clock, graphs = SimpleNamespace(now=100.0), []
    observer = fake_observer.FakeObserver(FIXTURES / "scenario_tf.json", clock=lambda: clock.now)
    observer.start(graphs.append, thread=False)
    observer.poll()
    snapshot = assemble(graphs[-1], FAKE_SOURCE, 1)
    by_name = {t.name: t for t in snapshot.topics}
    nodes = {e.id: e.node for t in snapshot.topics for e in t.publishers if e.node is not None}
    out = {"snapshot_tf.json": to_wire(snapshot)}
    for name, topics in (("tf_amr.json", ("/tf", "/tf_static")), ("tf_cell.json", ("/cell/tf", "/cell/tf_static"))):
        clock.now = 100.0
        observer.set_taps({})
        observer.set_taps({t: TapSpec(TF, latched=tf_latched(by_name[t]), every=True) for t in topics})
        clock.now = 102.5
        with mock.patch.object(fake_observer, "time", SimpleNamespace(time=lambda: WALL)):
            taken = observer.take_every()
        tree = FrameTree()
        for topic, every in taken.items():
            for sample in every.samples:
                tree.fold(topic, sample, [e.id for e in by_name[topic].publishers])
        findings = [(f, finding_text(f, tree, WALL, nodes)) for f in tf_findings(tree, WALL)]
        entries = [TfTopic(t, tree_of(t)[0], "counting", tf_latched(by_name[t])) for t in topics]
        out[name] = tf_json(tree, WALL, entries, findings, "waiting")
    return out


def main() -> None:
    TF_DIR.mkdir(exist_ok=True)
    for name, transforms in SAMPLES.items():
        (TF_DIR / name).write_bytes(tf_message(transforms))
    (FIXTURES / "scenario_tf.json").write_text(json.dumps(scenario(), indent=1) + "\n")
    for name, text in page_fixtures().items():
        (TF_DIR / name).write_text(text + "\n")


if __name__ == "__main__":
    main()
