# ADR-093: The observer reads `ros_discovery_info` with 16-byte and with 24-byte Gids

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
A Gid is the DDS ID inside a `ros_discovery_info` message. On 2026-11-30 the owner's ROS 2 Humble sim (8 Fast DDS
processes in Docker, `dds:0:br-0123456789ab`) showed 322 endpoints and no node, and no error.

The observer declared a 16-byte Gid, as spike 1 measured on Jazzy. Humble sends 24 bytes: the 16-byte GUID and 8 zero
bytes. The observer read the zero bytes as "0 nodes" and stopped. CDR, the byte encoding of DDS, carries no field
names, and zero is a valid count, so nothing failed.

Read in the ROS sources on 2026-11-30: `RMW_GID_STORAGE_SIZE` is 24 on `humble` and 16 on `iron`, `jazzy` and
`rolling`. On `humble`, `rmw_fastrtps` and `rmw_cyclonedds` both set the Gid to zero before they copy the GUID in. The
type name is the same on every distro, so discovery does not tell the two sizes apart. The bytes do:

| Bytes, with the 4-byte CDR header | 16-byte Gid | 24-byte Gid |
|---|---|---|
| 20 to 23 | the node count | zero |
| shortest message, no node | 24 bytes | 32 bytes |

With 16-byte Gids a zero node count ends the message at byte 24. Measured on Jazzy with Fast DDS and with Cyclone: a
process that destroyed its only node sent 24 bytes.

Decided by: the builder, after the owner said "ok" to the fix on 2026-11-30.

## Decision
- A message of 32 bytes or more whose bytes 20 to 27 are zero has 24-byte Gids. Every other message has 16-byte Gids.
- `ParticipantEntitiesInfo.deserialize` decides per message and cuts each Gid to its 16-byte GUID, the form that
  discovery gives for participants and endpoints. One domain may hold both sizes.
- The reader, its type, its QoS and its topic stay as they are.

## Alternatives Considered
### Pass the distro as an option
A domain may hold two distros, and the user would have to know why the graph is empty.

### Two readers, one per size
Both topics have the same name and the same type name, and R9 allows one reader.

### A reader type with no field, as the taps have (R334)
Cyclone then checks no message before Python sees it. One message that Python cannot decode would raise inside `take`
and lose the whole batch, and a Fast DDS process does not send its message again
([ADR-011](ADR-011-never-drop-node-claims.md)). It also matches no writer that announces its XTypes type. The present
reader type already passes a Humble message whole: 428 to 4220 bytes reached `deserialize`.

## Consequences
- Cost if wrong: a process with a third layout shows no node, as before this change.
- Cyclone checks a Humble message as a 16-byte message with no node, so it checks only its first 24 bytes. A broken
  Humble message would raise inside `take`. Not seen.
- A live Humble system with Cyclone DDS was not run. Its zero tail was read in the source.
- Jazzy's own `ros2 node list` has the same limit with a Humble process. roslurk cannot change that.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R609).
