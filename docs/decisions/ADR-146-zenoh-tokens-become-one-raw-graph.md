# ADR-146: A Zenoh observer turns the liveliness tokens into one raw graph in DDS spelling; `assemble` has no Zenoh branch

## Status
Proposed: a builder's ruling, open for the owner. Answers the open point of
[ADR-007](ADR-007-wire-schema-boundary.md): the one service object both observers fill is the snapshot's `Service`.
Builds on [ADR-006](ADR-006-native-observers.md) (a plain Zenoh session, no rclpy) and
[ADR-010](ADR-010-poll-alive-set.md) (a 200 ms tick).

## Date
2026-12-01

## Context
A raw graph (`RawGraph`) is what one observer saw at one moment: participants, endpoints and node claims, in DDS
terms. `assemble.assemble` turns it into the snapshot's nodes, topics, services and actions
([../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md)). It reads DDS names: `rt/chatter` is a topic,
`rq/add_two_intsRequest` the request side of a service.

rmw_zenoh announces each node and each endpoint as one liveliness token. Measured 2026-12-01 on the bench
(`rmw_zenoh_cpp` 0.2.11 on Zenoh 1.9.0, `eclipse-zenoh` 1.10.2, router on `tcp/127.0.0.1:17447`, domain 71: a
talker, a listener, `add_two_ints_server`, `fibonacci_action_server`, a talker in `/ns1/deep`):

- A client session (`mode="client"`, `connect/endpoints=["tcp/127.0.0.1:17447"]`, `scouting/multicast/enabled=false`)
  opened in 44 ms. A liveliness subscriber on `@ros2_lv/71/**` with `history=True` got all 64 tokens within 1 s, as
  `PUT` samples.
- A key reads `@ros2_lv/DOMAIN/ZID/NODE_ID/ENTITY_ID/KIND/ENCLAVE/NAMESPACE/NODE_NAME`, and for an endpoint
  `/NAME/TYPE/TYPE_HASH/QOS` after it. `KIND` is `NN` (node), `MP` (publisher), `MS` (subscription), `SS` (service
  server) or `SC` (service client). `%` stands for `/` inside a field. Two of the keys:
  `@ros2_lv/71/d550b29a1a40f3cd973f8b175f7fb20c/0/11/MP/%/%/talker/%chatter/std_msgs::msg::dds_::String_/RIHS01_df66...1a18/::,7:,:,:,,`
  and `@ros2_lv/71/f2e6...1658/0/11/SS/%/%/add_two_ints_server/%add_two_ints/example_interfaces::srv::dds_::AddTwoInts_/RIHS01_e118.../::,10:,:,:,,`.
- The zid (Zenoh session id) is hex with its leading zeros cut. One zid is one process, one rmw context.
- A service is one `SS` token whose type has no `_Request_` suffix. An action is three service tokens and two topic
  tokens under `/<action>/_action/`, the names DDS uses.
- The QoS field is `reliability:durability:history,depth:deadline:lifespan:liveliness`; an empty part is the rmw
  default. Read in rmw_zenoh's `liveliness_utils.cpp` (`qos_to_keyexpr`, `keyexpr_to_qos`, branch `jazzy`): each
  value is the rmw enum as a number, written only when it differs from the default profile (reliable, volatile).
- While a plain subscriber read `/chatter`, the token count stayed 64: a subscriber declares no token.

Measured on the owner's live stack (router Zenoh 1.10.1, domain 80): a default `eclipse-zenoh` client, shared memory
on, failed at once with `Unable to connect to any of [tcp/127.0.0.1:7447]`; the debug log said `Unexpected SHM
acknowledgement`. The stack turns shared memory on, and its processes run as root, so their segments in `/dev/shm`
are `-rw------- root`. With shared memory off in the client the session opened in under 10 ms and read all 55 tokens.

