# ADR-068: An address may name one IPv4 address of this host, and the scan names it on a two-subnet interface

## Status
Accepted. Amends [ADR-026](ADR-026-address-option.md) (the address grammar) and
[ADR-037](ADR-037-row-address-fewest-interfaces.md) (what a row's address names).

## Date
2026-11-23

## Context
On 2026-11-23 the owner opened `?on=dds:0:enp7s0` on a Unitree B2 on the wire. The systems list showed the domain
and its processes, and the graph said `Nothing seen on dds:0 yet`.

The laptop's `enp7s0` holds two IPv4 addresses: `192.168.112.100/24` first, `192.168.123.222/24` second. The robot
is `192.168.123.161`. Cyclone bound to `<NetworkInterface name="enp7s0"/>` keeps one address per interface, the
first (`ownip: udp/192.168.112.100` in its trace), and announces only that one. The robot's SPDP arrives by multicast,
so the observer saw 14 participants. The SEDP replies go by unicast to `192.168.112.100`, which the robot cannot
reach, so the observer saw 0 of the robot's endpoints. Bound to `<NetworkInterface address="192.168.123.222"/>`, it
saw 142 endpoints of 14 participants. Listing both addresses gave 0 again. A `name` that holds an address is refused
by Cyclone (`does not match an available interface`).

The owner, on 2026-11-23: "ok build fix now for all we discussed".

Decided by: the owner (build the fix) and the builder (the address form and the scan's rule).

## Decision
- An interface entry of an address is an interface name or one IPv4 address of this host: `dds:0:192.168.123.222`.
  The grammar does not change. `parse_address` keeps the entry as text.
- `interface_config` writes `<NetworkInterface address="A"/>` for an IPv4 entry and `name="N"` for any other.
- `dds_config` refuses an IPv4 entry that no interface of this host holds, as it refuses an unknown name.
- If the arrival interface of an SPDP packet holds two or more IPv4 addresses, then the scan names the address whose
  subnet holds the packet's sender. Otherwise it names the interface. A sender on none of the subnets also gets the
  interface name. The cover rule runs on these entries unchanged. An address of a physical interface counts as
  physical.
- This host's addresses come from `ip -o -4 addr show`, which sits beside `ss` in iproute2. With no `ip`, every
  arrival keeps its interface name, as before.

## Alternatives Considered
### Keep names, and bind every address of the interface
Measured: Cyclone with both addresses as two `NetworkInterface` entries read 0 of the robot's endpoints.

### Set `ExternalNetworkAddress` to the address on the peer's subnet
It changes what Cyclone announces and leaves the bind as it is. It needs the same knowledge of the peer's subnet, and
it is one more config element per address. Not chosen: the address entry says the same thing in the URL.

### Read the addresses with `ioctl(SIOCGIFCONF)`
It needs the standard library only. But it gives no prefix length for the second address of an interface. The
prefix is what tells which subnet holds a sender.

## Consequences
- The B2 row reads `dds:0:192.168.123.222`, and its graph shows the robot's topics. A page URL with an address entry
  works as one with a name.
- A host whose addresses change (DHCP) can make a saved address entry stale. `dds_config` then refuses it and lists
  this host's addresses.
- An interface with one address keeps its name in every row, so every existing address stays as it was.
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R435 to R437) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (`interface_config`).
