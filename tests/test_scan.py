import ipaddress
import json
import logging
import struct
import threading
from dataclasses import replace

import pytest

from roslurk.address import Address, format_address
from roslurk.assemble import participant
from roslurk.model import RawGraph, RawParticipant
from roslurk.host import parse_addresses, read_tcp_table, tcp_owners
from roslurk.scan import (
    NOT_CHECKED, Holder, ScanResult, Server, Sighting, arrival_entry, cover, discovery_servers, port_holders, tranches,
)
from roslurk.spdp import parse_spdp
from roslurk.messages import scan_json
from roslurk.text import scan_text
from tools.write_fixtures import fixture_result
from tests.helpers import A, B, F133_SIGHTINGS, IP_TEXT, SS_OTHERS, SS_TALKER, SS_TEXT, ss_line

CYCLONE_PREFIX = bytes.fromhex("0110") + bytes(range(1, 11))
SPDP_WRITER = bytes.fromhex("000100c2")


def _string(text: str, e: str) -> bytes:
    raw = text.encode() + b"\0"
    return struct.pack(e + "I", len(raw)) + raw + b"\0" * (-len(raw) % 4)


def _param(pid: int, value: bytes, e: str) -> bytes:
    value += b"\0" * (-len(value) % 4)
    return struct.pack(e + "HH", pid, len(value)) + value


def spdp_datagram(prefix: bytes, properties: dict[str, str], little_endian: bool = True,
                  inline_qos: bool = False) -> bytes:
    """Build one RTPS datagram, an INFO_TS then a DATA submessage, that announces a participant."""
    e = "<" if little_endian else ">"
    sentinel = struct.pack(e + "HH", 1, 0)
    props = struct.pack(e + "I", len(properties)) + b"".join(
        _string(k, e) + _string(v, e) for k, v in properties.items()
    )
    payload = (
        (b"\x00\x03" if little_endian else b"\x00\x02") + b"\x00\x00"
        + _param(0x0050, prefix + bytes.fromhex("000001c1"), e)
        + _param(0x0059, props, e)
        + sentinel
    )
    inline = _param(0x0070, bytes(4), e) + sentinel if inline_qos else b""
    flags = (1 if little_endian else 0) | 0x04 | (0x02 if inline_qos else 0)
    body = (
        struct.pack(e + "HH", 0, 16) + bytes.fromhex("000100c7") + SPDP_WRITER
        + struct.pack(e + "iI", 0, 1) + inline + payload
    )
    info_ts = bytes([0x09, 1 if little_endian else 0]) + struct.pack(e + "H", 8) + bytes(8)
    header = b"RTPS" + bytes([2, 5]) + prefix[:2] + prefix
    return header + info_ts + bytes([0x15, flags]) + struct.pack(e + "H", len(body)) + body


PROPS = {"__ProcessName": "listener", "__Pid": "4243", "__Hostname": "robot"}


def test_f130_parse_cyclone_announcement():
    raw = parse_spdp(spdp_datagram(CYCLONE_PREFIX, PROPS))
    assert raw.guid == CYCLONE_PREFIX + bytes.fromhex("000001c1")
    p = participant(raw)
    assert (p.vendor, p.pid, p.host, p.process_name) == ("Cyclone DDS", 4243, "robot", "listener")


def test_f131_parse_variants_and_garbage():
    expected = parse_spdp(spdp_datagram(CYCLONE_PREFIX, PROPS))
    assert parse_spdp(spdp_datagram(CYCLONE_PREFIX, PROPS, little_endian=False)) == expected
    assert parse_spdp(spdp_datagram(CYCLONE_PREFIX, PROPS, inline_qos=True)) == expected
    assert parse_spdp(b"hello") is None
    other = spdp_datagram(CYCLONE_PREFIX, PROPS).replace(SPDP_WRITER, bytes.fromhex("000003c2"))
    assert parse_spdp(other) is None
    full = spdp_datagram(CYCLONE_PREFIX, PROPS)
    assert all(parse_spdp(full[:n]) is None for n in range(len(full)))


def test_f132_cover():
    eno1 = frozenset({"eno1"})
    assert cover({"eno1": {"A", "B"}, "lo": {"A"}, "docker0": {"A"}}, eno1) == ("eno1",)
    assert cover({"docker0": {"A"}, "eno1": {"A"}}, eno1) == ("eno1",)
    assert cover({"eno1": {"A"}, "wlan0": {"B"}}, frozenset({"eno1", "wlan0"})) == ("eno1", "wlan0")
    assert cover({"docker0": {"A"}, "br-x": {"A"}}, frozenset()) == ("br-x",)


def test_f133_tranches():
    found = tranches(F133_SIGHTINGS, frozenset({"eno1"}))
    assert [t.address.domain for t in found] == [0, 71]
    second = found[1]
    assert second.address == Address("dds", 71, ("eno1",))
    assert [p.id for p in second.participants] == sorted(p.guid.hex() for p in (A, B))
    assert second.found_by == ("multicast",)


