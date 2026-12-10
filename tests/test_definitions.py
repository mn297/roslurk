import gzip
import json
import re
import subprocess
from importlib import resources
from pathlib import Path

import pytest

from roslurk.definitions import (
    DISTROS, MAX_FILE_BYTES, builtin_choice, builtin_text, builtin_types, find_definitions, nested_types, part_types,
    share_folders,
)

TIME = "int32 sec\nuint32 nanosec\n"
OTHER_TIME = "# another distro\nint32 sec\nuint32 nanosec\n"
HEADER = "builtin_interfaces/Time stamp\nstring frame_id\n"
JOINT_STATE = """# A comment that names geometry_msgs/Point, which is no field.
uint8 LIMIT=3  # a constant adds no type
std_msgs/Header header
string[] name
float64[<=3] position
float64[] velocity
float64[] effort
"""


def write(folder, ros_type, text):
    pkg, kind, name = ros_type.split("/")
    path = folder / pkg / kind / f"{name}.msg"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)


def test_f313_find_definitions(tmp_path):
    first = tmp_path / "ws" / "share"
    write(first, "std_msgs/msg/Header", HEADER)
    write(first, "builtin_interfaces/msg/Time", TIME)
    write(first, "sensor_msgs/msg/JointState", JOINT_STATE)
    second = tmp_path / "opt" / "share"
    write(second, "builtin_interfaces/msg/Time", OTHER_TIME)
    environ = {"AMENT_PREFIX_PATH": str(second.parent)}

    found = find_definitions("sensor_msgs/msg/JointState", [first], environ)
    assert found.ros_type == "sensor_msgs/msg/JointState"
    assert found.source == str(first)
    assert found.texts == (
        ("builtin_interfaces/msg/Time", TIME),
        ("sensor_msgs/msg/JointState", JOINT_STATE),
        ("std_msgs/msg/Header", HEADER),
    )
    # With no --msgs folder the type is not found; the install's Time alone comes from the second folder.
    assert find_definitions("builtin_interfaces/msg/Time", [], environ).texts == (
        ("builtin_interfaces/msg/Time", OTHER_TIME),)
    assert find_definitions("builtin_interfaces/msg/Time", [], environ).source == str(second)

    missing = find_definitions("pkg/msg/Missing", [first], environ)
    assert (missing.source, missing.texts) == (None, ())


def test_f313_bare_names_bounds_and_limits(tmp_path):
    share = tmp_path / "share"
    write(share, "robot/msg/State", "Motor[12] motors\nstring<=8 mode\nrobot/Imu imu\n")
    write(share, "robot/msg/Motor", "float32 q\n")
    write(share, "robot/msg/Imu", "float32[4] quaternion\n" + "#" * (64 * 1024))
    found = find_definitions("robot/msg/State", [share], {})
    assert [name for name, _ in found.texts] == ["robot/msg/Motor", "robot/msg/State"]


JTC_STATE = "control_msgs/msg/JointTrajectoryControllerState"
MODERN = "roslurk's built-in set (Jazzy, Kilted, Lyrical)"
RANGE = "sensor_msgs/msg/Range"


def hash_of(ros_type: str, distro: str = "jazzy") -> str:
    return next(entry["in"][distro] for entry in builtin_types()[ros_type] if entry["in"].get(distro))


def test_f317_database_holds_a_type_the_folders_lack(tmp_path):
    first = tmp_path / "ws" / "share"
    write(first, "std_msgs/msg/Header", HEADER)
    environ = {"AMENT_PREFIX_PATH": str(tmp_path / "opt")}
    assert not (first / "control_msgs").exists()

    found = find_definitions(JTC_STATE, [first], environ, [hash_of(JTC_STATE)])
    assert found.source == MODERN
    names = [name for name, _ in found.texts]
    assert names == sorted([
        JTC_STATE, "std_msgs/msg/Header", "builtin_interfaces/msg/Time", "builtin_interfaces/msg/Duration",
        "trajectory_msgs/msg/JointTrajectoryPoint", "trajectory_msgs/msg/MultiDOFJointTrajectoryPoint",
        "geometry_msgs/msg/Transform", "geometry_msgs/msg/Twist", "geometry_msgs/msg/Vector3",
        "geometry_msgs/msg/Quaternion",
    ])
    database = builtin_types()
    texts = dict(found.texts)
    assert texts["std_msgs/msg/Header"] == HEADER  # the folder's Header still wins
    assert all(texts[name] == builtin_text(name, "jazzy") for name in names if name != "std_msgs/msg/Header")
    assert set(names) <= set(database)
    assert find_definitions(JTC_STATE, [], {}, [hash_of(JTC_STATE)]).source == MODERN


