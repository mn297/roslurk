# ADR-139: The built-in message set holds turtlesim's types

## Status
Proposed: a builder's ruling on the owner's ask, open for the owner. Adds two packages to the set of
[ADR-113](ADR-113-one-message-database-for-four-distributions.md).

## Date
2026-12-01

## Context
The demo `demo` plays turtlesim ([ADR-138](ADR-138-a-demo-address-plays-a-bundled-mock-robot.md)). A topic's panel
decodes its message and shows its type from the definitions the server sends, and with no ROS install those come from
the built-in set, `ros_msgs.json.gz`. The set held no turtlesim type, so a click on `/turtle1/pose` would show bytes,
and the action `/turtle1/rotate_absolute` no parts. The owner asked to add them the way the set is built, with the
licence in the notices if the build needs it.

Turtlesim's types live in the package `turtlesim` on Humble (1.4.3) and Jazzy (1.8.4), and in `turtlesim_msgs` from
Kilted on (1.9.4, Lyrical 1.10.9); RoboStack has no `turtlesim_msgs` for Jazzy. The `turtlesim` package also pulls Qt.

Decided by: the builder.

## Decision
- The four msgdb features of `pixi.toml` add `ros-humble-turtlesim`, `ros-jazzy-turtlesim`,
  `ros-kilted-turtlesim-msgs` and `ros-lyrical-turtlesim-msgs`, pinned. `pixi run msgdb` reads them as it reads
  every package, and `pixi run notices` names both packages, under BSD, the licence their `package.xml` gives.
- Rolling is not added: its environment serves one slow test, which checks the hashes of the packages it holds.

## Alternatives Considered
### Definitions inside the demo's scenario
The fake taps could hand the page the `.msg` texts as a writer's announced type. Rejected: the panel would name the
writer as their source, which no real turtlesim does, and the action's and the services' parts would still be missing.

### Jazzy only
One line instead of four. Rejected: the set holds four distributions, and a real turtlesim on Humble, Kilted or
Lyrical would still show bytes.

## Consequences
- The set grows by 30 types to 840, and from 145 163 to 147 155 bytes; no other entry changed.
- `pixi.lock` grows by about 990 lines: Qt and its libraries in the Humble and Jazzy msgdb environments. Only the msgdb
  environments change.
- The notices, `NOTICE` and the README count 43 message packages, not 41.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1079).
