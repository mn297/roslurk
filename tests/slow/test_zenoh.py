import asyncio
import json
import os
import re
import shlex
import shutil
import signal
import socket
import statistics
import subprocess
import sys
import threading
import time
from pathlib import Path

import aiohttp
import pytest
import zenoh

from roslurk import scan
from roslurk.assemble import assemble
from roslurk.observer import TapSpec
from roslurk.zenoh_observer import TICK_SECONDS, ZenohObserver, router_graphs, session_config
from tests.helpers import inspect, next_text
from tests.helpers import watch as watch_topics
from tests.slow.bench import CYCLONE, FAST, ROOT, ZENOH, ZENOH_NODES, ZENOH_PORT, Bench
from tests.slow.helpers import (
    Recorder, connect, first_snapshot_with, free_port, has_nodes, node_names, run_roslurk, start_serve, stop_serve,
)
from tests.slow.test_scan import stream_scan
from tests.slow.test_taps import STRING_HASH, wait_for

pytestmark = pytest.mark.slow

ROUTER = ("127.0.0.1", ZENOH_PORT)


def watch(domain: int = 71) -> tuple[ZenohObserver, Recorder]:
    observer = ZenohObserver(domain, ROUTER)
    recorder = Recorder()
    observer.start(recorder)
    return observer, recorder


def test_s1108_the_client_reads_a_router_and_nodes_with_shared_memory_on():
    with Bench(71) as bench:
        bench.zenoh_entries = ("transport/shared_memory/enabled=true",)
        bench.router()
        bench.zenoh_nodes()
        observer, recorder = watch()
        try:
            graph = recorder.wait(has_nodes(*ZENOH_NODES), 10)
        finally:
            observer.stop()
    assert observer.answered
    assert graph is not None and node_names(graph) == set(ZENOH_NODES)


def test_s1109_dump_on_a_zenoh_address_gives_the_bench_snapshot():
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        observer, recorder = watch()
        try:
            assert recorder.wait(has_nodes(*ZENOH_NODES), 10)
        finally:
            observer.stop()
        code, out, err = run_roslurk("dump", "--on", f"zenoh:71:127.0.0.1:{ZENOH_PORT}", "--seconds", "4")
    assert (code, err) == (0, "")
    snapshot = json.loads(out)
    assert snapshot["source"] == {"transport": "zenoh", "domain": 71}
    assert {n["id"] for n in snapshot["nodes"]} == set(ZENOH_NODES)


def _until(recorder: Recorder, predicate, timeout: float) -> float | None:
    """Wait for a delivered graph that `predicate` accepts; give the seconds it took, or None."""
    began = time.monotonic()
    return None if recorder.wait(predicate, timeout) is None else time.monotonic() - began


def test_s1110_the_graph_follows_the_router_as_it_starts_stops_and_comes_back():
    with Bench(71) as bench:
        began = time.monotonic()
        observer, recorder = watch()
        started = time.monotonic() - began
        try:
            time.sleep(2)
            assert recorder.graphs == []
            router = bench.router()
            bench.start("demo_nodes_cpp", "talker", "rmw_zenoh_cpp")
            came = _until(recorder, has_nodes("/talker"), 10)

            router.send_signal(signal.SIGINT)
            router.wait(5)
            emptied = _until(recorder, lambda g: not g.participants, 5)

            router = bench.router()
            back = _until(recorder, has_nodes("/talker"), 10)

            router.kill()
            router.wait(5)
            killed = _until(recorder, lambda g: not g.participants, 30)
        finally:
            observer.stop()
    came_s, emptied_s, back_s, killed_s = (
        f"{s:.2f} s" if s is not None else "never" for s in (came, emptied, back, killed))
    print(f"\nC1110: start {started:.3f} s; graph {came_s} after the router started; empty {emptied_s} after SIGINT "
          f"ended it; back {back_s} after it started again; empty {killed_s} after SIGKILL")
    assert started < 0.1
    assert came is not None and came < 3
    assert emptied is not None and emptied < 2 * TICK_SECONDS
    assert back is not None and back < 3
    assert assemble(recorder.last, observer.source, 1).source.transport == "zenoh"