def test_f134_scan_text_and_json():
    result = ScanResult(10.0, ("eno1", "lo"), (), (), tranches(F133_SIGHTINGS, frozenset({"eno1"})), NOT_CHECKED)
    lines = scan_text(result, False).splitlines()
    assert lines[0].startswith("TRANCHE") and len(lines) == 4
    assert "Cyclone DDS 1, Fast DDS 1" in lines[2]
    assert lines[-1].startswith("not checked: Fast DDS Discovery Server")
    verbose = scan_text(result, True).splitlines()
    extra = [line for line in verbose if line not in lines]
    assert len(extra) == 3 and all(line.startswith("  ") for line in extra)
    message = json.loads(scan_json(result))
    assert message["type"] == "scan" and len(message["tranches"]) == 2
    assert message["tranches"][1]["address"] == "dds:71:eno1"


def test_f140_local_domains():
    def domains(ss_text):
        return tuple(sorted(port_holders(ss_text)))

    assert domains(SS_TEXT) == (71,)
    assert domains("\n".join(SS_TALKER + SS_OTHERS)) == (71,)
    assert domains("\n".join(SS_OTHERS)) == ()


def test_f403_port_holders():
    assert port_holders(SS_TEXT) == {71: (Holder(11, "talker"), Holder(12, "listener"))}
    assert tuple(sorted(port_holders(SS_TEXT))) == (71,)


def test_f405_discovery_servers():
    text = "\n".join([
        ss_line(11811, 'users:(("fast-discovery-",pid=20,fd=3))'),
        ss_line(7411, 'users:(("fast-discovery-",pid=20,fd=4))'),
        ss_line(59956, 'users:(("fast-discovery-",pid=20,fd=5))'), ss_line(25162, 'users:(("talker",pid=21,fd=3))'),
    ]) + "\n"
    table = Server("socket table", None, 20, "fast-discovery-", (7411, 11811))

    def env(address):
        return Server("environment", address, None, None, ())

    cases = [
        ({}, ()),
        ({"ROS_DISCOVERY_SERVER": "127.0.0.1:11811"}, (env("127.0.0.1:11811"),)),
        ({"ROS_DISCOVERY_SERVER": ";10.0.0.5;host:14520"}, (env("10.0.0.5:11811"), env("host:14520"))),
    ]
    for environ, from_env in cases:
        assert discovery_servers(text, environ) == (table, *from_env)
        assert discovery_servers(None, environ) == from_env


def test_f402_tranches_with_probes():
    found = tranches((
        Sighting(72, A, "lo", "probe"), Sighting(72, B, "lo", "probe"),
        Sighting(71, A, "eno1", "multicast"), Sighting(71, B, "lo", "probe"), Sighting(71, A, "lo", "probe"),
    ), frozenset({"eno1"}))
    assert [(format_address(t.address), [p.id for p in t.participants], t.found_by) for t in found] == [
        ("dds:71:eno1", [A.guid.hex()], ("multicast", "probe")),
        ("dds:71:lo", [B.guid.hex()], ("probe",)),
        ("dds:72:lo", sorted([A.guid.hex(), B.guid.hex()]), ("probe",)),
    ]


def _member(n: int) -> RawParticipant:
    return RawParticipant(bytes.fromhex("0110") + bytes([n]) + bytes(9) + bytes.fromhex("000001c1"),
                          (("__Hostname", "robot"), ("__Pid", str(n)), ("__ProcessName", f"p{n}")))


def test_f401_reach_groups():
    a, b, c = _member(1), _member(2), _member(3)

    def seen(*sightings):
        found = tranches([Sighting(70, who, where, how) for who, where, how in sightings], frozenset({"eno1"}))
        return [(format_address(t.address), [p.id for p in t.participants], t.found_by) for t in found]

    def ids(*members):
        return sorted(m.guid.hex() for m in members)

    assert seen((a, "eno1", "multicast"), (a, "lo", "multicast"), (b, "eno1", "multicast")) == [
        ("dds:70:eno1", ids(a, b), ("multicast",))]
    assert seen((a, "eno1", "multicast"), (a, "lo", "probe"), (b, "lo", "probe")) == [
        ("dds:70:eno1", ids(a), ("multicast", "probe")), ("dds:70:lo", ids(b), ("probe",))]
    assert seen((a, "lo", "probe"), (b, "lo", "probe")) == [("dds:70:lo", ids(a, b), ("probe",))]
    assert seen((a, "eno1", "multicast"), (b, "docker0", "multicast")) == [
        ("dds:70:docker0", ids(b), ("multicast",)), ("dds:70:eno1", ids(a), ("multicast",))]
    assert seen((a, "eno1", "multicast"), (a, "lo", "multicast"), (b, "lo", "probe"), (c, "eno1", "multicast")) == [
        ("dds:70:eno1,lo", ids(a, b, c), ("multicast", "probe"))]


