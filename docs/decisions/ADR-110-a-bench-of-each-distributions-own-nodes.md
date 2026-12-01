# ADR-110: "Works with distribution X" is measured on a bench of that distribution's own nodes

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
roslurk was built and tested against ROS 2 Jazzy only: the `bench` pixi environment from the channel
`robostack-jazzy`. One fix for Humble came from the owner's live sim
([ADR-093](ADR-093-read-both-gid-sizes.md)), tested with a plain Cyclone program that imitates a Humble process.
The owner wants roslurk to work with Humble, Iron, Jazzy, Kilted, Lyrical and Rolling.

Measured on 2026-11-30: the RoboStack channels `robostack-humble`, `robostack-jazzy`, `robostack-kilted`,
`robostack-lyrical` and `robostack-rolling` answer and hold `ros-base`, `demo_nodes_cpp`, `rmw_cyclonedds_cpp` and
`action_tutorials_cpp`. `robostack-iron` does not exist (HTTP 404). The Docker image `ros:iron-ros-base` exists; its
apt source is the final Iron snapshot, which still serves the three packages the image lacks.

## Decision
- One pixi environment per distribution that RoboStack serves holds that distribution's nodes and nothing of
  roslurk: `bench-humble`, `bench-kilted`, `bench-lyrical`, `bench-rolling`, beside the Jazzy `bench`. Each has its
  own channel list, so no two distributions share a solve.
- Iron's nodes run from a Docker image, `roslurk-bench-iron`, built from `tests/slow/docker/iron/Dockerfile`. Each
  node is one container on the host's network, PID and IPC namespaces, run as the calling user.
- roslurk and pytest stay in the default environment. `ROSLURK_DISTRO` names the install whose nodes the bench
  starts; unset, the nodes come from the running interpreter's own environment, as before.
- The core checks are the tests marked `distro` (S1001 to S1010 and S1012). `pixi run test-distro DISTRO` runs them
  on one distribution. `pixi run -e bench test-slow` runs them on Jazzy with the rest of the slow suite.
- What differs between distributions is one table in the test file, `FACTS`. A test asserts both sides of each
  difference, so a fact that changes upstream fails a test.
- A distribution whose environment is not installed is not run: nothing selects it. No test skips itself.

## Alternatives Considered
### Run the whole slow suite on every distribution
39 tests of 7 minutes, four more times, on a machine three builders share. Most of them test roslurk's own logic,
which does not change with the distribution. Not chosen; the suite can still be run by hand with `ROSLURK_DISTRO` set.

### Docker for every distribution
The official images would give Ubuntu's own builds. Each needs a pull of about 800 MB and an apt install, and a
container hides its sockets' owner from the scan unless it runs as the calling user. pixi installs each RoboStack
environment in seconds from the shared cache, and the Jazzy bench already runs that way. Chosen only for Iron.

### One environment with every distribution
RoboStack's `ros2-distro-mutex` package forbids it.

## Consequences
- Cost if wrong: a RoboStack build may differ from Ubuntu's build of the same distribution. Kilted's Fast DDS
  announces a type Cyclone refuses ([ADR-111](ADR-111-readers-announce-no-type.md)); whether Ubuntu's build does
  the same is not measured. Task 231 names it.
- Four bench environments take 2.1 GB on disk and the five message-package environments 2.8 GB.
- Iron is end of life since 2024-11. Its image is built once by `pixi run bench-iron-image`, and its checks need
  Docker.
- Rolling moves. Its facts are those of the versions `pixi.lock` pins.
- Binds [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1007).
