import dataclasses
import struct

import pytest

from roslurk.assemble import assemble
from roslurk.calls import FORMS, CallFailed, call_form, check_request, split_id, with_id
from roslurk.model import Source
from roslurk.scenario import frames

ADD = "example_interfaces/srv/AddTwoInts"


def snapshot_of(*nodes: dict, vendor: str | None = None):
    raw = frames({"frames": [{"at": 0, "nodes": [{"pubs": {}, "subs": {}, **node} for node in nodes]}]})[0][1]
    snapshot = assemble(raw, Source("fake", None), 1)
    if vendor is None:
        return snapshot
    return dataclasses.replace(snapshot, participants=tuple(
        dataclasses.replace(p, vendor=vendor) for p in snapshot.participants))


def failure(snapshot, service: str = "/add", ros_type: str = ADD) -> str:
    with pytest.raises(CallFailed) as raised:
        call_form(snapshot, service, ros_type)
    return str(raised.value)


def test_f1142_the_servers_vendor_picks_the_form():
    assert FORMS == {"Fast DDS": "plain", "Cyclone DDS": "id", "Zenoh": "query"}
    for vendor, form in FORMS.items():
        snapshot = snapshot_of({"name": "/server", "services": {"/add": ADD}}, vendor=vendor)
        assert call_form(snapshot, "/add", ADD) == form


def test_f1142_each_call_that_cannot_run_says_why():
    served = {"name": "/server", "services": {"/add": ADD}}
    fast = snapshot_of(served, vendor="Fast DDS")
    assert failure(fast, service="/nosuch") == "no service named /nosuch"
    assert failure(fast, ros_type="std_srvs/srv/Trigger") == f"/add has the type {ADD}, not std_srvs/srv/Trigger"
    assert failure(snapshot_of(served, vendor="RTI Connext")) == (
        "the server of /add runs on RTI Connext; roslurk calls Fast DDS, Cyclone DDS and Zenoh servers")
    unserved = dataclasses.replace(fast, services=(dataclasses.replace(fast.services[0], servers=()),))
    assert failure(unserved) == "/add has no server"
    two = snapshot_of(served, {"name": "/other", "services": {"/add": ADD}}, vendor="Fast DDS")
    mixed = dataclasses.replace(two, participants=(
        two.participants[0], dataclasses.replace(two.participants[1], vendor="Cyclone DDS")))
    assert failure(mixed) == "the servers of /add run on Cyclone DDS and Fast DDS; roslurk calls one kind at a time"
    assert call_form(two, "/add", ADD) == "plain"  # two servers of one vendor take one form


def test_f1142_the_id_goes_after_the_header_and_comes_back_out():
    request = b"\x00\x01\x00\x00" + struct.pack("<qq", 20, 22)
    sent = with_id(request, 0x1122334455667788, 7)
    assert sent == b"\x00\x01\x00\x00" + bytes.fromhex("8877665544332211") + struct.pack("<q", 7) + request[4:]
    assert split_id(sent) == (0x1122334455667788, 7, request)
    big_endian = b"\x00\x00\x00\x00" + struct.pack(">Qq", 5, 9) + b"\x2a"
    assert split_id(big_endian) == (5, 9, b"\x00\x00\x00\x00\x2a")
    assert split_id(b"\x00\x01\x00\x00" + bytes(15)) is None  # too short to hold an id


def test_f1142_only_little_endian_plain_cdr_is_a_request():
    check_request(b"\x00\x01\x00\x00")
    for bad in (b"", b"\x00\x01\x00", b"\x00\x00\x00\x00", b"\x00\x07\x00\x00", b"\x01\x01\x00\x00"):
        with pytest.raises(CallFailed, match="the request is not little-endian CDR"):
            check_request(bad)
