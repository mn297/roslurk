# ADR-138: The addresses `demo` and `demo-amr` play mock robots that ship in the package

## Status
Proposed: the owner's rulings below, and the builder's rulings for the rest, open for the owner. Amends the grammar
of [ADR-026](ADR-026-address-option.md): the bare words `demo` and `demo-amr` are two more addresses.

## Date
2026-12-01

## Context
A person who installs roslurk with no robot in reach sees an empty systems list. To show the tool to people, the
owner wants a demo network inside the page ([docs/research/polish.md](../research/polish.md), section 4). The fake
source already plays a scenario on a clock, loops it, ends a process, names programs and plays message samples, so
rates tick, a click shows messages, the doctor finds mistakes and the timeline gets marks.

The owner ruled on 2026-12-01: the demo's source is a fake scenario shaped like the `amr` mock robot, not a recording;
it shows in the page of a plain `roslurk serve`, with no flag; nobody may take it for a live system. Later the same
day: a second demo, turtlesim, comes first, since every ROS 2 beginner has seen its graph in rqt_graph; the AMR stays
second, for the doctor's findings and the timeline story.

Decided by: the owner (the rulings above); the builder (everything below).

## Decision
- **Two address words.** `demo` plays turtlesim, `demo-amr` the AMR: `Address(word, -1, ())`, printed as the word. A
  hyphen, not a colon: the word needs no escape in a URL and reads as one name; the parser costs the same either way.
  A demo's exclusive key is its word, so a demo never waits for a DDS address, ends one, or blocks the other demo.
  `roslurk env WORD` and `/api/env?on=WORD` refuse it.
- **One opener.** `sources.open_observer` builds a `FakeObserver` on the bundled scenario for a demo word, and a DDS
  observer for any other address. It opens no DDS participant and sends nothing on any network. Since every command
  opens its observer there, `roslurk --on demo`, `ls`, `doctor` and the other commands that take `--on` take the
  words at no cost, and the README gives `roslurk --on demo` as a command that needs no robot.
  `serve --source fake:FILE` hands a demo word to the same opener, so the browser tests open the bundled demos beside
  their own scenario.
- **One source of truth.** `tools/demo_scenario.py` writes both scenarios from tables of `demo_systems`' records:
  turtlesim from its own `TURTLESIM` table, the AMR from `amr(faults=True)`, the mock network's own. A fast test fails
  when a bundled file, or one of turtlesim's samples, differs from the tool's output. Every process runs on the host
  `demo-host`.
- **Turtlesim as the real one is.** Node, topic, service, action, type and QoS names as `ros2 node info` and
  `ros2 topic info -v` listed them for the real Jazzy turtlesim 1.8.4 and `turtle_teleop_key` (2026-12-01, domain 71):
  pose and colour at the measured 62.5 Hz. Two departures: the teleop drives at 1 Hz, as the tutorial's
  `ros2 topic pub --rate 1`, where the real one sends only on a key press; the colour sensor reads turtlesim's default
  background `(69, 86, 255)`, taken from its source: the check ran with Qt's offscreen platform, which read white.
  The pose samples are one lap of the tutorial's circle, 218 poses at 62.5 Hz, so the numbers move as a real turtle's
  do. No story: a clean doctor, no mark. A `teleop_turtle` that leaves and comes back would cost a frame and a pose
  that keeps moving with no driver; left out.
- **The AMR's story and faults.** `amr(faults=True)` gains a second fault: `/hmi/battery_monitor` reads
  `battery_state` in its own namespace, so `/battery_state` has no reader and the doctor reports a `near-name`. With
  the `scan_logger` QoS mismatch the mock already had, the doctor lists one error and one info. On a loop of 90 s the
  lidar driver's process ends at 40 s and stays announced, so its node reads stale and `/scan` reads `silent`; at 60 s
  a new process with a new PID takes its place, a restart mark. The fake observer reads `ended` inside the loop, and a
  scripted topic whose writers all ended sends its taps nothing (R1071).
- **The scenario format grows four optional keys** (R1070): `host`; a node's `pid` and `process`, so that nodes with
  one PID share one participant; an endpoint's `reliability` and `durability`; and a tap's `split`, so that 218 poses
  travel as one file. Without them a scenario loads as before.
- **Samples.** Turtlesim's three types are a few plain fields, so the tool writes their bytes itself, as `rclpy`
  serializes them; a test holds the bytes `rclpy` gave for each. The AMR's samples are the mock's own messages
  (`demo_systems.filled`), serialized by `rclpy` in the `demo` environment, every header stamp 0. Neither is a capture
  of a running system: the bytes are the same but for the stamps, and the tool writes them again with no network. The
  costmaps keep the mock's 200 x 200 grid.
- **Left out.** Service clients, which a scenario cannot script; `/rosout`, `/parameter_events` and the parameter
  services, as in every scenario; the AMR's lifecycle topics `*/transition_event`, which send one message at start that
  a tap never reads, so each of nine would add a `silent` finding and bury the two faults. Every fake participant reads
  as Fast DDS.
- **The rows.** The systems table ends with `demo        mock turtlesim, not a live system`, then
  `demo-amr    mock AMR, not a live system`. They are not scan rows: they carry no `data-address`, the scan never fills
  or removes them, the header picker does not list them, and a fresh page never moves to one (R1044).
- **The mark.** While the page shows the live view of a demo, the status bar reads `not a live system` in place of
  `live`, with the dot of `connecting`. The picker's button keeps its text on one line, so `demo-amr` does not break at
  its hyphen. No setting is added: the URL's `on` names the demo.

## Alternatives Considered
### A recording of the mock network
Rejected by the owner: a recording holds graphs only, so a click would show no message and no rate.

### A flag, `serve --demo`
Rejected by the owner: the demos show with no flag.

### The demo words in `serve` only
The opener is shared, so taking the words in `serve` only would cost a refusal in every other command. Rejected.

### `demo:amr` for the AMR
As cheap to parse, and parallel to `dds:41`. Rejected: the colon goes out as `%3A` in a URL, and it reads as a
transport with a domain named `amr`.

### Keep the AMR's lifecycle topics
The demo would match the mock in nine more topics, and the doctor would list eleven findings, nine of them `silent`.
Rejected for a demo whose point is the two faults; the cost is that the demo lacks topics the mock has.

### Samples from a capture of the running mock
It would need the `demo` environment, a test domain and the bench lock each time the samples change, for the same
bytes. Rejected.

## Consequences
- The wheel carries the two scenarios and 21 samples; see the measured size in Task 285.
- A change to the `amr` table or to `TURTLESIM` makes F1074 fail until `python -m tools.demo_scenario` runs again; a new
  AMR message type also needs `pixi run -e demo python -m tools.demo_scenario --samples`.
- In the systems list's panel at 960 px the status bar was already wider than the window (Task 263); the mark adds
  about 90 px there. Without the panel it fits (R991).
- Binds [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1072 to R1076),
  [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1077, R1078),
  [../../spec/SPEC-snapshot.md](../../spec/SPEC-snapshot.md) (R1070) and
  [../../spec/SPEC-observer.md](../../spec/SPEC-observer.md) (R1071).
