import dataclasses
import json
import time
import zlib

import pytest

from roslurk.assemble import assemble
from roslurk.changes import diff
from roslurk.feed import Follower, History, SnapshotFeed, watch_all, watch_for
from roslurk.model import RawGraph, to_wire
from roslurk.scenario import FAKE_SOURCE, load_scenario
from tests.helpers import FIXTURES, ManualObserver, ScriptedObserver

SMALL = load_scenario(FIXTURES / "scenario_small.json")


class Delivering:
    """Deliver the given raw graphs at once on start, as an observer that finds a running system does."""

    def __init__(self, *graphs: RawGraph, fail: bool = False):
        self.graphs = graphs
        self.fail = fail
        self.started = False
        self.stopped = False

    def start(self, on_change):
        if self.fail:
            raise RuntimeError("DDS_RETCODE_PRECONDITION_NOT_MET")
        self.started = True
        for graph in self.graphs:
            on_change(graph)

    def stop(self):
        self.stopped = True


def test_f604_a_feed_numbers_each_change_and_drops_equal_content():
    feed = SnapshotFeed(FAKE_SOURCE)
    assert feed.seq == 0 and feed.snapshot == assemble(RawGraph(), FAKE_SOURCE, 0)
    assert feed.push(RawGraph()) is None and feed.seq == 0  # the start counts as empty
    first = feed.push(SMALL[0][1])
    assert first == assemble(SMALL[0][1], FAKE_SOURCE, 1) and feed.snapshot == first and feed.seq == 1
    assert feed.push(SMALL[0][1]) is None and feed.snapshot == first
    # A property that `assemble` does not read changes the raw graph but not the content.
    graph = SMALL[0][1]
    extra = dataclasses.replace(graph.participants[0], properties=(*graph.participants[0].properties, ("zz", "1")))
    same = dataclasses.replace(graph, participants=(extra, *graph.participants[1:]))
    assert same != graph and feed.push(same) is None and feed.seq == 1
    second = feed.push(SMALL[1][1])
    assert second is not None and second.seq == 2 and len(second.nodes) == 6
    back = feed.push(RawGraph())
    assert back == assemble(RawGraph(), FAKE_SOURCE, 3)  # back to empty is a change
    assert feed.push(RawGraph()) is None and feed.seq == 3


def test_f605_watch_for_returns_the_last_raw_graph_and_stops_every_observer():
    observer = Delivering(SMALL[0][1], SMALL[1][1])
    assert watch_for(observer, 0) == SMALL[1][1] and observer.stopped
    assert watch_for(Delivering(), 0) is None
    assert watch_for(Delivering(SMALL[0][1], RawGraph()), 0) == RawGraph()  # an empty graph that came is not None

    observers = [Delivering(SMALL[0][1]), Delivering(), Delivering(SMALL[1][1])]
    start = time.monotonic()
    assert watch_all(observers, 0.1) == [SMALL[0][1], None, SMALL[1][1]]
    assert time.monotonic() - start < 0.25  # one wait for all three, not one each
    assert all(o.stopped for o in observers)

    good, bad, late = Delivering(), Delivering(fail=True), Delivering()
    with pytest.raises(RuntimeError):
        watch_all(iter([good, bad, late]), 0)
    assert good.stopped and not late.started


def test_f715_a_follower_gives_each_changed_snapshot_once():
    (_, frame_1), (_, frame_2) = SMALL
    observer = ManualObserver()
    with Follower(observer, throttle=0) as follower:
        assert follower.snapshot == assemble(RawGraph(), FAKE_SOURCE, 0)
        assert follower.next(0) is None
        observer.report(frame_1)
        first = follower.next(0)
        assert first == assemble(frame_1, FAKE_SOURCE, 1) and len(first.nodes) == 5
        observer.report(frame_1)
        assert follower.next(0) is None and follower.snapshot == first
        observer.report(frame_2)
        second = follower.next(0)
        assert (second.seq, len(second.nodes)) == (2, 6) and follower.snapshot == second
        assert not observer.stopped
    assert observer.stopped

    observer = ManualObserver()
    with pytest.raises(RuntimeError), Follower(observer, throttle=0.05) as follower:
        observer.report(frame_1)
        observer.report(frame_2)
        assert follower.next(1) == assemble(frame_2, FAKE_SOURCE, 1)  # the newest raw graph of the window
        raise RuntimeError("stop")
    assert observer.stopped