def test_scan_drops_its_own_probe_participants(monkeypatch):
    import os
    import socket

    from roslurk import scan as scan_module

    me = RawParticipant(bytes.fromhex("0110") + bytes(10) + bytes.fromhex("000001c1"),
                        (("__Hostname", socket.gethostname()), ("__Pid", str(os.getpid()))))

    def listen(seconds, joined, addresses=None):
        joined(("lo",), ())
        yield Sighting(72, me, "lo", "multicast")

    monkeypatch.setattr(scan_module, "listen", listen)
    heard = []
    result = scan_module.scan(0, on_first=lambda *args: heard.append(args), passive=True)
    assert result.tranches == () and heard == []


def test_f407_scan_text_and_json_name_unread_domains_and_servers():
    result = fixture_result()
    lines = scan_text(result, False).splitlines()
    tail = [
        "unread: dds:74 is held by listener[1007], talker[1008]; the lo probe read nothing",
        "discovery server: fast-discovery-[1009] on udp 7411, 11811; roslurk cannot read its clients",
        "discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER; roslurk cannot read its clients",
        "not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh routers on other hosts or ports",
    ]
    assert lines[0].startswith("TRANCHE") and [line.split()[0] for line in lines[1:4]] == [
        "dds:0:eno1", "dds:0:lo", "dds:71:eno1"]
    assert lines[4:] == tail
    message = json.loads(scan_json(result))
    assert list(message) == ["type", "schema", "seconds", "interfaces", "skipped", "probed", "tranches", "unread",
                             "servers", "not_checked", "quick", "done"]
    assert message["unread"] == [{"domain": 74, "processes": [{"pid": 1007, "process_name": "listener"},
                                                              {"pid": 1008, "process_name": "talker"}]}]
    assert message["servers"] == [
        {"found_by": "socket table", "address": None, "pid": 1009, "process_name": "fast-discovery-",
         "ports": [7411, 11811]},
        {"found_by": "environment", "address": "127.0.0.1:11811", "pid": None, "process_name": None, "ports": []},
    ]
    assert scan_text(replace(result, tranches=()), False).splitlines() == tail


def test_f408_scan_fixture_matches_its_generator(fixtures_dir):
    fixture = fixtures_dir / "scan_networks.json"
    assert fixture.read_text(encoding="utf-8") == scan_json(fixture_result()) + "\n"


def test_f422_parse_addresses():
    found = parse_addresses(IP_TEXT)
    assert list(found) == ["lo", "enp7s0", "wlp0s20f3", "veth1"]
    assert found["enp7s0"] == tuple(map(ipaddress.IPv4Interface, ("192.168.112.100/24", "192.168.123.222/24")))
    assert parse_addresses("") == {} and parse_addresses("garbage\n2: eth0 inet6 ::1/128") == {}


TCP_TEXT = """\
ESTAB 0      0               127.0.0.1:52714          127.0.0.1:17447 users:(("talker",pid=3652213,fd=48))
ESTAB 0      0      [::ffff:127.0.0.1]:41432 [::ffff:127.0.0.1]:7447 users:(("foxglove_bridge",pid=812,fd=31))
ESTAB 0      0               127.0.0.1:41500          127.0.0.1:7447
ESTAB 0      0               127.0.0.1:53318          127.0.0.1:17447 users:(("talker",pid=7,fd=48),("sh",pid=8,fd=3))
"""


def test_f1116_tcp_owners_maps_each_local_socket_to_its_process(monkeypatch, tmp_path):
    bench, stack = ("127.0.0.1", 17447), ("127.0.0.1", 7447)
    assert tcp_owners(TCP_TEXT) == {
        (("127.0.0.1", 52714), bench): ("talker", 3652213),
        (("127.0.0.1", 41432), stack): ("foxglove_bridge", 812),
        (("127.0.0.1", 41500), stack): None,
        (("127.0.0.1", 53318), bench): ("talker", 7),
    }
    monkeypatch.setenv("PATH", str(tmp_path))  # an empty folder: no `ss` to run
    assert read_tcp_table() is None


def test_f1116_a_table_that_is_not_utf8_reads_as_no_table(monkeypatch, tmp_path):
    # A process may name itself with any bytes, and `ss` prints them as they are.
    ss = tmp_path / "ss"
    ss.write_bytes(b"#!/bin/sh\nprintf 'ESTAB 0 0 127.0.0.1:1 127.0.0.1:2 users:((\"\\377\",pid=1,fd=3))\\n'\n")
    ss.chmod(0o755)
    monkeypatch.setenv("PATH", str(tmp_path))
    assert read_tcp_table() is None


def _zenoh(n: int, *properties: tuple[str, str]) -> RawParticipant:
    return RawParticipant(bytes([n]) * 16, (*properties, ("roslurk.vendor", "Zenoh")))


