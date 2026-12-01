# ADR-112: A tap does not fetch the XTypes type of a writer that announces a ROS type hash

## Status
Proposed: a builder's ruling, open for the owner. Amends [ADR-069](ADR-069-taps-take-the-writers-announced-type.md).

## Date
2026-11-30

## Context
ADR-069 made a tap read a writer that announces its XTypes type with that very type, fetched from the writer. On
2026-11-23 only plain DDS programs announced one, such as the Unitree SDK, and each fetch took under 0.01 s.

Measured on the distro bench on 2026-11-30:

| Writers | They announce an XTypes type | The fetch |
|---|---|---|
| Humble, Iron, Jazzy, both vendors; Kilted Cyclone | no | none |
| Kilted Fast DDS 3.2.5 | yes | fails at once for a type with a sequence; works for `std_msgs/msg/String` |
| Lyrical and Rolling, Fast DDS 3.6.2 | yes | works, and takes 2.0 s per type |
| Lyrical and Rolling, Cyclone DDS 11.0.1 | yes | the tap read its messages; its time was not measured |

On Lyrical the taps thread opened `/joint_states` 2.0 s and `/tf` 4.0 s after they were asked for. No tap is read
while the thread waits, so the first read took 40 messages at once and the rate read 40.1 Hz, then 29.9 Hz, for a
20 Hz topic. A page that shows 20 types in its window would wait 40 s.

Every ROS 2 writer from Iron on also announces the RIHS01 hash of its type. The page already decodes with a
definition it checked against that hash.

## Decision
- `takes_announced_type(type_id, user_data)` is true for a writer that announces an XTypes type and no ROS type
  hash. Only such a writer names a topic's announced type. So a tap fetches the type of a plain DDS program, as
  before, and never that of a ROS 2 writer.
- A ROS 2 writer is read by name, with the type that has no field ([ADR-111](ADR-111-readers-announce-no-type.md)).
  Its definition comes from the `--msgs` folders, the ROS install, or the built-in set
  ([ADR-113](ADR-113-one-message-database-for-four-distributions.md)), checked against its hash.

Measured after the change, on Lyrical: both taps counted from the first poll and read 20 Hz ± 2 after 8 s
(S1003, S1009).

## Alternatives Considered
### Keep the fetch for every writer
On Lyrical and Rolling it decodes a type that no folder and no built-in set holds, with no `--msgs`. It costs the
stalls above, and one type lookup request into each ROS process per type. Not chosen now; Task 233 keeps the
benefit open.

### Fetch on a thread of its own, and open the tap at once
The right shape for Task 233. It changes R338, the tap report and the taps' thread model, which is more than this
slice needs to make every distribution read.

### Fetch only for the selected topic
It still stalls every other tap for 2.0 s at each click on a new type.

## Consequences
- Cost if wrong: on Lyrical and Rolling, a message type that no folder and no built-in set holds shows as hex until
  the user adds `--msgs`, as on Iron and Jazzy. Before this change it decoded from the writer's type.
- roslurk sends no type lookup request to a ROS 2 process. Observe only ([ADR-001](ADR-001-observe-only.md)) holds
  with one packet kind less.
- The page reads `RIHS01 checked` on every distribution from Iron on, with the `.msg` text's constants.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1002).