def test_f318_a_folder_wins_over_the_database(tmp_path):
    share = tmp_path / "share"
    own_state = "# a robot's own build\nstd_msgs/Header header\nstring[] joint_names\n"
    write(share, "std_msgs/msg/Header", HEADER)
    write(share, JTC_STATE, own_state)

    found = find_definitions(JTC_STATE, [share], {})
    assert found.source == str(share)
    texts = dict(found.texts)
    assert texts[JTC_STATE] == own_state and texts["std_msgs/msg/Header"] == HEADER
    assert texts["builtin_interfaces/msg/Time"] == builtin_text("builtin_interfaces/msg/Time", "humble")
    assert sorted(texts) == ["builtin_interfaces/msg/Time", JTC_STATE, "std_msgs/msg/Header"]

    imu = find_definitions("sensor_msgs/msg/Imu", [share], {}, [hash_of("sensor_msgs/msg/Imu")])
    assert imu.source == MODERN
    assert dict(imu.texts)["std_msgs/msg/Header"] == HEADER
    assert dict(imu.texts)["sensor_msgs/msg/Imu"] == builtin_text("sensor_msgs/msg/Imu", "jazzy")


def test_f319_database_is_read_once_and_only_when_needed(tmp_path):
    share = tmp_path / "share"
    write(share, "std_msgs/msg/Header", HEADER)
    write(share, "builtin_interfaces/msg/Time", TIME)
    builtin_types.cache_clear()

    find_definitions("std_msgs/msg/Header", [share], {})
    assert builtin_types.cache_info().misses == 0 and builtin_types.cache_info().hits == 0

    find_definitions("sensor_msgs/msg/Imu", [share], {})
    find_definitions(JTC_STATE, [share], {})
    assert builtin_types.cache_info().misses == 1


def test_f320_database_entries_are_whole_hashed_and_closed():
    raw = json.loads(gzip.decompress((resources.files("roslurk") / "ros_msgs.json.gz").read_bytes()))
    assert (raw["schema"], tuple(raw["distros"])) == (2, DISTROS) == (2, ("humble", "jazzy", "kilted", "lyrical"))
    database = builtin_types()
    assert database == raw["types"]
    assert len(database) > 400
    for name, entries in database.items():
        assert len({entry["text"] for entry in entries}) == len(entries) >= 1, name
        held = [distro for entry in entries for distro in entry["in"]]
        assert len(set(held)) == len(held) and set(held) <= set(DISTROS), name
        for entry in entries:
            assert len(entry["text"].encode("utf-8")) <= MAX_FILE_BYTES, name
            for distro, type_hash in entry["in"].items():
                # Humble has no type hashes; every later distribution gives each type one.
                assert (type_hash is None) == (distro == "humble"), name
                assert type_hash is None or re.fullmatch(r"RIHS01_[0-9a-f]{64}", type_hash), name
                missing = [n for n in nested_types(name, entry["text"]) if builtin_text(n, distro) is None]
                assert missing == [], (name, distro)
    assert {distro: sum(distro in facts for facts in raw["packages"].values()) for distro in DISTROS} == {
        "humble": 43, "jazzy": 45, "kilted": 45, "lyrical": 44}
    packages = {name.split("/")[0] for name in database}
    assert {"control_msgs", "controller_manager_msgs", "moveit_msgs", "pal_statistics_msgs", "trajectory_msgs",
            "tf2_msgs", "visualization_msgs", "diagnostic_msgs", "nav2_msgs"} <= packages


def test_f321_database_hashes_equal_the_bench_install(fixtures_dir):
    table = json.loads((fixtures_dir / "type_hashes.json").read_text(encoding="utf-8"))
    database = builtin_types()
    assert len(table) == 203
    assert {name: hash_of(name) for name in table if name in database} == table