ROUTER_GRAPHS = {71: RawGraph((_zenoh(1, ("__Pid", "4242")), _zenoh(2))), 80: RawGraph((_zenoh(3),))}


def _zenoh_scan(monkeypatch, graphs=ROUTER_GRAPHS) -> list[tuple[str, int]]:
    """Stub the listener (one DDS sighting on domain 71), the probes, the socket table and the router look."""
    from roslurk import scan as scan_module

    looked: list[tuple[str, int]] = []

    def listen(seconds, joined, addresses=None):
        joined(("eno1",), ())
        yield Sighting(71, A, "eno1", "multicast")

    def look(router):
        looked.append(router)
        return graphs

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", lambda targets, seconds, stopped=None: [])
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: "")
    monkeypatch.setattr(scan_module, "router_look", look)
    return looked


def test_f1102_the_scan_lists_each_domain_behind_the_router_from_its_first_partial_result(monkeypatch):
    from roslurk import scan as scan_module

    looked = _zenoh_scan(monkeypatch)
    partials: list[ScanResult] = []
    result = scan_module.scan(0, on_partial=partials.append, environ={}, partial_every=0)
    assert looked == [("127.0.0.1", 7447)]
    first = partials[0].tranches
    assert [(format_address(t.address), len(t.participants), t.found_by) for t in first] == [
        ("zenoh:71", 2, ("router",)), ("zenoh:80", 1, ("router",))]
    assert {p.vendor for p in first[0].participants} == {"Zenoh"} and 4242 in {p.pid for p in first[0].participants}
    assert _rows(result)[0][0] == "dds:71:eno1" and [row for row, _ in _rows(result)] == [
        "dds:71:eno1", "zenoh:71", "zenoh:80"]
    message = json.loads(scan_json(result))
    assert message["schema"] == 2
    assert {k: v for k, v in message["tranches"][1].items() if k != "participants"} == {
        "address": "zenoh:71", "domain": 71, "interfaces": [], "found_by": ["router"]}

    other = scan_module.scan(0, environ={"ROSLURK_ZENOH_ROUTER": "127.0.0.1:17447"})
    assert looked[-1] == ("127.0.0.1", 17447)
    assert [row for row, _ in _rows(other)][1:] == ["zenoh:71:127.0.0.1:17447", "zenoh:80:127.0.0.1:17447"]

    passive = scan_module.scan(0, passive=True, environ={})
    assert len(looked) == 2 and [row for row, _ in _rows(passive)] == ["dds:71:eno1"]
    _zenoh_scan(monkeypatch, {})
    assert [row for row, _ in _rows(scan_module.scan(0, environ={}))] == ["dds:71:eno1"]


@pytest.mark.parametrize("value, router, rows", [
    ("robot-pc", ("robot-pc", 7447), ["zenoh:71:robot-pc", "zenoh:80:robot-pc"]),
    ("robot-pc:07448", ("robot-pc", 7448), ["zenoh:71:robot-pc:7448", "zenoh:80:robot-pc:7448"]),
    ("", ("127.0.0.1", 7447), ["zenoh:71", "zenoh:80"]),
])
def test_f1102_the_variable_names_the_router_as_an_address_does(monkeypatch, value, router, rows):
    from roslurk import scan as scan_module

    looked = _zenoh_scan(monkeypatch)
    result = scan_module.scan(0, environ={"ROSLURK_ZENOH_ROUTER": value})
    assert looked == [router]
    assert [row for row, _ in _rows(result)][1:] == rows


@pytest.mark.parametrize("value", ["robot-pc:abc", 'x","tcp/evil:1', "[::1]:7447", "h:99999", "h:0"])
def test_f1102_a_variable_that_names_no_router_asks_none_and_says_so(monkeypatch, caplog, value):
    from roslurk import scan as scan_module

    looked = _zenoh_scan(monkeypatch)
    with caplog.at_level(logging.WARNING, logger="roslurk.scan"):
        result = scan_module.scan(0, environ={"ROSLURK_ZENOH_ROUTER": value})
    assert looked == []  # never the router on 127.0.0.1:7447 that the variable keeps a test away from
    assert [row for row, _ in _rows(result)] == ["dds:71:eno1"] and result.not_checked[2] == "Zenoh"
    (record,) = caplog.records
    message = record.getMessage()
    assert message.startswith(f"roslurk: ROSLURK_ZENOH_ROUTER names no router: bad address 'zenoh:0:{value}")


def test_f1103_a_scan_that_asked_the_router_names_the_routers_it_did_not_ask(monkeypatch):
    from roslurk import scan as scan_module

    _zenoh_scan(monkeypatch)
    assert scan_module.scan(0, environ={}).not_checked == (
        "Fast DDS Discovery Server", "shared-memory-only systems", "Zenoh routers on other hosts or ports")
    assert scan_module.scan(0, passive=True, environ={}).not_checked == (
        "Fast DDS Discovery Server", "shared-memory-only systems", "Zenoh")


