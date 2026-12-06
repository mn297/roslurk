"""The rules of one service call a user asks for: the form its server takes, and the id that ties a reply to it.

A Fast DDS server reads a request as the bare message and names the caller in a part of the reply that a Cyclone
reader never sees. A Cyclone DDS server reads a 16-byte id before the message and writes it back before the response.
An rmw_zenoh server answers a query. `call_form` picks among the three by the vendor of the server's process, since a
request in the wrong form is no error on the wire: a Cyclone DDS server runs it with every field zero. Nothing here
opens a socket; the observers hold the transport.
"""

import struct
from dataclasses import dataclass

from roslurk.model import Snapshot

CALL_SECONDS = 10.0  # s a call waits for its reply; a guess, since no service of the bench takes 1 s
MATCH_SECONDS = 2.0  # s a DDS call waits for the server's endpoints to match; the bench took 0.02 to 0.48 s
# The vendor of a server's process -> the form of a call to it.
FORMS = {"Fast DDS": "plain", "Cyclone DDS": "id", "Zenoh": "query"}
_HEADER = 4  # bytes of the CDR encapsulation header
_ID = 16  # bytes of the id: an unsigned 64-bit guid, then a signed 64-bit sequence number


class CallFailed(Exception):
    """A call that did not run or got no reply; its text is what the page shows."""


@dataclass(frozen=True)
class Reply:
    """The response to one call, and whether the transport tied it to that call."""

    data: bytes  # CDR with its 4-byte encapsulation header
    matched: bool  # False when it is only the first reply that came after the request


def call_form(snapshot: Snapshot, service: str, ros_type: str) -> str:
    """Pick the form of a call to `service` by the vendor of its servers' processes, or raise `CallFailed`."""
    found = next((s for s in snapshot.services if s.name == service), None)
    if found is None:
        raise CallFailed(f"no service named {service}")
    if ros_type not in found.types:
        raise CallFailed(f"{service} has the type {', '.join(found.types)}, not {ros_type}")
    if not found.servers:
        raise CallFailed(f"{service} has no server")
    nodes = {n.id: n for n in snapshot.nodes}
    vendor_of = {p.id: p.vendor for p in snapshot.participants}
    vendors = sorted({vendor_of.get(p, "an unknown vendor")
                      for server in found.servers if server in nodes for p in nodes[server].participants})
    if len(vendors) > 1:
        raise CallFailed(f"the servers of {service} run on {' and '.join(vendors)}; roslurk calls one kind at a time")
    vendor = vendors[0] if vendors else "an unknown vendor"
    if vendor not in FORMS:
        raise CallFailed(f"the server of {service} runs on {vendor}; roslurk calls Fast DDS, Cyclone DDS and Zenoh "
                         "servers")
    return FORMS[vendor]


def check_request(request: bytes) -> None:
    """Raise `CallFailed` unless the bytes start with the header of little-endian plain CDR, `00 01`."""
    if len(request) < _HEADER or request[:2] != b"\x00\x01":
        raise CallFailed("the request is not little-endian CDR")


def with_id(request: bytes, guid: int, sequence: int) -> bytes:
    """Put a call's id between the header and the body of a little-endian request, as a Cyclone DDS server reads it.

    The body stays aligned: CDR aligns to at most 8 bytes from the end of the header, and the id is 16.
    """
    return request[:_HEADER] + struct.pack("<Qq", guid, sequence) + request[_HEADER:]


def split_id(reply: bytes) -> tuple[int, int, bytes] | None:
    """Take the id out of a Cyclone DDS reply: its guid, its sequence number and the response without them.

    The header's second byte says in which byte order the server wrote the id. A reply too short to hold one gives
    None.
    """
    if len(reply) < _HEADER + _ID:
        return None
    order = "<" if reply[1] & 1 else ">"
    guid, sequence = struct.unpack(order + "Qq", reply[_HEADER:_HEADER + _ID])
    return guid, sequence, reply[:_HEADER] + reply[_HEADER + _ID:]
