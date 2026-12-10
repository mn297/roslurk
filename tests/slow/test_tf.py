"""Slow tests of the TF taps on real writers, domain 73: every sample of `/tf`, its writer, and the static samples."""

import asyncio
import json
import time

import aiohttp
import pytest

from roslurk.observer import TapSpec
from tests.slow.bench import CYCLONE, FAST, ZENOH, ZENOH_PORT, Bench
from tests.slow.helpers import Recorder, attach, connect, first_snapshot_with, free_port, ros2, start_serve, stop_serve
from tests.slow.test_goals import zenoh_tokens
from tests.slow.test_taps import wait_for

pytestmark = pytest.mark.slow

DOMAIN = 73
TF = "tf2_msgs/msg/TFMessage"
# A robot of two links and one fixed joint: `robot_state_publisher` sends `base_link -> laser` on `/tf_static`.
URDF = ("<robot name='bench'><link name='base_link'/><link name='laser'/><joint name='laser_joint' type='fixed'>"
        "<parent link='base_link'/><child link='laser'/><origin xyz='0 0 0.2'/></joint></robot>")
STATIC_CHILDREN = (b"fast_static\x00", b"cyclone_static\x00", b"laser\x00")


def tf_values(child: str) -> str:
    return f"{{transforms: [{{header: {{frame_id: odom}}, child_frame_id: {child}, transform: {{rotation: {{w: 1.0}}}}}}]}}"


def publishers_of(graph, dds_topic: str) -> set[str]:
    return {end.guid.hex() for end in graph.endpoints if end.direction == "pub" and end.dds_topic == dds_topic}


def child_of(data: bytes, children: tuple[bytes, ...]) -> bytes | None:
    """Name which of the bench's child frames one `TFMessage` sample holds, by its NUL-ended name in the CDR."""
    found = [child for child in children if child in data]
    return found[0] if len(found) == 1 else None


@pytest.fixture(scope="module")
def two_dynamic_writers():
    """Run a Fast DDS and a Cyclone DDS `ros2 topic pub` of one transform each on `/tf` at 50 Hz, and tap `/tf`.

    Gives the samples of 2 s of `take_every`, taken after both writers' samples arrive, and the raw graph's publishers
    of `rt/tf`.
    """
    with Bench(DOMAIN) as bench:
        bench.pub("/tf", TF, tf_values("fast_child"), 50, FAST)
        bench.pub("/tf", TF, tf_values("cyclone_child"), 50, CYCLONE)
        observer, recorder = attach(DOMAIN)
        try:
            assert recorder.wait(lambda graph: len(publishers_of(graph, "rt/tf")) == 2, 30), "no two /tf writers"
            observer.set_taps({"/tf": TapSpec(TF, every=True)})
            children = (b"fast_child\x00", b"cyclone_child\x00")

            def both_arrive():
                samples = observer.take_every().get("/tf")
                return samples and {child_of(s.data, children) for s in samples.samples} >= set(children)

            assert wait_for(both_arrive, 10), "the samples of both writers did not arrive in 10 s"
            observer.take_every()
            time.sleep(2.0)
            every = observer.take_every()["/tf"]
            return every, publishers_of(recorder.last, "rt/tf")
        finally:
            observer.stop()


def test_s1203_an_every_tap_holds_each_sample_of_two_writers_at_50_hz(two_dynamic_writers, capsys):
    every, _ = two_dynamic_writers
    fast, cyclone = (sum(child_of(s.data, (child,)) is not None for s in every.samples)
                     for child in (b"fast_child\x00", b"cyclone_child\x00"))
    with capsys.disabled():
        print(f"\nS1203: in 2 s, {fast} Fast DDS and {cyclone} Cyclone DDS samples, {every.dropped} dropped")
    assert fast >= 95 and cyclone >= 95
    assert every.dropped == 0
    seen = [s.seen for s in every.samples]
    assert seen == sorted(seen)  # take order


def test_s1204_each_dds_sample_names_its_own_writer(two_dynamic_writers):
    every, publishers = two_dynamic_writers
    writers: dict[bytes, set] = {b"fast_child\x00": set(), b"cyclone_child\x00": set()}
    for sample in every.samples:
        writers[child_of(sample.data, tuple(writers))].add(sample.writer)
    (fast,), (cyclone,) = writers[b"fast_child\x00"], writers[b"cyclone_child\x00"]  # one writer each, never None
    assert {fast, cyclone} == publishers
    # The GUID prefix names the vendor: 010f Fast DDS (eProsima), 0110 Cyclone DDS (Eclipse).
    assert fast.startswith("010f") and cyclone.startswith("0110")