def test_f423_arrival_entry():
    addresses = parse_addresses(IP_TEXT)
    assert arrival_entry("enp7s0", "192.168.123.161", addresses) == "192.168.123.222"
    assert arrival_entry("enp7s0", "192.168.112.7", addresses) == "192.168.112.100"
    assert arrival_entry("enp7s0", "10.0.0.5", addresses) == "enp7s0"  # on neither subnet
    assert arrival_entry("wlp0s20f3", "10.36.1.1", addresses) == "wlp0s20f3"  # one address only
    assert arrival_entry("eno1", "192.168.123.161", addresses) == "eno1"  # unknown to `ip`
    assert arrival_entry("enp7s0", "not an address", addresses) == "enp7s0"


def test_f425_one_interface_two_subnets_two_rows():
    robot, laptop = _member(1), _member(2)
    found = tranches([Sighting(0, robot, "192.168.123.222", "multicast"),
                      Sighting(0, laptop, "192.168.112.100", "multicast")],
                     frozenset({"enp7s0", "192.168.112.100", "192.168.123.222"}))
    assert [format_address(t.address) for t in found] == ["dds:0:192.168.112.100", "dds:0:192.168.123.222"]
    # A physical address wins over a bridge that hears the same process.
    both = tranches([Sighting(0, robot, "192.168.123.222", "multicast"), Sighting(0, robot, "docker0", "multicast")],
                    frozenset({"192.168.123.222"}))
    assert [format_address(t.address) for t in both] == ["dds:0:192.168.123.222"]


def test_f960_a_broken_announcement_reads_as_none_and_never_raises():
    full = spdp_datagram(CYCLONE_PREFIX, PROPS)
    data = 20 + 12  # the RTPS header, then the INFO_TS submessage; the DATA submessage starts here
    assert full[data] == 0x15
    past = bytearray(full)
    struct.pack_into("<H", past, data + 4 + 2, 0xFFF0)  # octetsToInlineQos, past the end of the body
    assert parse_spdp(bytes(past)) is None
    with_flag = bytearray(past)
    with_flag[data + 1] |= 0x02
    assert parse_spdp(bytes(with_flag)) is None
    for datagram in (full, spdp_datagram(CYCLONE_PREFIX, PROPS, little_endian=False, inline_qos=True)):
        for at in range(len(datagram)):
            for value in (0x00, 0xFF):
                broken = bytearray(datagram)
                broken[at] = value
                parse_spdp(bytes(broken))  # Any result but an exception.
        for n in range(len(datagram)):
            assert parse_spdp(datagram[:n]) is None


def test_f961_a_domain_keeps_10000_sightings_and_the_scan_counts_the_announcements_it_drops(monkeypatch, capsys):
    from roslurk import scan as scan_module
    from roslurk.cli import main
    from roslurk.scan import SIGHTINGS_MAX, first_sighting

    assert SIGHTINGS_MAX == 10_000

    def guid(number: int) -> bytes:
        return bytes.fromhex("0110") + number.to_bytes(10, "big") + bytes.fromhex("000001c1")

    listened = threading.Event()

    def listen(seconds, joined, addresses=None):
        listened.clear()
        joined(("eno1",), ())
        for number in range(SIGHTINGS_MAX + 5):
            yield Sighting(71, RawParticipant(guid(number), ()), "eno1", "multicast")
        for number in range(3):
            yield Sighting(72, RawParticipant(guid(number), ()), "eno1", "multicast")
        listened.set()

    def probe(targets, seconds, stopped=None):
        # The scan keeps sightings in the order they come, so the probe's two come after the listener's last one.
        assert listened.wait(30)
        for n in range(2):
            yield Sighting(71, RawParticipant(guid(20_000 + n), ()), "lo", "probe")

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", probe)
    table = "\n".join(ss_line(port, f'users:(("talker",pid=1,fd={port}))') for port in (25160, 25161))  # domain 71
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: table)
    result = scan_module.scan(0)
    assert [(t.address.domain, len(t.participants)) for t in result.tranches] == [(71, SIGHTINGS_MAX), (72, 3)]
    assert result.dropped == ((71, 7),)
    assert main(["scan", "--seconds", "0"]) == 0
    err = capsys.readouterr().err
    assert "roslurk: dds:71: kept the first 10000 sightings; dropped 7 announcements of others\n" in err

    seen: dict = {}
    answers = [first_sighting(seen, 1, key, limit=2) for key in ("a", "b", "a", "c", "c")]
    assert answers + [first_sighting(seen, 2, "a", limit=2)] == [True, True, False, True, True, True]


def _here(n: int, pid: int) -> RawParticipant:
    """Make a Cyclone participant of this host with the given PID, as the scan tells its own process."""
    import socket

    return RawParticipant(bytes.fromhex("0110") + bytes([n]) + bytes(9) + bytes.fromhex("000001c1"),
                          (("__Hostname", socket.gethostname()), ("__Pid", str(pid))))


