"""Start mock ROS 2 systems shaped like an AMR, a pick cell, a warehouse fleet, a test rig and a sorting line.

Run it as `pixi run -e demo demo`, then point roslurk at the addresses it prints; Ctrl-C stops every process it
started. `pixi run -e demo demo amr cell` starts some of the systems, `--list` prints them without starting one,
`--base-domain N` moves them, and `--faults` adds the faults that `roslurk doctor` reports.

The systems differ in how a DDS peer finds them, so one `roslurk scan` shows each way: `amr`, `cell` and `fleet` send
multicast; `pendant` is bound to `lo`; `hil` keeps discovery on the machine with
`ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`; and the nodes of `sorter` are clients of a Fast DDS Discovery Server that
this script also starts, which the scan names and cannot read.

The nodes are real `rclpy` nodes with the node names, topic names, message types, QoS and rates that Nav2,
ros2_control, MoveIt and a camera pipeline use, grouped into processes the way those stacks ship them. No node
computes anything: a publisher repeats one message at its rate, and a service or an action answers with an empty
result. Each process runs Fast DDS or Cyclone DDS as its table row says, so the graphs of `amr`, `fleet` and `hil`
mix both. Every process of `cell` runs Cyclone DDS: with a Fast DDS process in the cell, `roslurk scan` printed the
cell and the pendant as one row, `dds:42:IFACE,lo`; with Cyclone DDS only it prints two, `dds:42:IFACE` and
`dds:42:lo`.

| System | Domain | What it mimics |
|---|---|---|
| `amr` | base | one mobile robot: lidar, IMU, wheel base, state estimation, the Nav2 servers |
| `cell` | base + 1 | a pick cell: a 6-axis arm on ros2_control, a gripper, MoveIt, a depth camera, a detector, a PLC bridge |
| `fleet` | base + 2 | four mobile robots in namespaces, a fleet adapter, a warehouse bridge, one shared map |
| `pendant` | base + 1, on `lo` | a teach pendant bound to the loopback interface, which the cell therefore cannot hear |
| `hil` | base + 3 | a hardware-in-the-loop test rig: a plant simulator, the controller under test, a test runner |
| `sorter` | base + 4 | a sorting line: a conveyor, a barcode reader, a diverter, behind a Discovery Server |
"""

import argparse
import array
import os
import shutil
import signal
import subprocess
import sys
import time
from dataclasses import dataclass, replace

FAST = "rmw_fastrtps_cpp"
CYCLONE = "rmw_cyclonedds_cpp"
# `lo` has no MULTICAST flag, so a Cyclone process bound to it sends no multicast: only a peer that pings the
# participant ports of `localhost` finds it. roslurk lists such a system in a row of its own, `dds:N:lo`.
LO_XML = (
    '<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces>'
    "<AllowMulticast>spdp</AllowMulticast></General></Domain></CycloneDDS>"
)
BASE_DOMAIN = 41
SERVER_PORT = 11845  # UDP; not 11811, the default of Fast DDS, where a Discovery Server in real use may listen
RESERVED = {0: "the default domain, where a live system may run", 77: "kept free of test systems by CONSTRAINTS.md",
            **{domain: "a domain of the slow tests" for domain in (71, 72, 73)}}
# The variables of the calling shell that would move a child to another domain, interface or discovery mode.
SHELL = ("ROS_DOMAIN_ID", "ROS_LOCALHOST_ONLY", "ROS_AUTOMATIC_DISCOVERY_RANGE", "ROS_STATIC_PEERS",
         "ROS_DISCOVERY_SERVER", "CYCLONEDDS_URI", "FASTRTPS_DEFAULT_PROFILES_FILE", "FASTDDS_DEFAULT_PROFILES_FILE")
ARM_JOINTS = ("shoulder_pan", "shoulder_lift", "elbow", "wrist_1", "wrist_2", "wrist_3")


@dataclass(frozen=True)
class Node:
    """One node: its name and namespace, and what it publishes, reads, serves and calls.

    A type is written `package/Name`; the list it stands in says whether it is a message, a service or an action.
    `pubs` holds (topic, type, Hz) or (topic, type, Hz, QoS); `subs` holds (topic, type) or (topic, type, QoS);
    `srvs` and `clients` hold (service, type); `servers` and `goals` hold (action, type) of an action server and
    of an action client. A name with no leading slash is in the node's namespace. The QoS names are those of `qos`.
    """

    name: str
    ns: str = ""
    pubs: tuple = ()
    subs: tuple = ()
    srvs: tuple = ()
    clients: tuple = ()
    servers: tuple = ()
    goals: tuple = ()

    @property
    def full_name(self) -> str:
        return f"{self.ns}/{self.name}"