def test_s1127_the_env_lines_put_a_shell_on_the_bench_router():
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        observer, recorder = watch()
        try:
            assert recorder.wait(has_nodes(*ZENOH_NODES), 10)
        finally:
            observer.stop()
        env = shlex.join([sys.executable, "-m", "roslurk.cli", "env", f"zenoh:71:127.0.0.1:{ZENOH_PORT}"])
        ros2 = shlex.join([*bench.install.tool("ros2"), "node", "list", "--no-daemon", "--spin-time", "2"])
        # The shell starts on another RMW and domain, so only the lines `env` prints can put it on the bench.
        done = bench.install.run(["bash", "-c", f'eval "$({env})" && {ros2}'],
                                 {"RMW_IMPLEMENTATION": "rmw_fastrtps_cpp", "ROS_DOMAIN_ID": "72"})
    assert done.returncode == 0, done.stderr
    # rmw_zenoh also prints Zenoh's config warnings on standard output.
    assert sorted(line for line in done.stdout.splitlines() if line.startswith("/")) == sorted(ZENOH_NODES)


def test_s1120_a_best_effort_publisher_reaches_a_reliable_echo_and_doctor_stays_quiet():
    with Bench(71) as bench:
        bench.router()
        bench.pub("/doctor_rel", "std_msgs/msg/String", "data: hi", 5, ZENOH, ("best_effort", "volatile"))
        echo = [*bench.install.tool("ros2"), "topic", "echo", "--once", "--no-daemon", "--qos-reliability",
                "reliable", "/doctor_rel", "std_msgs/msg/String"]
        heard = bench.install.run(echo, {"ROS_DOMAIN_ID": "71", **bench.rmw_env(ZENOH)}, timeout=30)
        bench.echo("/doctor_rel", "std_msgs/msg/String", ZENOH, ("reliable", "volatile"))
        address = f"zenoh:71:127.0.0.1:{ZENOH_PORT}"
        _, dumped, _ = run_roslurk("dump", "--on", address, "--seconds", "4")
        code, out, err = run_roslurk("doctor", "--on", address, "--seconds", "4", "--json")
    assert heard.returncode == 0 and "data: hi" in heard.stdout
    (rel,) = [t for t in json.loads(dumped)["topics"] if t["name"] == "/doctor_rel"]
    assert [e["reliability"] for e in rel["publishers"]] == ["best_effort"]
    assert [e["reliability"] for e in rel["subscribers"]] == ["reliable"]
    assert code in (0, 1), err
    assert [f for f in json.loads(out)["findings"] if f["subject"] == "/doctor_rel"] == []


def listed(bench: Bench, *args: str) -> set[str]:
    """Run one `ros2` listing on the bench's rmw_zenoh and keep its names; Zenoh's warnings share its output."""
    return {line for line in bench.ros2(*args, rmw=ZENOH).splitlines() if line.startswith("/")}


def test_s1106_the_snapshot_names_what_the_ros2_cli_on_rmw_zenoh_lists():
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        observer, recorder = watch()
        try:
            assert recorder.wait(has_nodes(*ZENOH_NODES), 10)
            time.sleep(4)
        finally:
            observer.stop()
        snapshot = assemble(recorder.last, observer.source, 1)
        nodes = listed(bench, "node", "list", "--no-daemon", "--spin-time", "2")
        topics = listed(bench, "topic", "list", "--no-daemon", "--spin-time", "2")
        services = listed(bench, "service", "list", "--no-daemon", "--spin-time", "2")
        # `ros2 action list` asks the daemon of the domain; a fresh one on the bench's RMW answers, then stops.
        ros2 = shlex.join(bench.install.tool("ros2"))
        stop = f"{ros2} daemon stop >/dev/null 2>&1"
        script = f"{stop}; {ros2} action list; code=$?; {stop}; exit $code"
        done = bench.install.run(["bash", "-c", script], {"ROS_DOMAIN_ID": "71", **bench.rmw_env(ZENOH)})
        actions = {line for line in done.stdout.splitlines() if line.startswith("/")}
    assert {n.id for n in snapshot.nodes} == nodes == set(ZENOH_NODES)
    assert topics <= {t.name for t in snapshot.topics} and {"/chatter", "/ns1/deep/chat/ter"} <= topics
    assert services <= {s.name for s in snapshot.services} and "/add_two_ints" in services
    assert actions == {a.name for a in snapshot.actions} == {"/fibonacci"}


