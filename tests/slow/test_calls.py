import asyncio
import json
import os
import signal
import struct
import time

import aiohttp
import pytest

from roslurk.assemble import assemble
from roslurk.calls import CallFailed, Reply, call_form
from roslurk.model import RawGraph
from tests.helpers import ADD, call_text, next_reply
from tests.slow.bench import CYCLONE, FAST, ZENOH, Bench
from tests.slow.helpers import attach, connect, free_port, start_serve, stop_serve
from tests.slow.test_zenoh import bench_tokens, watch

pytestmark = pytest.mark.slow

SERVICE = "/add_two_ints"
REQUEST = b"\x00\x01\x00\x00" + struct.pack("<qq", 20, 22)
SUM = b"\x00\x01\x00\x00" + struct.pack("<q", 42)


def served(graph: RawGraph) -> bool:
    """Tell whether the graph holds a server of the bench service: a reader of its requests that a node claims."""
    readers = {e.guid for e in graph.endpoints if e.dds_topic == f"rq{SERVICE}Request" and e.direction == "sub"}
    return any(readers & claim.endpoint_guids for claim in graph.node_claims)


def client_ends(graph: RawGraph) -> set[bytes]:
    """Give the endpoints a client of the bench service holds: a writer of its requests, a reader of its replies."""
    return {e.guid for e in graph.endpoints
            if (e.dds_topic, e.direction) in ((f"rq{SERVICE}Request", "pub"), (f"rr{SERVICE}Reply", "sub"))}


@pytest.mark.distro
@pytest.mark.parametrize("rmw, form", [(FAST, "plain"), (CYCLONE, "id")])
def test_s1140_a_dds_call_gets_the_sum_and_leaves_no_client(rmw, form):
    with Bench(71) as bench:
        server = bench.start("demo_nodes_cpp", "add_two_ints_server", rmw)
        observer, recorder = attach(71)
        watcher, seen = attach(71)  # a second participant, which lists the first one's endpoints
        try:
            assert recorder.wait(served, 15) and seen.wait(served, 15)
            picked = call_form(assemble(recorder.last, observer.source, 1), SERVICE, ADD)
            before = client_ends(seen.last)
            replies = [observer.call(SERVICE, ADD, REQUEST, picked, 5.0) for _ in range(3)]
            time.sleep(1.0)
            after = client_ends(seen.last)
            # A stopped server stays matched and answers nothing.
            os.kill(bench.pid(server), signal.SIGSTOP)
            try:
                with pytest.raises(CallFailed, match=rf"^no reply from {SERVICE} in 1 s$"):
                    observer.call(SERVICE, ADD, REQUEST, picked, 1.0)
            finally:
                os.kill(bench.pid(server), signal.SIGCONT)
        finally:
            observer.stop()
            watcher.stop()
    assert picked == form
    assert replies == [Reply(SUM, form == "id")] * 3
    assert before == after == set()


def test_s1141_a_zenoh_call_gets_the_sum_and_leaves_the_token_set_as_it_was():
    with Bench(71) as bench:
        bench.router()
        bench.start("demo_nodes_cpp", "add_two_ints_server", ZENOH)
        observer, recorder = watch()
        try:
            assert recorder.wait(served, 15)
            picked = call_form(assemble(recorder.last, observer.source, 1), SERVICE, ADD)
            before = bench_tokens()
            replies = [observer.call(SERVICE, ADD, REQUEST, picked, 5.0) for _ in range(3)]
            after = bench_tokens()
        finally:
            observer.stop()
    assert picked == "query"
    assert replies == [Reply(SUM, True)] * 3
    assert before == after and any(f"%{SERVICE[1:]}/" in key for key in before)


def test_s1142_a_page_call_through_serve_gets_the_sum():
    port = free_port()

    async def press() -> tuple[dict, bytes]:
        session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
        try:
            deadline = time.monotonic() + 20
            while (left := deadline - time.monotonic()) > 0:
                message = await ws.receive(timeout=left)
                if message.type == aiohttp.WSMsgType.TEXT and any(
                        s["name"] == SERVICE and s["servers"] for s in json.loads(message.data).get("services", ())):
                    break
            await ws.send_str(call_text(1, SERVICE, ADD, REQUEST))
            return await next_reply(ws, timeout=10)
        finally:
            await ws.close()
            await session.close()

    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "add_two_ints_server", CYCLONE)
        serve = start_serve(71, port)
        try:
            header, data = asyncio.run(press())
        finally:
            stop_serve(serve)
    assert (header["error"], header["matched"], header["ros_type"]) == (None, True, ADD + "_Response")
    assert data == SUM and header["size"] == len(SUM)
    assert (header["type_hash"] or "RIHS01_").startswith("RIHS01_")  # a Humble endpoint announces no hash
