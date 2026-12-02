"""Open the observer that watches an address, and import the transport's module only then.

`open_observer` is the one place that builds a DDS or Zenoh observer, for `roslurk dump` and the other watching
commands, for each address a page of `serve` names, and for the scan's probes. Nothing here imports
`roslurk.dds_observer` or `roslurk.zenoh_observer`, and with them `cyclonedds` or `zenoh`, before a call needs an
observer, so a command that reads a snapshot file runs without either. `exclusive_key` names what two open observers
of one process must not share.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import TYPE_CHECKING

from roslurk.address import Address, format_address, zenoh_router
from roslurk.dds_config import dds_config, external_domain, shell_config

if TYPE_CHECKING:
    from roslurk.observer import Observer

# The scenario file each demo word plays; `tools/demo_scenario.py` writes them and their samples.
DEMO_SCENARIOS = {word: Path(__file__).with_name("demo") / name
                  for word, name in (("demo", "turtlesim.json"), ("demo-amr", "amr.json"))}


def open_observer(address: Address, environ: Mapping[str, str], instance: int | None = None) -> "Observer":
    """Build the read-only observer of an address with the config of `dds_config`; it joins nothing until started.

    With an `instance`, the observer is a second one of a domain this process already watches: Cyclone holds it under
    that spare domain id, and its config names the address's domain as the one on the wire. Raise `ValueError` for an
    interface or IPv4 address this host lacks, and for an `instance` with an address that names no interface.
    For a demo word, `demo` or `demo-amr`, it plays that bundled mock robot instead, and joins no network at all. For
    a `zenoh:` address it builds a client session of the address's router, which no Cyclone config touches.
    """
    if address.transport in DEMO_SCENARIOS:
        from roslurk.fake_observer import FakeObserver

        return FakeObserver(DEMO_SCENARIOS[address.transport])
    if address.transport == "zenoh":
        from roslurk.zenoh_observer import ZenohObserver

        return ZenohObserver(address.domain, zenoh_router(address))
    from roslurk.dds_observer import DdsObserver

    config = dds_config(address.interfaces, environ)
    if instance is not None:
        if not address.interfaces:
            raise ValueError("a second observer of a domain needs an address that names an interface")
        config = external_domain(config, address.domain)
    return DdsObserver(address.domain, config, address.interfaces, instance)


def exclusive_key(address: Address) -> int | str:
    """Return what two open observers of one process must not share: the domain, as Cyclone holds one config each.

    A Zenoh session or a demo shares nothing with another observer, so its key is its whole address text, such as
    `zenoh:80` or `demo`: it never waits for another address or ends one.
    """
    return address.domain if address.transport == "dds" else format_address(address)