@dataclass(frozen=True)
class Process:
    """One operating-system process: the program it stands for, its RMW, and the nodes that share its participant."""

    name: str
    rmw: str
    nodes: tuple[Node, ...]


@dataclass(frozen=True)
class System:
    """The processes of one robot system, the domain it takes after the base domain, and how a peer finds it.

    At most one of the three flags is set. `lo` binds Cyclone DDS to the loopback interface. `local_range` starts
    every process with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. `server` makes every process a client of the
    Discovery Server on `SERVER_PORT`. With none, the system sends multicast.
    """

    name: str
    offset: int
    about: str
    processes: tuple[Process, ...]
    lo: bool = False
    local_range: bool = False
    server: bool = False

    def address(self, base: int) -> str:
        """Give the address `roslurk scan` prints for the system; for `server`, the domain that it reports unread."""
        return f"dds:{base + self.offset}{':lo' if self.lo or self.local_range else ''}"


def proc(name: str, rmw: str, *nodes: Node) -> Process:
    return Process(name, rmw, nodes)


def managed(node: Node) -> Node:
    """Add what a lifecycle node has: its state services and its transition topic."""
    name = node.name
    return replace(
        node,
        pubs=(*node.pubs, (f"{name}/transition_event", "lifecycle_msgs/TransitionEvent", 0)),
        srvs=(*node.srvs, (f"{name}/get_state", "lifecycle_msgs/GetState"),
              (f"{name}/change_state", "lifecycle_msgs/ChangeState")),
    )


def base_processes(ns: str) -> list[Process]:
    """Give the drivers and the state estimation of one mobile base in the namespace `ns`."""
    return [
        proc("sick_scan_xd", CYCLONE,
             Node("sick_scan", ns, pubs=(("scan", "sensor_msgs/LaserScan", 15, "sensor"),
                                         ("/diagnostics", "diagnostic_msgs/DiagnosticArray", 1)))),
        proc("ros2_control_node", FAST,
             Node("controller_manager", ns, pubs=(("dynamic_joint_states", "control_msgs/DynamicJointState", 50),)),
             Node("joint_state_broadcaster", ns, pubs=(("joint_states", "sensor_msgs/JointState", 50),)),
             Node("diff_drive_controller", ns, subs=(("cmd_vel", "geometry_msgs/Twist"),),
                  pubs=(("odom", "nav_msgs/Odometry", 50), ("tf", "tf2_msgs/TFMessage", 50)))),
        proc("robot_state_publisher", FAST,
             Node("robot_state_publisher", ns, subs=(("joint_states", "sensor_msgs/JointState"),),
                  pubs=(("tf", "tf2_msgs/TFMessage", 50), ("tf_static", "tf2_msgs/TFMessage", 0, "latched"),
                        ("robot_description", "std_msgs/String", 0, "latched")))),
        proc("base_io", CYCLONE,
             Node("imu_driver", ns, pubs=(("imu/data", "sensor_msgs/Imu", 100, "sensor"),)),
             Node("bms_driver", ns, pubs=(("battery_state", "sensor_msgs/BatteryState", 1),)),
             Node("safety_controller", ns, pubs=(("emergency_stop", "std_msgs/Bool", 0, "latched"),),
                  srvs=(("reset_safety", "std_srvs/Trigger"),))),
        proc("ekf_node", FAST,
             Node("ekf_filter_node", ns,
                  subs=(("odom", "nav_msgs/Odometry"), ("imu/data", "sensor_msgs/Imu", "sensor")),
                  pubs=(("odometry/filtered", "nav_msgs/Odometry", 30), ("tf", "tf2_msgs/TFMessage", 30)))),
    ]