def test_f1003_the_announced_hash_picks_the_distros_text_and_no_hash_picks_humbles():
    humble, modern = (builtin_text(RANGE, distro) for distro in ("humble", "jazzy"))
    assert "float32 variance" in modern and "float32 variance" not in humble
    assert builtin_choice(RANGE) == ("humble",)
    assert builtin_choice(RANGE, [hash_of(RANGE)]) == ("jazzy", "kilted", "lyrical")
    assert builtin_choice(RANGE, ["RIHS01_" + "0" * 64]) == ("lyrical",)
    assert builtin_choice("nav2_msgs/msg/Trajectory") == ("kilted",)
    assert builtin_choice("no_such_msgs/msg/Thing") == ()

    unhashed = find_definitions(RANGE, [], {})
    assert unhashed.source == "roslurk's built-in set (Humble)" and dict(unhashed.texts)[RANGE] == humble
    hashed = find_definitions(RANGE, [], {}, (hash_of(RANGE),))
    assert hashed.source == MODERN and dict(hashed.texts)[RANGE] == modern
    assert find_definitions(RANGE, [], {}, ("RIHS01_" + "0" * 64,)).source == "roslurk's built-in set (Lyrical)"

    pid = "control_msgs/msg/PidState"
    assert hash_of(pid, "jazzy") != hash_of(pid, "kilted") == hash_of(pid, "lyrical")
    old = find_definitions(pid, [], {}, [hash_of(pid, "jazzy")])
    new = find_definitions(pid, [], {}, [hash_of(pid, "kilted")])
    assert (old.source, new.source) == ("roslurk's built-in set (Jazzy)", "roslurk's built-in set (Kilted, Lyrical)")
    assert "p_error" in dict(old.texts)[pid] and "p_error" not in dict(new.texts)[pid]


def test_f1004_every_nested_type_comes_from_the_root_types_distro():
    humble = find_definitions(JTC_STATE, [], {})
    modern = find_definitions(JTC_STATE, [], {}, [hash_of(JTC_STATE)])
    assert humble.source == "roslurk's built-in set (Humble)"
    assert all(text == builtin_text(name, "humble") for name, text in humble.texts)
    assert all(text == builtin_text(name, "jazzy") for name, text in modern.texts)
    assert dict(humble.texts)[JTC_STATE] != dict(modern.texts)[JTC_STATE]


def test_f322_msgs_takes_a_colcon_install_folder(tmp_path):
    install = tmp_path / "install"
    write(install / "a" / "share", "a/msg/A", "int32 x\n")
    write(install / "b" / "share", "b/msg/B", "a/A inner\n")
    (install / "setup.bash").write_text("# not a package\n")
    merged = tmp_path / "merged"
    write(merged / "share", "c/msg/C", "float32 y\n")
    plain = tmp_path / "plain" / "share"
    write(plain, "d/msg/D", "bool z\n")
    empty = tmp_path / "empty"
    empty.mkdir()
    environ = {"AMENT_PREFIX_PATH": "/opt/ros"}

    assert share_folders([install], environ) == [install / "a" / "share", install / "b" / "share",
                                                 Path("/opt/ros/share")]
    assert share_folders([merged, plain, str(empty)], {}) == [merged / "share", plain, empty]

    found = find_definitions("b/msg/B", [install], {})
    assert found.source == str(install / "b" / "share")
    assert found.texts == (("a/msg/A", "int32 x\n"), ("b/msg/B", "a/A inner\n"))


def test_f959_a_type_name_with_a_nul_reads_as_no_file(tmp_path):
    share = tmp_path / "share"
    write(share, "pkg/msg/A", "int32 x\n")
    found = find_definitions("pkg/msg/A\x00B", [share], {})
    assert (found.source, found.texts) == (None, ())
    write(share, "pkg/msg/D", "pkg/A\x00B inner\nA plain\n")
    outer = find_definitions("pkg/msg/D", [share], {})
    assert outer.source == str(share) and [name for name, _ in outer.texts] == ["pkg/msg/A", "pkg/msg/D"]
    assert find_definitions("pkg/msg/A", [share], {}).texts == (("pkg/msg/A", "int32 x\n"),)


