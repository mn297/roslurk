# ADR-111: roslurk's readers announce no XTypes type, so they match a writer by name

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
Measured on the Kilted bench on 2026-11-30 (Fast DDS 3.2.5, `rmw_fastrtps_cpp` 9.3.5, from `robostack-kilted`):
roslurk showed the Cyclone `/listener` and no Fast DDS node. The `ros_discovery_info` reader matched 1 writer of 3.
A tap on a Fast DDS `sensor_msgs/msg/JointState` or `tf2_msgs/msg/TFMessage` matched 0 writers. roslurk's standard
error held pairs of lines such as:

```text
dq.builtin: type [PLAIN_SEQUENCE_SMALL 0000000000000000000000000000]: ddsi_xt_type_init_impl with invalid type object
dq.builtin: type [COMPLETE e1511f550bc23ce73cbdebe3dd84]: ddsi_xt_type_add_typeobj with invalid type object
```

The cause, read in the Cyclone DDS source (`ddsi_qosmatch.c`, `ddsi_qos_match_mask_p`). XTypes is the DDS standard
by which an endpoint announces the layout of its type. When a reader and a writer both announce a type, Cyclone
matches them only after it has fetched the writer's type and found the two assignable. When either announces none,
Cyclone compares the type names alone. From Kilted on, the Fast DDS writers of ROS 2 announce a type. Kilted's is
one that Cyclone DDS 11.1 refuses whenever it holds a sequence, so the type never resolves and the reader never
matches. `ros_discovery_info` holds two sequences. Lyrical's and Rolling's types (Fast DDS 3.6.2) are valid.

The Cyclone Python binding always announces a type: its C layer builds its own descriptor from it
(`clayer/pysertype.c`, `init_cdrstream_descriptor`), and refuses a topic without one. The readers of
`rmw_cyclonedds_cpp` announce none up to Kilted, which is why ROS itself reads these writers.

## Decision
- The `ros_discovery_info` reader and every tap reader of the type with no field are created by
  `dds_readers.name_matched_reader`: for the time the reader is created, the two sizes that tell Cyclone how long
  the binding's type information is are zero. Cyclone then records no type for the reader and announces none.
- The function finds the two sizes in the binding's struct by the address of the Python type before them, and
  checks both sizes and the bytes behind both pointers against the type's own. On no match it creates a plain
  reader and logs one warning. It puts the sizes back, so a later topic of the same type is created as before.
- One reader is created at a time, under a lock.
- A tap reader of a type fetched from a writer ([ADR-069](ADR-069-taps-take-the-writers-announced-type.md)) keeps
  its type: it is the writer's own.

Measured after the change, same bench: the reader matched 3 writers of 3 and roslurk named `/talker`; the two taps
read 20 Hz each. The same holds on Humble, Iron, Jazzy, Lyrical and Rolling (S1001 to S1003, S1009).

## Alternatives Considered
### Leave it and document Kilted with Fast DDS as unsupported
Fast DDS is Kilted's default. No node name and no message of most sensor types would mean roslurk does not work on
Kilted.

### A reader through the C library, with a descriptor that holds no type information
`ctypes` calls into `libddsc` can build such a topic. Reading the bytes back needs the layout of Cyclone's own
sample struct, several fields deep, with no value to check it against. More code that depends on more of the
library's layout.

### A reader with the writer's own type identifier
With type coercion disallowed, Cyclone matches two equal identifiers without fetching anything. The reader's own
type must still resolve in the local type library, and the only source of that type is the writer's refused answer.

### An older Cyclone in roslurk
The binding's 0.10 wheels end at Python 3.10, and `rmw_cyclonedds_cpp` reads these writers only because it announces
no type, not because 0.10 accepts theirs.

## Consequences
- Cost if wrong: the function depends on the field order of one struct in the binding, cyclonedds 11.1.0. A
  binding with another order gives a plain reader and one log line: roslurk then reads Kilted's Fast DDS nodes as
  before this change, and every other system as now. `pixi.toml` pins `cyclonedds` under 12, and S1001 to S1003 on
  Kilted fail on such an upgrade.
- A name-matched reader also matches a writer whose type differs under the same type name. Its messages reach the
  tap, and the page decodes them by the definition it picks.
- Cyclone still prints the two lines above on Kilted: Fast DDS processes ask each other for their types, and
  Cyclone hears the answers. Task 235.
- The typed-writer trap of ADR-069 is closed a second way for the type with no field. ADR-069's fetch stays for a
  writer that announces no ROS type hash ([ADR-112](ADR-112-a-ros-writers-type-is-not-fetched.md)).
- Seen on the same bench with no roslurk running: Kilted's own Cyclone `ros2 topic pub` ends with SIGSEGV beside
  Fast DDS publishers of `JointState` and `TFMessage`. So S1003 and S1009 run the two vendors one after the other.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1001).