def bench_tokens() -> set[str]:
    """Read the token keys of domain 71 from the bench router with roslurk's session config; none while it is down."""
    import zenoh

    try:
        session = zenoh.open(session_config(*ROUTER))
    except zenoh.ZError:
        return set()
    try:
        return {str(r.ok.key_expr) for r in session.liveliness().get("@ros2_lv/71/**", timeout=2.0) if r.ok}
    finally:
        session.close()


def router_records() -> tuple[str, list[dict]]:
    """Ask every router in reach for its admin record; give the asking session's zid and the records."""
    import zenoh

    session = zenoh.open(session_config(*ROUTER))
    try:
        return str(session.zid()), [json.loads(bytes(r.ok.payload)) for r in session.get("@/*/router", timeout=2.0)
                                    if r.ok]
    finally:
        session.close()


def test_s1111_the_observer_leaves_the_token_set_and_the_node_list_as_they_were():
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        deadline = time.monotonic() + 10
        while len(before := bench_tokens()) < 64 and time.monotonic() < deadline:
            time.sleep(0.2)
        nodes_before = listed(bench, "node", "list", "--no-daemon", "--spin-time", "2")
        observer, recorder = watch()
        try:
            assert recorder.wait(has_nodes(*ZENOH_NODES), 10)
            time.sleep(4)
            during = bench_tokens()
            nodes_during = listed(bench, "node", "list", "--no-daemon", "--spin-time", "2")
            asker, records = router_records()
        finally:
            observer.stop()
    assert len(before) == 64 and during == before
    assert nodes_during == nodes_before == set(ZENOH_NODES)
    (record,) = records  # the bench router's: no other router is in reach
    kinds = sorted(s["whatami"] for s in record["sessions"] if s["peer"] != asker)
    assert kinds == ["client"] + ["peer"] * 5  # the observer, and the five bench processes


STRING = "std_msgs/msg/String"
# The page's own decoder, `web/src/decode.ts`, run by node on one sample's bytes given as hex.
DECODE = """
import { definitionsFromBundle, decodeSample } from './src/decode.ts'
const definitions = await definitionsFromBundle(process.argv[2])
console.log(JSON.stringify(decodeSample(definitions, new Uint8Array(Buffer.from(process.argv[1], 'hex')))))
"""


def page_decode(sample: bytes, ros_type: str) -> dict:
    """Decode one sample's bytes as the page does, and give the decoder's answer."""
    done = subprocess.run([shutil.which("node"), "--experimental-strip-types", "--no-warnings", "--input-type=module",
                           "-e", DECODE, sample.hex(), ros_type], cwd=ROOT / "web", capture_output=True, text=True,
                          timeout=30, check=True)
    return json.loads(done.stdout)


def has_publisher(dds_topic: str):
    return lambda graph: any(e.dds_topic == dds_topic and e.direction == "pub" for e in graph.endpoints)


