"""Slow tests of the goals slice: an action's status tap on a real `fibonacci_action_server`, domain 73."""

import asyncio
import json
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
import pytest

from roslurk.observer import TapSpec
from tests.helpers import inspect
from tests.slow.bench import CYCLONE, FAST, ZENOH, ZENOH_PORT, Bench
from tests.slow.helpers import Recorder, attach, connect, first_snapshot_with, free_port, ros2, start_serve, stop_serve
from tests.slow.test_taps import wait_for
from tests.slow.test_zenoh import page_decode

pytestmark = pytest.mark.slow

DOMAIN = 73
STATUS = "/fibonacci/_action/status"
STATUS_TYPE = "action_msgs/msg/GoalStatusArray"
NAMES = {1: "ACCEPTED", 2: "EXECUTING", 4: "SUCCEEDED", 5: "CANCELED", 6: "ABORTED"}


def goal_statuses(data: bytes) -> list[tuple[str, float, int]]:
    """Read a little-endian CDR `GoalStatusArray` as (goal id hex, `goal_info.stamp` in s, status code) per goal."""
    assert data[:2] == b"\x00\x01", f"not little-endian plain CDR: {data[:4].hex()}"
    body = data[4:]  # CDR aligns each field from the end of the 4-byte encapsulation header.
    count, at, out = int.from_bytes(body[:4], "little"), 4, []
    for _ in range(count):
        uuid = body[at:at + 16]
        at += 16 + (-(at + 16) % 4)  # `stamp.sec` is an int32, aligned to 4 bytes.
        sec = int.from_bytes(body[at:at + 4], "little", signed=True)
        nanosec = int.from_bytes(body[at + 4:at + 8], "little")
        out.append((uuid.hex(), sec + nanosec / 1e9, body[at + 8]))
        at += 9
    return out


def send_goal(bench: Bench, rmw: str, order: int, log: Path) -> subprocess.Popen:
    """Start `ros2 action send_goal` on the bench's domain, its output in `log`; the bench stops it at the end."""
    env = {**bench.install.env, "ROS_DOMAIN_ID": str(bench.domain), **bench.rmw_env(rmw), "PYTHONUNBUFFERED": "1"}
    command = [*bench.install.tool("ros2"), "action", "send_goal", "/fibonacci",
               "action_tutorials_interfaces/action/Fibonacci", f"{{order: {order}}}"]
    with open(log, "w") as out:
        process = subprocess.Popen(command, env=env, stdout=out, stderr=subprocess.STDOUT)
    bench.processes.append(process)
    return process


def accepted(log: Path, timeout: float) -> bool:
    return bool(wait_for(lambda: "Goal accepted" in log.read_text(), timeout))


def first_sample_of_a_running_goal(observer, log: Path) -> tuple[float, tuple]:
    """Open the latched status tap 5 s after the goal's acceptance, and give the open time and its first sample."""
    assert accepted(log, 30), log.read_text()
    time.sleep(5)
    opened = time.time()
    observer.set_taps({STATUS: TapSpec(STATUS_TYPE, selected=True, latched=True)})
    newest = wait_for(lambda: observer.tap_report().newest.get(STATUS), 5)
    assert newest, "the latched tap got no stored array in 5 s"
    return opened, newest


def check_stored_array(opened: float, newest: tuple, capsys, label: str) -> None:
    received, data, sent, seen = newest
    goals = goal_statuses(data)
    with capsys.disabled():
        print(f"\n{label}: first sample {1000 * (seen - opened):.1f} ms after the open, sent {seen - sent:.3f} s "
              f"before it was seen; {[(g[:6], NAMES.get(s, s)) for g, _, s in goals]}")
    assert received == 1 and [s for _, _, s in goals] == [2]  # the one goal, EXECUTING
    assert seen - opened < 2.0
    assert seen - sent >= 4.0  # the array was written when the goal began, 5 s before the tap opened
    assert abs(sent - goals[0][1]) < 1.0  # ... at the goal's acceptance stamp, on the same clock


@pytest.mark.parametrize("rmw", [FAST, CYCLONE])
def test_s1200_a_latched_dds_tap_gets_the_stored_array_of_a_goal_that_began_before_it(rmw, tmp_path, capsys):
    with Bench(DOMAIN) as bench:
        bench.start("action_tutorials_cpp", "fibonacci_action_server", rmw)
        observer, _ = attach(DOMAIN)
        try:
            send_goal(bench, rmw, 10, tmp_path / "goal.txt")  # 9 s: one step a second
            opened, newest = first_sample_of_a_running_goal(observer, tmp_path / "goal.txt")
        finally:
            observer.stop()
    check_stored_array(opened, newest, capsys, f"S1200 {rmw}")


def zenoh_tokens() -> set[str]:
    """Read the token keys of domain 73 from the bench router with roslurk's session config."""
    import zenoh

    from roslurk.zenoh_observer import session_config

    session = zenoh.open(session_config("127.0.0.1", ZENOH_PORT))
    try:
        return {str(r.ok.key_expr) for r in session.liveliness().get(f"@ros2_lv/{DOMAIN}/**", timeout=2.0) if r.ok}
    finally:
        session.close()


