# ADR-021: Default view: topics, actions as edges, services not drawn, infrastructure behind one toggle

## Status
Accepted

## Date
2026-11-19

## Context
A ROS system has many names that every system shares and that hide the user's own names. An action appears on the
wire as two topics (`A/_action/feedback`, `A/_action/status`) and three services. rqt_graph users ask for services and
actions, message types, topic grouping and auto-refresh.

Decided by: owner (services not drawn: the owner's choice in the grilling).

## Decision
- The default view draws topics, plus each action folded into one edge from each client to each server.
- Services are in the snapshot and not drawn. The decisions of 2026-11-19 place them in the node panel (the `inspect` slice).
- Infrastructure hides behind one toggle, "show infrastructure". On the web page, infrastructure is: a topic named
  `/rosout`, `/parameter_events`, `/clock`, `/tf` or `/tf_static`; any topic, node or action with a name segment that
  starts with `_`. Endpoints of a hidden node are ignored (`skeleton` requirement R23). The toggle is
  `clickable-graph` requirement R40.

## Alternatives Considered
### Draw services
Rejected by the owner in the grilling. "Services drawn as edges" stays on the parked list.

## Consequences
- Cost if wrong: none for `skeleton` and `clickable-graph`.
- The CLI uses the same rule for nodes and topics, and adds parameter services
  ([ADR-022](ADR-022-infrastructure-rule.md)).
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
