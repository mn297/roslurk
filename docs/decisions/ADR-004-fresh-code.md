# ADR-004: Fresh code: copy nothing from `ros2graph_explorer`, use it as a feature checklist only

## Status
Accepted

## Date
2026-11-19

## Context
The owner's wish list says: "inspire from ros2graph_explorer", "rewrite everything cleanly", "clean data model,
modules, principal engineering level".

`ros2graph_explorer` is a third-party project under BSD-3. Research on 2026-11-19 found:

- It polls the rclpy graph API every 2 s and runs Graphviz `dot` on the server for each request. The browser polls
  over HTTP.
- It sees one domain and one RMW. It has no rates on the graph, no process info, no search and no namespace groups.
- It has no functional tests.

Details are in [../research/discovery.md](../research/discovery.md).

Decided by: not recorded; it is one of the decisions of 2026-11-19.

## Decision
Copy nothing from `ros2graph_explorer`. Use it as a feature checklist only. The folder `ros2graph_explorer/` is a
third-party clone that git ignores. Builders MUST NOT copy code from it.

## Alternatives Considered
None recorded.

## Consequences
- The same rule covers the spike code on the branch `spike/discovery-and-layout`: it is throwaway and not part of the
  product. A builder may read it as a reference and must not import from it. The `find-and-look` slice allowed porting
  the spike's SPDP parser, because that code is the owner's.
- Binds every module spec; see [../../spec/capability-map.md](../../spec/capability-map.md).
