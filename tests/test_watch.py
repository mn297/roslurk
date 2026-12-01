import io
import json
import re
import sys
import time
from dataclasses import replace

import pytest

from roslurk import cli, sources
from roslurk.address import Address
from roslurk.changes import Change, diff, listed
from roslurk.model import Action, Endpoint, RawGraph, Service, Snapshot, Topic, from_wire, to_wire
from roslurk.query import index, there
from roslurk.text import base_line, change_lines, clock_text
from tests.helpers import ScriptedObserver, run_main
from tests.test_changes import (
    EMPTY, FRAME_1, FRAME_2, FRAMES, NEW_DETECTOR, detector_on, end, graph, node, old_detector, rewire,
)

LATE_LINE = "+ node  /demo/late_node  late_node[1001] on fake-host  (1 sub)"
LATE_VERBOSE = """\
+ node  /demo/late_node  late_node[1001] on fake-host
+ sub   /chatter         /demo/late_node               reliable volatile
"""
REWIRE_LINES = """\
~ pub  /camera/image_raw  /camera/driver       reliable -> best_effort
- sub  /detections        /perception/tracker  reliable volatile
+ sub  /detections_raw    /perception/tracker  reliable volatile
"""
SECOND = "~ node  /perception/detector  second process: detector[4567] on fake-host"
GONE = "~ node  /perception/detector  process gone: detector[1004] on fake-host"
RESTARTED = ("~ node  /perception/detector  restarted: detector[1004] on fake-host -> "
             "detector[4567] on fake-host")


def lines_of(old: Snapshot, new: Snapshot, verbose: bool = False, processes: bool = True) -> list[str]:
    lines = change_lines(listed(diff(old, new, processes)), old, new, verbose)
    assert all(line.isascii() and line == line.rstrip() for line in lines)
    return lines


def test_f717_change_lines_of_a_node_that_joins_and_of_a_rewire(small):
    assert lines_of(FRAME_1, FRAME_2) == [LATE_LINE]
    assert lines_of(FRAME_2, FRAME_1) == [LATE_LINE.replace("+", "-")]
    # Without processes the change has no value, and the label comes from the snapshot.
    assert lines_of(FRAME_1, FRAME_2, processes=False) == [LATE_LINE]
    assert lines_of(FRAME_1, FRAME_2, verbose=True) == LATE_VERBOSE.splitlines()
    assert lines_of(small, rewire(small), processes=False) == REWIRE_LINES.splitlines()
    verbose = lines_of(small, rewire(small), verbose=True, processes=False)
    assert len(verbose) == 4 and verbose[2].split() == ["+", "topic", "/detections_raw",
                                                        "vision_msgs/msg/Detection2DArray"]


def test_f717_a_node_change_says_what_happened_to_its_processes(small):
    old = old_detector(small)
    third = replace(NEW_DETECTOR, id="010f0000000000aa00000000000001c1", pid=5678)
    both, only_new = detector_on(small, old, NEW_DETECTOR), detector_on(small, NEW_DETECTOR)
    assert lines_of(small, both) == [SECOND]
    assert lines_of(both, only_new) == [GONE]
    assert lines_of(small, only_new) == [RESTARTED]
    assert lines_of(both, detector_on(small, old, NEW_DETECTOR, third)) == [
        "~ node  /perception/detector  process added: detector[5678] on fake-host"]
    unknown = Change("changed", "node", "/n", None, None, ("abcdef0123" + "0" * 22,), ("9" * 32,))
    assert change_lines((unknown,), small, small) == ["~ node  /n  restarted: abcdef01 -> 99999999"]


def test_f717_a_second_process_prints_one_line_for_the_links_it_doubles(small):
    both = detector_on(small, old_detector(small), NEW_DETECTOR)
    twin = replace(both, topics=tuple(replace(t, **{
        side: tuple(x for e in getattr(t, side)
                    for x in ((e, replace(e, id="f" * 32)) if e.node == "/perception/detector" else (e,)))
        for side in ("publishers", "subscribers")}) for t in both.topics))
    assert lines_of(small, twin) == [SECOND]
    assert [line.split()[:3] for line in lines_of(small, twin, verbose=True)] == [
        ["~", "node", "/perception/detector"], ["~", "sub", "/camera/image_raw"], ["~", "pub", "/detections"]]
    assert lines_of(twin, detector_on(small, NEW_DETECTOR)) == [GONE]