def test_f983_an_announced_hash_sends_every_source_in_order_and_no_hash_keeps_the_first(tmp_path):
    from roslurk.messages import Texts

    state = "control_msgs/msg/SingleDOFState"
    humble, jazzy = builtin_text(state, "humble"), builtin_text(state, "jazzy")
    assert humble != jazzy and nested_types(state, jazzy) == []
    sourced = tmp_path / "opt" / "share"
    write(sourced, state, humble)
    environ = {"AMENT_PREFIX_PATH": str(tmp_path / "opt")}
    msgs = tmp_path / "msgs"
    write(msgs, state, humble)
    current = tmp_path / "current"
    write(current, state, jazzy)

    def candidates(found):
        return [(found.source, dict(found.texts)[state])] + [(o.source, dict(o.texts)[state]) for o in found.others]

    # A sourced Humble shadows no matching built-in text any more; with no hash it keeps its place.
    assert candidates(find_definitions(state, [], environ, [hash_of(state)])) == [(MODERN, jazzy), (str(sourced), humble)]
    plain = find_definitions(state, [], environ)
    assert candidates(plain) == [(str(sourced), humble)] and plain.others == ()
    # A --msgs text comes first, then the built-in text with the hash; a later text equal to an earlier one is left out.
    assert candidates(find_definitions(state, [msgs], environ, [hash_of(state)])) == [(str(msgs), humble), (MODERN, jazzy)]
    assert candidates(find_definitions(state, [current, msgs], {}, [hash_of(state)])) == [
        (str(current), jazzy), (str(msgs), humble)]
    # A hash the built-in set lacks: every folder in order, and no built-in text.
    made_up = "RIHS01_" + "0" * 64
    other = tmp_path / "other" / "share"
    write(other, state, "# another build\n" + humble)
    environ2 = {"AMENT_PREFIX_PATH": f"{tmp_path / 'opt'}:{tmp_path / 'other'}"}
    assert candidates(find_definitions(state, [msgs], environ2, [made_up])) == [
        (str(msgs), humble), (str(other), "# another build\n" + humble)]
    assert find_definitions(state, [], {}, [made_up]).source == "roslurk's built-in set (Lyrical)"
    # At most four candidates.
    folders = [tmp_path / f"m{i}" for i in range(6)]
    for i, folder in enumerate(folders):
        write(folder, state, f"# {i}\n{humble}")
    many = find_definitions(state, folders, environ, [hash_of(state)])
    assert 1 + len(many.others) == 4 and all(isinstance(o, Texts) for o in many.others)


def test_f1040_a_service_and_an_action_are_found_part_by_part_in_a_folder(tmp_path):
    share = tmp_path / "share"
    write(share, "arm/msg/Pose", "float64 x\n")
    for kind, name, text in (("srv", "Get", "# ask\nPose at\n---\nbool ok  # --- is no separator here\n"),
                             ("srv", "Empty", "---\n"), ("srv", "Cut", "bool ok\n"), ("srv", "End", "bool ok\n---"),
                             ("action", "Move", "Pose to\n---\nint32 code\n---\narm/Pose now\n")):
        (share / "arm" / kind).mkdir(parents=True, exist_ok=True)
        (share / "arm" / kind / f"{name}.{kind}").write_text(text)

    def texts(ros_type):
        found = find_definitions(ros_type, [share], {})
        assert found.source == str(share), ros_type
        return dict(found.texts)

    assert part_types("arm/srv/Get") == [("arm/srv/Get_Request",) * 2, ("arm/srv/Get_Response",) * 2]
    assert part_types("arm/action/Move") == [
        ("arm/action/Move_Goal", "arm/action/Move_SendGoal_Request"),
        ("arm/action/Move_Result", "arm/action/Move_GetResult_Response"),
        ("arm/action/Move_Feedback", "arm/action/Move_FeedbackMessage")]
    assert part_types("arm/msg/Pose") == part_types("Pose") == []
    pose = {"arm/msg/Pose": "float64 x\n"}
    assert texts("arm/srv/Get_Request") == {"arm/srv/Get_Request": "# ask\nPose at\n", **pose}
    assert texts("arm/srv/Get_Response") == {"arm/srv/Get_Response": "bool ok  # --- is no separator here\n"}
    assert texts("arm/srv/Empty_Request") == {"arm/srv/Empty_Request": ""}
    assert texts("arm/srv/End_Response") == {"arm/srv/End_Response": ""}
    assert texts("arm/action/Move_Goal") == {"arm/action/Move_Goal": "Pose to\n", **pose}
    assert texts("arm/action/Move_Result") == {"arm/action/Move_Result": "int32 code\n"}
    assert texts("arm/action/Move_Feedback") == {"arm/action/Move_Feedback": "arm/Pose now\n", **pose}
    for missing in ("arm/srv/Get", "arm/srv/Cut_Request", "arm/action/Move_SendGoal", "arm/srv/../Get_Request"):
        assert find_definitions(missing, [share], {}).source is None, missing


