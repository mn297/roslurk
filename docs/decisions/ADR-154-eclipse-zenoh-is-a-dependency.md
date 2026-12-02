# ADR-154: `eclipse-zenoh>=1.10,<2` is a dependency of the package, imported only when a Zenoh session opens

## Status
Proposed: a builder's ruling, open for the owner. Builds on [ADR-006](ADR-006-native-observers.md) (a plain Zenoh
session) and [ADR-118](ADR-118-python-3-12-to-3-13-and-cyclonedds-11-1.md) (the dependency ranges).

## Date
2026-12-01

## Context
roslurk installs with two dependencies, `cyclonedds` and `aiohttp` ([../../NOTICE](../../NOTICE)). Only
`dds_observer.py` and its parts import `cyclonedds`, and `sources.py` imports them inside the call that opens an
observer, so a command that reads a snapshot file needs no `cyclonedds`.

The Zenoh observer needs the Zenoh Python binding, `eclipse-zenoh` on PyPI, dual licensed EPL-2.0 OR Apache-2.0. It
was measured at 1.10.2 against a Zenoh 1.9.0 router (the bench) and a 1.10.1 router (the owner's stack). The tree
already holds `eclipse-zenoh = ">=1.10,<2"` in `pixi.toml` and `pyproject.toml`, and `ros-jazzy-rmw-zenoh-cpp` in the
`bench` environment.

## Decision
- `eclipse-zenoh>=1.10,<2` is a dependency of the package, beside `cyclonedds` and `aiohttp`.
- It is imported only when a `zenoh:` address opens or the scan asks a router: `sources.py` and `scan.py` import
  `roslurk.zenoh_observer` inside those calls.
- `NOTICE`, the README's install section and the release tests name it, with its licence. `THIRD_PARTY_NOTICES.md`
  names what the wheel bundles, and the wheel bundles no `eclipse-zenoh`, so that file does not change.

## Alternatives Considered
### An optional extra, `roslurk[zenoh]`
Rejected. The owner's stack is the reason for the slice; a default install that cannot read it fails the user who
needs it most. The binding is one wheel.

### Pin 1.10 only, as `cyclonedds` is pinned to 11.1
Rejected for now. Nothing patches the binding's internals, as `dds_readers.py` does for `cyclonedds`. Cost if wrong: a
2.0 under the range is excluded; a 1.11 that breaks the client is not, and the slow tests catch it.

## Consequences
- Every install pulls one more wheel; its size is not measured.
- A Zenoh router older than 1.9 or newer than 1.10 is not measured against this client.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1129) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (Tech Stack, Import boundaries).