def start_static_writers(bench: Bench, rmws: tuple[str, str, str]) -> None:
    """Start two `static_transform_publisher` and one `robot_state_publisher`, on the three RMWs given."""
    for rmw, child in zip(rmws[:2], ("fast_static", "cyclone_static")):
        bench.start("tf2_ros", "static_transform_publisher", rmw,
                    ["--x", "1", "--frame-id", "base_link", "--child-frame-id", child])
    bench.start("robot_state_publisher", "robot_state_publisher", rmws[2],
                ["--ros-args", "-p", f"robot_description:={URDF}"])


def take_for(observer, seconds: float) -> list:
    """Collect what `take_every` hands for `/tf_static` over `seconds`."""
    samples: list = []
    until = time.monotonic() + seconds
    while time.monotonic() < until:
        every = observer.take_every().get("/tf_static")
        if every is not None:
            samples += every.samples
        time.sleep(0.02)
    return samples


def test_s1205_a_latched_every_tap_gets_the_stored_sample_of_each_static_writer_on_dds(capsys):
    with Bench(DOMAIN) as bench:
        start_static_writers(bench, (FAST, CYCLONE, FAST))
        started = time.monotonic()
        observer, recorder = attach(DOMAIN)
        try:
            assert recorder.wait(lambda graph: len(publishers_of(graph, "rt/tf_static")) == 3, 30)
            time.sleep(max(0.0, 3.0 - (time.monotonic() - started)))
            observer.set_taps({"/tf_static": TapSpec(TF, latched=True, every=True)})
            samples = take_for(observer, 1.0)
            publishers = publishers_of(recorder.last, "rt/tf_static")
        finally:
            observer.stop()
    by_child = {child_of(s.data, STATIC_CHILDREN): s.writer for s in samples}
    named = {child.rstrip(b"\0").decode(): writer for child, writer in by_child.items() if child}
    with capsys.disabled():
        print(f"\nS1205: {len(samples)} samples in the first second: {named}")
    assert set(by_child) == set(STATIC_CHILDREN) and len(samples) == 3
    assert set(by_child.values()) == publishers  # three writers, each named, none None


def test_s1206_a_latched_every_tap_gets_the_stored_sample_of_each_static_writer_on_zenoh(capsys):
    from roslurk.zenoh_observer import ZenohObserver

    with Bench(DOMAIN) as bench:
        bench.router()
        time.sleep(1)
        start_static_writers(bench, (ZENOH, ZENOH, ZENOH))
        started = time.monotonic()
        observer = ZenohObserver(DOMAIN, ("127.0.0.1", ZENOH_PORT))
        recorder = Recorder()
        observer.start(recorder)
        try:
            assert recorder.wait(lambda graph: len(publishers_of(graph, "rt/tf_static")) == 3, 30)
            time.sleep(max(0.0, 3.0 - (time.monotonic() - started)))
            before = zenoh_tokens()
            observer.set_taps({"/tf_static": TapSpec(TF, latched=True, every=True)})
            samples = take_for(observer, 1.0)
            during = zenoh_tokens()
            publishers = publishers_of(recorder.last, "rt/tf_static")
        finally:
            observer.stop()
    by_child = {child_of(s.data, STATIC_CHILDREN): s.writer for s in samples}
    named = {child.rstrip(b"\0").decode(): writer for child, writer in by_child.items() if child}
    with capsys.disabled():
        print(f"\nS1206: {len(samples)} samples in the first second: {named}")
    assert set(by_child) == set(STATIC_CHILDREN) and len(samples) == 3
    assert set(by_child.values()) == publishers  # three writers, each named by its gid, none None
    assert during == before and any("tf_static" in key for key in before)


async def tf_messages(ws, seconds: float) -> list[dict]:
    """Read frames for `seconds`; give the `tf` messages among them."""
    found, until = [], time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        try:
            message = await ws.receive(timeout=left)
        except asyncio.TimeoutError:
            break
        if message.type == aiohttp.WSMsgType.TEXT and json.loads(message.data)["type"] == "tf":
            found.append(json.loads(message.data))
        elif message.type not in (aiohttp.WSMsgType.TEXT, aiohttp.WSMsgType.BINARY):
            break
    return found


