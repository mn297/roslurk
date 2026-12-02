"""Write the mock robots that `roslurk --on demo` and `--on demo-amr` play, as scenario files with message samples.

`python -m tools.demo_scenario` writes `src/roslurk/demo/turtlesim.json`, `amr.json` and turtlesim's samples.
`pixi run -e demo python -m tools.demo_scenario --samples` also writes the AMR's samples, which needs `rclpy`.

`demo` is the turtlesim tutorial: `/turtlesim` and `/teleop_turtle` as the real Jazzy nodes name their topics,
services and action, with the turtle driven in a circle. `demo-amr` is the `amr` system of `demo_systems` with its two
wiring faults: the same nodes, topics, types, QoS and rates as the mock network. It plays on a loop: the lidar driver's
process ends at 40 s, stays announced, and a new one starts at 60 s.

Left out, since a scenario cannot hold them or a tap would never read them: service clients, the parameter services,
`/rosout`, `/parameter_events`, and the AMR's lifecycle topics `*/transition_event`, which send one message at start
and would each read `silent` in the page's doctor.
"""

import argparse
import json
import math
import struct
import sys
from pathlib import Path

from roslurk.definitions import builtin_types
from tools.demo_systems import FAST, Node, Process, System, amr, filled, proc, typed

OUT = Path(__file__).resolve().parent.parent / "src" / "roslurk" / "demo"
HOST = "demo-host"
FIRST_PID = 1001
QOS = {  # the profiles of `demo_systems.run_process`
    "default": {"reliability": "reliable", "durability": "volatile"},
    "sensor": {"reliability": "best_effort", "durability": "volatile"},
    "latched": {"reliability": "reliable", "durability": "transient_local"},
}
LEFT_OUT = "/transition_event"

LOOP_SECONDS = 90  # the AMR's story
LIDAR = "sick_scan_xd"  # the process whose end and restart the loop plays
ENDS_AT, BACK_AT = 40, 60  # s into each loop: the lidar driver's process ends, then a new one starts

# The turtlesim tutorial as `ros2 node info` lists it on Jazzy (turtlesim 1.8.4). The pose and the colour go out at
# 62.5 Hz, turtlesim's frame rate. `turtle_teleop_key` sends only on a key press; here it drives at 1 Hz, as the
# tutorial's `ros2 topic pub --rate 1` does.
TURTLESIM = System("turtlesim", 0, "the turtlesim tutorial, one turtle driven in a circle", (
    proc("turtlesim_node", FAST, Node(
        "turtlesim", subs=(("turtle1/cmd_vel", "geometry_msgs/Twist"),),
        pubs=(("turtle1/pose", "turtlesim/Pose", 62.5), ("turtle1/color_sensor", "turtlesim/Color", 62.5)),
        srvs=(("clear", "std_srvs/Empty"), ("reset", "std_srvs/Empty"), ("spawn", "turtlesim/Spawn"),
              ("kill", "turtlesim/Kill"), ("turtle1/set_pen", "turtlesim/SetPen"),
              ("turtle1/teleport_absolute", "turtlesim/TeleportAbsolute"),
              ("turtle1/teleport_relative", "turtlesim/TeleportRelative")),
        servers=(("turtle1/rotate_absolute", "turtlesim/RotateAbsolute"),))),
    proc("turtle_teleop_key", FAST, Node(
        "teleop_turtle", pubs=(("turtle1/cmd_vel", "geometry_msgs/Twist", 1),),
        goals=(("turtle1/rotate_absolute", "turtlesim/RotateAbsolute"),))),
))
SPEED, TURN = 2.0, 1.8  # m/s and rad/s: the tutorial's circle
START = 5.544445  # m, where turtlesim puts `turtle1`, on both axes
BACKGROUND = (69, 86, 255)  # turtlesim's default background colour, what the sensor under the turtle reads


def _name(ns: str, name: str) -> str:
    return name if name.startswith("/") else f"{ns}/{name}"


def _end(type_name: str, profile: list) -> dict:
    return {"type": type_name, **QOS[profile[0] if profile else "default"]}


def rates(system: System) -> dict[str, tuple[str, float]]:
    """Map each topic the system sends at a rate to its message type and the sum of its writers' rates in Hz."""
    found: dict[str, tuple[str, float]] = {}
    for process in system.processes:
        for node in process.nodes:
            for topic, type_name, hz, *_ in node.pubs:
                name = _name(node.ns, topic)
                if hz > 0 and not name.endswith(LEFT_OUT):
                    found[name] = (type_name, found.get(name, (type_name, 0.0))[1] + hz)
    return found


def _nodes(process: Process, pid: int) -> list[dict]:
    nodes = []
    for node in process.nodes:
        pubs = {_name(node.ns, t): _end(typed(ty, "msg"), q) for t, ty, _, *q in node.pubs
                if not _name(node.ns, t).endswith(LEFT_OUT)}
        # An action server writes its feedback topic and an action client reads it, as `ros2 action` shows them.
        pubs |= {f"{_name(node.ns, a)}/_action/feedback": _end(typed(ty, "action") + "_FeedbackMessage", [])
                 for a, ty in node.servers}
        subs = {_name(node.ns, t): _end(typed(ty, "msg"), q) for t, ty, *q in node.subs}
        subs |= {f"{_name(node.ns, a)}/_action/feedback": _end(typed(ty, "action") + "_FeedbackMessage", [])
                 for a, ty in node.goals}
        services = {_name(node.ns, s): typed(ty, "srv") for s, ty in node.srvs}
        nodes.append({"name": node.full_name, "pid": pid, "process": process.name, "pubs": pubs, "subs": subs,
                      **({"services": services} if services else {})})
    return nodes