def test_f717_change_lines_of_links_and_types():
    def ends(count: int, reliability: str = "reliable", type_name: str = "T") -> tuple[Endpoint, ...]:
        return tuple(Endpoint(f"{i:032x}", "p", "/b", type_name, reliability, "volatile") for i in range(count))

    def topic(*publishers: Endpoint, types: tuple[str, ...] = ("T",)) -> Snapshot:
        return graph(topics=[Topic("/t", types, publishers, ())])

    def alone(old: Snapshot, new: Snapshot) -> str:
        (line,) = lines_of(old, new)
        return line

    action = [Action("/act", ("A",), (), ())]
    served = [Action("/act", ("A",), ("/b",), ())]
    assert alone(graph(actions=action), graph(actions=served)) == "+ server  /act  /b  action"
    assert alone(topic(*ends(2)), topic(*ends(1))) == "~ pub  /t  /b  2 endpoints -> 1 endpoint"
    assert alone(topic(), topic(types=("A", "B"))) == "~ topic  /t  types: T -> A, B"
    assert alone(topic(types=("A",)), topic(types=("A", "B"))) == "~ topic  /t  types: A -> A, B"
    retyped = topic(*ends(1, "best_effort", "U"))
    assert alone(topic(*ends(1)), retyped) == "~ pub  /t  /b  T -> U  reliable -> best_effort"
    two = (*ends(1), replace(ends(1, "best_effort")[0], id="f" * 32))
    assert alone(topic(*ends(1)), topic(*two)) == "~ pub  /t  /b  reliable -> best_effort/reliable"
    assert alone(topic(), topic(*two)) == "+ pub  /t  /b  best_effort volatile, reliable volatile"
    unclaimed = replace(ends(1)[0], node=None)
    assert alone(topic(), topic(unclaimed)) == "+ pub  /t  ?  reliable volatile"


DIFF_TEXT = "fake -> fake  2 added  1 removed  1 changed\n" + REWIRE_LINES
SAME_TEXT = "fake -> fake  0 added  0 removed  0 changed\n"


@pytest.fixture
def saved(tmp_path):
    """Give a writer that saves a snapshot under a name in a temporary folder, and returns its path."""

    def save(name: str, snapshot: Snapshot) -> str:
        path = tmp_path / name
        path.write_text(to_wire(snapshot))
        return str(path)

    return save


def test_f718_diff_prints_what_differs_between_two_files(small, saved, capsys, monkeypatch, no_network):
    before, after = saved("before.json", small), saved("after.json", rewire(small))
    assert run_main(["diff", before, after], capsys) == (1, DIFF_TEXT, "")
    monkeypatch.setattr(sys, "stdin", io.StringIO(to_wire(small)))
    assert run_main(["diff", "-", after], capsys) == (1, DIFF_TEXT, "")
    code, out, _ = run_main(["diff", before, after, "--json"], capsys)
    message = json.loads(out)
    assert code == 1 and len(out.splitlines()) == 1 and '"time":null' in out
    assert message["type"] == "changes" and len(message["changes"]) == 4
    _, out, _ = run_main(["diff", before, after, "-v"], capsys)
    lines = out.splitlines()[1:]
    assert len(lines) == 4 and sum(
        line.split() == ["+", "topic", "/detections_raw", "vision_msgs/msg/Detection2DArray"] for line in lines) == 1

    restarted = saved("restarted.json", detector_on(small, NEW_DETECTOR))
    assert run_main(["diff", before, restarted], capsys) == (0, SAME_TEXT, "")
    code, out, _ = run_main(["diff", before, restarted, "--processes"], capsys)
    assert code == 1 and out.splitlines() == ["fake -> fake  0 added  0 removed  1 changed", RESTARTED]