def test_s1113_a_tap_reads_the_rate_and_the_newest_message_of_a_zenoh_topic(capsys):
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        bench.pub("/zrate", STRING, "data: x", 100, ZENOH)
        observer, recorder = watch()
        try:
            assert recorder.wait(lambda g: has_nodes(*ZENOH_NODES)(g) and has_publisher("rt/zrate")(g), 15)
            observer.set_taps({"/chatter": TapSpec(STRING), "/zrate": TapSpec(STRING)})
            time.sleep(6)
            report = observer.tap_report()
        finally:
            observer.stop()
    zrate, chatter = report.taps["/zrate"], report.taps["/chatter"]
    decoded = page_decode(report.newest["/chatter"][1], STRING)
    with capsys.disabled():
        print(f"\nS1113: /zrate {zrate.hz:.2f} Hz, {zrate.received} received; /chatter {chatter.hz:.2f} Hz, "
              f"{chatter.received} received; the page decodes {decoded}")
    assert zrate.hz == pytest.approx(100, rel=0.1)
    assert chatter.hz == pytest.approx(1.0, abs=0.1)
    assert (zrate.matched, chatter.matched) == (1, 1)
    assert chatter.type_hashes == (STRING_HASH,)
    assert decoded["ok"] and re.fullmatch(r"Hello World: \d+", decoded["value"]["data"])


def test_s1134_a_tap_reads_again_after_the_router_comes_back(capsys):
    with Bench(71) as bench:
        router = bench.router()
        bench.pub("/zrate", STRING, "data: x", 100, ZENOH)
        observer, recorder = watch()

        def received() -> int:
            tap = observer.tap_report().taps.get("/zrate")
            return tap.received if tap else 0

        try:
            assert recorder.wait(has_publisher("rt/zrate"), 15)
            observer.set_taps({"/zrate": TapSpec(STRING)})
            assert wait_for(lambda: received() > 0, 5)
            time.sleep(1)
            router.send_signal(signal.SIGINT)
            router.wait(5)
            assert recorder.wait(lambda g: not g.participants, 5)
            time.sleep(1)
            stopped = received()
            restarted = time.monotonic()
            router = bench.router()
            again = wait_for(lambda: received() > stopped and time.monotonic(), 15)
            back = recorder.wait(has_publisher("rt/zrate"), 15) and time.monotonic()
            time.sleep(5)
            report = observer.tap_report().taps["/zrate"]
        finally:
            observer.stop()
    with capsys.disabled():
        print(f"\nS1134: the tap read {stopped} before the router stopped; its first sample again "
              f"{again - restarted:.2f} s after the router started, the publisher's token {back - restarted:.2f} s; "
              f"{report.received - stopped} more, {report.hz:.1f} Hz over the last 5 s")
    assert again and report.hz == pytest.approx(100, rel=0.1)


