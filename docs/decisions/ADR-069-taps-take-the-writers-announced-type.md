# ADR-069: A tap reads a writer that announces its XTypes type with that type, and the page decodes with it

## Status
Accepted. Amends [ADR-052](ADR-052-subscribe-to-named-topics.md) (its typed-writer trap is closed) and
[ADR-054](ADR-054-definitions-install-bundle-paths.md) (the writer's own type comes before every folder).

## Date
2026-11-23

## Context
On 2026-11-23, with the B2's topics in view, the owner clicked `/lowstate` and saw no message while the robot
published it. Every tap read `matched` 0 and `received` 0.

The Unitree SDK is plain Cyclone DDS, not ROS. Its writers announce their XTypes type in discovery, as ROS writers do
not ([ADR-054](ADR-054-definitions-install-bundle-paths.md)). A tap's reader type declares no field (R334). Cyclone
checks a typed reader against a typed writer field by field, and refused each match: `assignability check failed ...
required member match is missing`. This is the trap that ADR-052 and S303 wrote down.

`cyclonedds.dynamic.get_types_for_typeid` rebuilds the writer's type from its type id. A reader of that type matched
at once, and its `deserialize` can still hand back the received bytes. On the B2, `/lowstate` gave 100 samples of 1180
bytes in 2 s. `/sportmodestate` gave samples of 516 bytes. Both were plain little-endian CDR (`00010000`), and the IMU
read 9.68 m/s².

The `.msg` files on the owner's disk were not the robot's type. The live `SportModeState` ends with
`PathPoint[10] path_point`. The robot's backup copy says `PathPoint path_point`, and `~/b2_ws/install` has no such
field.

Cyclone already sent the robot's processes `DCPSTypeLookupRequest` messages for the old tap, to run the check that
failed. A fetch of the complete type is one more such request per type.

The owner, on 2026-11-23: "ok build fix now for all we discussed".

Decided by: the owner (build the fix) and the builder (how the type is fetched and spelled).

## Decision
- The observer keeps, per DDS topic, the type id that its alive writer with the smallest GUID announces.
- A tap of a topic with such a writer reads with the writer's own type, fetched with `get_types_for_typeid` (2 s at
  most) and kept per type id. A tap that opened before the type was known reopens with it. A failed fetch leaves the
  tap with the type that declares no field, and the row reads `no match`.
- The observer spells a fetched type and its nested structs as `.msg` texts (`msg_texts`) and gives them in the tap
  report, by ROS type. A type with an enum, a union, an optional field, an array of arrays or a mutable struct has no
  `.msg` spelling, and gets none.
- The server sends those texts as the topic's `definitions`, with `source` `the type the writer announces` and
  `announced` true, before any folder's file. When they come after a folder's file was sent, the server sends them
  again, and the page picks again.
- The page says `exact: the type the writer announces` for such a definition, in place of the hash check.

## Alternatives Considered
### Build the reader type from the `.msg` file
The anticipated design of SPEC-observer. It needs a definition on disk. If the file differs from the robot's type in
one field, the reader does not match. Neither file on the owner's disk equals the robot's type.

### A reader that announces no type, as ROS readers do
Cyclone then matches by name only. The Python binding always attaches the type it builds (`Topic` calls
`fill_type_data`), so this needs a change inside `cyclonedds`.

### Ask the owner for `--msgs` and keep the trap
The topic stays unreadable whatever folder is named: the match fails before any definition is used.

## Consequences
- S303, which asserted the trap, is retired. S310 checks the new rule on the same writer. See the Exceptions of
  [../../CONSTRAINTS.md](../../CONSTRAINTS.md).
- A writer's process gets a type lookup request per type that a page taps. It changes no state there and creates no
  node, topic or writer.
- The `definitions` message gains the key `announced`.
- Constants of a type do not travel in XTypes, so the type tree of such a topic shows no constants.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R338, R339) and
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R340, R341).