def _rows(result: ScanResult) -> list[tuple[str, list[str]]]:
    return [(format_address(t.address), [p.id for p in t.participants]) for t in result.tranches]


def test_f1020_scan_reports_the_result_so_far_each_time_it_changes(monkeypatch):
    from roslurk import scan as scan_module
    from roslurk.scan import Unread

    partials: list[ScanResult] = []
    has_a = threading.Event()

    def listen(seconds, joined, addresses=None):
        joined(("eno1",), ())
        yield Sighting(72, A, "eno1", "multicast")
        assert has_a.wait(30)  # The next sighting comes only after the caller got the result that holds A.
        yield Sighting(72, B, "eno1", "multicast")

    def on_partial(result):
        partials.append(result)
        if result.tranches:
            has_a.set()

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", lambda targets, seconds, stopped=None: [])
    monkeypatch.setattr(scan_module.host, "physical_interfaces", lambda: frozenset({"eno1"}))
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: SS_TEXT)
    both = [("dds:72:eno1", sorted([A.guid.hex(), B.guid.hex()]))]
    result = scan_module.scan(0, on_partial=on_partial, partial_every=0)
    count = len(partials)
    assert _rows(partials[0]) == [] and partials[0].interfaces == ("eno1",) and partials[0].probed == (71,)
    assert _rows(partials[1]) == [("dds:72:eno1", [A.guid.hex()])]
    # The reporter may or may not get to the result with B before the scan stops it.
    assert count in (2, 3) and [_rows(p) for p in partials[2:]] in ([], [both])
    assert all(not p.done and p.unread == () for p in partials)
    assert result.done and _rows(result) == both
    # Domain 71 holds port pairs and no probe read it: a verdict that only the finished scan gives.
    assert result.unread == (Unread(71, scan_module.port_holders(SS_TEXT)[71]),)
    assert not [t for t in threading.enumerate() if t.name == "roslurk-scan-report"] and len(partials) == count
    quiet = scan_module.scan(0, passive=True)
    assert quiet.done and _rows(quiet) == both and len(partials) == count


def test_f1021_a_probe_yields_each_participant_when_its_observer_first_delivers_it(monkeypatch, caplog):
    import pytest

    from roslurk import scan as scan_module
    from roslurk.address import parse_address
    from roslurk.model import RawGraph

    class Probe:
        """Stand in for one probe observer: deliver `first` at the start, then whatever the test hands `on_change`."""

        def __init__(self, address, instance, first=None, fails=None):
            self.address, self.instance, self.first, self.fails = address, instance, first, fails
            self.on_change = None
            self.stopped = False

        def start(self, on_change):
            if self.fails is not None:
                raise self.fails
            self.on_change = on_change
            if self.first is not None:
                on_change(self.first)

        def stop(self):
            self.stopped = True

    def opener(first=None, fails=None):
        made = {}

        def open_observer(address, environ, instance=None):
            entry = address.interfaces[0]
            observer = Probe(address, instance, (first or {}).get(entry), (fails or {}).get(entry))
            made[format_address(address)] = observer
            return observer

        return made, open_observer

    targets = [parse_address(text) for text in ("dds:71:lo", "dds:71:eno1", "dds:72:lo")]
    made, open_observer = opener(first={"eno1": RawGraph(participants=(A,))})
    monkeypatch.setattr(scan_module, "open_observer", open_observer)
    found = scan_module.probe(targets, 30)
    first = next(found)
    # The sighting came with every observer still running, 30 s before the probe's time is up.
    assert first == Sighting(71, A, "eno1", "probe") and not any(o.stopped for o in made.values())
    assert [(key, o.instance) for key, o in made.items()] == [("dds:71:lo", None), ("dds:71:eno1", 233),
                                                              ("dds:72:lo", None)]
    made["dds:71:eno1"].on_change(RawGraph(participants=(A,)))  # delivered again: no second sighting
    made["dds:71:lo"].on_change(RawGraph(participants=(A, B)))
    assert [next(found), next(found)] == [Sighting(71, A, "lo", "probe"), Sighting(71, B, "lo", "probe")]
    found.close()
    assert all(o.stopped for o in made.values())

    made, open_observer = opener(first={"lo": RawGraph(participants=(B,))}, fails={"eno1": ValueError("no eno1")})
    monkeypatch.setattr(scan_module, "open_observer", open_observer)
    with caplog.at_level("WARNING", logger="roslurk.scan"):
        found = scan_module.probe(targets, 30)
        assert [next(found), next(found)] == [Sighting(71, B, "lo", "probe"), Sighting(72, B, "lo", "probe")]
        found.close()
    assert [record.getMessage() for record in caplog.records] == ["roslurk: no probe of dds:71:eno1: no eno1"]
    assert made["dds:71:lo"].stopped and made["dds:72:lo"].stopped

    made, open_observer = opener(first={"lo": RawGraph(participants=(B,))})
    monkeypatch.setattr(scan_module, "open_observer", open_observer)
    stopped = threading.Event()
    found = scan_module.probe(targets, 3600, stopped)
    assert next(found) == Sighting(71, B, "lo", "probe")
    stopped.set()
    # Both `lo` observers delivered B at their start; the probe ends on the event, an hour before its time is up.
    assert list(found) in ([], [Sighting(72, B, "lo", "probe")]) and all(o.stopped for o in made.values())

    made, open_observer = opener(fails={"lo": RuntimeError("no domain")})
    monkeypatch.setattr(scan_module, "open_observer", open_observer)
    with pytest.raises(RuntimeError, match="no domain"):
        next(scan_module.probe([targets[1], targets[0]], 30))
    # `dds:71:eno1` had started before the `lo` observer of 71 failed; the probe stopped it on its way out.
    assert made["dds:71:eno1"].stopped


