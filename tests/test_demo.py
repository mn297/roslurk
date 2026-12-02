"""Checks of the demo words: the address, the observer every command opens for one, and the two bundled mock robots."""

import asyncio
import functools
import json
from pathlib import Path

import pytest
from aiohttp.test_utils import TestClient, TestServer

from roslurk import sources
from roslurk.address import DEMOS, MAX_DOMAIN, Address, format_address, parse_address
from roslurk.assemble import assemble
from roslurk.cli import main
from roslurk.definitions import builtin_choice, builtin_types
from roslurk.doctor import diagnose
from roslurk.fake_observer import FakeObserver
from roslurk.messages import Start
from roslurk.scenario import FAKE_SOURCE, frames, read_scenario, taps
from roslurk.server import make_app
from tools.demo_scenario import cdr, scenario_texts, turtle_samples

DEMO_DIR = Path(sources.__file__).with_name("demo")


def test_f1072_each_demo_word_is_an_address_that_no_other_address_shares_and_no_shell_joins(capsys):
    assert DEMOS == ("demo", "demo-amr")
    for word in DEMOS:
        assert format_address(parse_address(word)) == word and parse_address(word) == Address(word, -1, ())
    for text in ("DEMO", "demo:1", "dds:demo", "demo:amr", "demo-"):
        with pytest.raises(ValueError):
            parse_address(text)
    keys = [sources.exclusive_key(Address("dds", domain, ())) for domain in range(MAX_DOMAIN + 1)]
    keys += [sources.exclusive_key(parse_address(word)) for word in DEMOS]
    assert len(set(keys)) == len(keys)
    for word in DEMOS:
        assert main(["env", word]) == 2
        assert capsys.readouterr().err == f"roslurk: {word} is a mock robot built into roslurk; no shell joins it\n"


def test_f1073_every_command_and_each_serve_opener_play_the_bundled_robots(capsys):
    for word, name in (("demo", "turtlesim.json"), ("demo-amr", "amr.json")):
        assert isinstance(sources.open_observer(parse_address(word), {}), FakeObserver)
        assert sources.DEMO_SCENARIOS[word] == DEMO_DIR / name
    assert main(["doctor", "--on", "demo", "--seconds", "0.2"]) == 0
    assert "0 errors  0 warnings  0 info  (2 nodes, 3 topics" in capsys.readouterr().out
    assert main(["doctor", "--on", "demo-amr", "--seconds", "0.2"]) == 1
    out = capsys.readouterr().out
    assert "reliability  /scan" in out and "near-name  /hmi/battery_state" in out

    async def page(word):
        opener = functools.partial(sources.open_observer, environ={})
        app = make_app(None, Path("/nonexistent"), start=Start(None, "dds:5", (), False, 10), opener=opener,
                       history=0, throttle=0.05)
        async with TestClient(TestServer(app)) as client:
            ws = await client.ws_connect(f"/ws?on={word}")
            for _ in range(4):  # the empty start snapshot and its doctor frame come before the first frame's
                message = json.loads((await ws.receive(timeout=2)).data)
                if message["type"] == "snapshot" and message["participants"]:
                    break
            await ws.close()
            return message

    snapshot = asyncio.run(page("demo"))
    assert {participant["host"] for participant in snapshot["participants"]} == {"demo-host"}
    assert [node["id"] for node in snapshot["nodes"]] == ["/teleop_turtle", "/turtlesim"]


def test_f1074_the_bundled_robots_are_the_tools_tables_with_their_samples_and_stories():
    for name, text in scenario_texts().items():
        assert (DEMO_DIR / name).read_text(encoding="utf-8") == text, name
    for name, data in turtle_samples().items():
        assert (DEMO_DIR / name).read_bytes() == data, name
    # The bytes `rclpy.serialization.serialize_message` gave on Jazzy for a Pose, a Color and a Twist.
    assert cdr("5f", 1.0, 2.0, 0.5, 2.0, 1.8).hex() == "000100000000803f000000400000003f000000406666e63f"
    assert cdr("3B", 69, 86, 255).hex() == "000100004556ff00"
    assert cdr("6d", 2.0, 0, 0, 0, 0, 1.8).hex() == "00010000" "0000000000000040" + "00" * 32 + "cdccccccccccfc3f"

    turtlesim = read_scenario(DEMO_DIR / "turtlesim.json")
    ((_, graph),) = frames(turtlesim)
    assert diagnose(assemble(graph, FAKE_SOURCE, seq=1)).findings == ()
    pose = taps(turtlesim, DEMO_DIR)["/turtle1/pose"]
    assert (pose.hz, len(pose.samples), len(set(pose.samples))) == (62.5, 218, 218)  # one lap of 3.49 s

    amr = read_scenario(DEMO_DIR / "amr.json")
    for script in amr["taps"].values():
        (sample,) = script["files"]
        assert (DEMO_DIR / sample).read_bytes()[:4] == b"\x00\x01\x00\x00", sample  # CDR, little endian
    assert (amr["host"], amr["loop_seconds"], amr["ended"]) == ("demo-host", 90, {"1001": 40})
    (start, first), (back, second) = frames(amr)
    assert (start, back) == (0.0, 60.0)
    lidar = [next(dict(p.properties)["__Pid"] for p in graph.participants
                  if dict(p.properties)["__ProcessName"] == "sick_scan_xd") for graph in (first, second)]
    assert lidar == ["1001", "1010"]
    report = diagnose(assemble(first, FAKE_SOURCE, seq=1))
    assert [(f.check, f.subject, f.related) for f in report.findings] == [
        ("reliability", "/scan", ()), ("near-name", "/hmi/battery_state", ("/battery_state",))]


def test_f1079_the_built_in_set_holds_turtlesims_types_with_the_hashes_the_real_jazzy_nodes_announce():
    # What `ros2 topic info -v` printed for the real Jazzy turtlesim 1.8.4 and its teleop.
    announced = {"/turtle1/pose": "RIHS01_739beba26bcba6920404ba722b7b8321348512f92ea5be235c47251940dd8aa9",
                 "/turtle1/color_sensor": "RIHS01_74492579ec0d734707aede0e742ab76c55ac50d3ff917381e5163624cb657fe5",
                 "/turtle1/cmd_vel": "RIHS01_9c45bf16fe0983d80e3cfe750d6835843d265a9a6c46bd2e609fcddde6fb8d2a"}
    turtlesim = read_scenario(DEMO_DIR / "turtlesim.json")
    assert {topic: script["type_hash"] for topic, script in turtlesim["taps"].items()} == announced
    assert builtin_choice("turtlesim/msg/Pose", (announced["/turtle1/pose"],)) == ("jazzy",)
    for name in ("turtlesim/msg/Color", "turtlesim/srv/Spawn_Request", "turtlesim/action/RotateAbsolute_Goal",
                 "turtlesim_msgs/msg/Pose"):
        assert builtin_types().get(name), name