def nav2_container(ns: str, costmaps: bool) -> Process:
    """Give the Nav2 servers of one robot in one composed process, as `component_container_isolated` runs them."""
    servers = ("planner_server", "controller_server", "behavior_server", "bt_navigator", "amcl")
    nodes = [
        managed(Node("amcl", ns,
                     subs=(("scan", "sensor_msgs/LaserScan", "sensor"), ("/map", "nav_msgs/OccupancyGrid", "latched"),
                           ("initialpose", "geometry_msgs/PoseWithCovarianceStamped")),
                     pubs=(("amcl_pose", "geometry_msgs/PoseWithCovarianceStamped", 2, "latched"),
                           ("particle_cloud", "nav2_msgs/ParticleCloud", 2, "sensor"),
                           ("tf", "tf2_msgs/TFMessage", 20)))),
        managed(Node("planner_server", ns, pubs=(("plan", "nav_msgs/Path", 1),),
                     servers=(("compute_path_to_pose", "nav2_msgs/ComputePathToPose"),))),
        managed(Node("controller_server", ns, subs=(("odometry/filtered", "nav_msgs/Odometry"),),
                     pubs=(("cmd_vel_nav", "geometry_msgs/Twist", 20),),
                     servers=(("follow_path", "nav2_msgs/FollowPath"),))),
        managed(Node("behavior_server", ns, pubs=(("cmd_vel_nav", "geometry_msgs/Twist", 0),),
                     servers=(("spin", "nav2_msgs/Spin"), ("backup", "nav2_msgs/BackUp"), ("wait", "nav2_msgs/Wait")))),
        managed(Node("bt_navigator", ns,
                     subs=(("goal_pose", "geometry_msgs/PoseStamped"), ("odometry/filtered", "nav_msgs/Odometry")),
                     servers=(("navigate_to_pose", "nav2_msgs/NavigateToPose"),),
                     goals=(("compute_path_to_pose", "nav2_msgs/ComputePathToPose"),
                            ("follow_path", "nav2_msgs/FollowPath"), ("spin", "nav2_msgs/Spin"),
                            ("backup", "nav2_msgs/BackUp"), ("wait", "nav2_msgs/Wait")))),
        managed(Node("velocity_smoother", ns, subs=(("cmd_vel_nav", "geometry_msgs/Twist"),),
                     pubs=(("cmd_vel", "geometry_msgs/Twist", 20),))),
        Node("lifecycle_manager_navigation", ns,
             pubs=(("/diagnostics", "diagnostic_msgs/DiagnosticArray", 1),),
             srvs=(("lifecycle_manager_navigation/manage_nodes", "nav2_msgs/ManageLifecycleNodes"),),
             clients=tuple((f"{name}/{verb}", f"lifecycle_msgs/{kind}") for name in servers
                           for verb, kind in (("get_state", "GetState"), ("change_state", "ChangeState")))),
    ]
    if costmaps:
        for side, hz, extra in (("local", 2, ()), ("global", 1, (("/map", "nav_msgs/OccupancyGrid", "latched"),))):
            nodes.append(managed(Node(
                f"{side}_costmap", f"{ns}/{side}_costmap",
                subs=((f"{ns}/scan", "sensor_msgs/LaserScan", "sensor"), *extra),
                pubs=(("costmap", "nav_msgs/OccupancyGrid", hz, "latched"),
                      ("published_footprint", "geometry_msgs/PolygonStamped", hz)),
                srvs=((f"clear_entirely_{side}_costmap", "nav2_msgs/ClearEntireCostmap"),))))
    return Process("component_container_isolated", FAST, tuple(nodes))


MAP_SERVER = proc("map_server", FAST, managed(Node(
    "map_server", pubs=(("/map", "nav_msgs/OccupancyGrid", 0, "latched"),),
    srvs=(("map_server/load_map", "nav2_msgs/LoadMap"),))))


def amr(faults: bool) -> System:
    processes = [*base_processes(""), MAP_SERVER, nav2_container("", costmaps=True)]
    if faults:
        # A reliable reader of a best-effort writer never gets a message: the QoS mismatch that `doctor` reports.
        processes.append(proc("scan_logger", FAST, Node("scan_logger", subs=(("scan", "sensor_msgs/LaserScan"),))))
        # A relative name in the wrong namespace: it waits on /hmi/battery_state, and /battery_state has no reader.
        processes.append(proc("battery_monitor", CYCLONE,
                              Node("battery_monitor", "/hmi", subs=(("battery_state", "sensor_msgs/BatteryState"),))))
    return System("amr", 0, "one mobile robot with Nav2", tuple(processes))


