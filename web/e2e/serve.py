"""Run `roslurk` with four invented network interfaces in place of this host's, for the browser tests' screenshots.

The address form lists the host's interfaces, and a screenshot of it would show the build machine's bridges, veths and
VPN names. Here `serve` and its env lines see `lo`, `eth0`, `wlan0` and `docker0`, with `eth0` and `wlan0` physical.
Nothing else changes: the arguments go to `cli.entry` as to the `roslurk` command.
"""

import sys

from roslurk import cli, host

INTERFACES = {1: "lo", 2: "eth0", 3: "wlan0", 4: "docker0"}  # kernel index -> name, as `socket.if_nameindex` gives
PHYSICAL = frozenset({"eth0", "wlan0"})

host.interface_names = lambda: dict(INTERFACES)
host.physical_interfaces = lambda: PHYSICAL

if __name__ == "__main__":
    sys.exit(cli.entry())
