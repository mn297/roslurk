# ADR-026: One option `--on ADDR` replaces `--domain` and `--iface`; a bare number is a domain

## Status
Accepted. Amended by [ADR-138](ADR-138-a-demo-address-plays-a-bundled-mock-robot.md): the bare words `demo` and
`demo-amr` are two more addresses, roslurk's bundled mock robots. Amended by [ADR-144](ADR-144-zenoh-address-names-one-router.md) (proposed):
the transport `zenoh`, with `zenoh:D`, `zenoh:D:HOST` and `zenoh:D:HOST:PORT`.

## Date
2026-11-20

## Context
After the `skeleton` slice, `dump` and `serve` picked the system with two flags, `--domain N` and `--iface A,B`. `scan`
(in `find-and-look`) names each system it finds with an address, and the user should be able to copy that address into
any command. The CLI use-case study asked: "Is the tranche address `dds:77:lo` the one way to pick a system on every
command?" A tranche is one transport, one domain ID and one set of interfaces ([ADR-035](ADR-035-tranche.md)).

Decided by: planner; the owner asked for the most ergonomic syntax and left the choice to the planner. The owner's cut fixed the option name `--on`.

## Decision
One option, `--on ADDR`, picks the system on every command. `--domain` and `--iface` are deleted.

Grammar: `[TRANSPORT ":"] DOMAIN [":" NAME ("," NAME)*]`. `src/roslurk/address.py` holds the only parser and printer.

| Text | Result |
|---|---|
| `77` | `Address("dds", 77, ())` |
| `77:lo` | `Address("dds", 77, ("lo",))` |
| `dds:77` | `Address("dds", 77, ())` |
| `dds:77:lo,eno1` | `Address("dds", 77, ("lo", "eno1"))` |
| `77:lo,lo` | `Address("dds", 77, ("lo",))` |
| `zenoh:73` | `ValueError("bad address 'zenoh:73': zenoh is not supported yet")` |
| `tcp:1`, `abc`, `233`, `-1`, `77:`, `77:lo,`, `dds:`, the empty text, `dds:77:lo:x` | `ValueError("bad address 'TEXT': REASON")` |

- A bare number is the common case, so it is the shortest form: `77` is domain 77. `77:lo` pins the interfaces.
- `dds:77:lo` is the full form. `scan` prints it, so a user copies it without thought. `format_address` always prints
  the full form, and `parse_address(format_address(a)) == a` holds for every address.
- An empty interface list means that the Cyclone library and the environment choose.
- With no `--on`, roslurk follows the shell ([ADR-027](ADR-027-no-saved-context.md)).

Requirements R101, R102 and R104; tests F101 to F103 and F107.

## Alternatives Considered
The `find-and-look` spec gives one reason for all three rejected options: one `--on` is one thing to copy from `scan`,
it leaves room for `zenoh:` later, and no user exists yet.

### Keep the two flags `--domain` and `--iface`
Rejected, for the reason above.

### Keep both ways
Rejected, for the reason above.

### A positional `@77:lo`
Rejected, for the reason above.

## Consequences
- Cost if wrong: a rename of one option.
- A bad address, an unknown interface or a bad `ROS_DOMAIN_ID` exits with code 2 ([ADR-028](ADR-028-exit-codes.md)).
- Build ruling: `parse_address` treats a first part as a transport only when it is all letters. `-1` and the empty text
  get the domain error, not "unknown transport". The results equal the spec's rule; only the reason text differs.
- Measured at `find-and-look` step 6: `git grep -n "\-\-domain\|\-\-iface" -- src` prints no line.
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) and [../../spec/SPEC-scan.md](../../spec/SPEC-scan.md).