def cell(faults: bool) -> System:
    controllers = "joint_trajectory_controller"
    processes = [
        proc("ros2_control_node", CYCLONE,
             Node("controller_manager", pubs=(("dynamic_joint_states", "control_msgs/DynamicJointState", 100),)),
             Node("joint_state_broadcaster", pubs=(("joint_states", "sensor_msgs/JointState", 100),)),
             Node(controllers,
                  subs=((f"{controllers}/joint_trajectory", "trajectory_msgs/JointTrajectory"),),
                  pubs=((f"{controllers}/controller_state", "control_msgs/JointTrajectoryControllerState", 20),),
                  servers=((f"{controllers}/follow_joint_trajectory", "control_msgs/FollowJointTrajectory"),)),
             Node("gripper_controller", servers=(("gripper_controller/gripper_cmd", "control_msgs/GripperCommand"),)),
             Node("force_torque_sensor_broadcaster",
                  pubs=(("force_torque_sensor_broadcaster/wrench", "geometry_msgs/WrenchStamped", 100),))),
        proc("robot_state_publisher", CYCLONE,
             Node("robot_state_publisher", subs=(("joint_states", "sensor_msgs/JointState"),),
                  pubs=(("tf", "tf2_msgs/TFMessage", 100), ("tf_static", "tf2_msgs/TFMessage", 0, "latched"),
                        ("robot_description", "std_msgs/String", 0, "latched")))),
        proc("move_group", CYCLONE,
             Node("move_group",
                  subs=(("joint_states", "sensor_msgs/JointState"), ("planning_scene", "moveit_msgs/PlanningScene"),
                        ("collision_object", "moveit_msgs/CollisionObject"),
                        ("camera/depth/color/points", "sensor_msgs/PointCloud2", "sensor"),
                        ("robot_description", "std_msgs/String", "latched")),
                  pubs=(("monitored_planning_scene", "moveit_msgs/PlanningScene", 2),
                        ("display_planned_path", "moveit_msgs/DisplayTrajectory", 0)),
                  srvs=(("compute_ik", "moveit_msgs/GetPositionIK"), ("plan_kinematic_path", "moveit_msgs/GetMotionPlan"),
                        ("compute_cartesian_path", "moveit_msgs/GetCartesianPath"),
                        ("get_planning_scene", "moveit_msgs/GetPlanningScene"),
                        ("apply_planning_scene", "moveit_msgs/ApplyPlanningScene")),
                  servers=(("move_action", "moveit_msgs/MoveGroup"),
                           ("execute_trajectory", "moveit_msgs/ExecuteTrajectory")),
                  goals=((f"{controllers}/follow_joint_trajectory", "control_msgs/FollowJointTrajectory"),
                         ("gripper_controller/gripper_cmd", "control_msgs/GripperCommand")))),
        proc("realsense2_camera_node", CYCLONE,
             Node("camera", "/camera",
                  pubs=(("color/image_raw", "sensor_msgs/Image", 30, "sensor"),
                        ("color/camera_info", "sensor_msgs/CameraInfo", 30, "sensor"),
                        ("depth/image_rect_raw", "sensor_msgs/Image", 30, "sensor"),
                        ("depth/color/points", "sensor_msgs/PointCloud2", 15, "sensor"),
                        ("/tf_static", "tf2_msgs/TFMessage", 0, "latched")))),
        proc("object_detector", CYCLONE,
             Node("object_detector",
                  subs=(("camera/color/image_raw", "sensor_msgs/Image", "sensor"),
                        ("camera/color/camera_info", "sensor_msgs/CameraInfo", "sensor"),
                        ("camera/depth/image_rect_raw", "sensor_msgs/Image", "sensor")),
                  pubs=(("detections", "vision_msgs/Detection3DArray", 10),
                        ("detections/image", "sensor_msgs/Image", 10, "sensor")))),
        proc("pick_place_task", CYCLONE,
             Node("pick_place_task", subs=(("detections", "vision_msgs/Detection3DArray"),),
                  pubs=(("cell/state", "std_msgs/String", 1), ("/diagnostics", "diagnostic_msgs/DiagnosticArray", 1)),
                  srvs=(("start_cycle", "std_srvs/Trigger"),),
                  clients=(("compute_ik", "moveit_msgs/GetPositionIK"),
                           ("apply_planning_scene", "moveit_msgs/ApplyPlanningScene")),
                  goals=(("move_action", "moveit_msgs/MoveGroup"), ("execute_trajectory", "moveit_msgs/ExecuteTrajectory"),
                         ("gripper_controller/gripper_cmd", "control_msgs/GripperCommand")))),
        proc("plc_bridge", CYCLONE,
             Node("plc_bridge", subs=(("cell/state", "std_msgs/String"),),
                  pubs=(("cell/safety/estop", "std_msgs/Bool", 0, "latched"),
                        ("cell/conveyor/part_present", "std_msgs/Bool", 10)),
                  clients=(("start_cycle", "std_srvs/Trigger"),))),
    ]
    if faults:
        # A second process with the same node name: its parameters and services clash with the first one's.
        processes.append(proc("object_detector", CYCLONE, Node(
            "object_detector", subs=(("camera/color/image_raw", "sensor_msgs/Image", "sensor"),),
            pubs=(("detections", "vision_msgs/Detection3DArray", 10),))))
    return System("cell", 1, "a pick cell: arm, gripper, MoveIt, camera, detector, PLC bridge", tuple(processes))


