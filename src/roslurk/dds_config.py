"""Build the Cyclone config that binds an observer to interfaces or IPv4 addresses, or that the environment picks.

A config is XML text, so this module imports no `cyclonedds`: `roslurk env` and the export line of `dump` build one
without the library.
"""

from collections.abc import Mapping
from xml.sax.saxutils import quoteattr

from roslurk import host
from roslurk.address import is_ipv4


_PEERS = '<Peers><Peer Address="localhost"/></Peers>'
_NO_PRUNING = "<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay>"
_PING = "<SPDPInterval>1 s</SPDPInterval>"


def interface_config(names: list[str]) -> str:
    """Build a Cyclone config that binds the observer to the named network interfaces or IPv4 addresses.

    An IPv4 entry binds the one address: Cyclone keeps the first address of a named interface and
    announces it to every peer, so a peer on the interface's second subnet answers to an address it
    cannot reach, and the observer sees its processes but none of its topics.

    `lo` is this host's loopback interface, written with the kernel's name: `lo0` on macOS.
    With `lo` among them, the observer also pings `localhost`: `lo` carries no multicast, so a
    system bound to it is found only by unicast pings to its participant-index ports. The
    observer takes no index itself, so it never fills a slot the watched system needs. Without
    an index, a process that starts later cannot find the observer, so the observer keeps
    pinging every index port each second and finds such a process within about a second.
    """
    loopback = host.loopback_name()
    nics = "".join(
        f"<NetworkInterface address={quoteattr(name)}/>" if is_ipv4(name)
        else f"<NetworkInterface name={quoteattr(loopback if name == 'lo' else name)}/>"
        for name in names
    )
    # With Cyclone's defaults the pings to silent ports stop, and nodes started 3 s after the observer
    # were never seen in 90 s; with no pruning but the default interval they took 27 s; with both, 1.2 s.
    peers = _PEERS + _NO_PRUNING + _PING if "lo" in names or loopback in names else ""
    return (
        f"<CycloneDDS><Domain><General><Interfaces>{nics}</Interfaces></General>"
        "<Discovery><ParticipantIndex>none</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex>"
        f"{peers}</Discovery></Domain></CycloneDDS>"
    )


# For systems bound to `lo`, as Humble's ROS_LOCALHOST_ONLY=1 binds one; a default participant does not find them.
LOCALHOST_XML = interface_config(["lo"])
# For systems started with ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST. Their nodes stay on the default interface,
# send no multicast and ping the ports of `localhost`. A Cyclone DDS 11 node among them answers an observer that
# does the same, and does not answer one bound to `lo`.
RANGE_XML = (
    "<CycloneDDS><Domain><General><AllowMulticast>false</AllowMulticast></General>"
    "<Discovery><ParticipantIndex>none</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex>"
    f"{_PEERS}{_NO_PRUNING}{_PING}</Discovery></Domain></CycloneDDS>"
)


def external_domain(config: str, domain: int) -> str:
    """Return `config` with `domain` as the domain id Cyclone uses on the wire, under any id the process gives it.

    Cyclone holds one config per domain id in a process. With `ExternalDomainId`, a domain created under a spare id
    takes its discovery ports from `domain`, so a second observer of one domain can bind another interface. Raise
    `ValueError` for a config with no `<Discovery>` element.
    """
    if "<Discovery>" not in config:
        raise ValueError("the config has no <Discovery> element to name the domain in")
    return config.replace("<Discovery>", f"<Discovery><ExternalDomainId>{domain}</ExternalDomainId>", 1)


def shell_config(config: str) -> str:
    """Return `config` without the one element that Cyclone DDS 0.10 refuses, for the `ros2` tools of a shell.

    Humble, Iron, Jazzy and Kilted ship Cyclone DDS 0.10. It stops at `InitialLocatorPruneDelay`
    with `unknown element`, and a `ros2` command then creates no node. `pick_config` puts the
    element back when roslurk itself runs in a shell that holds such a config.
    """
    return config.replace(_NO_PRUNING, "")


def pick_config(environ: Mapping[str, str]) -> str | None:
    """Return the config the environment asks for and Cyclone would not read from it by itself, or None.

    With `CYCLONEDDS_URI` unset, that is the config that reads a system whose discovery stays on this
    host: `RANGE_XML` for `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, the variable from Iron on, else
    `LOCALHOST_XML` for `ROS_LOCALHOST_ONLY=1`, Humble's variable. With a `CYCLONEDDS_URI` that
    `shell_config` wrote, it is that config with its pruning element back.
    """
    uri = environ.get("CYCLONEDDS_URI")
    if uri:
        return uri.replace(_PEERS + _PING, _PEERS + _NO_PRUNING + _PING) if _PEERS + _PING in uri else None
    if environ.get("ROS_AUTOMATIC_DISCOVERY_RANGE") == "LOCALHOST":
        return RANGE_XML
    return LOCALHOST_XML if environ.get("ROS_LOCALHOST_ONLY") == "1" else None


def dds_config(interfaces: tuple[str, ...], environ: Mapping[str, str]) -> str | None:
    """Return the Cyclone config that binds the named interfaces or addresses, or the environment's choice for none.

    The kernel's name for the loopback interface, `lo0` on macOS, reads as `lo`. Raise `ValueError` that names each
    interface or IPv4 address this host lacks, and lists the ones it has.
    """
    if not interfaces:
        return pick_config(environ)
    loopback = host.loopback_name()
    interfaces = tuple("lo" if name == loopback else name for name in interfaces)
    known = set(host.interface_names().values())
    if unknown := [name for name in interfaces if not is_ipv4(name) and name not in known]:
        raise ValueError(f"no interface {', '.join(unknown)} on this host; it has {', '.join(sorted(known))}")
    if any(is_ipv4(entry) for entry in interfaces):
        local = {str(a.ip) for addresses in host.read_addresses().values() for a in addresses}
        if unknown := [entry for entry in interfaces if is_ipv4(entry) and entry not in local]:
            have = ", ".join(sorted(local)) or "none"
            raise ValueError(f"no address {', '.join(unknown)} on this host; it has {have}")
    return interface_config(list(interfaces))
