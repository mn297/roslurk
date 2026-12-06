import struct

import pytest
from cyclonedds.core import Policy, Qos

from roslurk import dds_readers
from roslurk.assemble import participant
from roslurk.dds_observer import (
    Gid, NodeEntitiesInfo, ParticipantEntitiesInfo, _properties, _qos, announced_types, claims_of,
)
from roslurk.dds_taps import plan_taps, tap_qos
from roslurk.model import RawNodeClaim, RawParticipant
from roslurk.observer import TapSpec

STRING, INT32 = "std_msgs/msg/String", "std_msgs/msg/Int32"


def test_f1009_a_binding_whose_type_information_is_not_found_gets_a_plain_reader_and_one_warning(monkeypatch, caplog):
    class NoEntity:
        """A topic that is no DDS entity, so the library gives no struct to search."""

        _ref = 0
        data_type = ParticipantEntitiesInfo

    ParticipantEntitiesInfo.__idl__.fill_type_data()
    created = []
    monkeypatch.setattr(dds_readers, "DataReader", lambda *args, **options: created.append((args, options)) or "reader")
    monkeypatch.setattr(dds_readers, "_warned", False)
    topic, qos = NoEntity(), Qos(Policy.Reliability.BestEffort)
    assert dds_readers._size_addresses(topic) is None
    with caplog.at_level("WARNING", logger="roslurk.dds_readers"):
        assert dds_readers.name_matched_reader("participant", topic, qos) == "reader"
        assert dds_readers.name_matched_reader("participant", topic, qos) == "reader"
    assert created == [(("participant", topic), {"qos": qos})] * 2
    assert [record.levelname for record in caplog.records] == ["WARNING"]


def test_f607_a_tap_reopens_when_its_type_changes_and_keeps_its_reader_when_selected():
    opened = {"/a": (TapSpec(STRING), None), "/b": (TapSpec(STRING), None)}
    wanted = {"/a": TapSpec(INT32), "/b": TapSpec(STRING, selected=True)}
    drop, opening = plan_taps(wanted, opened, {})
    assert drop == ["/a"]
    assert opening == {"/a": TapSpec(INT32)}


def test_f608_qos_reads_reliability_and_durability_from_the_policy_text():
    # A builtin sample's `qos` is a `Qos`; its policies come back as instances of the library's policy classes.
    assert _qos(Qos(), "pub") == ("reliable", "volatile")
    assert _qos(Qos(), "sub") == ("best_effort", "volatile")
    cases = [
        (Qos(Policy.Reliability.Reliable(1_000_000_000), Policy.Durability.TransientLocal), "sub",
         ("reliable", "transient_local")),
        (Qos(Policy.Reliability.BestEffort, Policy.Durability.Transient, Policy.History.KeepLast(10)), "pub",
         ("best_effort", "transient")),
        (Qos(Policy.Durability.Persistent), "pub", ("reliable", "persistent")),
        (Qos(Policy.Durability.Volatile, Policy.Reliability.Reliable(0)), "sub", ("reliable", "volatile")),
        ([Policy.Reliability.BestEffort, Policy.Durability.TransientLocal], "pub", ("best_effort", "transient_local")),
    ]
    for qos, direction, expected in cases:
        assert _qos(qos, direction) == expected, (qos, direction)


def test_f1133_a_dds_participant_cannot_name_its_own_vendor():
    qos = Qos(Policy.Property("roslurk.vendor", "Zenoh"), Policy.Property("roslurk.x", "1"),
              Policy.Property("__Pid", "4242"))
    assert _properties(qos) == (("__Pid", "4242"),)
    cyclone = bytes.fromhex("0110") + bytes(14)
    assert participant(RawParticipant(cyclone, _properties(qos))).vendor == "Cyclone DDS"


def test_f609_plan_taps_opens_drops_and_follows_the_announced_type_id():
    string = TapSpec(STRING)
    assert plan_taps({"/a": string, "/b": string}, {}, {}) == ([], {"/a": string, "/b": string})
    assert plan_taps({"/a": string}, {"/a": (string, None), "/b": (string, None)}, {}) == (["/b"], {})
    # A tap opened before its writer's type id was known reopens with it, and then stays.
    assert plan_taps({"/a": string}, {"/a": (string, None)}, {"rt/a": "id-1"}) == (["/a"], {"/a": string})
    assert plan_taps({"/a": string}, {"/a": (string, "id-1")}, {"rt/a": "id-1"}) == ([], {})
    assert plan_taps({"/a": string}, {"/a": (string, "id-1")}, {"rt/a": "id-2"}) == (["/a"], {"/a": string})
    assert plan_taps({"/a": string}, {"/a": (string, "id-1")}, {}) == (["/a"], {"/a": string})