def fleet(faults: bool) -> System:
    robots = [f"/amr_{number:02d}" for number in range(1, 5)]
    processes = [MAP_SERVER]
    for ns in robots:
        processes += [
            proc("amr_base", CYCLONE,
                 Node("base_driver", ns, subs=(("cmd_vel", "geometry_msgs/Twist"),),
                      pubs=(("odometry/filtered", "nav_msgs/Odometry", 30), ("tf", "tf2_msgs/TFMessage", 30),
                            ("battery_state", "sensor_msgs/BatteryState", 1))),
                 Node("sick_scan", ns, pubs=(("scan", "sensor_msgs/LaserScan", 15, "sensor"),)),
                 Node("docking_server", ns, servers=(("dock_robot", "nav2_msgs/DockRobot"),))),
            nav2_container(ns, costmaps=False),
        ]
    processes += [
        proc("fleet_adapter", FAST, Node(
            "fleet_adapter",
            subs=(("/fleet/task_requests", "std_msgs/String"),
                  *((f"{ns}/amcl_pose", "geometry_msgs/PoseWithCovarianceStamped", "latched") for ns in robots),
                  *((f"{ns}/battery_state", "sensor_msgs/BatteryState") for ns in robots)),
            pubs=(("/fleet/robot_states", "std_msgs/String", 2), ("/fleet/task_status", "std_msgs/String", 1)),
            srvs=(("/fleet/pause", "std_srvs/SetBool"),),
            goals=(*((f"{ns}/navigate_to_pose", "nav2_msgs/NavigateToPose") for ns in robots),
                   *((f"{ns}/dock_robot", "nav2_msgs/DockRobot") for ns in robots)))),
        proc("wms_bridge", CYCLONE, Node(
            "wms_bridge",
            subs=(("/fleet/task_status", "std_msgs/String"), ("/fleet/robot_states", "std_msgs/String")),
            pubs=(("/fleet/task_requests", "std_msgs/String", 0.2),), clients=(("/fleet/pause", "std_srvs/SetBool"),))),
    ]
    if faults:
        # Two types on one topic, and a reader of a topic that nothing writes.
        processes.append(proc("pose_relay", CYCLONE, Node(
            "pose_relay", "/amr_03", pubs=(("odometry/filtered", "geometry_msgs/PoseStamped", 5),),
            subs=(("dock_pose", "geometry_msgs/PoseStamped"),))))
    return System("fleet", 2, "four mobile robots, a fleet adapter and a warehouse bridge", tuple(processes))


def pendant(faults: bool) -> System:
    processes = (proc("teach_pendant", CYCLONE,
                      Node("teach_pendant", pubs=(("jog/twist", "geometry_msgs/TwistStamped", 50),
                                                  ("jog/enable", "std_msgs/Bool", 0, "latched")),
                           subs=(("joint_states", "sensor_msgs/JointState"), ("cell/state", "std_msgs/String")),
                           clients=(("start_cycle", "std_srvs/Trigger"),)),
                      Node("pendant_hmi", subs=(("/diagnostics", "diagnostic_msgs/DiagnosticArray"),))),)
    return System("pendant", 1, "a teach pendant bound to lo; the cell on the same domain cannot hear it", processes,
                  lo=True)


