# ADR-144: A `zenoh:` address names one domain behind one router: `zenoh:D`, `zenoh:D:HOST`, `zenoh:D:HOST:PORT`

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-026](ADR-026-address-option.md): its grammar gets the
transport `zenoh`, and `zenoh:73` no longer raises `zenoh is not supported yet`.

## Date
2026-12-01

## Context
An address is the text form of a tranche: one transport, one domain and one set of network interfaces
([ADR-035](ADR-035-tranche.md)). `src/roslurk/address.py` holds the only parser and printer. ADR-026 kept room for
`zenoh:` and rejected it with `zenoh is not supported yet`.

rmw_zenoh has no interfaces to pick. A process finds the others through one router. On the owner's stack every
process connects to `tcp/localhost:7447`; one router serves every ROS domain, and the domain is the second field of
each liveliness token key (`@ros2_lv/80/...`). So what picks a Zenoh system is a domain and a router.

## Decision
- `zenoh:D` is domain D behind the router at `127.0.0.1:7447`, the router of rmw_zenoh's default config.
- `zenoh:D:HOST` and `zenoh:D:HOST:PORT` name one router elsewhere. HOST is a host name or an IPv4 address: letters,
  digits, `.` and `-` only. PORT is a number from 1 to 65535; with no PORT the port is 7447.
- `Address("zenoh", D, interfaces)`: `interfaces` holds no entry for the default router, or one entry, `HOST` or
  `HOST:PORT`, as the text gave it.
- `format_address` writes back what `parse_address` read: `zenoh:80`, `zenoh:80:robot-pc`, `zenoh:80:10.0.0.5:7448`.
  `parse_address(format_address(a)) == a` holds as for DDS.
- The domain range is DDS's, 0 to 232, so one check serves both transports.
- Not in: IPv6 literals, two routers in one address, TLS or QUIC endpoints. Each is a `ValueError` with its reason.

## Alternatives Considered
### `zenoh:D` with no router part, the router always on `127.0.0.1:7447`
Rejected. A robot's router on another host would have no address, and the owner's laptop on a robot's cable is a
case the project already serves for DDS ([ADR-068](ADR-068-address-names-an-ipv4-address.md)).

### A Zenoh locator in the address, `zenoh:D:tcp/HOST:PORT`
Rejected. A `/` in an address breaks the page's URL key `on` less readably, and `tcp/` is the only protocol in scope.

### A port of 0 or no domain check for Zenoh
Rejected. One range and one parser for both transports keep `scan`, `cli.py` and `text.py` on `MAX_DOMAIN`.

## Consequences
- Cost if wrong: one parser branch and its table in [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
- `Address.interfaces` means "interface entries" for DDS and "router entry" for Zenoh. Code that reads it as
  interfaces must check the transport first: `dds_config`, the `serve --on` export line and `env_text`.
- A `zenoh:` address opens the same router every time; roslurk reads no `ZENOH_SESSION_CONFIG_URI` and no
  `ZENOH_CONFIG_OVERRIDE` ([ADR-145](ADR-145-the-default-address-follows-rmw-implementation.md)).
- Binds [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md) (R1100, R1101) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1126).