Measured on the bench, router absent or restarting (one run each): with no router, `zenoh.open` in client mode
raises `ZError: Unable to connect ...` in under 10 ms with `connect/timeout_ms=0`, after 1.5 s with 1500, and blocks
for good with -1. It never returns a session that connects later. A session that is open follows the router by
itself: when the router stopped (SIGINT) the subscriber got a `DELETE` for all 12 tokens at once, and 1.05 s after
the router started again the 12 tokens were back. `session.is_closed()` stayed false throughout.

## Decision
- A new module, `src/roslurk/zenoh_observer.py`, part of the `observer` module. Its pure part turns a set of token
  keys, plus the process facts of [ADR-149](ADR-149-zenoh-processes-from-the-routers-admin-space.md), into a
  `RawGraph` in DDS spelling:
  - one `RawParticipant` per zid; its GUID is the zid as 16 bytes, its properties hold `roslurk.vendor` = `Zenoh`;
  - `MP` and `MS` give one `RawEndpoint` `pub` or `sub` on `rt` + the name, with the token's type, hash, reliability
    and durability;
  - `SS` gives one endpoint that reads `rq<name>Request` with the type `<type minus its last _>_Request_`; `SC` one
    that writes it. That is all `assemble` needs to name the server and the client;
  - one `RawNodeClaim` per zid and node id, with the endpoints whose key carries that pair.
- `assemble.participant` reads `roslurk.vendor` before the GUID prefix table, so these participants read `Zenoh`.
- A key that does not parse is skipped. The observer keeps at most `TOKENS_MAX` = 20 000 tokens.
- `ZenohObserver(domain, router)` implements `Observer` and `TopicTaps`; its source is `Source("zenoh", D)`. Its
  session is a client session with multicast scouting off and shared memory off, built from roslurk's own config.
  It holds one liveliness subscriber with history on `@ros2_lv/D/**` and delivers the graph on a 200 ms tick when it
  changed. It declares no token, no publisher and no queryable.
- `start` never fails for want of a router. The observer's thread calls `zenoh.open` with `connect/timeout_ms=0`
  every `RETRY_SECONDS` = 1 s until a router answers. After that the session follows the router by itself.
- The bench ([../../spec/SPEC-observer.md](../../spec/SPEC-observer.md), Bench) gets a router on port 17447 and
  rmw_zenoh nodes that connect to it. No test talks to port 7447.

## Alternatives Considered
### A Zenoh branch in `assemble`
Rejected. `assemble` and every reader after it (doctor, trace, timeline, the page) would grow a second path. The DDS
spelling is a few string rules in one function.

### A new field on `RawParticipant` for the vendor
Rejected for now. A property needs no change of the model or of the scan's types; a DDS participant that announces
`roslurk.vendor` would also read with that vendor, a harmless lie.

### `liveliness().get` on each tick instead of a subscriber
Rejected. A query per 200 ms costs the router work for every token each time; the subscriber gets changes only.

### Let `eclipse-zenoh` retry the first connection (`connect/timeout_ms=-1`)
Rejected. `open` then blocks for good, and `stop` cannot end it.

## Consequences
- Cost if wrong: one module and one line of `assemble.participant`.
- The snapshot of a Zenoh system has the shape of a DDS one, so cards, panel, doctor, trace, timeline and the page
  work with no special case.
- An endpoint's id in the snapshot is a hash of its zid and entity id, not a DDS GUID. Its first two bytes say
  nothing about a vendor.
- `TOKENS_MAX` is deduced, not measured: 64 tokens for 5 nodes is about 13 per node, so the scale target, 300 nodes and
  1000 topics with three endpoints each, is about 7000 tokens. The builder records the time to build that graph.
- Not measured: a `kill -9` of the router, a pulled cable (no `DELETE` may come until the link's lease runs out, 60 s
  on the stack's config), two routers, Zenoh 1.x clients against older routers.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1104 to R1111) and
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R1118, R1119).
