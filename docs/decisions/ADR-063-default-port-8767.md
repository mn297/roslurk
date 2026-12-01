# ADR-063: `serve` listens on port 8767 by default

## Status
Proposed (builder's ruling, for the owner to accept or change)

## Date
2026-11-22

## Context
`serve` has listened on 8765 by default since `skeleton` (R21). `foxglove_bridge` also defaults to 8765 and runs on
the owner's machine, so `serve` with no `--port` failed there with "address already in use". `skeleton` left the
default for `networks-and-zenoh` to consider. Since then every demo, owner check and README line passes
`--port 8767`.

Other common defaults near it: `foxglove_bridge` 8765, `rosbridge_server` 9090.

Decided by: the builder, on 2026-11-22. The owner did not answer this one; the spec uses it until the owner does.

## Decision
- The default port of `serve` is 8767.
- An explicit `--port` that is taken still fails with the operating system's error and exit code 2.

## Alternatives Considered
### Keep 8765
Rejected. It fails on the owner's machine, and on any machine that runs `foxglove_bridge`.

### Try the next free port when the default is taken
Rejected. The URL would change from run to run, and a bookmark or a second tab would miss it.

## Consequences
- Cost if wrong: one constant and the docs that name it.
- The demos and owner checks can drop `--port 8767`.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (the `serve` options) and R21 of
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