def test_f1202_a_latched_tap_is_reliable_and_transient_local_and_reopens_when_latched_changes():
    status = "action_msgs/msg/GoalStatusArray"
    latched = tap_qos(TapSpec(status, selected=True, latched=True), 1000)
    assert latched[Policy.Reliability] == Policy.Reliability.Reliable(1_000_000_000)
    assert latched[Policy.Durability] == Policy.Durability.TransientLocal
    assert latched[Policy.History] == Policy.History.KeepLast(1000)
    plain = tap_qos(TapSpec(STRING, selected=True), 4)
    assert (plain[Policy.Reliability], plain[Policy.Durability], plain[Policy.History]) == (
        Policy.Reliability.BestEffort, Policy.Durability.Volatile, Policy.History.KeepLast(4))
    opened = {"/s": (TapSpec(status, latched=True), None)}
    assert plan_taps({"/s": TapSpec(status, selected=True, latched=True)}, opened, {}) == ([], {})
    assert plan_taps({"/s": TapSpec(status)}, opened, {}) == (["/s"], {"/s": TapSpec(status)})


def test_f610_the_writer_with_the_smallest_guid_names_a_topics_type():
    typed = [(bytes([2]) * 16, "rt/a", "id-2"), (bytes([1]) * 16, "rt/a", "id-1"), (bytes([3]) * 16, "rt/b", "id-3")]
    assert announced_types(typed) == {"rt/a": "id-1", "rt/b": "id-3"}
    assert announced_types(reversed(typed)) == {"rt/a": "id-1", "rt/b": "id-3"}
    assert announced_types([]) == {}


def gid(n: int) -> Gid:
    return Gid([n] * 16)


def test_f611_claims_of_the_alive_participants_with_their_endpoint_guids():
    talker, gone = bytes([1]) * 16, bytes([2]) * 16
    claims = {
        talker: ParticipantEntitiesInfo(gid(1), [NodeEntitiesInfo("/", "talker", [gid(3)], [gid(4), gid(5)]),
                                                 NodeEntitiesInfo("/ns", "relay", [], [])]),
        gone: ParticipantEntitiesInfo(gid(2), [NodeEntitiesInfo("/", "listener", [gid(6)], [])]),
    }
    endpoints = frozenset({bytes([3]) * 16, bytes([4]) * 16, bytes([5]) * 16})
    assert claims_of(claims, {talker}) == [RawNodeClaim(talker, "/", "talker", endpoints),
                                           RawNodeClaim(talker, "/ns", "relay", frozenset())]
    # A participant DDS dropped keeps its sample, so its claim comes back when DDS hears it again.
    assert claims_of(claims, {talker, gone})[2] == RawNodeClaim(gone, "/", "listener", frozenset({bytes([6]) * 16}))
    assert claims_of(claims, set()) == []


def info_cdr(gid_bytes: int, owner: int, nodes: list[tuple[str, str, list[int], list[int]]]) -> bytes:
    """Spell a `ParticipantEntitiesInfo` as little-endian CDR whose Gids hold a 16-byte GUID and a zero tail."""
    def gid_cdr(n: int) -> bytes:
        return bytes([n] * 16).ljust(gid_bytes, b"\0")

    out = struct.pack("<4B", 0, 1, 0, 0) + gid_cdr(owner) + struct.pack("<I", len(nodes))
    for namespace, name, readers, writers in nodes:
        for text in (namespace, name):
            out += struct.pack("<I", len(text) + 1) + text.encode() + b"\0"
            out += b"\0" * (-len(out) % 4)
        for gids in (readers, writers):
            out += struct.pack("<I", len(gids)) + b"".join(map(gid_cdr, gids))
    return out


@pytest.mark.parametrize("nodes", [
    [],
    [("/", "bare", [], [])],
    [("/", "talker", [3], [4, 5])],
    [("/", "talker", [3], [4]), ("/ns", "relay", [5, 6], [])],
])
def test_f612_discovery_info_reads_the_same_with_16_and_24_byte_gids(nodes):
    owner = bytes([1]) * 16
    expected = [RawNodeClaim(owner, namespace, name, frozenset(bytes([n]) * 16 for n in [*readers, *writers]))
                for namespace, name, readers, writers in nodes]
    for gid_bytes in (16, 24):
        info = ParticipantEntitiesInfo.deserialize(info_cdr(gid_bytes, 1, nodes))
        assert bytes(info.gid.data) == owner
        assert claims_of({owner: info}, {owner}) == expected, gid_bytes


def test_f612_discovery_info_of_a_live_humble_process(fixtures_dir):
    info = ParticipantEntitiesInfo.deserialize((fixtures_dir / "discovery_info_humble.cdr").read_bytes())
    owner = bytes.fromhex("010f79081600854a00000000000001c1")
    assert bytes(info.gid.data) == owner
    (claim,) = claims_of({owner: info}, {owner})
    assert (claim.namespace, claim.name) == ("/", "costmap_node")
    # An endpoint's GUID starts with the 12-byte prefix of its participant's GUID.
    assert {(len(g), g[:12]) for g in claim.endpoint_guids} == {(16, owner[:12])}
    assert len(claim.endpoint_guids) == 17