def test_s1201_a_latched_zenoh_tap_gets_the_stored_array_through_one_query(tmp_path, capsys):
    from roslurk.zenoh_observer import ZenohObserver

    with Bench(DOMAIN) as bench:
        bench.router()
        time.sleep(1)
        bench.start("action_tutorials_cpp", "fibonacci_action_server", ZENOH)
        observer = ZenohObserver(DOMAIN, ("127.0.0.1", ZENOH_PORT))
        observer.start(Recorder())
        try:
            send_goal(bench, ZENOH, 10, tmp_path / "goal.txt")
            assert accepted(tmp_path / "goal.txt", 30)
            before = zenoh_tokens()
            opened, newest = first_sample_of_a_running_goal(observer, tmp_path / "goal.txt")
            during = zenoh_tokens()
        finally:
            observer.stop()
    check_stored_array(opened, newest, capsys, "S1201 zenoh")
    assert during == before and any("fibonacci" in key for key in before)


async def read_frames(ws, seconds: float, seen: dict) -> None:
    """Keep each `definitions` message and each sample frame, as (header, bytes), that comes in `seconds`."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        try:
            message = await ws.receive(timeout=left)
        except asyncio.TimeoutError:
            return
        if message.type == aiohttp.WSMsgType.BINARY:
            length = int.from_bytes(message.data[:4], "big")
            seen["samples"].append((json.loads(message.data[4:4 + length]), message.data[4 + length:]))
        elif message.type == aiohttp.WSMsgType.TEXT and json.loads(message.data)["type"] == "definitions":
            seen["definitions"].append(json.loads(message.data)["ros_type"])
        elif message.type != aiohttp.WSMsgType.TEXT:
            return


def test_s1202_a_page_that_selects_a_status_topic_gets_its_stored_array_through_one_latched_subscription(
        tmp_path, capsys):
    port, share = free_port(), str(Path(sys.prefix) / "share")
    info = ("topic", "info", STATUS, "-v", "--no-daemon", "--spin-time", "4")
    status, chatter = {"definitions": [], "samples": []}, {"definitions": [], "samples": []}
    with Bench(DOMAIN) as bench:
        bench.start("action_tutorials_cpp", "fibonacci_action_server", FAST)
        bench.start("demo_nodes_cpp", "talker", CYCLONE)
        serve = start_serve(DOMAIN, port, "--msgs", share)
        try:
            goal = send_goal(bench, FAST, 2, tmp_path / "goal.txt")
            goal.wait(30)  # the client prints the result and exits, so its status reader goes
            assert "SUCCEEDED" in (tmp_path / "goal.txt").read_text(), (tmp_path / "goal.txt").read_text()

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                try:
                    assert await first_snapshot_with(ws, {"/fibonacci_action_server", "/talker"}, timeout=15)
                    await ws.send_str(inspect(STATUS))
                    during = asyncio.create_task(asyncio.to_thread(ros2, *info, domain=DOMAIN))
                    nodes = asyncio.create_task(asyncio.to_thread(
                        ros2, "node", "list", "--no-daemon", "--spin-time", "4", domain=DOMAIN))
                    await read_frames(ws, 8, status)
                    status["during"], status["nodes"] = await during, sorted((await nodes).split())
                    await ws.send_str(inspect("/chatter"))
                    await read_frames(ws, 3, chatter)
                    await ws.send_str(inspect(None))
                    await read_frames(ws, 10, {"definitions": [], "samples": []})
                    status["after"] = await asyncio.to_thread(ros2, *info, domain=DOMAIN)
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            stop_serve(serve)
    assert STATUS_TYPE in status["definitions"] and status["samples"], status
    header, data = status["samples"][0]
    decoded = page_decode(data, STATUS_TYPE)
    assert decoded["ok"] and [g["status"] for g in decoded["value"]["status_list"]] == [4]  # SUCCEEDED
    assert header["topic"] == STATUS and header["seen"] - header["sent"] > 1.0  # the array the server kept
    assert status["nodes"] == ["/fibonacci_action_server", "/talker"]
    subscriptions = status["during"].split("Subscription count:", 1)[1]
    assert subscriptions.startswith(" 1") and "_CREATED_BY_BARE_DDS_APP_" in subscriptions, status["during"]
    assert "RELIABLE" in subscriptions and "TRANSIENT_LOCAL" in subscriptions, status["during"]
    assert "Subscription count: 0" in status["after"], status["after"]
    talker = [h for h, _ in chatter["samples"] if h["topic"] == "/chatter"]
    assert talker and abs(talker[-1]["seen"] - talker[-1]["sent"]) < 1.0, talker
    with capsys.disabled():
        print(f"\nS1202: the stored array came {header['seen'] - header['sent']:.2f} s after its write; "
              f"{len(talker)} /chatter samples, the last {1000 * (talker[-1]['seen'] - talker[-1]['sent']):.1f} ms old")
