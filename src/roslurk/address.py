"""Address text such as `dds:77:lo,eno1` or `zenoh:80:robot-pc`: the one place that names a domain and how to reach it.

A DDS address names its network interfaces. An interface entry is an interface name, or one IPv4 address of this
host, such as `192.168.123.222`. An address entry binds Cyclone to that one address of its interface: Cyclone keeps
the first IPv4 address of a named interface, so on an interface with two subnets only the address reaches the peers
of the other one. A Zenoh address names the one router every process of the domain connects to, by default the one
at `127.0.0.1:7447`.
"""

import ipaddress
import string
from dataclasses import dataclass

MAX_DOMAIN = 232  # the highest DDS domain id whose ports fit below 65536
ECHO_MAX = 200  # characters of an address text that an error message repeats; the text may come from a page
ZENOH_ROUTER = ("127.0.0.1", 7447)  # the router rmw_zenoh's default config connects to
_HOST_CHARACTERS = frozenset(string.ascii_letters + string.digits + ".-")


@dataclass(frozen=True)
class Address:
    """One slice of the network where ROS processes find each other: transport, domain and interfaces."""

    transport: str  # "dds", "zenoh", or the word of a bundled mock robot, one of DEMOS
    domain: int  # 0 to MAX_DOMAIN; -1 for a mock robot, which joins no domain
    # dds: names or IPv4 addresses, in the order given, no duplicates; empty lets Cyclone choose.
    # zenoh: no entry for the router at 127.0.0.1:7447, else one `HOST` entry for port 7447 or one `HOST:PORT`
    # entry, PORT without leading zeros.
    interfaces: tuple[str, ...]


# The address words of roslurk's bundled mock robots, which `sources.open_observer` plays: turtlesim, then an AMR.
DEMOS = ("demo", "demo-amr")


def is_ipv4(entry: str) -> bool:
    """Tell an interface entry that is an IPv4 address, such as `192.168.123.222`, from an interface name."""
    try:
        ipaddress.IPv4Address(entry)
    except ValueError:
        return False
    return True


def _is_number(text: str) -> bool:
    return text.isascii() and text.isdecimal()


def parse_address(text: str) -> Address:
    """Read a DDS, Zenoh or demo address; raise `ValueError` for any other text.

    It reads `77`, `77:lo`, `dds:77`, `dds:77:lo,eno1`, `zenoh:80`, `zenoh:80:HOST`, `zenoh:80:HOST:PORT`, `demo` and
    `demo-amr`. The error repeats at most the first `ECHO_MAX` characters of the text.
    """

    def bad(reason: str) -> ValueError:
        return ValueError(f"bad address '{text[:ECHO_MAX]}': {reason}")

    if text in DEMOS:
        return Address(text, -1, ())

    parts = text.split(":")
    transport = "dds"
    if not _is_number(parts[0]) and parts[0].isalpha():
        transport = parts.pop(0)
        if transport not in ("dds", "zenoh"):
            raise bad(f"unknown transport '{transport[:ECHO_MAX]}'; use dds or zenoh")
    if not parts:
        raise bad("no domain")
    # A Zenoh router part may hold its own ':' before the port.
    if len(parts) > (3 if transport == "zenoh" else 2):
        raise bad("too many ':' parts")
    # Python refuses to read an integer of more than 4300 digits, leading zeros included, with another message, so
    # the zeros go first and a long number stops at its length.
    domain = parts[0].lstrip("0") or "0"
    if not _is_number(parts[0]) or len(domain) > 3 or int(domain) > MAX_DOMAIN:
        raise bad(f"domain must be a number from 0 to {MAX_DOMAIN}")
    entries: tuple[str, ...] = ()
    if transport == "zenoh" and len(parts) > 1:
        host = parts[1]
        port = (parts[2].lstrip("0") or "0") if len(parts) > 2 else str(ZENOH_ROUTER[1])
        if not host:
            raise bad("empty router host")
        if "," in host:
            raise bad("one router only")
        if not set(host) <= _HOST_CHARACTERS:
            raise bad("router host may hold letters, digits, '.' and '-' only")
        if not (_is_number(port) and len(port) <= 5 and 1 <= int(port) <= 65535):
            raise bad("port must be a number from 1 to 65535")
        # One router reads as one text, so it keys one hub of `serve`: no `:7447`, no entry for 127.0.0.1:7447.
        if (host, int(port)) != ZENOH_ROUTER:
            entries = (host if int(port) == ZENOH_ROUTER[1] else f"{host}:{port}",)
    elif len(parts) == 2:
        entries = tuple(dict.fromkeys(parts[1].split(",")))
        if "" in entries:
            raise bad("empty interface name")
    return Address(transport, int(domain), entries)


def zenoh_router(address: Address) -> tuple[str, int]:
    """Give the host and port of a Zenoh address's router: its `HOST` or `HOST:PORT` entry, else `127.0.0.1:7447`."""
    if not address.interfaces:
        return ZENOH_ROUTER
    host, _, port = address.interfaces[0].partition(":")
    return host, int(port) if port else ZENOH_ROUTER[1]


def format_address(address: Address) -> str:
    """Print the full form, such as `dds:77:lo,eno1`, `zenoh:80:robot-pc` or `demo`, as `parse_address` reads it."""
    if address.transport in DEMOS:
        return address.transport
    text = f"{address.transport}:{address.domain}"
    return f"{text}:{','.join(address.interfaces)}" if address.interfaces else text
