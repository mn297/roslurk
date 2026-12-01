# ADR-081: `graph` and `path` walk topic links and action links; services wait

## Status
Accepted

## Date
2026-11-29

## Context
`roslurk graph` and `roslurk path` answer "who feeds what" (U8 to U11 of
[../research/cli-use-cases.md](../research/cli-use-cases.md)). They walk links between nodes. The snapshot holds three
kinds of thing that join two nodes: a topic (publishers and subscribers), a service (servers and clients) and an
action (servers and clients).

- A topic carries a steady stream, and its direction is the data's: publisher to subscriber.
- An action is a command channel between two named nodes: MoveIt's `move_group` sends goals to a controller through
  `follow_joint_trajectory`, and no topic joins the two. The page already draws action lines (R208 of
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
- A service client is often a tool or a one-shot call. "Services drawn as edges" is on the Parked list of
  [../../tasks/plan.md](../../tasks/plan.md).

Every ROS node writes and reads `/parameter_events` and writes `/rosout` (spike 7,
[../research/spikes.md](../research/spikes.md)). With such topics as links, N nodes give N x N links through one
topic: 90 000 at 300 nodes (computed).

The owner was asked on 2026-11-29, with three choices: topics and actions; topics only; topics, actions and services.

Decided by: the owner, on 2026-11-29 (the builder's recommendation).

## Decision
- A **link** joins two nodes. A topic gives one link from each node that publishes it to each node that subscribes
  to it. An action gives one link from each client node to each server node.
- A service gives no link.
- The infrastructure rule ([ADR-022](ADR-022-infrastructure-rule.md)) keeps a link out when its topic, its action or
  one of its two nodes is infrastructure. `--all` puts such links back, as on every other command.
- An endpoint that no node claims gives no link: a link needs two node names.

## Alternatives Considered
### Topics only
Rejected by the owner. `roslurk path move_group controller` would find nothing on a MoveIt system.

### Topics, actions and services
Rejected by the owner for now. One-shot clients, such as tools and rviz, add links that carry no steady data.

## Consequences
- Cost if wrong: a chain that runs through a service call reads as broken. A `--services` option can add service
  links later with no change to the rule above.
- An action link points from the client to the server, the way the goal flows. Feedback and results flow back; the
  link has one direction only.
- A plain DDS writer with no ROS node is missing from `graph` and `path`. `roslurk doctor` lists it (`unclaimed`).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R702).