def test_f718_diff_compares_one_file_with_the_live_graph(small, saved, capsys, monkeypatch, empty_snapshot):
    before, asked = saved("before.json", small), []

    def observe(address, seconds, environ):
        asked.append((address, seconds))
        return rewire(small)

    monkeypatch.setattr(cli, "observe", observe)
    assert run_main(["diff", before, "--on", "71", "--seconds", "0.5"], capsys) == (1, DIFF_TEXT, "")
    assert asked == [(Address("dds", 71, ()), 0.5)]
    _, out, _ = run_main(["diff", before, "--on", "71", "--json"], capsys)
    assert abs(json.loads(out)["time"] - time.time()) < 5
    monkeypatch.setattr(cli, "observe", lambda address, seconds, environ: empty_snapshot(address.domain))
    code, out, err = run_main(["diff", before, "--on", "71"], capsys)
    assert code == 1 and out.startswith("fake -> dds:71  0 added  ")
    assert err == "roslurk: nothing seen on dds:71 in 4 s. Run 'roslurk scan' to find active systems.\n"


def test_f719_diff_exits_as_unix_diff(small, saved, capsys, no_network):
    before, after = saved("before.json", small), saved("after.json", rewire(small))
    assert run_main(["diff", before, after], capsys)[0] == 1
    assert run_main(["diff", before, before], capsys) == (0, SAME_TEXT, "")
    for argv, text in (
        (["diff", "/nonexistent", after], "cannot read a snapshot from /nonexistent: "),
        (["diff", "-", "-"], "only one of OLD and NEW may be '-'"),
        (["diff", before, after, "--from", before],
         "diff takes its snapshots as OLD and NEW; --from does not apply"),
        (["--from", before, "diff", before, after],
         "diff takes its snapshots as OLD and NEW; --from does not apply"),
        (["diff", before, after, "--on", "71"], "give NEW or --on, not both"),
    ):
        code, out, err = run_main(argv, capsys)
        assert (code, out) == (2, "") and err.startswith(f"roslurk: {text}") and len(err.splitlines()) == 1

    reader = Endpoint("e" * 32, "e" * 32, "/demo/listener", "rcl_interfaces/msg/Log", "reliable", "volatile")
    rosout = saved("rosout.json", replace(small, topics=tuple(
        replace(t, subscribers=(reader,)) if t.name == "/rosout" else t for t in small.topics)))
    assert run_main(["diff", before, rosout], capsys) == (0, SAME_TEXT + "hidden: 1 change (--all shows them)\n", "")
    code, out, _ = run_main(["diff", before, rosout, "--json"], capsys)
    assert code == 0 and json.loads(out)["hidden"] == 1 and json.loads(out)["changes"] == []
    code, out, _ = run_main(["diff", before, rosout, "--all"], capsys)
    assert code == 1 and out.splitlines() == ["fake -> fake  1 added  0 removed  0 changed",
                                              "+ sub  /rosout  /demo/listener  reliable volatile"]


RAW_1, RAW_2 = (raw for _, raw in FRAMES)


@pytest.fixture
def follow(monkeypatch):
    """Give a function that makes every live command read the given observer, with a short throttle."""

    def use(observer: ScriptedObserver) -> ScriptedObserver:
        monkeypatch.setattr(sources, "open_observer", lambda address, environ: observer)
        monkeypatch.setattr(cli, "FOLLOW_THROTTLE", 0.01)
        return observer

    return use


@pytest.fixture
def no_opener(monkeypatch):
    """Make `sources.open_observer` fail the test if a command opens an observer."""

    def opener(address, environ):
        raise AssertionError("an observer was opened")

    monkeypatch.setattr(sources, "open_observer", opener)


def two_frames() -> ScriptedObserver:
    return ScriptedObserver((0.0, RAW_1), (0.3, RAW_2), interrupt_at=0.6)


def test_f720_clock_text_and_base_line(small, monkeypatch):
    monkeypatch.setenv("TZ", "UTC")
    time.tzset()
    try:
        assert clock_text(1795960923) == "14:02:03"
        assert base_line(small, 1795960921, False) == "fake  5 nodes  3 topics  watching since 14:02:01"
        assert base_line(small, 1795960921, True) == "fake  5 nodes  4 topics  watching since 14:02:01"
        assert base_line(EMPTY, 1795960921, False) == "fake  0 nodes  0 topics  watching since 14:02:01"
    finally:
        monkeypatch.undo()
        time.tzset()


