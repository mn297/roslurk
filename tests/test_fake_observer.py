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
    assert report.newest["/chatter"] == (10, (fixtures_dir / "samples" / "chatter-0.cdr").read_bytes())
    typed = report.taps["/typed"]
    assert (typed.matched, typed.received, typed.hz) == (0, 0, None)
    assert "/typed" not in report.newest
    observer.set_taps({"/typed": string})
    assert "/chatter" not in observer.tap_report().taps
    observer.set_taps({"/typed": string, "/nobody": string})
    clock.now = 110.0
    nobody = observer.tap_report().taps["/nobody"]
    assert (nobody.matched, nobody.received, nobody.hz) == (1, 0, None)
