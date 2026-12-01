import asyncio
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import aiohttp
import pytest

from tests.helpers import inspect, watch
from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import (
    EXPECTED, connect, cpu_seconds, first_snapshot_with, free_port, ours, ros2, start_pairs, start_serve, stop_serve,
)

pytestmark = pytest.mark.slow

DOMAIN = 71


def test_s7_serve_sends_the_bench_and_a_late_node():
    port = free_port()
    env = {k: v for k, v in os.environ.items() if k not in ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY")}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        serve = subprocess.Popen(
            [sys.executable, "-m", "roslurk.cli", "serve", "--on", str(DOMAIN), "--port", str(port)],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        try:

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                try:
                    started = time.monotonic()
                    first = await first_snapshot_with(ws, {"/talker", "/listener"}, timeout=10)
                    assert first is not None, "no snapshot with /talker and /listener within 10 s"
                    print(f"S7: /talker and /listener after {time.monotonic() - started:.1f} s, seq {first['seq']}")
                    bench.start("demo_nodes_cpp", "listener", CYCLONE, extra_args=("--ros-args", "-r", "__node:=late_listener"))
                    started = time.monotonic()
                    later = await first_snapshot_with(ws, {"/late_listener"}, timeout=10)
                    assert later is not None, "no snapshot with /late_listener within 10 s of its start"
                    print(f"S7: /late_listener after {time.monotonic() - started:.1f} s, seq {later['seq']}")
                    assert later["seq"] > first["seq"]
                    assert later["source"] == {"transport": "dds", "domain": DOMAIN}
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            serve.send_signal(signal.SIGINT)
            out, _ = serve.communicate(timeout=10)
    assert serve.returncode == 0, out


STRING_HASH = "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18"
JOINTS = "{name: [hip, knee, ankle], position: [0.1, 0.2, 0.3], velocity: [1.0, 2.0, 3.0]}"


def test_s304_serve_taps_the_named_topics_and_lets_go(capsys):
    port, share = free_port(), str(Path(sys.prefix) / "share")
    info = ("topic", "info", "/chatter", "-v", "--no-daemon", "--spin-time", "4")
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        bench.pub("/joint_states", "sensor_msgs/msg/JointState", JOINTS, 50, CYCLONE)
        serve = start_serve(DOMAIN, port, "--msgs", share)
        seen = {"definitions": None, "samples": [], "rates": [], "first_sample_ms": None}
        try:

            async def read(ws, until: float):
                while (left := until - time.monotonic()) > 0:
                    try:
                        message = await ws.receive(timeout=left)
                    except asyncio.TimeoutError:
                        return
                    if message.type == aiohttp.WSMsgType.BINARY:
                        if seen["first_sample_ms"] is None:
                            seen["first_sample_ms"] = 1000 * (time.monotonic() - seen["asked"])
                        length = int.from_bytes(message.data[:4], "big")
                        seen["samples"].append((json.loads(message.data[4:4 + length]), message.data[4 + length:]))
                    elif message.type == aiohttp.WSMsgType.TEXT:
                        data = json.loads(message.data)
                        if data["type"] == "definitions":
                            seen["definitions"] = data
                        elif data["type"] == "rates":
                            seen["rates"].append(data)
                    else:
                        return

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                try:
                    assert await first_snapshot_with(ws, {"/talker", "/listener"}, timeout=15)
                    await ws.send_str(watch("/joint_states", "/chatter"))
                    seen["asked"] = time.monotonic()
                    await ws.send_str(inspect("/chatter"))
                    during = asyncio.create_task(asyncio.to_thread(ros2, *info, domain=DOMAIN))
                    nodes = asyncio.create_task(asyncio.to_thread(
                        ros2, "node", "list", "--no-daemon", "--spin-time", "4", domain=DOMAIN))
                    await read(ws, time.monotonic() + 10)
                    seen["during"], seen["nodes"] = await during, (await nodes).split()
                    await ws.send_str(inspect(None))
                    await ws.send_str(watch())
                    await read(ws, time.monotonic() + 10)
                    seen["after"] = await asyncio.to_thread(ros2, *info, domain=DOMAIN)
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            stop_serve(serve)
    definitions = seen["definitions"]
    assert definitions and definitions["ros_type"] == "std_msgs/msg/String" and definitions["source"] == share
    assert "std_msgs/msg/String" in definitions["texts"]
    assert seen["samples"], "no sample frame"
    header, data = seen["samples"][-1]
    assert b"Hello World: " in data and header["type_hash"] == STRING_HASH and header["size"] == len(data)
    joints = [e for r in seen["rates"] for e in r["topics"] if e["topic"] == "/joint_states" and e["state"] == "counting"]
    assert joints and abs(joints[-1]["hz"] - 50) <= 1, joints[-3:]
    assert sorted(seen["nodes"]) == ["/listener", "/talker"]
    assert "Subscription count: 2" in seen["during"] and "BEST_EFFORT" in seen["during"], seen["during"]
    assert "Subscription count: 1" in seen["after"], seen["after"]
    with capsys.disabled():
        print(f"\nS304: {len(seen['samples'])} samples in 10 s; /joint_states {joints[-1]['hz']} Hz; "
              f"subscribed {seen['rates'][-1]['subscribed']} at the end")
        print(f"C303: first sample of /chatter {seen['first_sample_ms']:.0f} ms after the page asked")


def test_s403_serve_opens_named_addresses_and_scans(capsys):
    port = 8795
    dropped = ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY", "ROS_DISCOVERY_SERVER")
    env = {k: v for k, v in os.environ.items() if k not in dropped}
    url = f"http://127.0.0.1:{port}"
    seen: dict = {}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        serve = subprocess.Popen([sys.executable, "-m", "roslurk.cli", "serve", "--port", str(port)],
                                 env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:

            async def run():
                session, first = await connect(f"{url}/ws?on={DOMAIN}", timeout=10)
                opened = time.monotonic()
                try:
                    seen["snapshot"] = await first_snapshot_with(first, {"/talker", "/listener"}, timeout=20)
                    seen["c402_ms"] = 1000 * (time.monotonic() - opened)
                    second = await session.ws_connect(f"{url}/ws?on={DOMAIN}:lo")
                    seen["refused"] = json.loads((await second.receive(timeout=5)).data)
                    await second.receive(timeout=5)
                    seen["code"] = second.close_code
                    started = time.monotonic()
                    async with session.get(f"{url}/api/scan") as resp:
                        seen["scan"] = (resp.status, await resp.text())
                    seen["c401_s"] = time.monotonic() - started
                    async with session.get(f"{url}/api/env", params={"on": f"{DOMAIN}:lo"}) as resp:
                        seen["env"] = (resp.status, await resp.text())
                finally:
                    await first.close()
                    await session.close()

            asyncio.run(run())
        finally:
            out = stop_serve(serve)
    expected_env = subprocess.run([sys.executable, "-m", "roslurk.cli", "env", f"{DOMAIN}:lo"], env=env,
                                  capture_output=True, text=True, timeout=30, check=True).stdout
    assert out.startswith(f"roslurk: systems list, {url}"), out
    assert seen["snapshot"] is not None, "no snapshot with /talker and /listener within 20 s"
    assert seen["snapshot"]["source"] == {"transport": "dds", "domain": DOMAIN}
    assert (seen["refused"]["reason"], seen["refused"]["held_by"], seen["code"]) == ("busy", f"dds:{DOMAIN}", 4409)
    status, text = seen["scan"]
    assert status == 200, text
    scan = json.loads(text)
    rows = [t for t in scan["tranches"] if t["domain"] == DOMAIN]
    assert rows, scan
    assert serve.pid not in {p["pid"] for t in scan["tranches"] for p in t["participants"]}, scan
    assert seen["env"] == (200, expected_env)
    with capsys.disabled():
        print(f"\nS403: rows on {DOMAIN}: {[t['address'] for t in rows]}; refused {seen['refused']['text']!r}")
        print(f"C401: GET /api/scan took {seen['c401_s']:.1f} s with the default 10 s")
        print(f"C402: first snapshot with both bench nodes {seen['c402_ms']:.0f} ms after /ws?on={DOMAIN} opened")


def test_c301_serve_cpu_at_the_cap(capsys):
    port, topics = free_port(), [f"/load_{i}" for i in range(50)]
    with Bench(72) as bench:
        bench.writer(topics, "bytes", 100)
        serve = start_serve(72, port)
        try:

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                try:
                    deadline = time.monotonic() + 15
                    while time.monotonic() < deadline:
                        message = await ws.receive(timeout=15)
                        data = json.loads(message.data)
                        if data["type"] == "snapshot" and len({t["name"] for t in data["topics"]} & set(topics)) == 50:
                            break
                    await ws.send_str(watch(*topics))
                    warm = time.monotonic() + 5
                    while time.monotonic() < warm:
                        await ws.receive(timeout=5)
                    start, wall = cpu_seconds(serve.pid), time.monotonic()
                    last = None
                    while time.monotonic() - wall < 10:
                        message = await ws.receive(timeout=10)
                        if message.type == aiohttp.WSMsgType.TEXT and json.loads(message.data)["type"] == "rates":
                            last = json.loads(message.data)
                    return 100 * (cpu_seconds(serve.pid) - start) / (time.monotonic() - wall), last
                finally:
                    await ws.close()
                    await session.close()

            percent, last = asyncio.run(run())
        finally:
            stop_serve(serve)
    counting = [e for e in last["topics"] if e["state"] == "counting"]
    with capsys.disabled():
        print(f"\nC301: serve took {percent:.1f}% of one core with {len(counting)} of 50 topics counting, "
              f"{last['used']['msgs']} msg/s and {last['used']['bytes']} B/s in the budget")


def test_s404_a_named_address_takes_the_domain_of_an_idle_start_hub(capsys):
    port = 8795
    dropped = ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY", "ROS_DISCOVERY_SERVER")
    env = {k: v for k, v in os.environ.items() if k not in dropped}
    url = f"http://127.0.0.1:{port}"
    seen: dict = {}
    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        command = [sys.executable, "-m", "roslurk.cli", "serve", "--port", str(port), "--on", f"{DOMAIN}:lo"]
        serve = subprocess.Popen(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:

            async def run():
                session, ws = await connect(f"{url}/ws?on={DOMAIN}", timeout=10)
                opened = time.monotonic()
                try:
                    seen["snapshot"] = await first_snapshot_with(ws, {"/talker", "/listener"}, timeout=20)
                    seen["ms"] = 1000 * (time.monotonic() - opened)
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            out = stop_serve(serve)
    assert f"roslurk: dds:{DOMAIN}:lo, {url}" in out, out
    assert seen["snapshot"] is not None, "no snapshot with /talker and /listener within 20 s"
    assert seen["snapshot"]["source"] == {"transport": "dds", "domain": DOMAIN}
    with capsys.disabled():
        print(f"\nS404: dds:{DOMAIN} drew both bench nodes {seen['ms']:.0f} ms after the open, past the start hub "
              f"dds:{DOMAIN}:lo")


def test_s502_serve_sends_the_bench_mismatches_to_the_page(capsys):
    port = free_port()
    with Bench(DOMAIN) as bench:
        start_pairs(bench)
        serve = start_serve(DOMAIN, port)
        try:

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                last = None
                try:
                    deadline = time.monotonic() + 10
                    while (left := deadline - time.monotonic()) > 0:
                        try:
                            message = await ws.receive(timeout=left)
                        except asyncio.TimeoutError:
                            break
                        if message.type == aiohttp.WSMsgType.TEXT and json.loads(message.data)["type"] == "doctor":
                            last = json.loads(message.data)
                    return last
                finally:
                    await ws.close()
                    await session.close()

            last = asyncio.run(run())
        finally:
            stop_serve(serve)
    assert last is not None
    with capsys.disabled():
        print(f"\nS502: the last doctor message holds on /doctor_*: {ours(last)}")
    assert ours(last) == EXPECTED


def test_s1022_serve_streams_the_scan_and_opens_the_next_stream_with_the_last_one(capsys):
    port = free_port()
    dropped = ("CYCLONEDDS_URI", "ROS_LOCALHOST_ONLY", "ROS_DISCOVERY_SERVER")
    env = {k: v for k, v in os.environ.items() if k not in dropped} | {"ROS_DOMAIN_ID": str(DOMAIN)}
    url = f"http://127.0.0.1:{port}"
    ndjson = {"Accept": "application/x-ndjson"}
    first: list[tuple[float, dict]] = []
    second: list[dict] = []

    def rows(message: dict) -> list[dict]:
        return [t for t in message["tranches"] if t["domain"] == DOMAIN]

    with Bench(DOMAIN) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        time.sleep(5)  # Past the startup burst of announcements, so the first rows come from the probes.
        serve = subprocess.Popen(
            [sys.executable, "-m", "roslurk.cli", "serve", "--port", str(port), "--scan-seconds", "8"],
            env=env, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        try:

            async def run():
                async with aiohttp.ClientSession() as session:
                    deadline = time.monotonic() + 10
                    while True:  # until the child server listens
                        try:
                            async with session.get(f"{url}/api/start"):
                                break
                        except aiohttp.ClientConnectionError:
                            assert time.monotonic() < deadline, "serve did not start"
                            await asyncio.sleep(0.1)
                    asked = time.monotonic()
                    async with session.get(f"{url}/api/scan", headers=ndjson) as resp:
                        assert (resp.status, resp.content_type) == (200, "application/x-ndjson")
                        async for line in resp.content:
                            first.append((time.monotonic() - asked, json.loads(line)))
                    # Read to its end, so no scan child outlives the test.
                    async with session.get(f"{url}/api/scan", headers=ndjson) as resp:
                        async for line in resp.content:
                            second.append(json.loads(line))

            asyncio.run(run())
        finally:
            stop_serve(serve)
    with_row = [(at, message) for at, message in first if rows(message)]
    assert with_row, first
    first_at, early = with_row[0]
    last_at, last = first[-1]
    assert first_at < 3 and early["done"] is False and "age" not in early, (first_at, early)
    assert last["done"] is True and last_at >= 8, (last_at, last)
    assert all("age" not in message for _, message in first)
    assert serve.pid not in {p["pid"] for t in last["tranches"] for p in t["participants"]}, last
    # The next stream opens with the scan that just ended, and says how old it is.
    assert 0 <= second[0]["age"] < 5 and {**second[0], "age": None} == {**last, "age": None}, second[0]
    assert second[-1]["done"] is True and "age" not in second[-1] and rows(second[-1])
    with capsys.disabled():
        print(f"\nC1021: first line with a row of dds:{DOMAIN} {first_at:.2f} s after the request; the last line after "
              f"{last_at:.2f} s; {len(first)} lines")