def test_f720_watch_prints_the_base_line_then_each_change(follow, capsys):
    follow(two_frames())
    code, out, err = run_main(["watch", "--on", "71", "--seconds", "0.1"], capsys)
    base, late = out.splitlines()
    assert (code, err) == (130, "")
    assert re.fullmatch(r"fake  5 nodes  3 topics  watching since \d\d:\d\d:\d\d", base)
    assert re.fullmatch(r"\d\d:\d\d:\d\d", late[:8]) and late[8:] == "  " + LATE_LINE

    follow(two_frames())
    code, out, _ = run_main(["watch", "/camera", "--on", "71", "--seconds", "0.1"], capsys)
    assert code == 130 and len(out.splitlines()) == 1 and out.startswith("fake  5 nodes")

    follow(two_frames())
    _, out, _ = run_main(["watch", "-v", "--on", "71", "--seconds", "0.1"], capsys)
    assert [line[10:] for line in out.splitlines()[1:]] == LATE_VERBOSE.splitlines()


def test_f720_watch_flushes_the_base_line_and_each_batch(follow, monkeypatch):
    class Recorder(io.StringIO):
        flushed: list[int] = []  # lines written before each flush

        def flush(self):
            self.flushed.append(len(self.getvalue().splitlines()))

    follow(two_frames())
    monkeypatch.setattr(sys, "stdout", recorder := Recorder())
    assert cli.main(["watch", "--on", "71", "--seconds", "0.1"]) == 130
    assert recorder.flushed[:2] == [1, 2]


def test_f720_watch_on_an_empty_base_hints_and_goes_on(follow, capsys):
    follow(ScriptedObserver((0.2, RAW_1), interrupt_at=0.4))
    code, out, err = run_main(["watch", "--on", "71", "--seconds", "0.1"], capsys)
    assert code == 130 and out.startswith("fake  0 nodes  0 topics  watching since ")
    assert len(out.splitlines()) == 6  # the base line, then one line per node of frame 1
    assert err == "roslurk: nothing seen on fake in 0.1 s. Run 'roslurk scan' to find active systems.\n"


def test_f721_watch_json_prints_one_document_per_line(follow, capsys):
    follow(two_frames())
    code, out, _ = run_main(["watch", "--json", "--on", "71", "--seconds", "0.1"], capsys)
    first, second = out.splitlines()
    message = json.loads(second)
    assert code == 130 and len(from_wire(first).nodes) == 5
    assert (message["type"], message["seq"], message["hidden"]) == ("changes", 2, 0)
    assert message["counts"] == {"added": 2, "removed": 0, "changed": 0}
    assert abs(message["time"] - time.time()) < 5


def test_f721_watch_json_counts_what_the_infrastructure_rule_left_out(follow, capsys):
    def raw(*names: str) -> RawGraph:
        kept = [c for c in RAW_2.node_claims if c.name in names]
        ids = {c.participant_guid for c in kept}
        return RawGraph(tuple(p for p in RAW_2.participants if p.guid in ids),
                        tuple(e for e in RAW_2.endpoints if e.participant_guid in ids), tuple(kept))

    # The talker writes /chatter and /rosout: 3 changes to list, and the /rosout topic and link to hide.
    follow(ScriptedObserver((0.0, raw("driver")), (0.2, raw("driver", "talker")), interrupt_at=0.4))
    _, out, _ = run_main(["watch", "--json", "--on", "71", "--seconds", "0.1"], capsys)
    message = json.loads(out.splitlines()[1])
    assert (message["counts"]["added"], message["hidden"]) == (3, 2)
    follow(ScriptedObserver((0.0, raw("driver")), (0.2, raw("driver", "talker")), interrupt_at=0.4))
    _, out, _ = run_main(["watch", "/camera", "--json", "--on", "71", "--seconds", "0.1"], capsys)
    assert len(out.splitlines()) == 1  # nothing the pattern keeps is listed


def test_f722_watch_refuses_a_file_and_stops_its_observer(follow, no_opener, capsys, monkeypatch):
    refusal = "roslurk: watch reads a live system; --from does not apply\n"
    for argv in (["watch", "--from", "x"], ["--from", "x", "watch"]):
        assert run_main(argv, capsys) == (2, "", refusal)
    observer = follow(two_frames())
    assert run_main(["watch", "--on", "71", "--seconds", "0.1"], capsys)[0] == 130
    assert observer.started and observer.stopped
    observer = follow(ScriptedObserver(interrupt_at=0.05))  # Ctrl-C before the base is taken
    assert run_main(["watch", "--on", "71", "--seconds", "0.2"], capsys) == (130, "", "")
    assert observer.stopped

    def opener(address, environ):
        raise ValueError("no interface nosuch0")

    monkeypatch.setattr(sources, "open_observer", opener)
    assert run_main(["watch", "--on", "71:nosuch0"], capsys) == (2, "", "roslurk: no interface nosuch0\n")