def test_f1022_the_scan_probes_the_shells_domain_from_the_start(monkeypatch):
    from roslurk import scan as scan_module
    from roslurk.address import parse_address
    from roslurk.scan import quick_look

    addresses = parse_addresses(IP_TEXT)
    # `enp7s0` holds two addresses and `eno9` none: the quick look probes neither.
    physical = frozenset({"enp7s0", "wlp0s20f3", "eno9"})
    entries = ("lo", "wlp0s20f3")
    assert quick_look({}, physical, addresses) == Address("dds", 0, entries)
    assert quick_look({"ROS_DOMAIN_ID": ""}, physical, addresses) == Address("dds", 0, entries)
    assert quick_look({"ROS_DOMAIN_ID": "0" * 5000}, physical, addresses) == Address("dds", 0, entries)
    assert quick_look({"ROS_DOMAIN_ID": "0" * 5000 + "71"}, physical, addresses) == Address("dds", 71, entries)
    assert quick_look({"ROS_DOMAIN_ID": "5"}, physical, addresses) == Address("dds", 5, entries)
    assert quick_look({"ROS_DOMAIN_ID": "5"}, physical, {}) == Address("dds", 5, ("lo",))
    for bad in ("abc", "999", "9" * 5000):
        assert quick_look({"ROS_DOMAIN_ID": bad}, physical, addresses) is None

    probes, starts = [], []

    def listen(seconds, joined, addresses=None):
        joined(("lo",), ())
        yield from ()

    def probe(targets, seconds, stopped=None):
        probes.append([format_address(target) for target in targets])
        return []

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", probe)
    monkeypatch.setattr(scan_module.host, "physical_interfaces", lambda: physical)
    monkeypatch.setattr(scan_module.host, "read_addresses", lambda: addresses)
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: SS_TEXT)  # domain 71 holds port pairs
    off_lo = ["wlp0s20f3"]
    for shell, expected in (("71", ["dds:71:lo", *(f"dds:71:{entry}" for entry in off_lo)]),
                            ("72", ["dds:72:lo", *(f"dds:72:{entry}" for entry in off_lo), "dds:71:lo"])):
        result = scan_module.scan(0, on_start=lambda *args: starts.append(args), environ={"ROS_DOMAIN_ID": shell})
        assert probes[-1] == expected
        assert result.probed == (71,) and result.quick == Address("dds", int(shell), entries)
        assert starts[-1] == (("lo",), (), (71,), result.quick)
    assert all(parse_address(text).interfaces for text in probes[-1])
    count = len(probes)
    passive = scan_module.scan(0, on_start=lambda *args: starts.append(args), passive=True,
                               environ={"ROS_DOMAIN_ID": "71"})
    assert passive.quick is None and len(probes) == count and starts[-1] == (("lo",), (), (), None)


def test_f1023_a_probe_off_lo_counts_as_reach_on_its_interface():
    a, b = _member(1), _member(2)

    def seen(*sightings):
        found = tranches([Sighting(70, who, where, how) for who, where, how in sightings],
                         frozenset({"eno1", "wlan0"}))
        return [(format_address(t.address), [p.id for p in t.participants], t.found_by) for t in found]

    assert seen((a, "eno1", "probe")) == [("dds:70:eno1", [a.guid.hex()], ("probe",))]
    assert seen((a, "eno1", "probe"), (a, "lo", "probe"), (b, "lo", "probe")) == [
        ("dds:70:eno1", [a.guid.hex()], ("probe",)), ("dds:70:lo", [b.guid.hex()], ("probe",))]
    assert seen((a, "eno1", "probe"), (b, "eno1", "multicast")) == [
        ("dds:70:eno1", sorted([a.guid.hex(), b.guid.hex()]), ("multicast", "probe"))]
    assert seen((a, "eno1", "probe"), (b, "wlan0", "multicast")) == [
        ("dds:70:eno1", [a.guid.hex()], ("probe",)), ("dds:70:wlan0", [b.guid.hex()], ("multicast",))]