def test_f1041_the_database_holds_the_parts_of_services_and_actions():
    for ros_type in ("moveit_msgs/action/MoveGroup", "moveit_msgs/srv/GetPositionIK", "std_srvs/srv/Trigger"):
        for part, _ in part_types(ros_type):
            assert {distro for entry in builtin_types()[part] for distro in entry["in"]} == set(DISTROS), part
    goal = dict(find_definitions("moveit_msgs/action/MoveGroup_Goal", [], {}).texts)
    assert "MotionPlanRequest request" in goal["moveit_msgs/action/MoveGroup_Goal"]
    assert "moveit_msgs/msg/MotionPlanRequest" in goal
    assert dict(find_definitions("std_srvs/srv/Trigger_Request", [], {}).texts) == {"std_srvs/srv/Trigger_Request": ""}

    result = "nav2_msgs/action/NavigateToPose_Result"
    humble, jazzy = (builtin_text(result, distro) for distro in ("humble", "jazzy"))
    assert "error_code" in jazzy and "error_code" not in humble
    assert dict(find_definitions(result, [], {}).texts)[result] == humble
    assert dict(find_definitions(result, [], {}, (hash_of(result),)).texts)[result] == jazzy


UNITREE = {"unitree_api": 8, "unitree_go": 24, "unitree_hg": 11}  # types per package at the pinned commit
SPORT_MODE_CMD = "unitree_go/msg/SportModeCmd"
UNITREE_SOURCE = "roslurk's built-in set (unitree_ros2 668d1ec)"


def test_f1256_the_database_holds_the_unitree_types_with_hashes_from_jazzy_on(tmp_path):
    from tools.build_msgdb import UNITREE_COMMIT, pinned_head

    database = builtin_types()
    held = {pkg: sorted(name for name in database if name.startswith(pkg + "/")) for pkg in UNITREE}
    assert {pkg: len(names) for pkg, names in held.items()} == UNITREE
    for name in (name for names in held.values() for name in names):
        [entry] = database[name]  # upstream's one text, in every distribution
        assert set(entry["in"]) == set(DISTROS) and entry["in"]["humble"] is None, name
        assert all(re.fullmatch(r"RIHS01_[0-9a-f]{64}", entry["in"][d]) for d in ("jazzy", "kilted", "lyrical")), name
        missing = [(n, d) for d in DISTROS for n in nested_types(name, entry["text"]) if builtin_text(n, d) is None]
        assert missing == [], name
    # The hash colcon wrote for the same text in the owner's B2 workspace.
    assert hash_of(SPORT_MODE_CMD) == "RIHS01_22c42d22e75a8d419fa6473b1d3ae92b3fa7473ca9d7bc9e336785659e7ab928"

    # The build stops on a missing checkout and on one at another commit.
    with pytest.raises(SystemExit, match="is missing"):
        pinned_head(tmp_path / "absent")
    repo = tmp_path / "unitree_ros2"
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=test", "-c", "user.email=test@example.com",
                    "-c", "commit.gpgsign=false", "commit", "-q", "--allow-empty", "-m", "other"], check=True)
    with pytest.raises(SystemExit, match=f"not the pinned {UNITREE_COMMIT}"):
        pinned_head(repo)


def test_f1257_a_unitree_type_comes_from_the_built_in_set_with_its_commit(tmp_path):
    plain = find_definitions(SPORT_MODE_CMD, [], {})
    assert plain.source == UNITREE_SOURCE
    assert [name for name, _ in plain.texts] == ["unitree_go/msg/BmsCmd", "unitree_go/msg/PathPoint", SPORT_MODE_CMD]
    hashed = find_definitions(SPORT_MODE_CMD, [], {}, [hash_of(SPORT_MODE_CMD)])
    assert (hashed.source, hashed.texts, hashed.others) == (UNITREE_SOURCE, plain.texts, ())

    # A --msgs folder that holds the type comes first, with or without a hash.
    msgs = tmp_path / "msgs"
    write(msgs, SPORT_MODE_CMD, "# the robot's own build\n" + builtin_text(SPORT_MODE_CMD, "jazzy"))
    assert find_definitions(SPORT_MODE_CMD, [msgs], {}).source == str(msgs)
    first = find_definitions(SPORT_MODE_CMD, [msgs], {}, [hash_of(SPORT_MODE_CMD)])
    assert (first.source, [other.source for other in first.others]) == (str(msgs), [UNITREE_SOURCE])
    # A hash no Unitree text has: no built-in candidate beside a folder's. With no folder, the built-in text is the
    # last resort, as for every type (R983); its hash is not the announced one, so the page refuses it.
    made_up = "RIHS01_" + "0" * 64
    beside = find_definitions(SPORT_MODE_CMD, [msgs], {}, [made_up])
    assert (beside.source, beside.others) == (str(msgs), ())
    alone = find_definitions(SPORT_MODE_CMD, [], {}, [made_up])
    assert alone.source == UNITREE_SOURCE and made_up not in builtin_types()[SPORT_MODE_CMD][0]["in"].values()
