import json

from roslurk.fake_observer import FakeObserver
from roslurk.observer import TapSpec


class Clock:
    def __init__(self):
        self.now = 100.0

    def __call__(self) -> float:
        return self.now


def test_f14_frames_follow_the_clock_and_loop(fixtures_dir):
    clock, graphs = Clock(), []
    observer = FakeObserver(fixtures_dir / "scenario_small.json", clock=clock)
    observer.start(graphs.append, thread=False)
    for t in (0, 3.1, 6.1, 9.1):
        clock.now = 100.0 + t
        observer.poll()
    assert [len(g.node_claims) for g in graphs] == [5, 6, 5, 6]
    observer.poll()
    assert len(graphs) == 4  # no change, no delivery
    assert observer.source.transport == "fake" and observer.source.domain is None


def test_f303_fake_taps_follow_the_script_on_the_clock(fixtures_dir):
    clock = Clock()
    observer = FakeObserver(fixtures_dir / "scenario_inspect.json", clock=clock)
    observer.start(lambda graph: None, thread=False)
    string = TapSpec("std_msgs/msg/String")
    observer.set_taps({"/chatter": string, "/typed": string})
    clock.now = 100.15
    report = observer.tap_report()
    assert report.at == 100.15
    assert report.taps["/chatter"].received == 1 and report.taps["/chatter"].hz is None
    clock.now = 101.0
    report = observer.tap_report()
    chatter = report.taps["/chatter"]
    assert (chatter.received, chatter.hz, chatter.matched) == (10, 10.0, 1)
    assert chatter.type_hashes == ("RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18",)
    assert chatter.mean_size == 24 and chatter.bytes_per_s == 240
    assert report.newest["/chatter"][:3] == (10, (fixtures_dir / "samples" / "chatter-0.cdr").read_bytes(), None)
    typed = report.taps["/typed"]
    assert (typed.matched, typed.received, typed.hz) == (0, 0, None)
    assert "/typed" not in report.newest
    observer.set_taps({"/typed": string})
    assert "/chatter" not in observer.tap_report().taps
    observer.set_taps({"/typed": string, "/nobody": string})
    clock.now = 110.0
    nobody = observer.tap_report().taps["/nobody"]
    assert (nobody.matched, nobody.received, nobody.hz) == (1, 0, None)


def test_f1071_an_ended_process_runs_again_each_loop_and_its_topic_sends_nothing_meanwhile(tmp_path):
    string = "std_msgs/msg/String"
    path = tmp_path / "scenario.json"
    path.write_text(json.dumps({"host": "demo-host", "loop_seconds": 10, "ended": {"7": 4}, "frames": [
        {"at": 0, "nodes": [{"name": "/lidar", "pid": 7, "pubs": {"/scan": string, "/diag": string}, "subs": {}},
                            {"name": "/manager", "pid": 8, "pubs": {"/diag": string}, "subs": {}}]}],
        "taps": {"/scan": {"hz": 10, "size": 8}, "/diag": {"hz": 10, "size": 8}}}))
    clock = Clock()
    observer = FakeObserver(path, clock=clock)
    assert observer.processes.host == "demo-host"
    observer.start(lambda graph: None, thread=False)
    observer.poll()
    observer.set_taps({"/scan": TapSpec(string), "/diag": TapSpec(string)})

    def at(seconds):
        clock.now = 100.0 + seconds
        observer.poll()
        return observer.tap_report()

    report = at(2)
    assert report.taps["/scan"].hz == report.taps["/diag"].hz == 10.0
    report = at(5)
    assert not observer.processes.alive(7) and observer.processes.alive(8)
    scan = report.taps["/scan"]
    assert (scan.hz, scan.matched, "/scan" in report.newest) == (None, 1, False)
    assert report.taps["/diag"].hz == 10.0  # Its second writer still runs.
    report = at(11)
    assert observer.processes.alive(7) and report.taps["/scan"].hz == 10.0


def test_f1143_a_fake_call_answers_a_response_of_zeros(fixtures_dir):
    from roslurk.calls import Reply

    observer = FakeObserver(fixtures_dir / "scenario_services.json")
    reply = observer.call("/add_two_ints", "example_interfaces/srv/AddTwoInts", b"\x00\x01\x00\x00" + bytes(16),
                          "plain", 1.0)
    assert reply == Reply(b"\x00\x01\x00\x00" + bytes(64), True)