def _frame(system: System, pids: list[int], at: float) -> dict:
    return {"at": at, "nodes": [node for process, pid in zip(system.processes, pids) for node in _nodes(process, pid)]}


def _sample_file(system: System, topic: str) -> str:
    return f"samples/{system.name}_" + topic.strip("/").replace("/", "_") + ".cdr"


def _jazzy_hash(ros_type: str) -> str | None:
    return next((entry["in"]["jazzy"] for entry in builtin_types().get(ros_type, ()) if "jazzy" in entry["in"]), None)


def _taps(system: System, split: dict[str, int]) -> dict:
    # `split` names the topics whose one file holds many samples, each of that many bytes.
    return {topic: {"hz": hz, "files": [_sample_file(system, topic)],
                    **({"split": split[topic]} if topic in split else {}),
                    "type_hash": _jazzy_hash(typed(type_name, "msg"))}
            for topic, (type_name, hz) in sorted(rates(system).items())}


def amr_scenario() -> dict:
    """Build `demo-amr` from `amr(faults=True)`: two frames, the lidar driver's end, and one tap per rate."""
    system = amr(faults=True)
    pids = [FIRST_PID + index for index in range(len(system.processes))]
    lidar = next(index for index, process in enumerate(system.processes) if process.name == LIDAR)
    back = [*pids[:lidar], FIRST_PID + len(pids), *pids[lidar + 1:]]  # the restarted driver gets the next PID
    return {"host": HOST, "loop_seconds": LOOP_SECONDS,
            "frames": [_frame(system, pids, 0), _frame(system, back, BACK_AT)],
            "ended": {str(pids[lidar]): ENDS_AT}, "taps": _taps(system, {})}


def cdr(fields: str, *values: float) -> bytes:
    """Serialize a message of plain fields of one kind as `rclpy` does: little-endian CDR, padded to 4 bytes."""
    body = struct.pack("<" + fields, *values)
    return b"\x00\x01\x00\x00" + body + bytes(-len(body) % 4)


def turtle_samples() -> dict[str, bytes]:
    """Give each turtlesim sample file's bytes: a lap of the circle as poses at 62.5 Hz, else one message."""
    hz = rates(TURTLESIM)["/turtle1/pose"][1]
    radius = SPEED / TURN
    poses = b""
    for step in range(round(hz * 2 * math.pi / TURN)):
        turned = TURN * step / hz
        heading = math.atan2(math.sin(turned), math.cos(turned))  # turtlesim keeps theta in [-pi, pi]
        poses += cdr("5f", START + radius * math.sin(turned), START + radius * (1 - math.cos(turned)), heading,
                     SPEED, TURN)
    files = {"/turtle1/pose": poses, "/turtle1/color_sensor": cdr("3B", *BACKGROUND),
             "/turtle1/cmd_vel": cdr("6d", SPEED, 0, 0, 0, 0, TURN)}
    return {_sample_file(TURTLESIM, topic): data for topic, data in files.items()}


def turtlesim_scenario() -> dict:
    """Build `demo` from TURTLESIM: one frame that holds, and one tap per rate."""
    pids = [FIRST_PID + index for index in range(len(TURTLESIM.processes))]
    return {"host": HOST, "loop_seconds": None, "frames": [_frame(TURTLESIM, pids, 0)],
            "taps": _taps(TURTLESIM, {"/turtle1/pose": len(cdr("5f", 0, 0, 0, 0, 0))})}


def scenario_texts() -> dict[str, str]:
    """Write each bundled file's text, by its name, as the generated fixtures are written."""
    return {name: json.dumps(scenario, indent=1) + "\n"
            for name, scenario in (("turtlesim.json", turtlesim_scenario()), ("amr.json", amr_scenario()))}


def write_amr_samples(folder: Path) -> None:
    """Serialize the mock's message of each AMR topic with `rclpy`, as its publisher sends it, into `folder`."""
    from rclpy.serialization import serialize_message
    from rosidl_runtime_py.utilities import get_message

    system = amr(faults=True)
    for old in (folder / "samples").glob(f"{system.name}_*.cdr"):
        old.unlink()
    for topic, (type_name, _) in rates(system).items():
        message = filled(get_message(typed(type_name, "msg"))(), type_name)
        (folder / _sample_file(system, topic)).write_bytes(serialize_message(message))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Write the scenarios that `roslurk --on demo` and `demo-amr` play.")
    parser.add_argument("--out", type=Path, default=OUT, help=f"the folder to write (default {OUT})")
    parser.add_argument("--samples", action="store_true", help="also write the AMR's message samples; needs rclpy")
    args = parser.parse_args(argv)
    (args.out / "samples").mkdir(parents=True, exist_ok=True)
    for name, text in scenario_texts().items():
        (args.out / name).write_text(text, encoding="utf-8")
    for name, data in turtle_samples().items():
        (args.out / name).write_bytes(data)
    if args.samples:
        write_amr_samples(args.out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
