"""Read the SPDP announcement of a DDS participant, and name the UDP ports DDS discovery uses on each domain.

A participant announces itself on the multicast group `GROUP`, port `spdp_port(domain)`, and holds a unicast port
pair for its participant index. Port formula and packet layout: OMG DDSI-RTPS 2.5, sections 8.3 and 9.6.
"""

import struct

from roslurk.address import MAX_DOMAIN
from roslurk.model import RawParticipant

GROUP = "239.255.0.1"  # default SPDP multicast group
SPDP_WRITER = bytes.fromhex("000100c2")  # entity id of the builtin participant announcer
PARTICIPANT_ENTITY = bytes.fromhex("000001c1")

_DATA = 0x15
_PID_SENTINEL = 0x0001
_PID_PROPERTY_LIST = 0x0059


def spdp_port(domain: int) -> int:
    """Return the UDP port that a domain's SPDP multicast uses: 7400 plus 250 times the domain id."""
    return 7400 + 250 * domain


def unicast_domain(port: int) -> int | None:
    """Return the domain whose participant-index unicast discovery port this is, or None.

    A participant with index i on domain d holds 7400 + 250 d + 10 + 2 i for discovery and the next port for its
    data, so the discovery port sits 10 to 248 above the domain's 7400 + 250 d, at an even offset.
    """
    domain, offset = divmod(port - 7400, 250)
    if port >= 7400 and domain <= MAX_DOMAIN and 10 <= offset <= 248 and offset % 2 == 0:
        return domain
    return None


def _string(buf: bytes, pos: int, e: str) -> tuple[str, int]:
    (length,) = struct.unpack_from(e + "I", buf, pos)
    if pos + 4 + length > len(buf):
        raise ValueError("string runs past its parameter")
    text = buf[pos + 4:pos + 4 + length].rstrip(b"\0").decode(errors="replace")
    return text, pos + 4 + ((length + 3) & ~3)  # CDR pads each string to 4 bytes


def _parameters(buf: bytes, pos: int, e: str) -> tuple[dict[int, bytes], int]:
    """Read a parameter list up to its sentinel and return the values by id, and the offset after it."""
    found: dict[int, bytes] = {}
    while True:
        pid, length = struct.unpack_from(e + "HH", buf, pos)
        pos += 4
        if pid == _PID_SENTINEL:
            return found, pos
        if pos + length > len(buf):
            raise ValueError("parameter runs past the submessage")
        found.setdefault(pid, buf[pos:pos + length])
        pos += length


def parse_spdp(datagram: bytes) -> RawParticipant | None:
    """Return the participant that an SPDP announcement names, or None for any other or broken datagram.

    It never raises: a datagram comes from whoever reaches the host, and one broken datagram must not end a scan.
    """
    try:
        return _parse_spdp(datagram)
    except (struct.error, ValueError, IndexError):  # IndexError: an inline-QoS offset past the submessage body.
        return None


def _parse_spdp(datagram: bytes) -> RawParticipant | None:
    if len(datagram) < 20 or datagram[:4] != b"RTPS":
        return None
    prefix = datagram[8:20]
    pos = 20
    while pos + 4 <= len(datagram):
        kind, flags = datagram[pos], datagram[pos + 1]
        e = "<" if flags & 1 else ">"
        (length,) = struct.unpack_from(e + "H", datagram, pos + 2)
        end = pos + 4 + length if length else len(datagram)
        if end > len(datagram):
            return None
        body = datagram[pos + 4:end]
        if kind == _DATA and flags & 0x04 and body[8:12] == SPDP_WRITER:
            (to_inline_qos,) = struct.unpack_from(e + "H", body, 2)
            at = 4 + to_inline_qos
            if flags & 0x02:
                _, at = _parameters(body, at, e)
            pe = "<" if body[at + 1] & 1 else ">"  # the payload states its own byte order
            params, _ = _parameters(body, at + 4, pe)
            properties = {}
            if value := params.get(_PID_PROPERTY_LIST):
                (count,) = struct.unpack_from(pe + "I", value, 0)
                p = 4
                for _ in range(count):
                    key, p = _string(value, p, pe)
                    properties[key], p = _string(value, p, pe)
            return RawParticipant(prefix + PARTICIPANT_ENTITY, tuple(sorted(properties.items())))
        if not length:
            return None
        pos = end
    return None
