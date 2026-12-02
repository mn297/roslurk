import json
import shutil

from roslurk.scenario import TapScript, frames, load_scenario, taps
from tools.write_fixtures import write_fixtures

GENERATED = ("snapshot_small.json", "scenario_300.json", "snapshot_300.json", "recording_old.ndjson")


def test_f10_load_small(fixtures_dir):
    loaded = load_scenario(fixtures_dir / "scenario_small.json")
    assert [at for at, _ in loaded] == [0.0, 3.0]
    first, second = loaded[0][1], loaded[1][1]
    assert len(second.node_claims) == len(first.node_claims) + 1 == 6
    # Sorted names: /camera/driver, /demo/late_node, /demo/listener, /demo/talker, ...
    talker = next(c for c in first.node_claims if c.name == "talker")
    assert talker.participant_guid.hex() == "010f0000" "00000003" "00000000" "000001c1"
    assert talker.namespace == "/demo"
    pubs = [e for e in first.endpoints if e.participant_guid == talker.participant_guid]
    by_topic = {e.dds_topic: e for e in pubs}
    assert by_topic["rt/chatter"].guid.hex() == "010f00000000000300000000" "000001" "03"
    assert by_topic["rt/rosout"].guid.hex() == "010f00000000000300000000" "000002" "03"
    assert by_topic["rt/chatter"].dds_type == "std_msgs::msg::dds_::String_"
    assert talker.endpoint_guids == frozenset(e.guid for e in pubs)
    listener = next(c for c in first.node_claims if c.name == "listener")
    sub = next(e for e in first.endpoints if e.guid in listener.endpoint_guids and e.direction == "sub")
    assert sub.guid.hex() == "010f00000000000200000000" "000002" "04"
    participant = next(p for p in first.participants if p.guid == talker.participant_guid)
    assert dict(participant.properties) == {"__Hostname": "fake-host", "__Pid": "1003", "__ProcessName": "talker"}


def test_f11_fixtures_regenerate_byte_equal(tmp_path, fixtures_dir):
    shutil.copy(fixtures_dir / "scenario_small.json", tmp_path)
    write_fixtures(tmp_path)
    for name in GENERATED:
        assert (tmp_path / name).read_bytes() == (fixtures_dir / name).read_bytes(), name
    big = json.loads((fixtures_dir / "snapshot_300.json").read_text())
    assert len(big["nodes"]) == 300 and len(big["topics"]) == 1000
    assert big["seq"] == 1 and big["source"] == {"transport": "fake", "domain": None}
    small = json.loads((fixtures_dir / "snapshot_small.json").read_text())
    assert len(small["nodes"]) == 5 and small["seq"] == 1


def test_f307_scenario_taps(fixtures_dir):
    inspect = json.loads((fixtures_dir / "scenario_inspect.json").read_text())
    scripts = taps(inspect, fixtures_dir)
    assert sorted(scripts) == ["/camera/image_raw", "/chatter", "/goal_pose", "/joint_states", "/lowstate", "/typed"]
    chatter = scripts["/chatter"]
    assert chatter == TapScript(
        10.0,
        tuple((fixtures_dir / "samples" / f"chatter-{i}.cdr").read_bytes() for i in range(3)),
        "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18",
        1,
    )
    assert scripts["/typed"] == TapScript(10.0, (bytes(24),), None, 0)
    assert len(scripts["/camera/image_raw"].samples[0]) == 921652
    small = json.loads((fixtures_dir / "scenario_small.json").read_text())
    assert taps(small, fixtures_dir) == {}
    loaded = frames(inspect)
    assert len(loaded) == 1 and len(loaded[0][1].node_claims) == 8


def test_f1070_a_scenario_names_its_host_its_processes_each_endpoints_qos_and_split_samples(tmp_path):
    (tmp_path / "poses.cdr").write_bytes(b"aabbcc")
    split = taps({"taps": {"/pose": {"hz": 1, "files": ["poses.cdr"], "split": 2}}}, tmp_path)
    assert split["/pose"].samples == (b"aa", b"bb", b"cc")
    best_effort = {"type": "sensor_msgs/msg/LaserScan", "reliability": "best_effort"}
    latched = {"type": "std_msgs/msg/String", "durability": "transient_local"}
    ((_, graph),) = frames({"host": "demo-host", "frames": [{"at": 0, "nodes": [
        {"name": "/a", "pid": 7, "process": "container", "pubs": {"/scan": best_effort}, "subs": {}},
        {"name": "/b", "pid": 7, "pubs": {"/x": "std_msgs/msg/String"}, "subs": {"/map": latched}},
        {"name": "/c", "pubs": {}, "subs": {"/x": "std_msgs/msg/String"}},
    ]}]})
    alone, shared = graph.participants  # sorted by GUID: the node-index GUID first
    assert len(graph.participants) == 2 and shared.guid.hex() == "010f0001" "00000007" "00000000" "000001c1"
    assert dict(shared.properties) == {"__Hostname": "demo-host", "__Pid": "7", "__ProcessName": "container"}
    assert dict(alone.properties) == {"__Hostname": "demo-host", "__Pid": "1002", "__ProcessName": "c"}
    assert alone.guid.hex() == "010f0000" "00000002" "00000000" "000001c1"
    ends = {(e.dds_topic, e.direction): e for e in graph.endpoints}
    assert [ends[key].guid.hex()[24:] for key in (("rt/scan", "pub"), ("rt/x", "pub"), ("rt/map", "sub"))] == [
        "00000103", "00000203", "00000304"]
    qos = {key: (e.reliability, e.durability) for key, e in ends.items()}
    assert qos == {("rt/scan", "pub"): ("best_effort", "volatile"), ("rt/x", "pub"): ("reliable", "volatile"),
                   ("rt/map", "sub"): ("reliable", "transient_local"), ("rt/x", "sub"): ("reliable", "volatile")}
    claims = {c.name: c for c in graph.node_claims}
    assert claims["a"].participant_guid == claims["b"].participant_guid == shared.guid
    assert claims["b"].endpoint_guids == {ends[("rt/x", "pub")].guid, ends[("rt/map", "sub")].guid}
