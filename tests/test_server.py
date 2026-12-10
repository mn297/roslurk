import asyncio
import dataclasses
import json
import threading
import time
from pathlib import Path

import aiohttp
import pytest
from yarl import URL
from aiohttp.test_utils import TestClient, TestServer

from roslurk.assemble import assemble
from roslurk.calls import CallFailed, Reply
from roslurk.cli import build_parser, env_text
from roslurk.address import format_address, parse_address
from roslurk.messages import Budget, Interface, Start, installed_version
from roslurk.model import RawGraph, RawNodeClaim, RawParticipant
from roslurk.observer import TapReport, TapSpec, TapState
from roslurk.scenario import FAKE_SOURCE, frames, load_scenario
from roslurk.server import BUILD_HINT, make_app
from tests.helpers import (
    ADD, FIXTURES, REQUEST, ManualObserver, TapObserver, call_text, inspect, next_reply, next_text, watch,
)

SMALL = load_scenario(FIXTURES / "scenario_small.json")
# The server intervals of these tests, in s: a fifth to a twentieth of the defaults, so that a wait of a few rounds
# takes a fraction of a second.
THROTTLE = 0.05
ROUND = 0.05
SAMPLE = 0.02
INTERVALS = {"throttle": THROTTLE, "rates_every": ROUND, "samples_every": SAMPLE}
# The tests of the frames before the history keep no history, so a `history` or `changes` frame never comes between
# the frames they read; the history's own tests ask for one.
NO_HISTORY = {"history": 0}

STRING = "std_msgs/msg/String"
ABC = frames({"frames": [{"at": 0, "nodes": [
    {"name": "/n", "pubs": {"/a": STRING, "/b": STRING, "/c": STRING}, "subs": {}}]}]})[0][1]


def graph_with(n: int) -> RawGraph:
    return RawGraph(participants=tuple(RawParticipant(bytes([1, 16]) + i.to_bytes(14, "big"), ()) for i in range(n)))


def run(scenario, web_dir: Path | None = None, observer=None, **options):
    async def main():
        watched = observer or ManualObserver()
        app = make_app(watched, web_dir or Path("/nonexistent"), **{**INTERVALS, **NO_HISTORY, **options})
        async with TestClient(TestServer(app)) as client:
            await scenario(client, watched)
        assert watched.stopped

    asyncio.run(main())


def entries(rates: dict) -> list[str]:
    return [e["topic"] for e in rates["topics"]]


async def wait_seq(client, seq, timeout=2.0):
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        snap = await (await client.get("/api/snapshot")).json()
        if snap["seq"] == seq:
            return snap
        await asyncio.sleep(0.01)
    raise AssertionError(f"seq {seq} not reached")


async def next_snapshot(ws, timeout=1.0):
    """Read a snapshot frame and the doctor frame that the server sends right after each snapshot."""
    msg = await ws.receive(timeout=timeout)
    assert msg.type == aiohttp.WSMsgType.TEXT, msg
    snapshot = json.loads(msg.data)
    if snapshot["type"] == "snapshot":
        doctor = await ws.receive(timeout=timeout)
        assert doctor.type == aiohttp.WSMsgType.TEXT and json.loads(doctor.data)["type"] == "doctor", doctor
    return snapshot


def test_f15_empty_start_snapshot():
    async def scenario(client, observer):
        resp = await client.get("/api/snapshot")
        assert resp.status == 200
        snap = await resp.json()
        assert snap["type"] == "snapshot" and snap["schema"] == 2 and snap["seq"] == 0
        assert all(snap[k] == [] for k in ("participants", "nodes", "topics", "services", "actions"))

    run(scenario)


def test_f16_ws_sends_latest_at_once():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        snap = await next_snapshot(ws)
        assert snap["seq"] == 1 and len(snap["nodes"]) == 5
        await ws.close()

    run(scenario)


def test_f17_push_to_every_connection():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        a, b = await client.ws_connect("/ws"), await client.ws_connect("/ws")
        assert (await next_snapshot(a))["seq"] == 1 and (await next_snapshot(b))["seq"] == 1
        observer.report(SMALL[1][1])
        for ws in (a, b):
            snap = await next_snapshot(ws)
            assert snap["seq"] == 2 and len(snap["nodes"]) == 6
            await ws.close()

    run(scenario)


def test_f18_burst_is_throttled_to_newest():
    async def scenario(client, observer):
        ws = await client.ws_connect("/ws")
        assert (await next_snapshot(ws))["seq"] == 0
        for n in range(1, 11):
            observer.report(graph_with(n))
            await asyncio.sleep(THROTTLE / 50)  # The ten reports span about 10 ms, a fifth of the throttle window.
        snap = await next_snapshot(ws, timeout=2.4 * THROTTLE)
        assert snap["seq"] == 1 and len(snap["participants"]) == 10
        try:
            extra = await ws.receive(timeout=2 * THROTTLE)
            raise AssertionError(f"unexpected second frame: {extra}")
        except asyncio.TimeoutError:
            pass
        await ws.close()

    run(scenario)


def test_seq_holds_for_equal_content():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        observer.report(SMALL[0][1])
        observer.report(RawGraph())  # back to empty is a change
        await wait_seq(client, 2)
        observer.report(RawGraph())
        await asyncio.sleep(3 * THROTTLE)
        assert (await (await client.get("/api/snapshot")).json())["seq"] == 2

    run(scenario)


def test_f19_inbound_is_discarded():
    async def scenario(client, observer):
        ws = await client.ws_connect("/ws")
        await next_snapshot(ws)
        await ws.send_str("hello")
        observer.report(SMALL[0][1])
        snap = await next_snapshot(ws)
        assert snap["seq"] == 1 and not ws.closed
        await ws.close()

    run(scenario)


def test_f20_static_files_and_build_hint(tmp_path):
    web_dir = tmp_path / "dist"
    web_dir.mkdir()
    (tmp_path / "secret.txt").write_text("outside")

    async def scenario(client, observer):
        resp = await client.get("/")
        assert resp.status == 200 and await resp.text() == BUILD_HINT
        (web_dir / "index.html").write_text("<p>roslurk</p>")
        (web_dir / "app.js").write_text("1")
        assert await (await client.get("/")).text() == "<p>roslurk</p>"
        assert await (await client.get("/app.js")).text() == "1"
        assert (await client.get("/missing.js")).status == 404
        resp = await client.get(URL("/%2E%2E/secret.txt", encoded=True))
        assert resp.status == 404, await resp.text()

    run(scenario, web_dir)


def test_f21_serve_defaults_and_options():
    args = build_parser().parse_args(["serve"])
    assert (args.host, args.port, args.source) == ("127.0.0.1", 8767, "dds")
    args = build_parser().parse_args(["serve", "--host", "0.0.0.0", "--port", "9000"])
    assert (args.host, args.port) == ("0.0.0.0", 9000)