def test_f723_a_name_is_there_when_something_serves_it():
    found = index(graph(
        [node("/n")],
        [Topic("/r", ("T",), (), (end(1, "/n"),)), Topic("/w", ("T",), (end(2, "/n"),), ())],
        [Service("/s", ("S",), ("/n",), ())],
        [Action("/a", ("A",), (), ("/n",))],
    ))
    assert [name for name in ("/n", "/w", "/s", "/r", "/a", "/nosuch") if there(found, name)] == ["/n", "/w", "/s"]


def seconds_in(line: str, words: str) -> float:
    match = re.fullmatch(rf"{words} after (\d+\.\d) s\n", line)
    assert match, line
    return float(match[1])


def test_f723_wait_returns_when_every_name_is_there(follow, capsys):
    observer = follow(ScriptedObserver((0.0, RAW_1), (0.2, RAW_2)))
    start = time.monotonic()
    code, out, err = run_main(["wait", "/demo/talker", "--on", "71"], capsys)
    assert (code, err) == (0, "") and seconds_in(out, "there") < 0.2
    assert time.monotonic() - start < 0.2 and observer.stopped
    observer = follow(ScriptedObserver((0.0, RAW_1), (0.2, RAW_2)))
    start = time.monotonic()
    code, out, _ = run_main(["wait", "demo/late_node", "/chatter", "--on", "71"], capsys)
    assert code == 0 and seconds_in(out, "there") >= 0.2
    assert time.monotonic() - start >= 0.2 and observer.stopped


def test_f723_wait_gone_returns_when_no_name_is_there(follow, capsys):
    observer = follow(ScriptedObserver((0.0, RAW_1), (0.2, RawGraph())))
    start = time.monotonic()
    code, out, _ = run_main(["wait", "/demo/talker", "--gone", "--on", "71", "--seconds", "0.1"], capsys)
    assert code == 0 and seconds_in(out, "gone") >= 0.2
    assert time.monotonic() - start >= 0.2 and observer.stopped
    follow(ScriptedObserver((0.0, RAW_1)))  # a name that is not there counts as gone after --seconds, not before
    start = time.monotonic()
    assert run_main(["wait", "/nosuch", "--gone", "--on", "71", "--seconds", "0.1"], capsys)[0] == 0
    assert time.monotonic() - start >= 0.1


def test_f724_wait_returns_1_when_its_timeout_passes_first(follow, capsys):
    for argv, line in (
        (["/nosuch", "--timeout", "0.2"], "still missing after 0.2 s: /nosuch"),
        (["/demo/talker", "/nosuch", "--timeout", "0.2"], "still missing after 0.2 s: /nosuch"),
        (["zz", "/aa", "--timeout", "0.1"], "still missing after 0.1 s: /zz, /aa"),
        (["/demo/talker", "--gone", "--seconds", "0.05", "--timeout", "0.3"],
         "still there after 0.3 s: /demo/talker"),
    ):
        observer = follow(ScriptedObserver((0.0, RAW_1)))
        assert run_main(["wait", *argv, "--on", "71"], capsys) == (1, "", f"roslurk: {line}\n")
        assert observer.stopped


def test_f724_wait_refuses_what_it_cannot_do_before_it_observes(no_opener, capsys):
    refusal = "roslurk: wait reads a live system; --from does not apply\n"
    for argv in (["wait", "/x", "--from", "f"], ["--from", "f", "wait", "/x"]):
        assert run_main(argv, capsys) == (2, "", refusal)
    for argv, text in (
        (["--timeout", "1"], "--timeout 1 is shorter than --seconds 4"),
        (["--timeout", "0.5", "--seconds", "1"], "--timeout 0.5 is shorter than --seconds 1"),
    ):
        assert run_main(["wait", "/x", "--gone", "--on", "71", *argv], capsys) == (
            2, "", f"roslurk: {text}; a name cannot be known gone sooner\n")