def subscriptions(info: str) -> str:
    """Cut `ros2 topic info -v` down to its subscription part."""
    return info.split("Subscription count:", 1)[1]


def test_s1207_a_page_with_its_tf_tab_open_taps_both_tf_topics_through_serve_and_names_each_writer(capsys):
    port, seen = free_port(), {}
    tab = {True: json.dumps({"type": "tf_view", "schema": 1, "open": True}),
           False: json.dumps({"type": "tf_view", "schema": 1, "open": False})}

    def info(topic: str) -> str:
        return ros2("topic", "info", topic, "-v", "--no-daemon", "--spin-time", "4", domain=DOMAIN)

    with Bench(DOMAIN) as bench:
        bench.pub("/tf", TF, tf_values("fast_child"), 20, FAST)
        bench.pub("/tf", TF, tf_values("cyclone_child"), 20, CYCLONE)
        start_static_writers(bench, (FAST, CYCLONE, FAST))
        serve = start_serve(DOMAIN, port)
        try:
            async def run():
                session, ws = await connect(f"http://127.0.0.1:{port}/ws", timeout=10)
                try:
                    snapshot = await first_snapshot_with(ws, {"/robot_state_publisher"}, timeout=20)
                    assert snapshot, "no snapshot with /robot_state_publisher in 20 s"
                    seen["nodes"] = sorted(n["id"] for n in snapshot["nodes"] if not n["name"].startswith("_"))
                    await asyncio.sleep(3)  # every writer is in the snapshot the tap reads
                    await ws.send_str(tab[True])
                    during = [asyncio.create_task(asyncio.to_thread(info, topic)) for topic in ("/tf", "/tf_static")]
                    nodes = asyncio.create_task(asyncio.to_thread(
                        ros2, "node", "list", "--no-daemon", "--spin-time", "4", domain=DOMAIN))
                    seen["tf"] = await tf_messages(ws, 8)
                    seen["during"] = [await task for task in during]
                    seen["listed"] = sorted((await nodes).split())
                    await ws.send_str(tab[False])
                    seen["closed"] = await tf_messages(ws, 10)
                    seen["after"] = [await asyncio.to_thread(info, topic) for topic in ("/tf", "/tf_static")]
                finally:
                    await ws.close()
                    await session.close()

            asyncio.run(run())
        finally:
            stop_serve(serve)
    first, last = seen["tf"][0], seen["tf"][-1]
    assert first["state"] in ("waiting", "counting") and last["state"] == "counting"
    assert [(t["name"], t["latched"]) for t in last["topics"]] == [("/tf", False), ("/tf_static", True)]
    (tree,) = last["trees"]
    named = {(t["parent"], t["child"]): [w["endpoint"] for w in t["writers"]] for t in tree["transforms"]}
    assert sorted(named) == [("base_link", "cyclone_static"), ("base_link", "fast_static"), ("base_link", "laser"),
                             ("odom", "cyclone_child"), ("odom", "fast_child")]
    assert all(len(writers) == 1 and writers[0] is not None for writers in named.values()), named
    assert len({writers[0] for writers in named.values()}) == 5  # five writers, each its own
    # The static frames hang from base_link, the dynamic ones from odom: odom is a second root.
    assert tree["roots"] == ["base_link", "odom"]
    assert [(f["check"], f["subject"]) for f in last["findings"]] == [("tf-roots", "odom")], last["findings"]
    assert (last["undecoded"], last["refused"], last["dropped"]) == (0, 0, 0)
    assert seen["listed"] == seen["nodes"]  # serve adds no node
    tf, static = (subscriptions(text) for text in seen["during"])
    assert tf.startswith(" 1") and "_CREATED_BY_BARE_DDS_APP_" in tf and "BEST_EFFORT" in tf and "VOLATILE" in tf, tf
    assert static.startswith(" 1") and "RELIABLE" in static and "TRANSIENT_LOCAL" in static, static
    assert seen["closed"] == []  # a closed tab gets no `tf`
    assert all(subscriptions(text).startswith(" 0") for text in seen["after"]), seen["after"]
    with capsys.disabled():
        print(f"\nS1207: {len(seen['tf'])} tf messages in 8 s, the last {len(named)} transforms, roots {tree['roots']}")