def test_f715_a_follower_waits_out_its_throttle_and_its_timeout():
    (_, frame_1), (_, frame_2) = SMALL
    with Follower(ManualObserver(), throttle=0.05) as follower:
        start = time.monotonic()
        assert follower.next(0.02) is None
        assert 0.02 <= time.monotonic() - start < 0.05
    scripted = ScriptedObserver((0.0, frame_1), (0.02, frame_2), (0.08, RawGraph()))
    with Follower(scripted, throttle=0.05) as follower:
        start = time.monotonic()
        seqs, nodes = [], []
        while len(seqs) < 2:
            snapshot = follower.next(None)
            seqs.append(snapshot.seq)
            nodes.append(len(snapshot.nodes))
        assert (seqs, nodes) == ([1, 2], [6, 0]) and time.monotonic() - start >= 0.1
    assert scripted.stopped


def test_f715_a_follower_that_fails_to_start_stops_its_observer():
    class Failing(ManualObserver):
        def start(self, on_change):
            raise RuntimeError("DDS_RETCODE_PRECONDITION_NOT_MET")

    observer = Failing()
    with pytest.raises(RuntimeError), Follower(observer):
        pass
    assert observer.stopped


def _frames() -> list:
    """Give the two frames of the small scenario as snapshots with their wire texts, `seq` 0."""
    snapshots = [assemble(graph, FAKE_SOURCE, 0) for _, graph in SMALL]
    return [(s, to_wire(s)) for s in snapshots]


def _added_in_turn(history: History, times: int) -> list:
    """Add the two frames in turn, `seq` 1 up, at time 100 + `seq`; return what each `add` gave."""
    pairs = _frames()
    given = []
    for seq in range(1, times + 1):
        snapshot, _ = pairs[(seq - 1) % 2]
        numbered = dataclasses.replace(snapshot, seq=seq)
        given.append(history.add(numbered, to_wire(numbered), 100.0 + seq))
    return given


def test_f802_history_keeps_the_newest_entries_packed_with_their_changes():
    late = diff(*(s for s, _ in _frames()))
    gone = diff(*reversed([s for s, _ in _frames()]))
    whole = History()
    _added_in_turn(whole, 2)
    assert [(e.seq, e.time, e.changes) for e in whole.entries] == [(1, 101.0, ()), (2, 102.0, late)]
    assert [p.process_name for p in whole.entries[1].participants] == ["late_node"]
    assert whole.entries[0].participants == ()

    three = History(max_count=3)
    given = _added_in_turn(three, 5)
    assert given[-1] == three.entries[-1]
    assert [e.seq for e in three.entries] == [3, 4, 5]
    assert [e.changes for e in three.entries] == [gone, late, gone]
    assert all(zlib.decompress(e.packed).decode() == three.text(e.seq) for e in three.entries)

    sizes = [len(e.packed) for e in whole.entries]
    small = History(max_bytes=sum(sizes) - 1)
    _added_in_turn(small, 2)
    assert [e.seq for e in small.entries] == [2]

    none = History(max_count=0)
    assert _added_in_turn(none, 2) == [None, None] and none.entries == ()


def test_f803_history_gives_back_a_kept_text_byte_for_byte():
    history = History(max_count=3)
    _added_in_turn(history, 5)
    texts = {seq: to_wire(dataclasses.replace(_frames()[(seq - 1) % 2][0], seq=seq)) for seq in range(1, 6)}
    assert [history.text(seq) for seq in (3, 4, 5)] == [texts[3], texts[4], texts[5]]
    assert history.text(1) is None and history.text(2) is None and history.text(9) is None


def test_c801_history_add_of_300_nodes_is_fast(big, budget_scale):
    gone = "/navigation/unit0/node_226"
    (participant,) = next(n for n in big.nodes if n.id == gone).participants
    after = dataclasses.replace(
        big, seq=big.seq + 1, participants=tuple(p for p in big.participants if p.id != participant),
        nodes=tuple(n for n in big.nodes if n.id != gone),
        topics=tuple(dataclasses.replace(t, publishers=tuple(e for e in t.publishers if e.node != gone),
                                         subscribers=tuple(e for e in t.subscribers if e.node != gone))
                     for t in big.topics))
    first, second = to_wire(big), to_wire(after)
    spent = 0.0
    for _ in range(10):
        history = History()
        history.add(big, first, 1.0)
        start = time.perf_counter()
        entry = history.add(after, second, 2.0)
        spent += time.perf_counter() - start
    mean_ms = spent * 100  # 10 runs: seconds to mean milliseconds
    print(f"C801: History.add of a 300-node snapshot took {mean_ms:.2f} ms, mean of 10; packed {len(entry.packed)} B")
    assert len(entry.changes) == 8
    assert mean_ms < 20 * budget_scale


