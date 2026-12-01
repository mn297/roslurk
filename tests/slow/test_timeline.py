import asyncio
import json
import signal
import time

import aiohttp
import pytest

from tests.slow.bench import CYCLONE, FAST, Bench
from tests.slow.helpers import connect, first_snapshot_with, free_port, start_serve, stop_serve

pytestmark = pytest.mark.slow

DOMAIN = 71


async def next_message(ws, kind: str, until, timeout: float) -> tuple[dict | None, float]:
    """Read text frames until a message of `kind` that `until` accepts; return it and the monotonic time it came."""
    deadline = time.monotonic() + timeout
    while (left := deadline - time.monotonic()) > 0:
        try:
            frame = await ws.receive(timeout=left)
        except asyncio.TimeoutError:
            break
        if frame.type != aiohttp.WSMsgType.TEXT:
            break
        message = json.loads(frame.data)
        if message["type"] == kind and until(message):
            return message, time.monotonic()
    return None, time.monotonic()


def removed(name: str):
    return lambda message: any(c["op"] == "removed" and c["key"] == f"node:{name}" for c in message["changes"])


def test_s801_a_node_that_stops_is_a_change_and_the_graph_before_it_answers_by_seq():
    port = free_port()
    with Bench(DOMAIN) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        serve = start_serve(DOMAIN, port)
        try:

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws?on={DOMAIN}", timeout=10)
                try:
                    first = await first_snapshot_with(ws, {"/talker", "/listener"}, timeout=10)
                    assert first is not None, "no snapshot with /talker and /listener within 10 s"
                    talker.send_signal(signal.SIGINT)
                    stopped = time.monotonic()
                    change, came = await next_message(ws, "changes", removed("/talker"), timeout=5)
                    assert change is not None, "no changes message with the removed /talker within 5 s"
                    print(f"S801: the removed /talker came {came - stopped:.1f} s after SIGINT, seq {change['seq']}")
                    assert abs(change["time"] - time.time()) < 5
                    before = await session.get(f"http://127.0.0.1:{port}/api/snapshot?on={DOMAIN}&seq={change['seq'] - 1}")
                    assert before.status == 200
                    assert "/talker" in {n["id"] for n in (await before.json())["nodes"]}
                    doctor = await session.get(f"http://127.0.0.1:{port}/api/doctor?on={DOMAIN}&seq={change['seq'] - 1}")
                    assert doctor.status == 200 and (await doctor.json())["type"] == "doctor"
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            stop_serve(serve)


def test_s802_a_hard_killed_local_node_reads_stale_before_it_leaves():
    port = free_port()
    with Bench(DOMAIN) as bench:
        talker = bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        serve = start_serve(DOMAIN, port)
        try:

            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws?on={DOMAIN}", timeout=10)
                try:
                    first = await first_snapshot_with(ws, {"/talker", "/listener"}, timeout=10)
                    assert first is not None, "no snapshot with /talker and /listener within 10 s"
                    (node,) = [n for n in first["nodes"] if n["id"] == "/talker"]
                    await asyncio.sleep(1.5)  # One stale look, once a second, sees the talker's PID alive.
                    # The test is the talker's parent and does not reap it, so the stale look meets a zombie.
                    talker.send_signal(signal.SIGKILL)
                    killed = time.monotonic()
                    stale, came = await next_message(
                        ws, "stale", lambda m: set(node["participants"]) <= set(m["participants"]), timeout=3)
                    assert stale is not None, "no stale message with the talker's participant within 3 s"
                    print(f"S802: stale {came - killed:.1f} s after kill -9; notes {stale['notes']}")
                    assert [n["nodes"] for n in stale["notes"] if n["participant"] in node["participants"]] == [["/talker"]]
                    change, left = await next_message(ws, "changes", removed("/talker"), timeout=30)
                    assert change is not None, "no changes message with the removed /talker within 30 s"
                    print(f"S802: the removed /talker came {left - killed:.1f} s after kill -9")
                    assert 15 <= left - killed <= 25
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            stop_serve(serve)