def test_f308_each_socket_keeps_its_requests():
    async def scenario(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await next_snapshot(ws)
        await ws.send_str(watch("/b", "/a"))
        assert entries(await next_text(ws, "rates")) == ["/a", "/b"]
        await ws.send_str(inspect("/a"))
        await ws.send_str("hello")
        await ws.send_str(watch("/c"))
        rates = await next_text(ws, "rates", until=lambda r: entries(r) == ["/a", "/c"])
        assert {e["topic"]: e["state"] for e in rates["topics"]} == {"/a": "waiting", "/c": "waiting"}
        assert not ws.closed
        await ws.close()

    run(scenario, observer=TapObserver())


def test_f310_set_taps_only_when_the_wanted_set_changes():
    async def requests(ws):
        await ws.send_str(watch("/b", "/a"))
        await next_text(ws, "rates", until=lambda r: entries(r) == ["/a", "/b"])
        await ws.send_str(inspect("/a"))
        await ws.send_str("hello")
        await ws.send_str(watch("/c"))
        return await next_text(ws, "rates", until=lambda r: entries(r) == ["/a", "/c"])

    async def tapped(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await requests(ws)
        await asyncio.sleep(2.2 * ROUND)  # two rounds of admit with nothing new
        shown, picked = TapSpec(STRING), TapSpec(STRING, selected=True)
        assert observer.calls == [{"/b": shown, "/a": shown}, {"/a": picked, "/b": shown},
                                  {"/a": picked, "/c": shown, "/b": shown}]
        await ws.close()

    run(tapped, observer=TapObserver())

    for observer, options in ((TapObserver(), {"subscribe": False}), (ManualObserver(), {})):
        async def untapped(client, observer):
            observer.report(ABC)
            await wait_seq(client, 1)
            ws = await client.ws_connect("/ws")
            rates = await requests(ws)
            assert rates["subscribing"] is False and rates["subscribed"] == 0
            assert {e["state"] for e in rates["topics"]} == {"off"}
            assert getattr(observer, "calls", []) == []
            await ws.close()

        run(untapped, observer=observer, **options)


def tap(hz, size=24, matched=1):
    return TapState(hz, (hz or 0) * size, size, 5, matched, (), 0.0)


def test_f311_rates_once_per_second_and_at_once_after_a_request():
    # The first round comes 0.2 s after the first request, later than half a round of 0.25 s, so a reply within half
    # a round is the reply at once and not the round's.
    round_ = 0.25  # s

    def counting(rates):
        return rates["topics"][0]["state"] == "counting"

    async def scenario(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        observer.taps = TapReport(0.5, {"/a": tap(10.0), "/b": tap(None), "/c": tap(50.0, 120)})
        first, second = await client.ws_connect("/ws"), await client.ws_connect("/ws")
        loop = asyncio.get_running_loop()
        sent = loop.time()
        await first.send_str(watch("/b", "/a"))
        at_once = await next_text(first, "rates", timeout=0.5 * round_)
        assert loop.time() - sent < 0.5 * round_
        await second.send_str(watch("/c"))
        await next_text(second, "rates", timeout=0.5 * round_)
        later = await next_text(first, "rates", timeout=1.2 * round_, until=counting)
        other = await next_text(second, "rates", timeout=1.2 * round_, until=counting)
        assert list(at_once) == ["type", "schema", "subscribing", "subscribed", "budget", "used", "topics"]
        assert later["budget"] == {"msgs": 5000, "bytes": 4000000, "readers": 200}
        assert later["subscribing"] is True and later["subscribed"] == 3
        assert later["topics"] == [
            {"topic": "/a", "state": "counting", "hz": 10.0, "bytes_per_s": 240, "matched": 1},
            {"topic": "/b", "state": "waiting", "hz": None, "bytes_per_s": None, "matched": 1},
        ]
        assert other["topics"] == [{"topic": "/c", "state": "counting", "hz": 50.0, "bytes_per_s": 6000, "matched": 1}]
        assert later["used"] == {"msgs": 60.0, "bytes": 6240}
        await first.close()
        await second.close()

    run(scenario, observer=TapObserver(), rates_every=round_)


def test_f312_one_sample_of_the_newest_and_only_to_the_page_that_selected_it():
    data = (FIXTURES / "samples" / "chatter-0.cdr").read_bytes()

    async def scenario(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        first, second = await client.ws_connect("/ws"), await client.ws_connect("/ws")
        await second.send_str(watch("/c"))
        await first.send_str(inspect("/a"))
        await next_text(first, "rates")
        await next_text(second, "rates")
        state = TapState(1.0, 24.0, 24.0, 3, 1, ("RIHS01_" + "ab" * 32,), 0.0)
        observer.taps = TapReport(1.0, {"/a": state}, {"/a": (3, b"old", None, 0.0)})
        # No await between the two reports: 3 is never read.
        observer.taps = TapReport(1.0, {"/a": state}, {"/a": (7, data, 1796502842.2582041, 1796502842.25947)})
        frames_in = {first: [], second: []}
        loop = asyncio.get_running_loop()
        deadline = loop.time() + 5 * SAMPLE  # five rounds of samples
        while (left := deadline - loop.time()) > 0:
            for ws in (first, second):
                try:
                    msg = await ws.receive(timeout=min(left, SAMPLE / 2))
                except asyncio.TimeoutError:
                    continue
                if msg.type == aiohttp.WSMsgType.BINARY:
                    frames_in[ws].append(msg.data)
        assert len(frames_in[first]) == 1 and frames_in[second] == []
        frame = frames_in[first][0]
        length = int.from_bytes(frame[:4], "big")
        header = json.loads(frame[4:4 + length])
        assert header == {"type": "sample", "schema": 2, "topic": "/a", "ros_type": STRING,
                          "type_hash": "RIHS01_" + "ab" * 32, "received": 7, "size": 24,
                          "sent": 1796502842.258204, "seen": 1796502842.25947}
        assert frame[4 + length:] == data
        await first.close()
        await second.close()

    run(scenario, observer=TapObserver())


def test_f1201_a_selected_status_topic_gets_a_latched_tap_its_definitions_and_samples():
    status, kind = "/fibonacci/_action/status", "action_msgs/msg/GoalStatusArray"
    feedback = "action_tutorials_interfaces/action/Fibonacci_FeedbackMessage"
    graph = frames({"frames": [{"at": 0, "nodes": [
        {"name": "/server", "pubs": {"/fibonacci/_action/feedback": feedback}, "subs": {}},
        {"name": "/client", "pubs": {}, "subs": {"/fibonacci/_action/feedback": feedback}}]}]})[0][1]
    data = bytes.fromhex("00010000") + bytes(4)  # an array with no goal

    async def scenario(client, observer):
        observer.report(graph)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(inspect(status))
        definitions = await next_text(ws, "definitions")
        assert definitions["ros_type"] == kind and kind in definitions["texts"]
        assert observer.calls[-1] == {status: TapSpec(kind, selected=True, latched=True)}
        observer.taps = TapReport(1.0, {status: TapState(None, 0.0, 8.0, 1, 1, (), 0.0)}, {status: (1, data, 5.0, 9.5)})
        msg = await ws.receive(timeout=10 * SAMPLE)
        while msg.type != aiohttp.WSMsgType.BINARY:
            msg = await ws.receive(timeout=10 * SAMPLE)
        length = int.from_bytes(msg.data[:4], "big")
        header = json.loads(msg.data[4:4 + length])
        assert (header["topic"], header["ros_type"], header["sent"], header["seen"]) == (status, kind, 5.0, 9.5)
        assert msg.data[4 + length:] == data
        await ws.close()

    run(scenario, observer=TapObserver())


def test_f324_the_type_the_writer_announces_wins_and_comes_again():
    announced = ((STRING, "string data\n"),)

    async def scenario(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(inspect("/a"))
        first = await next_text(ws, "definitions")
        observer.taps = TapReport(1.0, {}, {}, {STRING: announced})
        later = await next_text(ws, "definitions", timeout=4 * ROUND)
        with pytest.raises((AssertionError, asyncio.TimeoutError)):
            await next_text(ws, "definitions", timeout=3 * ROUND)  # once per page and source
        await ws.close()
        assert (first["source"], first["announced"]) == ("roslurk's built-in set (Humble)", False)
        assert later == {"type": "definitions", "schema": 2, "ros_type": STRING,
                         "source": "the type the writer announces", "texts": {STRING: "string data\n"},
                         "announced": True, "others": []}

    run(scenario, observer=TapObserver())


def test_f1005_the_announced_hash_picks_the_built_in_text_and_a_later_hash_sends_it_again():
    from roslurk.definitions import builtin_text, builtin_types

    kind = "sensor_msgs/msg/Range"
    graph = frames({"frames": [{"at": 0, "nodes": [{"name": "/n", "pubs": {"/range": kind}, "subs": {}}]}]})[0][1]
    announced = next(entry["in"]["jazzy"] for entry in builtin_types()[kind] if "jazzy" in entry["in"])

    async def scenario(client, observer):
        observer.report(graph)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(inspect("/range"))
        first = await next_text(ws, "definitions")
        observer.taps = TapReport(1.0, {"/range": TapState(1.0, 24.0, 24.0, 3, 1, (announced,), 0.0)}, {}, {})
        later = await next_text(ws, "definitions", timeout=4 * ROUND)
        await ws.close()
        assert (first["source"], first["texts"][kind]) == ("roslurk's built-in set (Humble)",
                                                           builtin_text(kind, "humble"))
        assert (later["source"], later["texts"][kind]) == ("roslurk's built-in set (Jazzy, Kilted, Lyrical)",
                                                           builtin_text(kind, "jazzy"))
        assert first["texts"][kind] != later["texts"][kind]

    run(scenario, observer=TapObserver())


def test_f1044_a_define_sends_the_parts_of_a_service_or_action_of_the_graph():
    from roslurk.definitions import builtin_text, builtin_types

    action, service = "nav2_msgs/action/NavigateToPose", "std_srvs/srv/Trigger"
    feedback = action + "_FeedbackMessage"
    graph = frames({"frames": [{"at": 0, "nodes": [{
        "name": "/n", "pubs": {"/go/_action/feedback": feedback}, "subs": {}, "services": {"/stop": service}}]}]})[0][1]
    announced = next(e["in"]["jazzy"] for e in builtin_types()[action + "_Feedback"] if "jazzy" in e["in"])
    hashed = dataclasses.replace(graph, endpoints=tuple(
        dataclasses.replace(e, type_hash=announced) if "feedback" in e.dds_topic else e for e in graph.endpoints))

    async def scenario(client, observer):
        observer.report(hashed)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        for ros_type in ("nav2_msgs/action/Wait", action, service):  # no server of the graph has the first type
            await ws.send_str(json.dumps({"type": "define", "schema": 1, "ros_type": ros_type}))
        got = [await next_text(ws, "definitions") for _ in range(5)]
        with pytest.raises((AssertionError, asyncio.TimeoutError)):
            await next_text(ws, "rates", timeout=3 * ROUND)
        await ws.close()
        assert [message["ros_type"] for message in got] == [
            action + "_Goal", action + "_Result", action + "_Feedback", service + "_Request", service + "_Response"]
        part = got[2]
        assert (part["source"], part["texts"][part["ros_type"]]) == (
            "roslurk's built-in set (Jazzy, Kilted)", builtin_text(part["ros_type"], "jazzy"))
        assert got[4]["texts"] == {service + "_Response": builtin_text(service + "_Response", "humble")}

    run(scenario)


START = Start(None, "dds:5", (Interface("eno1", True), Interface("lo", False)), True, 10, "0.4.0")


class Opener:
    """Build one observer per call, as `serve` builds one per address a page names, and keep them."""

    def __init__(self, kind=ManualObserver):
        self.kind = kind
        self.calls = []
        self.observers = []

    def __call__(self, address):
        self.calls.append(address)
        self.observers.append(self.kind())
        return self.observers[-1]


def serve(scenario, observer=None, **options):
    async def main():
        app = make_app(observer, Path("/nonexistent"), **{**INTERVALS, **NO_HISTORY, **options})
        async with TestClient(TestServer(app)) as client:
            await scenario(client)

    asyncio.run(main())


async def refusal(ws) -> tuple[dict, int]:
    """Read the one `refused` frame of a socket and the code it closes with."""
    msg = await ws.receive(timeout=2)
    assert msg.type == aiohttp.WSMsgType.TEXT, msg
    refused = json.loads(msg.data)
    closing = await ws.receive(timeout=2)
    assert closing.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED), closing
    return refused, ws.close_code


async def silent(ws, seconds=3 * THROTTLE) -> bool:
    try:
        await ws.receive(timeout=seconds)
    except asyncio.TimeoutError:
        return True
    return False


def test_f411_one_hub_per_address_key():
    opener = Opener()

    async def scenario(client):
        a, b = await client.ws_connect("/ws?on=77:lo"), await client.ws_connect("/ws?on=dds:77:lo")
        assert (await next_snapshot(a))["seq"] == 0 and (await next_snapshot(b))["seq"] == 0
        assert opener.calls == [parse_address("77:lo")]
        opener.observers[0].report(SMALL[0][1])
        assert len((await next_snapshot(a))["nodes"]) == 5 and len((await next_snapshot(b))["nodes"]) == 5
        c = await client.ws_connect("/ws?on=78")
        assert (await next_snapshot(c))["nodes"] == []
        opener.observers[0].report(SMALL[1][1])
        assert (await next_snapshot(a))["seq"] == 2 and await silent(c)
        assert len(opener.calls) == 2 and opener.calls[1].domain == 78
        resp = await client.get("/api/snapshot", params={"on": "77:lo"})
        assert resp.status == 200 and (await resp.json())["seq"] == 2
        assert (await client.get("/api/snapshot", params={"on": "79"})).status == 404
        for ws in (a, b, c):
            await ws.close()

    serve(scenario, start=START, opener=opener)
    assert all(observer.stopped for observer in opener.observers)


def test_f416_refusals():
    with pytest.raises(ValueError) as bad:
        parse_address("abc")

    async def systems_list(client):
        refused, code = await refusal(await client.ws_connect("/ws?on=abc"))
        assert (refused, code) == ({"type": "refused", "schema": 1, "address": "abc", "reason": "bad_address",
                                    "held_by": None, "text": str(bad.value)}, 4400)
        refused, code = await refusal(await client.ws_connect("/ws"))
        assert (refused["address"], refused["reason"], code) == ("", "no_address", 4404)
        assert refused["text"] == "this serve opens on the systems list; name an address with ?on="

    serve(systems_list, start=START, opener=Opener())

    async def one_address(client):
        refused, code = await refusal(await client.ws_connect("/ws?on=dds:5"))
        assert (refused["reason"], refused["text"], code) == ("one_address", "this serve shows fake only", 4403)

    serve(one_address, ManualObserver())


def test_f412_a_second_address_on_an_open_domain_is_busy():
    opener = Opener()

    async def scenario(client):
        held = await client.ws_connect("/ws?on=dds:77:lo")
        await next_snapshot(held)
        refused, code = await refusal(await client.ws_connect("/ws?on=77:eno1"))
        assert (refused["reason"], refused["held_by"], code) == ("busy", "dds:77:lo", 4409)
        assert refused["text"] == "domain 77 is open as dds:77:lo in another page"
        assert len(opener.calls) == 1
        await held.close()

    serve(scenario, start=START, opener=opener)


class CountingObserver(ManualObserver):
    """Count the calls to `stop`."""

    def __init__(self):
        super().__init__()
        self.stops = 0

    def stop(self):
        super().stop()
        self.stops += 1


def test_f413_a_named_hub_stops_after_its_linger():
    opener = Opener(CountingObserver)

    async def scenario(client):
        ws = await client.ws_connect("/ws?on=dds:77:lo")
        await next_snapshot(ws)
        await ws.close()
        await asyncio.sleep(0.3)
        assert opener.observers[0].stops == 1
        assert (await client.get("/api/snapshot", params={"on": "77:lo"})).status == 404
        ws = await client.ws_connect("/ws?on=78")
        await next_snapshot(ws)
        await ws.close()
        await asyncio.sleep(0.1)
        again = await client.ws_connect("/ws?on=78")
        await next_snapshot(again)
        await asyncio.sleep(0.3)
        assert len(opener.calls) == 2 and opener.observers[1].stops == 0
        assert (await client.get("/api/snapshot", params={"on": "78"})).status == 200
        await again.close()

    serve(scenario, start=START, opener=opener, linger=0.2)
    start_hub = CountingObserver()

    async def start_stays(client):
        ws = await client.ws_connect("/ws")
        await next_snapshot(ws)
        await ws.close()
        await asyncio.sleep(0.3)
        assert start_hub.stops == 0
        assert (await client.get("/api/snapshot")).status == 200

    serve(start_stays, start_hub, opener=opener, linger=0.2)
    assert start_hub.stops == 1


def test_f420_a_hub_with_no_socket_gives_its_domain_away():
    opener = Opener(CountingObserver)
    start_hub = CountingObserver()

    async def scenario(client):
        named = await client.ws_connect("/ws?on=dds:77:lo")
        assert (await next_snapshot(named))["type"] == "snapshot"
        assert start_hub.stops == 1 and len(opener.calls) == 1
        assert (await client.get("/api/snapshot")).status == 404
        await named.close()
        start = await client.ws_connect("/ws")
        assert (await next_snapshot(start))["type"] == "snapshot"
        assert opener.observers[0].stops == 1 and len(opener.calls) == 2
        assert opener.calls[1] == parse_address("dds:77")
        await start.close()
        await asyncio.sleep(0.4)
        assert opener.observers[1].stops == 0
        assert (await client.get("/api/snapshot")).status == 200
        held = await client.ws_connect("/ws?on=dds:77:lo")
        await next_snapshot(held)
        refused, code = await refusal(await client.ws_connect("/ws"))
        assert (refused["reason"], refused["held_by"], code) == ("busy", "dds:77:lo", 4409)
        await held.close()

    serve(scenario, start_hub, start=Start("dds:77", "dds:0", (), False, 10), opener=opener, linger=0.3,
          busy_wait=0.2)


def test_f421_a_busy_socket_waits_for_the_holder_to_close():
    opener = Opener(CountingObserver)

    async def scenario(client):
        first = await client.ws_connect("/ws?on=dds:77:lo")
        await next_snapshot(first)
        second = await client.ws_connect("/ws?on=77:eno1")
        await asyncio.sleep(0.1)
        await first.close()
        assert (await next_snapshot(second, timeout=0.5))["type"] == "snapshot"
        assert opener.observers[0].stops == 1 and len(opener.calls) == 2
        loop = asyncio.get_running_loop()
        opened = loop.time()
        refused, code = await refusal(await client.ws_connect("/ws?on=77:lo"))
        assert (refused["reason"], refused["held_by"], code) == ("busy", "dds:77:eno1", 4409)
        assert loop.time() - opened >= 0.5
        await second.close()

    serve(scenario, start=START, opener=opener, busy_wait=0.5)


def test_f414_the_caps_hold_across_hubs():
    opener = Opener(TapObserver)

    async def open_hub(client, on, topic, hz):
        ws = await client.ws_connect(f"/ws?on={on}")
        await next_snapshot(ws)
        observer = opener.observers[-1]
        observer.taps = TapReport(0.5, {topic: tap(hz)})
        observer.report(ABC)
        await next_snapshot(ws)
        await ws.send_str(watch(topic))
        await next_text(ws, "rates")
        return ws

    async def scenario(client):
        a = await open_hub(client, "71", "/a", 4000.0)
        b = await open_hub(client, "72", "/b", 2000.0)
        await asyncio.sleep(2.2 * ROUND)  # two rounds of each hub
        rates_a = await next_text(a, "rates", timeout=1.2 * ROUND)
        rates_b = await next_text(b, "rates", timeout=1.2 * ROUND)
        assert rates_a["topics"][0]["state"] == "counting" and rates_b["topics"][0]["state"] == "over_budget"
        for rates in (rates_a, rates_b):
            assert rates["subscribed"] == 1 and abs(rates["used"]["msgs"] - 4000) < 1, rates
            assert rates["budget"] == {"msgs": 5000, "bytes": 4000000, "readers": 200}
        await a.close()
        await b.close()

    serve(scenario, start=START, opener=opener, budget=Budget(5000, 4_000_000, 200))


START_EXAMPLE = (
    '{"type":"start","schema":1,"address":null,"shell":"dds:5","interfaces":[{"name":"eno1","physical":true},'
    '{"name":"lo","physical":false}],"scan":true,"scan_seconds":10,"version":"0.4.0"}'
)
SCAN_FIXTURE = (FIXTURES / "scan_networks.json").read_text(encoding="utf-8")


def test_f410_start():
    async def fake(client):
        start = await (await client.get("/api/start")).json()
        assert (start["type"], start["address"], start["scan"]) == ("start", "fake", False)
        assert start["version"] == installed_version()

    serve(fake, ManualObserver())

    async def systems_list(client):
        resp = await client.get("/api/start")
        assert resp.status == 200 and await resp.text() == START_EXAMPLE

    serve(systems_list, start=START)


def test_f415_one_scan_for_concurrent_requests():
    import sys

    from roslurk import cli

    calls = []

    async def scanner(report):
        calls.append(1)
        await asyncio.sleep(0.1)
        return SCAN_FIXTURE

    async def shared(client):
        first, second = await asyncio.gather(client.get("/api/scan"), client.get("/api/scan"))
        texts = [await first.text(), await second.text()]
        assert (first.status, second.status, len(calls)) == (200, 200, 1) and texts == [SCAN_FIXTURE] * 2
        assert (await client.get("/api/scan")).status == 200 and len(calls) == 2

    serve(shared, start=START, scanner=scanner)

    async def broken(report):
        raise RuntimeError("roslurk: the scan broke")

    async def failed(client):
        resp = await client.get("/api/scan")
        assert resp.status == 502 and "roslurk: the scan broke" in await resp.text()

    serve(failed, start=START, scanner=broken)

    async def off(client):
        resp = await client.get("/api/scan")
        assert (resp.status, await resp.text()) == (503, "scan is off for this serve")

    serve(off, start=START)
    assert cli.scan_command(10, 4242) == [
        sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds", "10", "--drop-pid", "4242"]


def test_f417_env():
    with pytest.raises(ValueError) as bad:
        parse_address("abc")

    async def scenario(client):
        resp = await client.get("/api/env", params={"on": "77:lo"})
        assert (resp.status, await resp.text()) == (200, "export ROS_DOMAIN_ID=77\n")
        resp = await client.get("/api/env", params={"on": "abc"})
        assert (resp.status, await resp.text()) == (400, str(bad.value))

    serve(scenario, start=START, env=lambda address: "export ROS_DOMAIN_ID=77\n")


def test_f1121_a_zenoh_address_opens_its_own_hub_beside_a_dds_hub_of_its_domain():
    opener = Opener()

    async def scenario(client):
        held = await client.ws_connect("/ws?on=dds:80")
        await next_snapshot(held)
        first = await client.ws_connect("/ws?on=zenoh:80:127.0.0.1:17447")
        second = await client.ws_connect("/ws?on=zenoh:80:127.0.0.1:17448")
        assert (await next_snapshot(first))["type"] == "snapshot" and (await next_snapshot(second))["type"] == "snapshot"
        assert [format_address(a) for a in opener.calls] == [
            "dds:80", "zenoh:80:127.0.0.1:17447", "zenoh:80:127.0.0.1:17448"]
        assert not any(observer.stopped for observer in opener.observers)
        refused, code = await refusal(await client.ws_connect("/ws?on=dds:80:lo"))
        assert (refused["reason"], refused["held_by"], code) == ("busy", "dds:80", 4409)
        resp = await client.get("/api/env", params={"on": "zenoh:80:robot-pc"})
        text = await resp.text()
        assert resp.status == 200 and "export RMW_IMPLEMENTATION=rmw_zenoh_cpp\n" in text and "tcp/robot-pc:7447" in text
        for ws in (held, first, second):
            await ws.close()

    serve(scenario, start=START, opener=opener, env=lambda address: env_text(address, {}))


def test_f1121_the_spellings_of_one_router_open_one_hub():
    opener = Opener()

    async def scenario(client):
        pages = [await client.ws_connect(f"/ws?on={text}") for text in (
            "zenoh:80:127.0.0.1:17447", "zenoh:80:127.0.0.1:017447", "zenoh:80", "zenoh:80:127.0.0.1:7447")]
        for page in pages:
            assert (await next_snapshot(page))["type"] == "snapshot"
        assert [format_address(a) for a in opener.calls] == ["zenoh:80:127.0.0.1:17447", "zenoh:80"]
        for page in pages:
            await page.close()

    serve(scenario, start=START, opener=opener)


def test_child_scanner_answers_only_a_scan_message():
    import sys

    from roslurk.server import ScanFailed, child_scanner

    python = sys.executable

    async def main():
        reports = []
        assert await child_scanner([python, "-c", "print('{\"type\":\"scan\"}')"], 1)(reports.append) == (
            '{"type":"scan"}')
        assert reports == []
        cases = [
            ([python, "-c", "import sys; print('roslurk: no', file=sys.stderr); sys.exit(2)"], 1,
             ["the scan exited with code 2", "roslurk: no"]),
            ([python, "-c", "print('hello')"], 1, ["the scan printed no scan message"]),
            ([python, "-c", "import time; time.sleep(30)"], 0.3 - 30, ["the scan did not end within 0.3 s"]),
        ]
        for command, seconds, lines in cases:
            with pytest.raises(ScanFailed) as failed:
                await child_scanner(command, seconds)(reports.append)
            assert str(failed.value).splitlines() == lines

    asyncio.run(main())


class FailingObserver(ManualObserver):
    """Fail at start, as a Cyclone domain that refuses a second config does."""

    def start(self, on_change):
        raise RuntimeError("DDS_RETCODE_PRECONDITION_NOT_MET")


def test_an_observer_that_fails_to_start_holds_no_domain():
    kinds = iter([FailingObserver, ManualObserver])
    opener = Opener(lambda: next(kinds)())

    async def scenario(client):
        refused, code = await refusal(await client.ws_connect("/ws?on=77:lo"))
        assert (refused["reason"], code) == ("bad_address", 4400)
        assert refused["text"] == "cannot open dds:77:lo: DDS_RETCODE_PRECONDITION_NOT_MET"
        ws = await client.ws_connect("/ws?on=77:eno1")
        assert (await next_snapshot(ws))["seq"] == 0
        await ws.close()

    serve(scenario, start=START, opener=opener)


def test_f518_serve_sends_the_doctor_message_after_each_snapshot():
    from roslurk.doctor import CHECKS, diagnose
    from roslurk.fake_observer import FakeObserver
    from roslurk.model import from_wire
    from roslurk.messages import doctor_json
    from roslurk.query import index

    def expected(snapshot_text: str) -> dict:
        snapshot = from_wire(snapshot_text)
        return json.loads(doctor_json(diagnose(snapshot, CHECKS, show_hidden=True), index(snapshot)))

    async def frames_of(ws, count: int) -> list[str]:
        out = []
        for _ in range(count):
            msg = await ws.receive(timeout=2)
            assert msg.type == aiohttp.WSMsgType.TEXT, msg
            out.append(msg.data)
        return out

    async def fake(client, observer):
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        snapshot, doctor = await frames_of(ws, 2)
        assert json.loads(doctor) == expected(snapshot)
        found = [(f["check"], f["subject"]) for f in json.loads(doctor)["findings"]]
        assert found == [("types", "/scan"), ("near-name", "/joint_state"), ("dead-end", "/joint_state"),
                         ("dead-end", "/joint_states")]
        await ws.close()

    class Fake(FakeObserver):
        stopped = False

        def stop(self):
            super().stop()
            self.stopped = True

    run(fake, observer=Fake(FIXTURES / "scenario_doctor.json"))

    async def manual(client, observer):
        ws = await client.ws_connect("/ws")
        snapshot, doctor = await frames_of(ws, 2)
        assert json.loads(snapshot)["seq"] == 0 and json.loads(doctor) == expected(snapshot)
        observer.report(SMALL[0][1])
        snapshot, doctor = await frames_of(ws, 2)
        assert json.loads(snapshot)["seq"] == 1 and json.loads(doctor) == expected(snapshot)
        second = await client.ws_connect("/ws")
        assert await frames_of(second, 2) == [snapshot, doctor]
        await ws.close()
        await second.close()

    run(manual)


class Clock:
    """Give the time a test sets, in seconds since 1970, as the hub's wall clock."""

    def __init__(self, now: float = 1795456413.0):
        self.now = now

    def __call__(self) -> float:
        return self.now


async def texts(ws, count: int) -> list[dict]:
    """Read `count` frames that must all be text, parsed."""
    out = []
    for _ in range(count):
        msg = await ws.receive(timeout=2)
        assert msg.type == aiohttp.WSMsgType.TEXT, msg
        out.append(json.loads(msg.data))
    return out


def test_f807_each_hub_adds_each_numbered_snapshot_to_its_history():
    from roslurk.changes import diff

    clock = Clock()

    async def scenario(client, observer):
        for seq, frame in enumerate((SMALL[0][1], SMALL[1][1], SMALL[0][1]), 1):
            clock.now += 10
            observer.report(frame)
            await wait_seq(client, seq)
        ws = await client.ws_connect("/ws")
        history = (await texts(ws, 3))[2]
        assert history["type"] == "history"
        assert [(e["seq"], e["time"]) for e in history["entries"]] == [
            (1, 1795456423.0), (2, 1795456433.0), (3, 1795456443.0)]
        frame_1, frame_2 = (assemble(raw, FAKE_SOURCE, 0) for raw in (SMALL[0][1], SMALL[1][1]))
        assert [c["key"] for c in history["entries"][1]["changes"]] == [c.key for c in diff(frame_1, frame_2)]
        await ws.close()

    run(scenario, history=1000, clock=clock)

    async def none(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        assert [m["type"] for m in await texts(ws, 2)] == ["snapshot", "doctor"]
        assert await silent(ws)
        await ws.close()

    run(none, history=0, clock=clock)


def test_f807_serve_history_sets_the_count_of_every_hub(monkeypatch):
    from roslurk import server
    from roslurk.cli import main

    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append(options))
    fake = ["serve", "--source", "fake:tests/fixtures/scenario_small.json"]
    assert main(fake) == 0 and main([*fake, "--history", "5"]) == 0 and main([*fake, "--history", "0"]) == 0
    assert [options["history"] for options in runs] == [1000, 5, 0]


def test_f808_a_new_socket_gets_the_history_and_every_socket_each_change():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        snapshot, doctor, history = await texts(ws, 3)
        assert (snapshot["type"], doctor["type"], history["type"]) == ("snapshot", "doctor", "history")
        assert [e["seq"] for e in history["entries"]] == [1] and history["limit"] == 1000
        observer.report(SMALL[1][1])
        snapshot, doctor, changes = await texts(ws, 3)
        assert (snapshot["type"], snapshot["seq"], doctor["type"]) == ("snapshot", 2, "doctor")
        assert (changes["type"], changes["seq"], changes["counts"]) == (
            "changes", 2, {"added": 2, "removed": 0, "changed": 0})
        assert changes["time"] is not None and changes["hidden"] == 0
        await ws.close()

    run(scenario, history=1000)

    async def none(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        assert [m["type"] for m in await texts(ws, 2)] == ["snapshot", "doctor"]
        observer.report(SMALL[1][1])
        assert [m["type"] for m in await texts(ws, 2)] == ["snapshot", "doctor"]
        assert await silent(ws)
        await ws.close()

    run(none, history=0)


def test_f809_a_past_snapshot_and_its_findings_answer_by_number():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        observer.report(SMALL[1][1])
        await wait_seq(client, 2)
        first = await client.get("/api/snapshot?seq=1")
        assert first.status == 200 and len((await first.json())["nodes"]) == 5
        assert len((await (await client.get("/api/snapshot?seq=2")).json())["nodes"]) == 6
        for missing in ("9", "x", "-1"):
            assert (await client.get(f"/api/snapshot?seq={missing}")).status == 404
        newest = await (await client.get("/api/snapshot")).json()
        assert newest["seq"] == 2
        doctor = await client.get("/api/doctor?seq=1")
        assert doctor.status == 200
        message = await doctor.json()
        assert message["type"] == "doctor" and message["source"] == {"transport": "fake", "domain": None}
        assert (await client.get("/api/doctor?seq=9")).status == 404
        assert (await (await client.get("/api/doctor")).json())["type"] == "doctor"
        assert (await client.get("/api/snapshot?on=dds:99&seq=1")).status == 404

        # A snapshot with other findings: each seq answers its own, not the newest.
        ((_, clash),) = load_scenario(FIXTURES / "scenario_doctor.json")
        observer.report(clash)
        await wait_seq(client, 3)

        async def findings(query):
            return [(f["check"], f["subject"]) for f in (await (await client.get(f"/api/doctor{query}")).json())["findings"]]

        first, third = await findings("?seq=1"), await findings("?seq=3")
        assert first == [("dead-end", "/rosout")] and first != third and ("types", "/scan") in third
        assert await findings("") == third

    run(scenario, history=1000)


def test_c802_one_flush_with_the_history_on_is_fast(budget_scale):
    from roslurk.model import RawGraph as Raw
    from roslurk.server import DEFAULT_BUDGET, _Hub, _Ledger

    (_, whole), = load_scenario(FIXTURES / "scenario_300.json")
    gone = whole.participants[0].guid
    less = Raw(tuple(p for p in whole.participants if p.guid != gone),
               tuple(e for e in whole.endpoints if e.participant_guid != gone),
               tuple(c for c in whole.node_claims if c.participant_guid != gone))

    async def main():
        hub = _Hub(ManualObserver(), None, _Ledger(DEFAULT_BUDGET))
        spent = 0.0
        for run_number in range(11):
            hub.on_raw(less if run_number % 2 else whole)
            hub.cancel()
            start = time.perf_counter()
            hub.flush()
            if run_number:  # The first flush has no snapshot before it to diff.
                spent += time.perf_counter() - start
        return spent * 100, len(hub.history.entries)  # 10 runs: seconds to mean milliseconds

    mean_ms, kept = asyncio.run(main())
    print(f"C802: one hub flush of scenario_300.json with the history on took {mean_ms:.1f} ms, mean of 10")
    assert kept == 11
    assert mean_ms < 50 * budget_scale


def _process(index: int, host: str, pid: int, name: str) -> tuple[RawParticipant, RawNodeClaim]:
    """Give one participant on `host` with `pid`, and its claim of the node `/stale/<name>`."""
    guid = bytes.fromhex(f"0110{index:028x}")
    properties = (("__Hostname", host), ("__Pid", str(pid)), ("__ProcessName", name))
    return RawParticipant(guid, properties), RawNodeClaim(guid, "/stale", name, frozenset())


def _three_processes() -> RawGraph:
    """Two participants on `this-host`, PIDs 11 and 12, and one on `other-host`, PID 13; a fourth here, PID 14."""
    made = [_process(1, "this-host", 11, "a"), _process(2, "this-host", 12, "b"), _process(3, "other-host", 13, "c"),
            _process(4, "this-host", 14, "d")]
    return RawGraph(tuple(p for p, _ in made), (), tuple(c for _, c in made))


def test_f810_the_stale_look_marks_a_local_participant_whose_pid_it_saw_alive_and_no_longer_sees():
    from roslurk.stale import Processes, StaleLook

    alive = {11: True, 12: True, 13: True, 14: False}
    snapshot = assemble(_three_processes(), FAKE_SOURCE, 1)
    ids = {p.process_name: p.id for p in snapshot.participants}
    look = StaleLook(Processes("this-host", alive.__getitem__))
    assert not look.look(snapshot, 100.0, None) and look.stale == frozenset() and look.notes == ()
    alive[12] = False
    assert look.look(snapshot, 101.0, None)
    assert look.stale == {ids["b"]}
    (note,) = look.notes
    assert (note.time, note.participant, note.nodes, note.label) == (101.0, ids["b"], ("/stale/b",), "b[12] on this-host")
    alive[13] = False  # another host's PID table says nothing of this host's processes
    assert not look.look(snapshot, 102.0, None) and look.stale == {ids["b"]}
    assert ids["d"] not in look.stale  # PID 14 was never seen alive, so it is never trusted
    # A participant that leaves goes from both sets; its note stays while the history holds an older entry.
    gone = dataclasses.replace(snapshot, participants=tuple(p for p in snapshot.participants if p.id != ids["b"]))
    assert look.look(gone, 103.0, 100.5) and look.stale == frozenset() and look.notes == (note,)
    assert look.look(gone, 104.0, 101.5) and look.notes == ()


def test_f810_a_hub_sends_stale_when_the_set_changes_and_to_a_new_socket():
    from roslurk.stale import Processes

    alive = {11: True, 12: True, 13: True, 14: True}

    async def scenario(client, observer):
        observer.report(_three_processes())
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        assert [m["type"] for m in await texts(ws, 3)] == ["snapshot", "doctor", "history"]
        await asyncio.sleep(3 * ROUND)  # Each PID is seen alive at least once.
        alive[12] = False
        stale = await next_text(ws, "stale")
        assert stale["source"] == {"transport": "fake", "domain": None}
        (participant,) = stale["participants"]
        assert [(n["participant"], n["nodes"], n["label"]) for n in stale["notes"]] == [
            (participant, ["/stale/b"], "b[12] on this-host")]
        late = await client.ws_connect("/ws")
        assert [m["type"] for m in await texts(late, 4)] == ["snapshot", "doctor", "history", "stale"]
        await ws.close()
        await late.close()

    run(scenario, history=1000, processes=Processes("this-host", lambda pid: alive[pid]))


def test_f810_a_fake_source_ends_the_processes_of_its_scenario(fixtures_dir):
    from roslurk.fake_observer import FakeObserver

    now = [0.0]
    observer = FakeObserver(fixtures_dir / "scenario_stale.json", clock=lambda: now[0])
    observer.start(lambda graph: None, thread=False)
    assert observer.processes.host == "fake-host"
    ended = {int(pid): at for pid, at in json.loads((fixtures_dir / "scenario_stale.json").read_text())["ended"].items()}
    ((pid, at),) = ended.items()
    assert observer.processes.alive(pid) and observer.processes.alive(pid + 1)
    now[0] = at
    assert not observer.processes.alive(pid) and observer.processes.alive(pid + 1)


def test_f811_serve_record_names_a_new_file_and_needs_one_address(tmp_path, monkeypatch, capsys):
    from roslurk import server
    from roslurk.cli import main

    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append(options))
    monkeypatch.delenv("CYCLONEDDS_URI", raising=False)
    new = tmp_path / "new.ndjson"
    assert main(["serve", "--on", "71", "--record", str(new)]) == 0
    assert runs[-1]["record"] == str(new) and not new.exists()  # serve writes it once its start hub starts
    old = tmp_path / "old.ndjson"
    old.write_text("kept\n")
    capsys.readouterr()
    assert main(["serve", "--on", "71", "--record", str(old)]) == 2
    assert capsys.readouterr().err == f"roslurk: {old} exists; name a new file\n" and old.read_text() == "kept\n"
    for argv in (["serve", "--record", "f"], ["serve", "--source", "fake:tests/fixtures/scenario_small.json", "--record", "f"]):
        assert main(argv) == 2
        assert len(capsys.readouterr().err.splitlines()) == 1
    assert len(runs) == 1


def test_f811_the_start_hub_writes_one_recording_line_and_one_frame_per_snapshot(tmp_path):
    from roslurk.feed import read_recording

    path = tmp_path / "run.ndjson"
    clock = Clock()

    async def scenario(client, observer):
        for seq, frame in enumerate((SMALL[0][1], SMALL[1][1]), 1):
            clock.now += 10
            observer.report(frame)
            await wait_seq(client, seq)

    run(scenario, history=1000, clock=clock, record=str(path))
    head = json.loads(path.read_text().splitlines()[0])
    assert (head["type"], head["source"], head["address"], head["started"]) == (
        "recording", {"transport": "fake", "domain": None}, None, 1795456413.0)
    assert [(t, s.seq, len(s.nodes)) for t, s in read_recording(path)] == [(1795456423.0, 1, 5), (1795456433.0, 2, 6)]


def test_f812_serve_from_a_recording_opens_no_observer_and_fills_the_history(tmp_path):
    from roslurk.feed import read_recording
    from roslurk.messages import frame_json, recording_json
    from roslurk.model import to_wire

    frame_1, frame_2 = (assemble(raw, FAKE_SOURCE, seq) for seq, (_, raw) in enumerate(SMALL, 1))
    path = tmp_path / "run.ndjson"
    head = recording_json(FAKE_SOURCE, "dds:71", 1795456410.0)
    path.write_text("\n".join([head, frame_json(to_wire(frame_1), 1795456411.5), frame_json(to_wire(frame_2), 1795456414.25)]) + "\n")

    def opener(address):
        raise AssertionError(f"serve --from opened an observer for {address}")

    async def main():
        app = make_app(None, Path("/nonexistent"), **INTERVALS, opener=opener, replay=(head, read_recording(path)))
        async with TestClient(TestServer(app)) as client:
            ws = await client.ws_connect("/ws")
            snapshot, doctor, history, recording = await texts(ws, 4)
            assert (snapshot["seq"], len(snapshot["nodes"]), doctor["type"]) == (2, 6, "doctor")
            assert [(e["seq"], e["time"]) for e in history["entries"]] == [(1, 1795456411.5), (2, 1795456414.25)]
            assert recording == json.loads(head)
            first = await client.get("/api/snapshot?seq=1")
            assert await first.text() == to_wire(frame_1)
            start = await (await client.get("/api/start")).json()
            assert (start["address"], start["scan"]) == ("dds:71", False)
            await ws.close()

    asyncio.run(main())


def test_f812_serve_from_reads_the_file_and_refuses_on(tmp_path, monkeypatch, capsys):
    from roslurk import server
    from roslurk.cli import main
    from roslurk.messages import frame_json, recording_json
    from roslurk.model import to_wire

    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append((observer, options)))
    path = tmp_path / "run.ndjson"
    head = recording_json(FAKE_SOURCE, None, 1.0)
    path.write_text(head + "\n" + frame_json(to_wire(assemble(SMALL[0][1], FAKE_SOURCE, 1)), 2.0) + "\n")
    assert main(["serve", "--from", str(path)]) == 0
    observer, options = runs[-1]
    assert observer is None and options["opener"] is None and options["scanner"] is None
    assert options["replay"][0] == head and [t for t, _ in options["replay"][1]] == [2.0]
    capsys.readouterr()
    assert main(["serve", "--from", str(path), "--on", "71"]) == 2
    assert main(["serve", "--from", str(tmp_path / "none.ndjson")]) == 2
    assert len(capsys.readouterr().err.splitlines()) == 2 and len(runs) == 1


def test_f810_pid_alive_reads_a_zombie_and_a_reaped_child_as_ended():
    import os
    import subprocess
    from pathlib import Path

    from roslurk.host import pid_alive

    assert pid_alive(os.getpid())
    child = subprocess.Popen(["true"])
    deadline = time.monotonic() + 5
    stat = Path(f"/proc/{child.pid}/stat")
    while stat.read_text().rpartition(")")[2].split()[0] != "Z":  # Not reaped yet: the child is a zombie.
        assert time.monotonic() < deadline, "the child did not end within 5 s"
        time.sleep(0.01)
    assert not pid_alive(child.pid)
    child.wait()
    assert not pid_alive(child.pid)


def free_port() -> int:
    import socket

    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        return probe.getsockname()[1]


def on_port(scenario, listen: int, **options):
    """Run `scenario(client)` against an app served on port `listen`, built with `options` beside the short intervals."""
    async def main():
        app = make_app(ManualObserver(), Path("/nonexistent"), **{**INTERVALS, **NO_HISTORY, **options})
        async with TestClient(TestServer(app, port=listen)) as client:
            await scenario(client)

    asyncio.run(main())


async def raw_status(port: int, head: str) -> tuple[int, str]:
    """Send one raw HTTP/1.0 request head and return the answer's status and body."""
    reader, writer = await asyncio.open_connection("127.0.0.1", port)
    writer.write(head.encode() + b"\r\n\r\n")
    answer = await reader.read()
    writer.close()
    status_line, _, rest = answer.decode().partition("\r\n")
    return int(status_line.split()[1]), rest.partition("\r\n\r\n")[2]


def test_f951_only_a_host_this_serve_listens_on_passes():
    from roslurk.server import HOST_REFUSED

    port = free_port()

    async def status(client, host):
        response = await client.get("/api/start", headers={"Host": host})
        return response.status, await response.text()

    async def loopback(client):
        for host in (f"127.0.0.1:{port}", f"LOCALHOST:{port}", f"[::1]:{port}"):
            assert (await status(client, host))[0] == 200, host
        for host in (f"evil.test:{port}", "127.0.0.1:1", f"192.168.1.5:{port}", f"127.0.0.1.evil.test:{port}",
                     f"::1:{port}", "127.0.0.1", "127.0.0.1:" + "9" * 5000, f"127.0.0.1:{port}:{port}", f"[::1:{port}"):
            assert await status(client, host) == (403, HOST_REFUSED), host
        assert await raw_status(port, "GET /api/start HTTP/1.0") == (403, HOST_REFUSED)
        assert await raw_status(port, f"GET /api/start HTTP/1.0\r\nHost: 127.0.0.1:{port}") == (200, await (
            await client.get("/api/start")).text())
        assert (await client.get("/index.html", headers={"Host": f"evil.test:{port}"})).status == 403

    on_port(loopback, port)
    on_port(loopback, port, port=port)

    async def wildcard(client):
        for host in (f"127.0.0.1:{port}", f"192.168.1.5:{port}", f"[fe80::1]:{port}"):
            assert (await status(client, host))[0] == 200, host
        for host in (f"robot.local:{port}", "192.168.1.5:1", f"fe80::1:{port}", f"[robot.local]:{port}"):
            assert (await status(client, host))[0] == 403, host

    on_port(wildcard, port, host="0.0.0.0", port=port)
    on_port(wildcard, port, host="::", port=port)

    async def named(client):
        assert (await status(client, f"10.1.2.3:{port}"))[0] == 200
        assert (await status(client, f"localhost:{port}"))[0] == 200
        assert (await status(client, f"192.168.1.5:{port}"))[0] == 403

    on_port(named, port, host="10.1.2.3", port=port)

    async def ipv6(client):
        assert (await status(client, f"[FD00::5]:{port}"))[0] == 200
        assert (await status(client, f"[fd00::6]:{port}"))[0] == 403

    on_port(ipv6, port, host="fd00::5", port=port)


def test_f952_a_socket_only_from_its_own_origin_and_api_only_to_its_own_pages():
    from roslurk.server import ORIGIN_REFUSED, SITE_REFUSED

    async def scenario(client, observer):
        own = f"http://127.0.0.1:{client.port}"
        for origin in (own, own.upper(), None):
            ws = await client.ws_connect("/ws", origin=origin)
            assert (await next_snapshot(ws))["seq"] == 0
            await ws.close()
        for origin in ("http://evil.test", f"http://localhost:{client.port}", f"https://127.0.0.1:{client.port}",
                       "null"):
            with pytest.raises(aiohttp.WSServerHandshakeError) as refused:
                await client.ws_connect("/ws", origin=origin)
            assert refused.value.status == 403, origin
        response = await client.get("/ws", headers={"Origin": "http://evil.test"})
        assert (response.status, await response.text()) == (403, ORIGIN_REFUSED)
        for site, expected in (("same-origin", 200), ("none", 200), ("cross-site", 403), ("same-site", 403),
                               ("Same-Origin", 200), (None, 200)):
            headers = {} if site is None else {"Sec-Fetch-Site": site}
            for path in ("/api/snapshot", "/api/start"):
                response = await client.get(path, headers=headers)
                assert response.status == expected, (path, site)
                if expected == 403:
                    assert await response.text() == SITE_REFUSED
        files = await client.get("/index.html", headers={"Sec-Fetch-Site": "cross-site"})
        assert (files.status, await files.text()) == (200, BUILD_HINT)  # The files route takes the Host check only.

    run(scenario)


def test_f953_a_network_bind_warns_on_standard_error(monkeypatch, capsys):
    from roslurk import server

    monkeypatch.setattr(server.web, "run_app", lambda app, **options: None)
    monkeypatch.setattr(server, "listen", lambda host, port: [])  # A test binds no address it does not own.
    for host in ("127.0.0.1", "localhost", "::1", "127.0.0.2"):
        server.run(None, host, 8767, label="systems list")
        out, err = capsys.readouterr()
        assert out == f"roslurk: systems list, http://{host}:8767\n" and err == "", host
    for host in ("0.0.0.0", "192.168.1.5", "::", "robot.local"):
        server.run(None, host, 8767, label="systems list")
        err = capsys.readouterr().err
        assert err == (f"roslurk: serve listens on {host} with no login; anyone who can reach port 8767 can read the "
                       "graph, subscribe to its topics and call its services\n"), host
        assert err.isascii()


def test_f954_a_socket_pings_and_refuses_a_frame_over_the_page_message_cap():
    from roslurk.messages import PAGE_TEXT_MAX

    async def pings(client, observer):
        ws = await client.ws_connect("/ws", autoping=False)
        kinds = []
        while aiohttp.WSMsgType.PING not in kinds:
            kinds.append((await ws.receive(timeout=0.5)).type)
        assert kinds[:2] == [aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.TEXT]
        await ws.close()

    run(pings, heartbeat=0.2)

    async def caps(client, observer):
        ws = await client.ws_connect("/ws")
        await next_snapshot(ws)
        await ws.send_str(watch("/" + "a" * (PAGE_TEXT_MAX - 64)))  # A page message just under the cap is read.
        assert not ws.closed
        await ws.send_str("x" * (PAGE_TEXT_MAX + 1))
        closing = await ws.receive(timeout=1.0)
        assert closing.type in (aiohttp.WSMsgType.CLOSE, aiohttp.WSMsgType.CLOSED) and ws.close_code == 1009

    run(caps)


class HeldSocket:
    """A socket stub whose sends wait until the test lets them go, and which records what it sent and its close."""

    def __init__(self):
        self.sent: list[str] = []
        self.gate = asyncio.Event()
        self.closed_with: tuple[int, bytes] | None = None

    async def send_str(self, data: str) -> None:
        await self.gate.wait()
        self.sent.append(data)

    async def close(self, *, code: int, message: bytes) -> None:
        self.closed_with = (code, message)


def test_f955_an_outbox_keeps_the_newest_frame_of_a_kind_and_every_changes_frame():
    from roslurk.server import CHANGES_BACKLOG, _Outbox

    async def main():
        socket = HeldSocket()
        tasks: set[asyncio.Task] = set()

        def spawn(coroutine):
            task = asyncio.create_task(coroutine)
            tasks.add(task)
            return task

        outbox = _Outbox(socket, spawn)
        outbox.put("snapshot", "snapshot 1")
        await asyncio.sleep(0)  # The send task takes snapshot 1 and waits on the gate.
        for kind, data in (("doctor", "doctor 1"), ("changes", "changes 1"), ("snapshot", "snapshot 2"),
                           ("rates", "rates 1"), ("rates", "rates 2"), ("history", "history"),
                           ("doctor", "doctor 2"), ("definitions std_msgs/msg/String", "string 1"),
                           ("definitions std_msgs/msg/Int8", "int 1"), ("definitions std_msgs/msg/String", "string 2"),
                           ("changes", "changes 2")):
            outbox.put(kind, data)
        socket.gate.set()
        await asyncio.wait_for(asyncio.gather(*tasks), 1.0)
        assert socket.sent == ["snapshot 1", "doctor 2", "changes 1", "snapshot 2", "rates 2", "history", "string 2",
                               "int 1", "changes 2"]
        assert socket.closed_with is None

        socket.gate.clear()
        socket.sent.clear()
        outbox.put("changes", "changes 0")
        await asyncio.sleep(0)  # In flight: it counts no more as waiting.
        for number in range(1, CHANGES_BACKLOG + 1):
            outbox.put("changes", f"changes {number}")
        outbox.put("snapshot", "snapshot 3")
        assert socket.closed_with is None
        outbox.put("changes", "changes over")
        await asyncio.sleep(0)
        assert socket.closed_with == (1013, b"slow reader")
        outbox.put("changes", "changes after")
        socket.gate.set()
        await asyncio.wait_for(asyncio.gather(*tasks), 1.0)
        assert socket.sent == ["changes 0"]

    asyncio.run(main())


def test_f955_a_page_that_stops_reading_is_closed_and_its_next_socket_gets_the_history(monkeypatch):
    from roslurk import server

    sockets: list = []  # the server's sockets, in the order of their first send
    hold = asyncio.Event()
    release = asyncio.Event()
    sent = server._send

    async def send(ws, data):
        if ws not in sockets:
            sockets.append(ws)
        if ws is sockets[0] and hold.is_set():
            await release.wait()  # The first page stops reading.
        await sent(ws, data)

    monkeypatch.setattr(server, "_send", send)

    async def scenario(client, observer):
        slow = await client.ws_connect("/ws")
        snapshot, doctor, history = await texts(slow, 3)
        assert (snapshot["seq"], history["type"]) == (0, "history")
        other = await client.ws_connect("/ws")
        await texts(other, 3)
        hold.set()
        for seq in range(1, 6):
            observer.report(SMALL[seq % 2][1])
            await wait_seq(client, seq)
        closing = await slow.receive(timeout=2.0)
        while closing.type == aiohttp.WSMsgType.TEXT:
            closing = await slow.receive(timeout=2.0)
        assert (closing.type, closing.data, closing.extra) == (aiohttp.WSMsgType.CLOSE, 1013, "slow reader")
        seen = []
        while len(seen) < 5:
            message = json.loads((await other.receive(timeout=2.0)).data)
            if message["type"] == "changes":
                seen.append(message["seq"])
        assert seen == [1, 2, 3, 4, 5]  # The other page misses no `changes` frame.
        release.set()
        again = await client.ws_connect("/ws")
        snapshot, doctor, history = await texts(again, 3)
        assert (snapshot["seq"], [e["seq"] for e in history["entries"]]) == (5, [1, 2, 3, 4, 5])
        for ws in (other, again):
            await ws.close()

    run(scenario, history=1000, backlog=3)


def test_f956_a_path_with_a_nul_is_not_found(tmp_path):
    (tmp_path / "index.html").write_text("<p>roslurk</p>")

    async def scenario(client, observer):
        for path in ("/%00", "/a%00b.js", "/assets/%00/x.js"):
            response = await client.get(URL(path, encoded=True))
            assert response.status == 404, path
        assert (await client.get("/")).status == 200

    run(scenario, tmp_path)


def test_f957_every_response_carries_nosniff_and_the_policy_and_the_page_and_api_are_not_cached(tmp_path):
    from roslurk.server import CONTENT_SECURITY_POLICY

    (tmp_path / "index.html").write_text("<p>roslurk</p>")
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "x.js").write_text("1")

    async def scenario(client, observer):
        assert CONTENT_SECURITY_POLICY == ("default-src 'self'; base-uri 'none'; object-src 'none'; "
                                           "form-action 'none'; frame-ancestors 'none'")
        for path, cached in (("/", False), ("/index.html", False), ("/assets/x.js", True), ("/api/start", False),
                             ("/api/snapshot", False), ("/missing.js", True)):
            response = await client.get(path)
            assert response.headers["X-Content-Type-Options"] == "nosniff", path
            assert response.headers["Content-Security-Policy"] == CONTENT_SECURITY_POLICY, path
            assert ("Cache-Control" not in response.headers) == cached, path
            if not cached:
                assert response.headers["Cache-Control"] == "no-cache", path
        refused = await client.get("/api/start", headers={"Host": "evil.test"})
        assert refused.status == 403 and refused.headers["X-Content-Type-Options"] == "nosniff"
        assert refused.headers["Content-Security-Policy"] == CONTENT_SECURITY_POLICY

    run(scenario, tmp_path)


def test_f958_an_env_error_holds_at_most_400_characters():
    from roslurk.cli import env_text

    many = ",".join(f"nic{number}" for number in range(800))

    async def scenario(client, observer):
        response = await client.get(f"/api/env?on=dds:1:{many}")
        text = await response.text()
        assert response.status == 400 and text.startswith("no interface nic0, nic1") and len(text) == 400
        response = await client.get("/api/env?on=" + "x" * 5000)
        text = await response.text()
        assert response.status == 400 and text.startswith("bad address 'xxx") and len(text) <= 400

    run(scenario, env=lambda address: env_text(address, {}))


def test_f973_serve_says_in_one_line_why_it_cannot_start_and_reports_ready_after_the_bind(monkeypatch, capsys):
    import socket

    from roslurk import server
    from roslurk.cli import main

    small = f"fake:{FIXTURES / 'scenario_small.json'}"
    held = socket.socket()
    held.bind(("127.0.0.1", 0))
    held.listen()
    taken = held.getsockname()[1]
    seen = []
    monkeypatch.setattr(server.web, "run_app", lambda app, **options: seen.append(options))

    def refuses(argv, words):
        assert main(["serve", *argv]) == 2
        out, err = capsys.readouterr()
        assert out == "" and err.startswith("roslurk: ") and len(err.splitlines()) == 1, err
        assert "Traceback" not in err and words in err, (argv, err)

    try:
        refuses(["--source", small, "--port", str(taken)], f"port {taken} on 127.0.0.1 is in use")
        refuses(["--source", f"fake:{FIXTURES / 'missing.json'}"], "cannot read the scenario")
        refuses(["--source", small, "--host", "192.0.2.1", "--port", "0"], "--host 192.0.2.1 is no address of")
        with pytest.raises(SystemExit) as stop:
            main(["serve", "--source", small, "--port", "70000"])
        assert stop.value.code == 2 and "must be a port number from 0 to 65535" in capsys.readouterr().err
        with monkeypatch.context() as patch:
            def unknown(*args, **kwargs):
                raise socket.gaierror(socket.EAI_NONAME, "Name or service not known")

            patch.setattr(server.socket, "getaddrinfo", unknown)
            refuses(["--source", small, "--host", "robot.invalid"], "--host robot.invalid names no address")
    finally:
        held.close()
    assert seen == []

    def ready(app, **options):
        (bound,) = options["sock"]
        seen.append((bound.getsockname()[1], capsys.readouterr().out))
        bound.close()

    monkeypatch.setattr(server.web, "run_app", ready)
    assert main(["serve", "--source", small, "--port", "0"]) == 0
    ((port, out),) = seen
    assert port != 0 and out == f"roslurk: fake source, http://127.0.0.1:{port}\n"


def test_f974_a_refused_host_name_says_to_open_the_page_by_ip_address_or_pass_the_name_as_host():
    port = free_port()

    async def wildcard(client):
        refused = await client.get("/api/start", headers={"Host": f"robot.local:{port}"})
        text = await refused.text()
        assert refused.status == 403 and text.startswith("roslurk: refused: the Host header names no address")
        assert "IP address" in text and "--host" in text and text.isascii() and "\n" not in text
        assert (await client.get("/api/start", headers={"Host": f"10.0.0.5:{port}"})).status == 200

    on_port(wildcard, port, host="0.0.0.0", port=port)


def test_f975_a_seq_of_thousands_of_digits_answers_404_not_500():
    async def scenario(client, observer):
        observer.report(SMALL[0][1])
        await wait_seq(client, 1)
        for path in ("/api/snapshot", "/api/doctor"):
            for seq in ("9" * 5000, "1" + "0" * 20, "0" * 21 + "1"):
                response = await client.get(f"{path}?seq={seq}")
                assert response.status == 404 and len(await response.text()) < 200, (path, len(seq))
            assert (await client.get(f"{path}?seq=1")).status == 200

    run(scenario, history=1000)


def test_f978_serve_from_refuses_history(tmp_path, monkeypatch, capsys):
    from roslurk import server
    from roslurk.cli import main
    from roslurk.messages import frame_json, recording_json
    from roslurk.model import to_wire

    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append(options))
    path = tmp_path / "run.ndjson"
    path.write_text(recording_json(FAKE_SOURCE, None, 1.0) + "\n" +
                    frame_json(to_wire(assemble(SMALL[0][1], FAKE_SOURCE, 1)), 2.0) + "\n")
    for history in ("5", "0", "1000"):
        assert main(["serve", "--from", str(path), "--history", history]) == 2
        err = capsys.readouterr().err
        assert err == "roslurk: --from shows a recording; give no --on, --source, --record or --history with it\n"
    assert runs == []
    assert main(["serve", "--source", "fake:tests/fixtures/scenario_small.json"]) == 0
    assert runs[-1]["history"] == 1000


NDJSON = {"Accept": "application/x-ndjson"}


def scan_texts() -> tuple[str, str, str, str]:
    """Write four scan messages of one made-up scan: no row yet, one row, the finished scan, and a later finished one."""
    from dataclasses import replace

    from roslurk.messages import scan_json
    from tools.write_fixtures import fixture_result

    final = fixture_result()
    return (scan_json(replace(final, tranches=(), unread=(), done=False)),
            scan_json(replace(final, tranches=final.tranches[:1], unread=(), done=False)),
            scan_json(final), scan_json(replace(final, seconds=8.0)))


async def next_line(response) -> str:
    """Read the next line of a streamed answer, or the empty text at its end."""
    return (await asyncio.wait_for(response.content.readline(), 5)).decode().rstrip("\n")


class ScriptedScanner:
    """Run each scan by the steps a test hands it: `report` a text, `end` with a text, or `fail` with an error text."""

    def __init__(self):
        self.calls = 0
        self._steps: asyncio.Queue | None = None

    def step(self, kind: str, text: str) -> None:
        assert self._steps is not None
        self._steps.put_nowait((kind, text))

    def open(self) -> None:
        """Make the queue of steps, inside the event loop of the test."""
        self._steps = asyncio.Queue()

    async def __call__(self, report) -> str:
        assert self._steps is not None
        self.calls += 1
        while True:
            kind, text = await self._steps.get()
            if kind == "end":
                return text
            if kind == "fail":
                raise RuntimeError(text)
            report(text)


def test_f1030_the_scan_stream_relays_each_partial_result_and_shares_one_run():
    empty, one_row, final, _ = scan_texts()
    scanner = ScriptedScanner()

    async def scenario(client):
        scanner.open()
        plain = asyncio.ensure_future(client.get("/api/scan"))
        first = await client.get("/api/scan", headers=NDJSON)
        assert (first.status, first.content_type) == (200, "application/x-ndjson")
        scanner.step("report", empty)
        # The line comes while the scanner waits for its next step: the scan has not ended.
        assert await next_line(first) == empty and not plain.done()
        scanner.step("report", one_row)
        assert await next_line(first) == one_row
        second = await client.get("/api/scan", headers=NDJSON)
        assert await next_line(second) == one_row  # A late request starts with the newest partial result.
        scanner.step("end", final)
        for response in (first, second):
            assert [await next_line(response), await next_line(response)] == [final, ""]
        answer = await plain
        assert (answer.status, answer.content_type, await answer.text()) == (200, "application/json", final)
        assert scanner.calls == 1

    serve(scenario, start=START, scanner=scanner)


def test_f1031_a_failed_scan_ends_its_stream_with_one_scan_failed_line():
    empty = scan_texts()[0]

    async def broken(report):
        report(empty)
        raise RuntimeError("the scan broke")

    async def failed(client):
        stream = await client.get("/api/scan", headers=NDJSON)
        assert stream.status == 200
        lines = [await next_line(stream) for _ in range(3)]
        assert lines == [empty, '{"type":"scan_failed","schema":1,"text":"the scan broke"}', ""]
        plain = await client.get("/api/scan")
        assert plain.status == 502 and "the scan broke" in await plain.text()

    serve(failed, start=START, scanner=broken)

    async def off(client):
        for headers in (NDJSON, {}):
            resp = await client.get("/api/scan", headers=headers)
            assert (resp.status, await resp.text()) == (503, "scan is off for this serve")

    serve(off, start=START)


def test_f1032_a_stream_opens_with_the_last_finished_scan_and_its_age():
    empty, one_row, final, later = scan_texts()
    scanner = ScriptedScanner()
    now = [50.0]

    def aged(text: str, age: float) -> dict:
        return {**json.loads(text), "age": age}

    async def scenario(client):
        scanner.open()
        stream = await client.get("/api/scan", headers=NDJSON)
        now[0] = 100.0
        scanner.step("end", final)
        # No scan has ended before this one, so no remembered line opens the stream.
        assert [await next_line(stream), await next_line(stream)] == [final, ""]

        now[0] = 142.5
        stream = await client.get("/api/scan", headers=NDJSON)
        # The remembered scan comes while the new scan has reported nothing.
        line = await next_line(stream)
        assert json.loads(line) == aged(final, 42.5) and line == final[:-1] + ',"age":42.5}'
        scanner.step("report", one_row)
        assert await next_line(stream) == one_row
        now[0] = 150.0
        scanner.step("end", later)
        assert [await next_line(stream), await next_line(stream)] == [later, ""]

        now[0] = 160.0
        stream = await client.get("/api/scan", headers=NDJSON)
        assert json.loads(await next_line(stream)) == aged(later, 10.0)
        scanner.step("fail", "the scan broke")
        assert json.loads(await next_line(stream))["type"] == "scan_failed"

        # A failed scan leaves the remembered one as it was.
        now[0] = 149.0  # a clock set back gives the age 0, never a negative one
        stream = await client.get("/api/scan", headers=NDJSON)
        assert json.loads(await next_line(stream)) == aged(later, 0.0)
        scanner.step("report", empty)
        assert await next_line(stream) == empty
        # A request that joins a running scan gets the remembered scan too, then at once the newest partial result:
        # the page keeps the remembered rows while that result has none.
        joined = await client.get("/api/scan", headers=NDJSON)
        assert json.loads(await next_line(joined)) == aged(later, 0.0)
        assert await next_line(joined) == empty
        scanner.step("end", final)
        assert [await next_line(stream), await next_line(joined)] == [final, final]
        assert scanner.calls == 4

    serve(scenario, start=START, scanner=scanner, clock=lambda: now[0])


CHILD_SCAN = """
import os, sys, time
print('{"type":"scan","done":false,"n":1}', flush=True)
while not os.path.exists(sys.argv[1]):
    time.sleep(0.01)
print('{"type":"scan","done":false,"n":2}', flush=True)
print('{"type":"scan","done":true,"n":3}', flush=True)
"""


def test_f1033_the_child_scanner_reports_each_partial_line_when_it_comes(tmp_path):
    import sys

    from roslurk.server import ScanFailed, child_scanner

    python = sys.executable
    gate = tmp_path / "go"
    reports = []

    def report(text):
        reports.append(text)
        gate.touch()  # The child prints its next line only now, so this report came before the child ended.

    async def main():
        assert await child_scanner([python, "-c", CHILD_SCAN, str(gate)], 30)(report) == (
            '{"type":"scan","done":true,"n":3}')
        assert reports == ['{"type":"scan","done":false,"n":1}', '{"type":"scan","done":false,"n":2}']
        partial = """print('{"type":"scan","done":false}')"""
        for script in (partial + """; print('hello'); print('{"type":"scan"}')""", partial):
            with pytest.raises(ScanFailed) as failed:
                await child_scanner([python, "-c", script], 30)(lambda text: None)
            assert str(failed.value) == "the scan printed no scan message"
        # One line may be longer than the 64 KiB that a stream reader takes by default.
        padded = """print('{"type":"scan","pad":"' + 'p' * 100000 + '"}')"""
        long = await child_scanner([python, "-c", padded], 30)(lambda text: None)
        assert json.loads(long)["pad"] == "p" * 100000

    asyncio.run(main())


def test_f1035_a_page_that_leaves_its_stream_does_not_end_the_scan(caplog):
    empty, one_row, final, _ = scan_texts()
    scanner = ScriptedScanner()

    async def scenario(client):
        scanner.open()
        stream = await client.get("/api/scan", headers=NDJSON)
        scanner.step("report", empty)
        assert await next_line(stream) == empty
        stream.close()  # The page leaves in the middle of the scan.
        scanner.step("report", one_row)
        joined = await client.get("/api/scan", headers=NDJSON)
        assert await next_line(joined) == one_row
        scanner.step("end", final)
        assert [await next_line(joined), await next_line(joined)] == [final, ""]
        assert scanner.calls == 1
        # The scan that the first page left is the one the server remembers.
        later = await client.get("/api/scan", headers=NDJSON)
        assert json.loads(await next_line(later)) == {**json.loads(final), "age": 0.0}
        scanner.step("end", final)
        assert await next_line(later) == final

    with caplog.at_level("WARNING"):
        serve(scenario, start=START, scanner=scanner, clock=lambda: 7.0)
    assert not caplog.records, [record.getMessage() for record in caplog.records]


SERVED = frames({"frames": [{"at": 0, "nodes": [
    {"name": "/server", "pubs": {}, "subs": {}, "services": {"/add": ADD}}]}]})[0][1]
RESPONSE = b"\x00\x01\x00\x00" + bytes([42]) + bytes(7)


class CallObserver(ManualObserver):
    """Answer each call with `outcome`, or raise it, once `release` is set, and keep what each call asked."""

    def __init__(self):
        super().__init__()
        self.asked: list[tuple] = []
        self.release = threading.Event()
        self.release.set()
        self.outcome: Reply | Exception = Reply(RESPONSE, True)

    def call(self, service, ros_type, request, form, seconds):
        self.asked.append((service, ros_type, request, form, seconds))
        assert self.release.wait(5)
        if isinstance(self.outcome, Exception):
            raise self.outcome
        return self.outcome


def test_f1145_a_call_gets_one_reply_frame_with_the_observers_bytes():
    announced = "RIHS01_" + "ab" * 32
    server = SERVED.endpoints[0]
    writer = dataclasses.replace(server, guid=server.guid[:15] + b"\x03", direction="pub", dds_topic="rr/addReply",
                                 dds_type="example_interfaces::srv::dds_::AddTwoInts_Response_", type_hash=announced)

    async def scenario(client, observer):
        observer.report(SERVED)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(call_text(7))
        header, data = await next_reply(ws)
        seconds = header.pop("seconds")
        assert header == {"type": "reply", "schema": 1, "id": 7, "service": "/add", "ros_type": ADD + "_Response",
                          "type_hash": None, "error": None, "matched": True, "size": len(RESPONSE)}
        assert data == RESPONSE and 0 <= seconds < 1
        # The scenario's GUIDs carry the Fast DDS vendor id, so the request goes out as it came.
        assert observer.asked == [("/add", ADD, REQUEST, "plain", 10.0)]

        observer.report(dataclasses.replace(SERVED, endpoints=(*SERVED.endpoints, writer)))
        observer.outcome = Reply(RESPONSE, False)
        await asyncio.sleep(3 * THROTTLE)
        await ws.send_str(call_text(8))
        header, data = await next_reply(ws)
        assert (header["id"], header["type_hash"], header["matched"], data) == (8, announced, False, RESPONSE)
        await ws.close()

    run(scenario, observer=CallObserver())


def test_f1145_a_call_that_cannot_run_is_refused_with_its_reason_and_reaches_no_server():
    async def scenario(client, observer):
        observer.report(SERVED)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        refusals = [
            (call_text(1, service="/nosuch"), "no service named /nosuch"),
            (call_text(2, ros_type="std_srvs/srv/Trigger"), f"/add has the type {ADD}, not std_srvs/srv/Trigger"),
            (call_text(3, request=b"\x00\x00\x00\x00"), "the request is not little-endian CDR"),
        ]
        for text, reason in refusals:
            await ws.send_str(text)
            header, data = await next_reply(ws)
            assert (header["error"], header["size"], data) == (reason, 0, b""), text
        assert observer.asked == []

        observer.outcome = CallFailed("no reply from /add in 10 s")
        await ws.send_str(call_text(4))
        assert (await next_reply(ws))[0]["error"] == "no reply from /add in 10 s"
        observer.outcome = RuntimeError("boom")
        await ws.send_str(call_text(5))
        assert (await next_reply(ws))[0]["error"] == "the call failed: boom"
        await ws.close()

    run(scenario, observer=CallObserver())

    async def no_calls(client, observer):
        observer.report(SERVED)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(call_text(1))
        assert (await next_reply(ws))[0]["error"] == "this source takes no call"
        await ws.close()

    run(no_calls)


def test_f1145_one_call_runs_at_a_time_and_the_loop_serves_meanwhile():
    async def scenario(client, observer):
        observer.report(SERVED)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        observer.release.clear()
        await ws.send_str(call_text(1))
        await ws.send_str(call_text(2))
        header, _ = await next_reply(ws)
        assert (header["id"], header["error"]) == (2, "another call runs on this system")
        assert (await (await client.get("/api/snapshot")).json())["seq"] == 1  # served while the call waits
        assert len(observer.asked) == 1
        observer.release.set()
        header, data = await next_reply(ws)
        assert (header["id"], header["error"], data) == (1, None, RESPONSE)
        await ws.send_str(call_text(3))
        assert (await next_reply(ws))[0]["id"] == 3
        await ws.close()

    run(scenario, observer=CallObserver())


class EveryObserver(TapObserver):
    """A tap observer whose `take_every` hands out what a test queues, one dict per call, then nothing.

    Its tap report holds no tap and carries the monotonic clock's time.
    """

    def __init__(self):
        super().__init__()
        self.every: list[dict] = []

    def take_every(self):
        return self.every.pop(0) if self.every else {}

    def tap_report(self):
        return TapReport(time.monotonic())  # the report's time is the clock `admit` lingers by


def tf_view(open_: bool) -> str:
    return json.dumps({"type": "tf_view", "schema": 1, "open": open_})


def test_f1255_a_tf_view_gets_tf_at_once_and_each_second_and_the_tree_clears_after_the_taps_go(monkeypatch):
    from roslurk import budget
    from roslurk.observer import Every, TapSample
    from tests.test_tf import cdr

    monkeypatch.setattr(budget, "LINGER_SECONDS", 0.3)
    tf_type = "tf2_msgs/msg/TFMessage"
    graph = frames({"frames": [{"at": 0, "nodes": [
        {"name": "/ekf", "pubs": {"/tf": tf_type}, "subs": {}},
        {"name": "/static", "pubs": {"/tf_static": {"type": tf_type, "durability": "transient_local"}}, "subs": {}}]}]})[0][1]
    writer = next(e.guid.hex() for e in graph.endpoints if e.dds_topic == "rt/tf")
    odom = cdr([("odom", "base", 100.0, (1.0, 0.0, 0.0), (0.0, 0.0, 0.0, 1.0))])

    async def scenario(client, observer):
        observer.report(graph)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        started = time.monotonic()
        await ws.send_str(tf_view(True))
        first = await next_text(ws, "tf", timeout=0.5)
        assert time.monotonic() - started < 0.3  # at once, not after a second
        assert first["state"] == "waiting" and first["trees"] == []
        assert [(t["name"], t["tree"], t["latched"]) for t in first["topics"]] == [
            ("/tf", "/", False), ("/tf_static", "/", True)]
        assert observer.calls[-1] == {"/tf": TapSpec(tf_type, every=True),
                                      "/tf_static": TapSpec(tf_type, latched=True, every=True)}
        observer.every.append({"/tf": Every((TapSample(odom, None, time.time(), writer),), 2)})
        second = await next_text(ws, "tf", until=lambda m: m["state"] == "counting")
        (transform,) = second["trees"][0]["transforms"]
        assert (transform["parent"], transform["child"], transform["writers"][0]["endpoint"]) == ("odom", "base", writer)
        assert second["dropped"] == 2
        third = await next_text(ws, "tf")  # one each `tf_every`, the same transform a little older
        (later,) = third["trees"][0]["transforms"]
        assert {**later, "age": None} == {**transform, "age": None} and later["age"] > transform["age"]
        # The view closes: no more `tf`; once the taps linger out, the tree is empty when a view opens again.
        await ws.send_str(tf_view(False))
        await asyncio.sleep(0.6)
        assert "/tf" not in observer.calls[-1]
        await ws.send_str(tf_view(True))
        again = await next_text(ws, "tf")
        assert again["state"] == "waiting" and again["trees"] == [] and again["dropped"] == 0
        await ws.close()

    run(scenario, observer=EveryObserver(), tf_every=0.2, fold_every=0.02)


def test_f1255_a_hub_that_cannot_tap_or_replays_says_why_in_its_tf_message():
    async def scenario(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(tf_view(True))
        assert (await next_text(ws, "tf"))["state"] == "off"
        await ws.close()

    run(scenario, observer=EveryObserver(), subscribe=False)

    async def no_topic(client, observer):
        observer.report(ABC)
        await wait_seq(client, 1)
        ws = await client.ws_connect("/ws")
        await ws.send_str(tf_view(True))
        message = await next_text(ws, "tf")
        assert (message["state"], message["topics"]) == ("no_topic", [])
        await ws.close()

    run(no_topic, observer=EveryObserver())

    from roslurk.messages import recording_json

    head = recording_json(FAKE_SOURCE, "dds:71", 1795456410.0)
    frame = (1795456411.5, assemble(SMALL[0][1], FAKE_SOURCE, 1))

    async def replay():
        app = make_app(None, Path("/nonexistent"), **INTERVALS, replay=(head, [frame]))
        async with TestClient(TestServer(app)) as client:
            ws = await client.ws_connect("/ws")
            await ws.send_str(tf_view(True))
            assert (await next_text(ws, "tf"))["state"] == "replay"
            await ws.close()

    asyncio.run(replay())
