"""Address text such as `dds:77:lo,eno1`: the one place that names a domain and its network interfaces.

An interface entry is an interface name, or one IPv4 address of this host, such as `192.168.123.222`. An
address entry binds Cyclone to that one address of its interface: Cyclone keeps the first IPv4 address of a
named interface, so on an interface with two subnets only the address reaches the peers of the other one.
"""

import ipaddress
from dataclasses import dataclass

MAX_DOMAIN = 232  # the highest DDS domain id whose ports fit below 65536
ECHO_MAX = 200  # characters of an address text that an error message repeats; the text may come from a page


@dataclass(frozen=True)
class Address:
    """One slice of the network where ROS processes find each other: transport, domain and interfaces."""

    transport: str  # "dds", or the word of a bundled mock robot, one of DEMOS
    domain: int  # 0 to MAX_DOMAIN; -1 for a mock robot, which joins no domain
    interfaces: tuple[str, ...]  # names or IPv4 addresses, in the order given, no duplicates; empty lets Cyclone choose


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
    """Read `77`, `77:lo`, `dds:77`, `dds:77:lo,eno1`, `demo` or `demo-amr`; raise `ValueError` for any other text.

    The error repeats at most the first `ECHO_MAX` characters of the text.
    """

    def bad(reason: str) -> ValueError:
        return ValueError(f"bad address '{text[:ECHO_MAX]}': {reason}")

    if text in DEMOS:
        return Address(text, -1, ())

    parts = text.split(":")
    transport = "dds"
    if not _is_number(parts[0]) and parts[0].isalpha():
        transport = parts.pop(0)
        if transport == "zenoh":
            raise bad("zenoh is not supported yet")
        if transport != "dds":
            raise bad(f"unknown transport '{transport[:ECHO_MAX]}'; use dds")
    if not parts:
        raise bad("no domain")
    if len(parts) > 2:
        raise bad("too many ':' parts")
    # Python refuses to read an integer of more than 4300 digits, with another message, so a long number stops here.
    if not _is_number(parts[0]) or len(parts[0].lstrip("0")) > 3 or int(parts[0]) > MAX_DOMAIN:
        raise bad(f"domain must be a number from 0 to {MAX_DOMAIN}")
    names: tuple[str, ...] = ()
    if len(parts) == 2:
        names = tuple(dict.fromkeys(parts[1].split(",")))
        if "" in names:
            raise bad("empty interface name")
    return Address(transport, int(parts[0]), names)


def format_address(address: Address) -> str:
    """Print the full form, `dds:77` or `dds:77:lo,eno1`, or a demo word, which `parse_address` reads back as it was."""
    if address.transport in DEMOS:
        return address.transport
    text = f"{address.transport}:{address.domain}"
    return f"{text}:{','.join(address.interfaces)}" if address.interfaces else text