def hz_lines(bench: Bench, topic: str) -> tuple[subprocess.Popen, list[tuple[float, float]]]:
    """Start `ros2 topic hz` on rmw_zenoh, and collect each average it prints with the time it came."""
    env = {**bench.install.env, "ROS_DOMAIN_ID": str(bench.domain), **bench.rmw_env(ZENOH)}
    # A window of 1000 messages is the last second at 1000 Hz.
    hz = subprocess.Popen([*bench.install.tool("ros2"), "topic", "hz", "--window", "1000", topic], env=env,
                          stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
    bench.processes.append(hz)
    rates: list[tuple[float, float]] = []

    def read() -> None:
        for line in hz.stdout:
            if found := re.search(r"average rate: ([0-9.]+)", line):
                rates.append((time.monotonic(), float(found.group(1))))

    threading.Thread(target=read, daemon=True).start()
    return hz, rates


def test_s1114_a_held_drain_slows_no_publisher_and_a_tap_adds_no_token(capsys):
    with Bench(71) as bench:
        bench.router()
        bench.pub("/zfast", STRING, "data: x", 1000, ZENOH, ("reliable", "volatile"), history="keep_all")
        _, rates = hz_lines(bench, "/zfast")
        observer, recorder = watch()
        try:
            assert recorder.wait(has_publisher("rt/zfast"), 15)
            deadline = time.monotonic() + 20
            while len(rates) < 4 and time.monotonic() < deadline:
                time.sleep(0.2)
            before = bench_tokens()
            tapped = time.monotonic()
            observer.set_taps({"/zfast": TapSpec(STRING)})
            assert wait_for(lambda: (tap := observer.tap_report().taps.get("/zfast")) and tap.received > 0, 5)
            during = bench_tokens()
            with observer._taps_lock:  # the taps thread waits for this lock, so nothing drains the ring
                held = time.monotonic()
                time.sleep(5)
                released = time.monotonic()
            at_release = observer.tap_report().taps["/zfast"].received
            time.sleep(2)
            after_release = observer.tap_report().taps["/zfast"].received
        finally:
            observer.stop()
    untapped = [rate for at, rate in rates if at < tapped]
    # The first average inside the hold may still count the second before it.
    while_held = [rate for at, rate in rates if held + 1 <= at <= released]
    with capsys.disabled():
        print(f"\nS1114: ros2 topic hz before the tap {untapped}; while the drain was held {while_held}; the tap "
              f"received {at_release} at the release, {after_release} 2 s later; {len(before)} tokens before, "
              f"{len(during)} with the tap")
    assert untapped and while_held
    assert min(while_held) >= 0.9 * statistics.median(untapped)
    assert after_release > at_release
    assert during == before and before


# A client of the test, as a node that starts and stops: it declares and undeclares `count` liveliness tokens named
# `@ros2_lv/71/NAME/N`, then publishes 1000 messages a second for 3 s on `71/probe/NAME`, then closes. It prints one
# line after each part: the seconds of the tokens, the messages it sent, and how `close` ended.
CLIENT = """
import sys, time, zenoh
from roslurk.zenoh_observer import session_config
count, port, name = int(sys.argv[1]), int(sys.argv[2]), sys.argv[3]
session = zenoh.open(session_config("127.0.0.1", port))
liveliness = session.liveliness()
began = time.monotonic()
for n in range(count):
    liveliness.declare_token(f"@ros2_lv/71/{name}/{n}").undeclare()
print(time.monotonic() - began, flush=True)
publisher = session.declare_publisher(f"71/probe/{name}", congestion_control=zenoh.CongestionControl.BLOCK)
sent, began = 0, time.monotonic()
while (now := time.monotonic()) - began < 3:
    while sent < int((now - began) * 1000):
        publisher.put(b"x" * 10)
        sent += 1
    time.sleep(0.0005)
print(sent, flush=True)
publisher.undeclare()
began = time.monotonic()
try:
    session.close()
    print(f"{time.monotonic() - began:.2f} s", flush=True)
except zenoh.ZError as error:
    print(f"failed after {time.monotonic() - began:.2f} s: {str(error).split(' at ')[0]}", flush=True)
"""
CYCLES = 15_000  # a PUT and a DELETE each: 30 000 samples, more than the liveliness FIFO's TOKENS_MAX of 20 000


def test_s1135_a_held_tick_slows_no_other_publisher_and_loses_no_token_sample(capsys):
    with Bench(71) as bench:
        bench.router()
        bench.pub("/zfast", STRING, "data: x", 1000, ZENOH, ("reliable", "volatile"), history="keep_all")
        _, rates = hz_lines(bench, "/zfast")
        observer, recorder = watch()
        hold, ticks, apply = threading.Event(), [], observer._apply
        drained = {"free": 0, "held": 0}  # the liveliness samples drained of each client, by its token name

        def held_apply(changes):  # the observer thread waits here, after its drain, while `hold` is set
            ticks.append((time.monotonic(), len(changes)))
            for key, _ in changes:
                if (name := key.split("/")[2]) in drained:
                    drained[name] += 1
            while hold.is_set():
                time.sleep(0.01)
            return apply(changes)

        def client(name: str, release: bool) -> list[str]:
            """Run the client; with `release`, end the hold once it has sent its messages, before its `close`."""
            child = subprocess.Popen([sys.executable, "-c", CLIENT, str(CYCLES), str(ZENOH_PORT), name],
                                     stdout=subprocess.PIPE, text=True)
            lines = [child.stdout.readline().strip(), child.stdout.readline().strip()]
            if release:
                hold.clear()
            lines.append(child.stdout.readline().strip())
            child.wait(30)
            return lines

        observer._apply = held_apply
        listener = None
        try:
            assert recorder.wait(has_publisher("rt/zfast"), 15)
            deadline = time.monotonic() + 20
            while len(rates) < 4 and time.monotonic() < deadline:
                time.sleep(0.2)
            listener = zenoh.open(session_config(*ROUTER))
            got = {"free": 0, "held": 0}  # the messages of each client that reached another subscriber
            listener.declare_subscriber("71/probe/*", lambda sample: got.__setitem__(
                name := str(sample.key_expr).rsplit("/", 1)[1], got[name] + 1))
            free = client("free", False)
            assert wait_for(lambda: drained["free"] == 2 * CYCLES, 30)
            hold.set()
            time.sleep(0.5)
            held = time.monotonic()
            on_hold = client("held", True)
            released = next(at for at, _ in ticks if at > held)  # the tick that came after the hold
            assert wait_for(lambda: drained["held"] == 2 * CYCLES, 30)
            time.sleep(1)
        finally:
            hold.clear()
            observer.stop()
            if listener is not None:
                listener.close()
    untapped = [rate for at, rate in rates if at < held]
    while_held = [rate for at, rate in rates if held + 1 <= at <= released]
    after = [count for at, count in ticks if at > held and count]
    with capsys.disabled():
        print(f"\nS1135: tokens {free[0][:4]} s, {on_hold[0][:4]} s with the tick held; another subscriber got "
              f"{got['free']} of the client's {free[1]} messages, {got['held']} of {on_hold[1]} with the tick held; "
              f"close {free[2]}, then {on_hold[2]}; ros2 topic hz before {untapped}, while held {while_held}; the "
              f"ticks after the release drained {after}")
    assert untapped and while_held
    assert min(while_held) >= 0.9 * statistics.median(untapped)
    assert drained["held"] == 2 * CYCLES


WRITER = """
import sys, time, zenoh
from roslurk.zenoh_observer import session_config
rate, seconds, port = float(sys.argv[1]), float(sys.argv[2]), int(sys.argv[3])
session = zenoh.open(session_config("127.0.0.1", port))
publisher = session.declare_publisher("71/zfast/std_msgs::msg::dds_::String_/RIHS01_x",
                                      congestion_control=zenoh.CongestionControl.BLOCK)
payload = bytes.fromhex("00010000020000007800")
sent, start = 0, time.monotonic()
while (now := time.monotonic()) - start < seconds:
    while sent < int((now - start) * rate):
        publisher.put(payload)
        sent += 1
    time.sleep(0.0005)
print(sent / (time.monotonic() - start))
publisher.undeclare()
session.close()
"""


def test_c1114_the_rate_at_which_a_tap_starts_to_read_low(capsys):
    # A plain Zenoh publisher of the test, in its own process, on the key rmw_zenoh gives `/zfast`: a Python ROS
    # publisher could not send this fast.
    results = []
    with Bench(71) as bench:
        bench.router()
        observer, _ = watch()
        try:
            for rate in (45000, 60000):
                observer.set_taps({"/zfast": TapSpec(STRING)})  # a new tap per rate counts from zero
                time.sleep(0.5)
                writer = subprocess.run([sys.executable, "-c", WRITER, str(rate), "6", str(ZENOH_PORT)],
                                        capture_output=True, text=True, timeout=30, check=True)
                results.append((rate, float(writer.stdout), observer.tap_report().taps["/zfast"].hz))
                observer.set_taps({})
                time.sleep(0.2)
        finally:
            observer.stop()
    with capsys.disabled():
        print("\nC1114: " + "; ".join(f"sent {sent:.0f}/s, the tap read {hz:.0f}/s ({100 * (hz / sent - 1):+.1f}%)"
                                      for _, sent, hz in results))
    assert all(hz for _, _, hz in results)


def test_s1117_each_bench_process_carries_this_host_its_pid_and_its_name():
    with Bench(71) as bench:
        bench.router()
        nodes = bench.zenoh_nodes()
        observer, recorder = watch()
        try:
            assert recorder.wait(has_nodes(*ZENOH_NODES), 10)
            time.sleep(4)
        finally:
            observer.stop()
        expected = {(socket.gethostname(), bench.pid(node), Path(node.args[0]).name[:15]) for node in nodes}
    snapshot = assemble(recorder.last, observer.source, 1)
    # `ss` prints the kernel's name of a process, cut to 15 characters: `add_two_ints_se`.
    assert {(p.host, p.pid, p.process_name) for p in snapshot.participants} == expected


def counts(graphs: dict) -> dict[int, int]:
    return {domain: len(graph.participants) for domain, graph in graphs.items()}


def scanned(*args: str) -> tuple[int, str, list[tuple[float, dict]]]:
    """Run a 4 s streamed scan as a child on the bench router; give its exit code, its stderr and its stamped lines."""
    child, stamped, reader = stream_scan(4, dict(os.environ), *args)
    try:
        code = child.wait(timeout=60)
        reader.join(timeout=10)
    finally:
        child.kill()
    return code, child.stderr.read(), stamped


def zenoh_rows(message: dict) -> list[dict]:
    return [t for t in message["tranches"] if t["address"].startswith("zenoh:")]


def test_s1102_the_scans_first_line_holds_the_bench_domain_and_no_router_costs_no_time(capsys):
    with Bench(71) as bench:
        router = bench.router()
        nodes = bench.zenoh_nodes()
        assert wait_for(lambda: counts(router_graphs(ROUTER, 1.0)).get(71) == len(nodes), 15)
        found = scanned()
        passive = scanned("--passive")
        began = time.monotonic()
        scan.router_look(ROUTER)
        look = time.monotonic() - began
        bench.stop(router)
        began = time.monotonic()
        assert scan.router_look(ROUTER) == {}
        no_look = time.monotonic() - began
        lost = scanned()
        pids = {bench.pid(node) for node in nodes}
    firsts = [stamped[0][0] for _, _, stamped in (found, passive, lost)]
    with capsys.disabled():
        print(f"\nC1102: router_look {1000 * look:.1f} ms with the router, {1000 * no_look:.1f} ms without; first "
              f"line {firsts[0]:.2f} s with the router, {firsts[1]:.2f} s passive, {firsts[2]:.2f} s with no router")

    code, err, stamped = found
    (row,) = zenoh_rows(stamped[0][1])
    assert (row["address"], row["found_by"]) == ("zenoh:71:127.0.0.1:17447", ["router"])
    assert {(p["host"], p["vendor"]) for p in row["participants"]} == {(socket.gethostname(), "Zenoh")}
    assert {p["pid"] for p in row["participants"]} == pids
    assert stamped[-1][1]["not_checked"][2] == "Zenoh routers on other hosts or ports" and code == 0
    for code, err, stamped in (passive, lost):
        assert not any(zenoh_rows(message) for _, message in stamped)
        assert code == (0 if stamped[-1][1]["tranches"] else 1) and "Traceback" not in err
    assert passive[2][-1][1]["not_checked"][2] == "Zenoh"
    assert firsts[0] < firsts[1] + 1 and firsts[2] <= firsts[0]


async def _read_page(ws, seen: dict, seconds: float) -> None:
    """Keep the `rates` messages and the sample frames a socket gets for `seconds`."""
    until = time.monotonic() + seconds
    while (left := until - time.monotonic()) > 0:
        try:
            message = await ws.receive(timeout=left)
        except asyncio.TimeoutError:
            return
        if message.type == aiohttp.WSMsgType.BINARY:
            length = int.from_bytes(message.data[:4], "big")
            seen["samples"].append((json.loads(message.data[4:4 + length]), message.data[4 + length:]))
        elif message.type == aiohttp.WSMsgType.TEXT:
            if (data := json.loads(message.data))["type"] == "rates":
                seen["rates"].append(data)
        else:
            return


def test_s1121_serve_shows_the_zenoh_bench_beside_a_dds_hub_of_its_domain(capsys):
    port, address = free_port(), f"zenoh:71:127.0.0.1:{ZENOH_PORT}"
    url = f"http://127.0.0.1:{port}"
    seen: dict = {"rates": [], "samples": []}
    with Bench(71) as bench:
        bench.start("demo_nodes_cpp", "talker", FAST)
        bench.start("demo_nodes_cpp", "listener", CYCLONE)
        serve = start_serve(address, port)  # before the router: the hub waits for it
        try:

            async def run():
                session, first = await connect(f"{url}/ws", timeout=10)
                try:
                    seen["empty"] = await next_text(first, "snapshot", timeout=5)
                    async with session.get(f"{url}/api/start") as resp:
                        seen["start"] = await resp.json()
                    bench.router()
                    started = time.monotonic()
                    bench.zenoh_nodes()
                    seen["full"] = await first_snapshot_with(first, set(ZENOH_NODES), timeout=15)
                    seen["fill_s"] = time.monotonic() - started
                    await first.send_str(watch_topics("/chatter"))
                    await first.send_str(inspect("/chatter"))
                    await _read_page(first, seen, 8)
                    second = await session.ws_connect(f"{url}/ws?on=dds:71")
                    seen["dds"] = await first_snapshot_with(second, {"/talker", "/listener"}, timeout=15)
                    before = len(seen["rates"])
                    await _read_page(first, seen, 3)
                    seen["kept"] = len(seen["rates"]) > before and not first.closed
                    await second.close()
                finally:
                    await first.close()
                    await session.close()

            asyncio.run(run())
        finally:
            out = stop_serve(serve)
    chatter = [e for r in seen["rates"] for e in r["topics"] if e["topic"] == "/chatter" and e["state"] == "counting"]
    with capsys.disabled():
        print(f"\nS1121: {seen['start']['address']} empty before the router; the five nodes {seen['fill_s']:.1f} s "
              f"after the router started; /chatter {chatter[-1]['hz'] if chatter else None} Hz; "
              f"{len(seen['samples'])} samples")
    assert out.startswith(f"roslurk: {address}, {url}"), out
    assert seen["start"]["address"] == address
    assert (seen["empty"]["nodes"], seen["empty"]["source"]) == ([], {"transport": "zenoh", "domain": 71})
    assert seen["full"] is not None and {n["id"] for n in seen["full"]["nodes"]} == set(ZENOH_NODES)
    assert seen["full"]["source"] == {"transport": "zenoh", "domain": 71}
    assert chatter and chatter[-1]["hz"] == pytest.approx(1.0, abs=0.2), chatter[-3:]
    assert seen["samples"] and b"Hello World: " in seen["samples"][-1][1]
    assert seen["dds"] is not None and seen["dds"]["source"] == {"transport": "dds", "domain": 71}
    assert "/ns1/deep/talker2" not in {n["id"] for n in seen["dds"]["nodes"]}
    assert seen["kept"]


def test_s1112_one_router_look_reads_two_domains_behind_one_router():
    with Bench(71) as bench:
        bench.router()
        bench.zenoh_nodes()
        bench.start("demo_nodes_cpp", "talker", ZENOH, env={"ROS_DOMAIN_ID": "72"})

        def both():
            graphs = router_graphs(ROUTER, 1.0)
            return graphs if counts(graphs) == {71: len(ZENOH_NODES), 72: 1} else None

        graphs = wait_for(both, 15)
    assert graphs is not None
    assert node_names(graphs[71]) == set(ZENOH_NODES) and node_names(graphs[72]) == {"/talker"}