def test_f805_the_recording_lines_hold_the_snapshot_text_unchanged(small):
    from roslurk.messages import frame_json, recording_json
    from roslurk.model import from_wire

    text = (FIXTURES / "snapshot_small.json").read_text().rstrip("\n")
    head = json.loads(recording_json(small.source, "dds:71", 1795456413.12345))
    assert head == {"type": "recording", "schema": 1, "source": {"transport": "fake", "domain": None},
                    "address": "dds:71", "started": 1795456413.123}
    line = frame_json(text, 1795456416.8479)
    assert line == '{"type":"frame","schema":1,"time":1795456416.848,"snapshot":' + text + "}"
    frame = json.loads(line)
    assert list(frame) == ["type", "schema", "time", "snapshot"]
    assert to_wire(from_wire(json.dumps(frame["snapshot"], separators=(",", ":"), ensure_ascii=False))) == text
    assert json.loads(recording_json(small.source, None, 1.0))["address"] is None


def _recording(tmp_path, lines: list[str], name: str = "run.ndjson"):
    path = tmp_path / name
    path.write_text("".join(line + "\n" for line in lines))
    return path


def test_f806_read_recording_gives_each_frame_and_skips_a_cut_off_last_line(tmp_path):
    from roslurk.feed import read_recording
    from roslurk.messages import frame_json, recording_json

    snapshots = [dataclasses.replace(s, seq=seq) for seq, (s, _) in enumerate(_frames() + _frames()[:1], 1)]
    head = recording_json(FAKE_SOURCE, None, 100.0)
    frames = [frame_json(to_wire(s), 100.0 + s.seq) for s in snapshots]
    whole = read_recording(_recording(tmp_path, [head, *frames]))
    assert [(t, s.seq, len(s.nodes)) for t, s in whole] == [(101.0, 1, 5), (102.0, 2, 6), (103.0, 3, 5)]
    assert whole[1][1] == snapshots[1]
    cut = _recording(tmp_path, [head, *frames[:2], frames[2][: len(frames[2]) // 2]], "cut.ndjson")
    assert [s.seq for _, s in read_recording(cut)] == [1, 2]
    bad = _recording(tmp_path, [head, frames[0], "{}", frames[2]], "bad.ndjson")
    with pytest.raises(ValueError, match="line 3"):
        read_recording(bad)
    headless = _recording(tmp_path, frames, "headless.ndjson")
    with pytest.raises(ValueError, match="line 1"):
        read_recording(headless)



def test_f976_a_recording_roslurk_cannot_read_says_why_and_a_gzip_file_reads(tmp_path, capsys):
    import gzip

    from roslurk.cli import main
    from roslurk.feed import read_recording
    from roslurk.messages import frame_json, recording_json

    snapshots = [dataclasses.replace(s, seq=seq) for seq, (s, _) in enumerate(_frames(), 1)]
    head = recording_json(FAKE_SOURCE, "dds:71:lo", 100.0)
    frames = [frame_json(to_wire(s), 100.0 + s.seq) for s in snapshots]
    plain = _recording(tmp_path, [head, *frames])
    packed = tmp_path / "run.ndjson.gz"
    packed.write_bytes(gzip.compress(plain.read_bytes()))
    assert read_recording(packed) == read_recording(plain) and len(read_recording(plain)) == 2

    newer = _recording(tmp_path, [head.replace('"schema":1', '"schema":9'), *frames], "newer.ndjson")
    with pytest.raises(ValueError, match="line 1 is a recording of schema 9; this roslurk reads schema 1; a newer"):
        read_recording(newer)
    later = _recording(tmp_path, [head, frames[0].replace('"schema":1', '"schema":9', 1), frames[1]], "later.ndjson")
    with pytest.raises(ValueError, match="line 2 is a frame of schema 9; this roslurk reads schema 1"):
        read_recording(later)
    for address in ("dds:999", "x" * 500, 7):
        bad = _recording(tmp_path, [head.replace('"dds:71:lo"', json.dumps(address)), *frames], "bad.ndjson")
        with pytest.raises(ValueError, match="line 1 names a bad address: ") as refused:
            read_recording(bad)
        assert len(str(refused.value)) < len(str(bad)) + 250
    assert main(["serve", "--from", str(bad)]) == 2
    out, err = capsys.readouterr()
    assert out == "" and err.startswith(f"roslurk: cannot read a recording from {bad}: ") and len(err.splitlines()) == 1
    from roslurk.cli import read_replay

    assert read_replay(str(packed)) == (head, read_recording(plain))


def test_f715_ctrl_c_ends_a_wait_with_no_limit():
    scripted = ScriptedObserver(interrupt_at=0.05)
    start = time.monotonic()
    with pytest.raises(KeyboardInterrupt), Follower(scripted) as follower:
        follower.next(None)
    assert scripted.stopped and time.monotonic() - start < 0.5