def hil(faults: bool) -> System:
    processes = (
        proc("plant_simulator", CYCLONE,
             Node("plant_simulator", subs=(("joint_commands", "std_msgs/Float64MultiArray"),
                                           ("plant/disturbance", "geometry_msgs/WrenchStamped")),
                  pubs=(("joint_states", "sensor_msgs/JointState", 100), ("imu/data", "sensor_msgs/Imu", 100, "sensor")))),
        proc("controller_under_test", FAST,
             Node("joint_controller",
                  subs=(("joint_states", "sensor_msgs/JointState"), ("imu/data", "sensor_msgs/Imu", "sensor"),
                        ("reference_trajectory", "trajectory_msgs/JointTrajectory")),
                  pubs=(("joint_commands", "std_msgs/Float64MultiArray", 100),
                        ("controller_state", "control_msgs/JointTrajectoryControllerState", 20)))),
        proc("test_runner", FAST,
             Node("test_runner", subs=(("controller_state", "control_msgs/JointTrajectoryControllerState"),),
                  pubs=(("reference_trajectory", "trajectory_msgs/JointTrajectory", 1),
                        ("test/verdict", "std_msgs/String", 0, "latched")),
                  clients=(("inject_fault", "std_srvs/Trigger"),))),
        proc("fault_injector", CYCLONE,
             Node("fault_injector", pubs=(("plant/disturbance", "geometry_msgs/WrenchStamped", 10),),
                  srvs=(("inject_fault", "std_srvs/Trigger"),))),
        proc("rig_logger", CYCLONE,
             Node("rig_logger", subs=(("joint_states", "sensor_msgs/JointState"),
                                      ("joint_commands", "std_msgs/Float64MultiArray"),
                                      ("test/verdict", "std_msgs/String", "latched")))),
    )
    return System("hil", 3, "a hardware-in-the-loop test rig with discovery kept on the machine", processes,
                  local_range=True)


def sorter(faults: bool) -> System:
    processes = (
        proc("conveyor_driver", FAST,
             Node("conveyor_driver", subs=(("conveyor/cmd_speed", "std_msgs/Float32"),),
                  pubs=(("conveyor/speed", "std_msgs/Float32", 20), ("conveyor/part_present", "std_msgs/Bool", 10)))),
        proc("barcode_reader", FAST, Node("barcode_reader", pubs=(("barcode", "std_msgs/String", 2),))),
        proc("sort_controller", FAST,
             Node("sort_controller",
                  subs=(("barcode", "std_msgs/String"), ("conveyor/part_present", "std_msgs/Bool"),
                        ("diverter/state", "std_msgs/UInt8")),
                  pubs=(("conveyor/cmd_speed", "std_msgs/Float32", 10), ("diverter/cmd", "std_msgs/UInt8", 2)),
                  clients=(("diverter/home", "std_srvs/Trigger"),))),
        proc("diverter_driver", FAST,
             Node("diverter_driver", subs=(("diverter/cmd", "std_msgs/UInt8"),),
                  pubs=(("diverter/state", "std_msgs/UInt8", 5),), srvs=(("diverter/home", "std_srvs/Trigger"),))),
    )
    return System("sorter", 4, "a sorting line behind a Fast DDS Discovery Server; roslurk names it, unread",
                  processes, server=True)


def systems(faults: bool = False) -> dict[str, System]:
    made = (amr(faults), cell(faults), fleet(faults), pendant(faults), hil(faults), sorter(faults))
    return {system.name: system for system in made}


def typed(name: str, kind: str) -> str:
    package, short = name.split("/")
    return f"{package}/{kind}/{short}"


def filled(message, type_name: str):
    """Give the message a payload of the size a real one has, scaled down for images and clouds."""
    if type_name == "sensor_msgs/Image":
        message.width, message.height, message.encoding, message.step = 160, 120, "rgb8", 480
        message.data = array.array("B", bytes(160 * 120 * 3))
    elif type_name == "sensor_msgs/PointCloud2":
        message.width, message.height, message.point_step, message.row_step = 4000, 1, 16, 64000
        message.data = array.array("B", bytes(64000))
    elif type_name == "sensor_msgs/LaserScan":
        message.ranges = array.array("f", [2.0] * 720)
    elif type_name == "nav_msgs/OccupancyGrid":
        message.info.width, message.info.height, message.info.resolution = 200, 200, 0.05
        message.data = array.array("b", bytes(200 * 200))
    elif type_name == "sensor_msgs/JointState":
        message.name = list(ARM_JOINTS)
        message.position = array.array("d", [0.0] * len(ARM_JOINTS))
    return message