def test_f962_the_observer_keeps_4096_claims_and_drops_gone_participants_first():
    from roslurk.dds_observer import CLAIMS_MAX, keep_claim, prune_claims

    assert CLAIMS_MAX == 4096
    claims: dict = {}
    for number in range(4100):
        keep_claim(claims, bytes([number % 256, number // 256]), f"sample {number}")
    alive = {bytes([0, 0]), bytes([1, 0]), bytes([4099 % 256, 4099 // 256])}
    keep_claim(claims, bytes([2, 0]), "sample 2 again")
    prune_claims(claims, alive)
    assert len(claims) == 4096 and list(claims)[-1] == bytes([2, 0]) and claims[bytes([2, 0])] == "sample 2 again"
    assert all(bytes([n, 0]) not in claims for n in (3, 4, 5, 6)) and bytes([7, 0]) in claims
    prune_claims(claims, alive, limit=4)
    assert list(claims) == [bytes([0, 0]), bytes([1, 0]), bytes([4099 % 256, 4099 // 256]), bytes([2, 0])]
    many = {bytes([n]): n for n in range(5)}
    prune_claims(many, set(many), limit=4)
    assert len(many) == 5


def test_f1027_a_second_observer_of_a_domain_names_it_as_the_external_domain_id(monkeypatch):
    from roslurk import host
    from roslurk.address import parse_address
    from roslurk.dds_config import external_domain, interface_config
    from roslurk.dds_observer import DdsObserver
    from roslurk.sources import open_observer

    config = interface_config(["eno1"])
    named = external_domain(config, 71)
    assert "<Discovery><ExternalDomainId>71</ExternalDomainId><ParticipantIndex>none</ParticipantIndex>" in named
    assert named.replace("<ExternalDomainId>71</ExternalDomainId>", "") == config
    with pytest.raises(ValueError, match="no <Discovery> element"):
        external_domain("<CycloneDDS><Domain/></CycloneDDS>", 71)
    second, plain = DdsObserver(71, named, ("eno1",), 233), DdsObserver(71)
    for observer in (second, plain):
        assert observer.address.domain == 71 and observer.source.domain == 71
    assert (second.instance, plain.instance) == (233, None)

    monkeypatch.setattr(host, "interface_names", lambda: {1: "lo", 2: "eno1"})
    opened = open_observer(parse_address("dds:71:eno1"), {}, 233)
    assert (opened.instance, opened.address, opened._config) == (233, parse_address("dds:71:eno1"), named)
    first = open_observer(parse_address("dds:71:eno1"), {})
    assert (first.instance, first._config) == (None, config)
    with pytest.raises(ValueError, match="names an interface"):
        open_observer(parse_address("dds:71"), {}, 233)


def test_f1140_a_request_type_writes_the_bytes_it_was_given_and_declares_no_field():
    from roslurk.dds_calls import _request_type

    name = "example_interfaces::srv::dds_::AddTwoInts_Request_"
    kind = _request_type(name)
    structs = [pair.type_object.complete.struct_type
               for pair in kind.__idl__.get_type_mapping().identifier_object_pair_complete]
    assert [(s.header.detail.type_name, list(s.member_seq)) for s in structs] == [(name, [])]
    payload = b"\x00\x01\x00\x00" + struct.pack("<qq", 20, 22)
    sample = kind()
    sample.payload = payload
    assert sample.serialize(use_version_2=False) == payload
    assert _request_type(name) is kind


def test_f1140_a_reply_is_picked_by_its_id_or_as_the_first_to_come():
    from roslurk.calls import Reply, with_id
    from roslurk.dds_calls import pick_reply

    response = b"\x00\x01\x00\x00" + struct.pack("<q", 42)
    other = b"\x00\x01\x00\x00" + struct.pack("<q", 7)
    assert pick_reply("plain", [response, other], 5, 1) == Reply(response, False)
    assert pick_reply("plain", [], 5, 1) is None
    theirs, ours = with_id(other, 6, 1), with_id(response, 5, 1)
    assert pick_reply("id", [theirs, ours], 5, 1) == Reply(response, True)
    assert pick_reply("id", [theirs, with_id(response, 5, 2), b"\x00\x01\x00\x00"], 5, 1) is None


def test_f1140_a_failed_call_leaves_no_reference_to_the_participant(monkeypatch):
    import gc
    import weakref

    from roslurk import dds_calls
    from roslurk.calls import CallFailed

    class Part:
        pass

    monkeypatch.setattr(dds_calls, "Topic", lambda *args: None)
    monkeypatch.setattr(dds_calls, "name_matched", lambda *args: None)
    monkeypatch.setattr(dds_calls, "_exchange", lambda *args: CallFailed("no reply from /s in 1 s"))
    part = Part()
    gone = weakref.ref(part)
    # With the collector off, only a reference cycle through the raised error could keep the participant alive.
    gc.disable()
    try:
        try:
            dds_calls.call(part, "/s", "a/srv/B", b"\x00\x01\x00\x00", "plain", 1.0)
        except CallFailed:
            pass
        del part
        assert gone() is None
    finally:
        gc.enable()