def test_f1024_the_scan_drops_the_probe_sightings_of_its_own_process(monkeypatch):
    import os

    from roslurk import scan as scan_module

    def listen(seconds, joined, addresses=None):
        joined(("lo",), ())
        yield from ()

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", lambda targets, seconds, stopped=None: [
        Sighting(71, _here(1, os.getpid()), "eno1", "probe"), Sighting(71, _here(2, 4243), "eno1", "probe")])
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: None)
    result = scan_module.scan(0)
    assert [[p.pid for p in t.participants] for t in result.tranches] == [[4243]]


def test_f1025_the_scan_message_and_the_listening_line_name_the_quick_look():
    from roslurk.text import listening_line

    final = json.loads(scan_json(fixture_result()))
    older = ["type", "schema", "seconds", "interfaces", "skipped", "probed", "tranches", "unread", "servers",
             "not_checked"]
    assert list(final) == [*older, "quick", "done"]
    assert (final["schema"], final["quick"], final["done"]) == (2, None, True)
    quick = Address("dds", 5, ("eno1", "lo"))
    partial = json.loads(scan_json(replace(fixture_result(), quick=quick, done=False)))
    assert (partial["quick"], partial["done"]) == ({"domain": 5, "interfaces": ["eno1", "lo"]}, False)
    assert {key: partial[key] for key in older} == {key: final[key] for key in older}
    assert listening_line(10, ("eno1",), (), (72,), quick) == (
        "roslurk: listening 10 s on 233 domains and 1 interface; probing dds:5 on eno1, lo; "
        "probing local domains 72 on lo")
    assert listening_line(10, ("eno1",), (), (), quick).endswith("and 1 interface; probing dds:5 on eno1, lo")
    assert listening_line(10, ("eno1",), (), (72,)).endswith("and 1 interface; probing local domains 72 on lo")


def test_f1028_a_scan_that_ends_early_stops_its_probes_and_an_error_of_on_partial_rises(monkeypatch):
    import pytest

    from roslurk import scan as scan_module

    stops: list[bool] = []

    def cut_listen(seconds, joined, addresses=None):
        joined(("lo",), ())
        raise KeyboardInterrupt
        yield  # a generator, as `listen` is

    def waiting_probe(targets, seconds, stopped=None):
        # The probe would run an hour; it ends only because the scan sets `stopped`.
        stops.append(stopped.wait(60))
        return
        yield

    monkeypatch.setattr(scan_module, "listen", cut_listen)
    monkeypatch.setattr(scan_module, "probe", waiting_probe)
    monkeypatch.setattr(scan_module.host, "read_socket_table", lambda: None)
    partials = []
    with pytest.raises(KeyboardInterrupt):
        scan_module.scan(3600, on_partial=partials.append, partial_every=0)
    assert stops == [True] and len(partials) == 1
    assert not [t for t in threading.enumerate() if t.name in ("roslurk-scan-report", "roslurk-probe")]

    reported = threading.Event()

    def listen(seconds, joined, addresses=None):
        joined(("lo",), ())
        yield Sighting(72, A, "eno1", "multicast")
        assert reported.wait(30)  # The reporter has met the error before the listener ends.

    def broken_pipe(result):
        if result.tranches:
            reported.set()
            raise BrokenPipeError("the reader left")

    monkeypatch.setattr(scan_module, "listen", listen)
    monkeypatch.setattr(scan_module, "probe", lambda targets, seconds, stopped=None: [])
    with pytest.raises(BrokenPipeError, match="the reader left"):
        scan_module.scan(0, on_partial=broken_pipe, partial_every=0)
    assert not [t for t in threading.enumerate() if t.name == "roslurk-scan-report"]


def test_f1236_the_loopback_interface_is_lo_on_every_host(monkeypatch):
    from roslurk import host

    monkeypatch.setattr(host.socket, "if_nameindex", lambda: [(1, "lo0"), (2, "en0")])
    monkeypatch.setattr(host.sys, "platform", "darwin")
    assert (host.loopback_name(), host.interface_names()) == ("lo0", {1: "lo", 2: "en0"})
    monkeypatch.setattr(host.sys, "platform", "linux")
    assert (host.loopback_name(), host.interface_names()) == ("lo", {1: "lo0", 2: "en0"})


def test_f1239_a_dds_process_binds_its_port_while_the_scan_listens(monkeypatch):
    import socket
    import sys

    from roslurk import host, scan

    monkeypatch.setattr(host, "interface_names", lambda: {})
    bound = []

    def joined(interfaces, skipped):
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as other:
            other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            if sys.platform == "darwin":
                other.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEPORT, 1)
            other.bind(("", 7400 + 250 * 71))
            bound.append(other.getsockname()[1])

    assert list(scan.listen(0, joined, {})) == []
    assert bound == [7400 + 250 * 71]