def run_process(process: Process, rate_scale: float) -> None:
    """Create the process's nodes in this interpreter and spin them until a signal stops it."""
    import rclpy
    from rclpy.action import ActionClient, ActionServer
    from rclpy.executors import ExternalShutdownException, SingleThreadedExecutor
    from rclpy.qos import DurabilityPolicy, QoSProfile, ReliabilityPolicy
    from rosidl_runtime_py.utilities import get_action, get_message, get_service

    qos = {
        "default": QoSProfile(depth=10),
        "sensor": QoSProfile(depth=5, reliability=ReliabilityPolicy.BEST_EFFORT),
        "latched": QoSProfile(depth=1, durability=DurabilityPolicy.TRANSIENT_LOCAL),
    }

    def finish(action_type):
        def execute(goal):
            goal.succeed()
            return action_type.Result()
        return execute

    def repeat(node, publisher, message):
        def tick():
            header = getattr(message, "header", None)
            if header is not None:
                header.stamp = node.get_clock().now().to_msg()
            publisher.publish(message)
        return tick

    rclpy.init()
    executor = SingleThreadedExecutor()
    keep = []  # rclpy frees an action server or client that nothing refers to
    for spec in process.nodes:
        node = rclpy.create_node(spec.name, namespace=spec.ns or "/")
        executor.add_node(node)
        for topic, type_name, hz, *profile in spec.pubs:
            message_type = get_message(typed(type_name, "msg"))
            publisher = node.create_publisher(message_type, topic, qos[profile[0] if profile else "default"])
            tick = repeat(node, publisher, filled(message_type(), type_name))
            tick()
            if hz * rate_scale > 0:
                node.create_timer(1.0 / (hz * rate_scale), tick)
        for topic, type_name, *profile in spec.subs:
            node.create_subscription(get_message(typed(type_name, "msg")), topic, lambda message: None,
                                     qos[profile[0] if profile else "default"])
        for name, type_name in spec.srvs:
            node.create_service(get_service(typed(type_name, "srv")), name, lambda request, response: response)
        for name, type_name in spec.clients:
            node.create_client(get_service(typed(type_name, "srv")), name)
        for name, type_name in spec.servers:
            action_type = get_action(typed(type_name, "action"))
            keep.append(ActionServer(node, action_type, name, finish(action_type)))
        for name, type_name in spec.goals:
            keep.append(ActionClient(node, get_action(typed(type_name, "action")), name))
    try:
        executor.spin()
    except (KeyboardInterrupt, ExternalShutdownException):
        pass


def child_env(system: System, process: Process, domain: int) -> dict[str, str]:
    env = {name: value for name, value in os.environ.items() if name not in SHELL}
    env |= {"ROS_DOMAIN_ID": str(domain), "RMW_IMPLEMENTATION": CYCLONE if system.lo else process.rmw}
    if system.lo:
        env["CYCLONEDDS_URI"] = LO_XML
    if system.local_range:
        env["ROS_AUTOMATIC_DISCOVERY_RANGE"] = "LOCALHOST"
    if system.server:
        env["ROS_DISCOVERY_SERVER"] = f"127.0.0.1:{SERVER_PORT}"
    return env


def discovery_server() -> subprocess.Popen:
    """Start a Fast DDS Discovery Server with id 0 on `127.0.0.1:SERVER_PORT`, as `fastdds discovery` does."""
    # The binary itself, not the `fastdds` wrapper script, so that the stop signal reaches the server process.
    program = shutil.which("fast-discovery-server", path=os.path.join(sys.prefix, "bin"))
    if program is None:
        sys.exit(f"demo_systems: no fast-discovery-server in {sys.prefix}/bin; run it as `pixi run -e demo demo`")
    env = {name: value for name, value in os.environ.items() if name not in SHELL}
    return subprocess.Popen([program, "-i", "0", "-l", "127.0.0.1", "-p", str(SERVER_PORT)], env=env,
                            stdout=subprocess.DEVNULL)


