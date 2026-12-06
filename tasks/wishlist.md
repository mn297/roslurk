# Wishlist: features roslurk does not have yet

Written 2026-11-30, checked against `c932c3b` (branch `release`). It lists the ideas from the rival-tool study
([../docs/research/landscape.md](../docs/research/landscape.md)) and its per-tool notes that no slice has built. It is
not a plan: nothing here has a date. To start one, get the owner's answer, update the spec, then add a task to
[todo.md](todo.md).

What is not on this page:

- Features already parked, such as Zenoh, TF and CLI rates: [plan.md](plan.md), section "Parked". A row here that is
  also parked says so.
- Owner checks, release steps and known faults: [todo.md](todo.md).

Size: S is days, M is a week or two. Sizes marked "est." are estimates made for this page; the others come from the
landscape report. "Decision N" is a question in section 5 of that report.

## Built since the report (2026-11-23)

| Idea of the report | Now in |
|---|---|
| 1 QoS rules, 4 `--fail-on` and `--ignore`, 7 dead ends | `roslurk doctor` |
| 2 finding record | `doctor`, except a finding id of its own: a finding has a check, a severity and a subject |
| 3 rules on schema 1 | `doctor`: duplicate names, two types, unclaimed endpoints. Not "client with no server" (`client-no-server` below) |
| 6 change events and diff | `roslurk diff`, `watch` and `wait` (`trace`) |
| 9 findings in the page | the page's doctor list and marks. Not the "recovered" look (`recovered-look` below) |
| 10 Mermaid export | `roslurk graph --mermaid` (`trace`) |
| 11 recording and replay | `serve --history`, `--record` and `--from` (`timeline`) |

Also built, from the CLI study: the executable of local nodes (U32), in `show` and in the page's panel.

Left from the top 12: idea 5 (`silent-sooner`), idea 8 (`latched-click`) and idea 12 (`type-hash`), with the rests of 3 and 9 named above.

## First

| Name | Wish | Today | Size | Waits on |
|---|---|---|---|---|
| `silent-sooner` | A stopped topic reads `silent` soon: after `max(2 s, 4 x mean period)` (idea 5) | A stopped topic keeps a rate for up to 30 s, and its state says `counting` (`src/roslurk/rates.py:45-48`, `src/roslurk/budget.py:130-131`). So the page's `silent` check is late | S | Decision 11; see the note below |
| `latched-click` | A click on a latched topic, such as `/robot_description`, shows its last message at once (idea 8) | Every tap but an action's status tap (ADR-160) is volatile and best effort, so it shows nothing until the next publish | S, plus one bench test | Decision 8. It may amend ADR-052 |
| `client-no-server` | `doctor` names a service or action client with no server (rest of idea 3). Also in Parked | No such check among the seven in `src/roslurk/doctor.py:229-236` | S | Decision 10 |
| `mcp` | A read-only MCP server over `dump`, `ls`, `show`, `doctor` and `diff`, with no tap | None. Agents use `--json` and `--from` | S | Decision 4, which says to ask again at `release`. That is now |

**`silent-sooner` and Task 240.** Task 240 in [todo.md](todo.md) covers the same fault, but only for slow topics, and suggests 3
gaps instead of 4. Fast topics need it too. A simulation with the real `RateCounter` on 2026-11-30, with no live
system and samples taken every 20 ms:

| Topic | 4 s after it stops | 5.1 to 29 s after | 31 s after |
|---|---|---|---|
| 100 Hz | 101.0 Hz | 50.0 Hz | no rate |
| 1 Hz | 1.0 Hz | 1.0 Hz | no rate |

One rule should settle both. The risk is a slow topic, such as 0.2 Hz, that flickers between `counting` and `silent`.

## The live graph page

| Name | Wish | Today | Size | Source |
|---|---|---|---|---|
| `one-sided-views` | One-click views: only topics with no subscriber, only topics with no publisher | The topic table sorts by state, and `check=dead-end` in the URL lists dead ends. No filter shows only those | S est. | vscode-ros2-visualiser |
| `frame-by-host` | Frame the cards by host, then by process | `frameBy` has process, namespace and none (`web/src/settings.ts:12`) | S est. | Fast-DDS-monitor |
| `plot-fields` | Plot numeric fields of a clicked topic over time, inside the rate budget | The panel shows the message as a tree or JSON, with no plot | M est. | ros2graph_explorer |
| `save-picture` | Save the graph as a picture (PNG or SVG) | No export in the page. `roslurk graph --mermaid` gives a text diagram | S est. | ros2-node-map |
| `recovered-look` | A cleared finding reads "recovered" for a few seconds (rest of idea 9) | A cleared finding disappears | S est. | ros2-node-map |
| `sample-writer` | Show which writer sent each message, for a topic with two writers | The sample header has no writer (`SampleHeader` in `src/roslurk/messages.py`) | S est. | cyclonedds-insight |
| `hide-groups` | Named hide groups: debug, infrastructure, common services, lifecycle | One switch, `infra` | S est. | ros2-node-map |
| `back-edge-arcs` | Draw lines against the flow as arcs | Not checked against today's layout | S est. | vscode-ros2-visualiser |

A visual choice goes to the owner as one tick box per option on real data.

## Try it and connect it

| Name | Wish | Today | Size | Source |
|---|---|---|---|---|
| `bundled-recording` | A small recording shipped in the package, so `roslurk serve` can show a graph with no robot | `serve --from FILE` replays a recording, but the user must have one | S est. | ros_graph_debugger |
| `rosgraph-reader` | Read a saved `/rosgraph` message of graph-monitor through `--from` | `--from` reads roslurk's own files | M est. | foxglove_extensions |
| `lifecycle-badge` | A badge on lifecycle nodes, found from their `get_state` service with no call | No badge | S est. | ros_graph_debugger |

## Later, or only if a real case shows up

| Name | Wish | Why it waits |
|---|---|---|
| `type-hash` | `doctor` flags one type name with two definitions, from the type hash (idea 12). Also in Parked | Decision 12 recommends waiting: 621 endpoints on the z1 capture, none differs. It adds a field to the snapshot schema |
| `deadline-rate` | Rate verdict against a declared deadline, as graph-monitor does | Deadline is not in the snapshot (ADR-074), and z1 sets none |
| `system-stats` | Read `/diagnostics` or `/topic_statistics` beyond a click | Decision 3 recommends no change: a click already taps them |
| `rate-min-max` | Minimum and maximum rate, and bytes per message, beside the mean | The bytes per message are already counted; check first that anyone needs it |

## Open: no decision bars these

No decision limits the features roslurk may have (DECISIONS.md). Each of these costs the watched system something, so
its spec says what it adds.

| Name | Wish | Today |
|---|---|---|
| `page-publishes` | Publish on a topic from the page | The page calls a service by hand (ADR-155), which also reads and sets parameters and reads a lifecycle state; it publishes nothing |
| `polled-calls` | Call a service on a timer or on page load, such as a poll of lifecycle states | A call happens once per press of Call |
| `unnamed-taps` | Subscribe to topics no page names: every action's status, `/diagnostics`, a `silent` check in `doctor`, CLI rates | Only `serve` subscribes, to named topics (ADR-052) |
| `host-agent` | An agent on each host that reports CPU, memory and temperature. Also in Parked | None; see [../docs/research/rclshark.md](../docs/research/rclshark.md) |

## Not wanted

- Copy code from ros2graph_explorer (ADR-004) or from Fast-DDS-monitor (GPL-3.0). This is a licence rule, not a
  limit on features.