def table(chosen: list[System], base: int) -> str:
    lines = [f"{'system':8} {'address':11} {'processes':>9} {'nodes':>5}  what it mimics"]
    for system in chosen:
        nodes = sum(len(process.nodes) for process in system.processes)
        lines.append(f"{system.name:8} {system.address(base):11} {len(system.processes):9} {nodes:5}  {system.about}")
    return "\n".join(lines)


def start(chosen: list[System], base: int, faults: bool, rate_scale: float) -> int:
    """Start one child per process, wait until a signal or a child that fails, then stop every child.

    A child fails when it exits by itself with an error. A child that a signal ended, as with `kill -9`, stops
    nothing.
    """
    children: list[tuple[str, subprocess.Popen]] = []
    stop = []
    for number in (signal.SIGINT, signal.SIGTERM):
        signal.signal(number, lambda *_: stop.append(True))
    if any(system.server for system in chosen):
        children.append(("discovery server", discovery_server()))
    for system in chosen:
        for index, process in enumerate(system.processes):
            command = [sys.executable, __file__, "--child", f"{system.name}:{index}", "--rate-scale", str(rate_scale),
                       *(["--faults"] if faults else []), process.name]
            env = child_env(system, process, base + system.offset)
            children.append((f"{system.name}/{process.name}", subprocess.Popen(command, env=env)))
    print(table(chosen, base))
    print(f"\n{len(children)} processes started. Try `roslurk scan`, or `roslurk serve` and pick an address. "
          "Ctrl-C stops them.", flush=True)
    failed = None
    signalled: set[int] = set()  # the PIDs of the children that a signal from outside ended
    while not stop and failed is None:
        time.sleep(0.5)
        for name, child in children:
            code = child.poll()
            # `kill -9` on one process is how one tries roslurk on a node that died, so the other processes go on.
            if code is not None and code < 0 and code != -signal.SIGINT and child.pid not in signalled:
                signalled.add(child.pid)
                print(f"demo_systems: signal {-code} ended the process {name}; the others go on", file=sys.stderr,
                      flush=True)
        failed = next((name for name, child in children if (child.poll() or 0) > 0), None)
    for _, child in children:
        if child.poll() is None:
            child.send_signal(signal.SIGINT)
    deadline = time.monotonic() + 5
    for _, child in children:
        try:
            child.wait(max(0.0, deadline - time.monotonic()))
        except subprocess.TimeoutExpired:
            child.kill()
    if failed:
        print(f"demo_systems: the process {failed} ended by itself; its error is above", file=sys.stderr)
    return 1 if failed else 0


def main(argv: list[str] | None = None) -> int:
    known = systems()
    parser = argparse.ArgumentParser(description="Start mock ROS 2 systems to try roslurk on.")
    parser.add_argument("names", nargs="*", metavar="SYSTEM", help=f"which systems; all by default: {', '.join(known)}")
    parser.add_argument("--base-domain", type=int, default=BASE_DOMAIN, help=f"the first DDS domain ({BASE_DOMAIN})")
    parser.add_argument("--faults", action="store_true", help="add the faults that `roslurk doctor` reports")
    parser.add_argument("--rate-scale", type=float, default=1.0, help="multiply every publishing rate; 0 sends once")
    parser.add_argument("--list", action="store_true", help="print the systems and their nodes, and start nothing")
    parser.add_argument("--child", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    known = systems(args.faults)
    if args.child:
        name, index = args.child.split(":")
        run_process(known[name].processes[int(index)], args.rate_scale)
        return 0
    unknown = [name for name in args.names if name not in known]
    if unknown:
        parser.error(f"no system named {unknown[0]}; the systems are {', '.join(known)}")
    chosen = [known[name] for name in (args.names or known)]
    for system in chosen:
        domain = args.base_domain + system.offset
        if domain in RESERVED or not 0 <= domain <= 232:
            parser.error(f"{system.name} would run on domain {domain}: {RESERVED.get(domain, 'not a DDS domain')}")
    if args.list:
        print(table(chosen, args.base_domain))
        for system in chosen:
            for process in system.processes:
                print(f"\n{system.name}: {process.name} ({process.rmw})")
                print("\n".join(f"  {node.full_name}" for node in process.nodes))
        return 0
    return start(chosen, args.base_domain, args.faults, args.rate_scale)


if __name__ == "__main__":
    sys.exit(main())
