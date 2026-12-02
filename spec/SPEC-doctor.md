# Spec: roslurk doctor — V1

`roslurk doctor` flags wiring mistakes in one ROS 2 system: a writer and a reader on one topic whose QoS never lets
them match, one topic with two types, one node name in two processes, endpoints that no node claims, and a topic name
that looks like a typo of another. Each finding has a severity: error, warning or info. The checks read one snapshot
only, so they cost the watched system nothing. `doctor.py` holds them as pure functions; `roslurk doctor` prints them
and returns an exit code; `roslurk serve` sends them to the page ([SPEC-web.md](SPEC-web.md), R518 to R527).
Specified 2026-11-23 on the owner's six answers ([ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md)
to [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)) and spike 6
([../docs/research/spikes.md](../docs/research/spikes.md)). The checks, the command and `serve`'s message are built
(2026-11-23).

## Objective

The CLI use-case study calls the diagnosis "the strongest reason to install" roslurk
([../docs/research/cli-use-cases.md](../docs/research/cli-use-cases.md), [ADR-003](../docs/decisions/ADR-003-first-cli-slice.md)).
A pair with QoS that cannot match is silent: the reader gets nothing, and only the reader's own log may say why.
Spike 6 found one case where no log says anything: a reader of `std_msgs/msg/Int32` on a topic written as
`std_msgs/msg/String` received 0 messages and printed no line, on every vendor mix.

User stories:

| ID | The user asks | V1 answer |
|---|---|---|
| U12 | Which publisher and subscriber pairs have QoS that cannot match? | `roslurk doctor`: errors `reliability` and `durability`. Deadline and liveliness are parked ([ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md)) |
| U13 | Which topics are dead ends: publishers with no subscriber, or the reverse? | `roslurk doctor --check dead-end`: info, off by default ([ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md)) |
| U14 | Does one topic carry two types? | Error `types` |
| U15 | Do two nodes share one name? | Warning `duplicate` |
| U16 | Is `/scan` versus `/scan_raw` a remap mistake? Is `/cmd_vel` versus `/robot1/cmd_vel` a namespace mistake? | Info `near-name`: a read-only topic next to a write-only topic of the same type, one edit apart or with the same last part. A guess, so it can be wrong |
| U17 | Which endpoints does no node claim? | Info `unclaimed` |
| U28 | Fail the build on a QoS mismatch | `roslurk doctor --fail-on error`: exit 1 on an error ([ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md)) |

Done when:

1. `roslurk doctor` flags a deliberate best_effort-to-reliable pair, a volatile-to-transient_local pair and a topic
   with two types on the bench, as errors, and exits 1. Tests: S501.
2. On a working system it prints one line and exits 0. Tests: F512; H501.
3. The page marks the rows that a finding names and lists the findings ([SPEC-web.md](SPEC-web.md)). Tests: B501,
   B502; H502.

## Tech Stack

- Python 3.12, standard library only in `doctor.py`. No new dependency.
- `query.py` ([SPEC-cli.md](SPEC-cli.md)) for the infrastructure rule and the name rule.
- pytest 9.2.0. The slow test uses the `bench` environment (ROS 2 Jazzy from robostack) and `ros2 topic pub` and
  `ros2 topic echo --no-daemon` with QoS flags.

## Commands

```sh
pixi run test                                                     # every fast test, no network
pixi run pytest tests/test_doctor.py                              # this module's checks and its command
pixi run roslurk doctor --from tests/fixtures/snapshot_small.json  # one line, exit 0
pixi run roslurk doctor --check dead-end --all --from tests/fixtures/snapshot_small.json
pixi run roslurk doctor --on 77:lo --fail-on warning; echo $?      # a live system; 0 clean, 1 findings, 2 error
pixi run -e bench test-slow -k s501                               # the bench mismatches on domain 71
```

## Project Structure

| File | What it holds |
|---|---|
| `src/roslurk/doctor.py` | `Check`, `ALL` and the `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS` derived from it, `Finding`, `Report`, two functions per check (`check_NAME`, `detail_NAME`), `diagnose`, `finding_detail`, `severity_counts` |
| `src/roslurk/text.py` | Owned by [SPEC-cli.md](SPEC-cli.md). This spec owns the contract of `doctor_text` in it (R510) |
| `src/roslurk/messages.py` | Owned by [SPEC-snapshot.md](SPEC-snapshot.md). This spec owns the contract of `doctor_json` in it (R511) |
| `src/roslurk/cli.py` | Owned by [SPEC-cli.md](SPEC-cli.md). This spec owns the contract of the `doctor` subcommand (R512 to R515) |
| `tests/test_doctor.py` | F501 to F515, F517, C501 |
| `tests/test_readme.py` | F516 beside F150 |
| `tests/slow/test_doctor.py` | S501 |
| `tests/slow/bench.py` | `Bench.pub` takes QoS flags; `Bench.echo` starts `ros2 topic echo --no-daemon` with QoS flags (S501) |
| `tests/fixtures/scenario_doctor.json` | Hand-written; one type clash, one near name, one silent topic. Owned by [SPEC-web.md](SPEC-web.md) (F518, B501 to B504); F509 reads it too |

## Design

### Terms

| Term | Meaning |
|---|---|
| Check | One rule over a snapshot, with a name such as `reliability`. The names are the CLI's and the URL's words |
| Finding | One result of one check, about one subject, with one severity |
| Subject | The topic name or node id that a finding is about |
| Severity | `error`: the pair never delivers, proven on the bench. `warning`: certain, but data may still flow. `info`: may be normal |
| Writer, reader | A DDS writer (`publishers` in the snapshot) and a DDS reader (`subscribers`) |
| Rank | The order of durability: `volatile` 0, `transient_local` 1, `transient` 2, `persistent` 3 |
| User topic | A topic that the infrastructure rule of [SPEC-cli.md](SPEC-cli.md) does not hide |
| Write-only topic, read-only topic | A topic with writers and no reader; a topic with readers and no writer |
| Bench | The test ROS nodes of `tests/slow/bench.py`, on domains 71 to 73 |

### Facts the design rests on

| Fact | Tag |
|---|---|
| A best_effort writer and a reliable reader on one topic deliver nothing, on all four mixes of Fast DDS and Cyclone DDS writers and readers. The reader logs `incompatible QoS ... RELIABILITY` | measured 2026-11-23 (spike 6) |
| A volatile writer and a transient_local reader deliver nothing on all four mixes; the reader logs `DURABILITY`. transient_local to volatile delivers | measured 2026-11-23 (spike 6) |
| A `std_msgs/msg/String` writer and a `std_msgs/msg/Int32` reader on one topic deliver nothing on all four mixes, and the reader logs no line | measured 2026-11-23 (spike 6) |
| reliable to best_effort delivers | measured 2026-11-23 (spike 6) |
| A writer matches a reader only when its durability is at least the reader's, in the order volatile, transient_local, transient, persistent | read (DDS 1.4, section 2.2.3, Durability, RxO); transient and persistent not measured: `ros2 topic pub` offers neither |
| A deadline, liveliness kind or lease that does not fit the reader blocks the pair on all four mixes; the snapshot does not hold these policies | measured 2026-11-23 (spike 6) |
| roslurk's observer drops its own participant's endpoints, so a roslurk process never flags its own taps | read in `src/roslurk/dds_observer.py`, `_read_graph` |
| Another roslurk `serve`'s tap and a plain DDS program's endpoints have no node; a ros2 daemon's and every `ros2` command's endpoints are claimed by nodes whose names start with `_` | measured 2026-11-23 (spike 6) |
| After a `kill -9` and a restart under the same name, an observer that ran through it lists two participants for the name until the old lease ends: about 9 s for Cyclone, about 20 s for Fast DDS. A fresh observer lists one | measured 2026-11-23 (spike 6) |
| On z1 (26 nodes, 55 user topics) every default check finds 0; dead ends find 41 | measured 2026-11-23 (spike 6) |
| Two names one edit apart: 15111 pairs on the 300-node fixture; 0 when one name must be write-only and the other read-only | measured 2026-11-23 (spike 6) |
| A prototype of every check took 0.7 ms on the 300-node fixture and 0.3 ms on z1 | measured 2026-11-23 (spike 6) |

### Checks (R501 to R508)

`src/roslurk/doctor.py` imports `roslurk.model`, `roslurk.query`, `roslurk.labels` for the words of a detail, and
`roslurk.messages` for the type `CheckName` only, under `TYPE_CHECKING`: `messages.py` imports `doctor.py` to write
the doctor message.

```python
SEVERITIES = ("error", "warning", "info")   # most severe first

@dataclass(frozen=True)
class Check:
    name: CheckName
    severity: str                            # one of SEVERITIES
    default: bool                            # true when it runs without --check
    subject_kind: Literal["topic", "node"]   # what a finding's subject names, for the infrastructure rule
    run: Callable[[Snapshot], tuple[Finding, ...]]
    detail: Callable[[Finding, Snapshot], str]

ALL = (
    Check("reliability", "error", True, "topic", check_reliability, detail_reliability),
    Check("durability", "error", True, "topic", check_durability, detail_durability),
    Check("types", "error", True, "topic", check_types, detail_types),
    Check("duplicate", "warning", True, "node", check_duplicate, detail_duplicate),
    Check("unclaimed", "info", True, "topic", check_unclaimed, detail_unclaimed),
    Check("near-name", "info", True, "topic", check_near_name, detail_near_name),
    Check("dead-end", "info", False, "topic", check_dead_end, detail_dead_end),
)
CHECKS = tuple(c.name for c in ALL)                       # the seven names, in this order
SEVERITY = {c.name: c.severity for c in ALL}
DEFAULT_CHECKS = tuple(c.name for c in ALL if c.default)  # every check but dead-end

@dataclass(frozen=True)
class Finding:
    check: CheckName               # one of CHECKS
    severity: str                  # SEVERITY[check]
    subject: str                   # a topic name, or a node id for duplicate
    related: tuple[str, ...]       # near-name: the write-only topic names, sorted; else empty
    writers: tuple[str, ...]       # endpoint ids of the writers involved, sorted
    readers: tuple[str, ...]       # endpoint ids of the readers involved, sorted
    participants: tuple[str, ...]  # duplicate and unclaimed: participant ids, sorted; else empty
```

A finding's `check` names the check that found it, its `severity` is that check's, and its `subject` is the topic or
node it is about. `CheckName`, in `messages.py`, is the `typing.Literal` of the seven names, so a type checker flags
a misspelt check.

Each check is one `Check` record in `ALL`, and `CHECKS`, `SEVERITY` and `DEFAULT_CHECKS` derive from that one
tuple. A record holds the check's two functions. `run` is `check_NAME(snapshot) -> tuple[Finding, ...]`, with `-`
written as `_` (`check_near_name`). `detail` is `detail_NAME(finding, index) -> str`, the words of one finding
(Text and JSON). `diagnose` reads `subject_kind` for the infrastructure rule, and `finding_detail` calls the record's
`detail`. Adding a check means one `Check` record and its two functions. The page keeps its own list of the names in
`web/src/doctor.ts` ([SPEC-web.md](SPEC-web.md), Doctor on the page). A finding carries no id of its own: a stable id
waits for the first command that needs one.

A check looks at every topic and node of the snapshot, infrastructure included; `diagnose` hides some later (R509).
One finding per subject per check: a topic with three bad writers and two bad readers is one finding that names all
five.

| Check | Severity | Default | A finding when | `writers`, `readers`, `participants` |
|---|---|---|---|---|
| `reliability` (R502) | error | on | the topic has a writer with `best_effort` and a reader with `reliable` | the best_effort writers; the reliable readers |
| `durability` (R503) | error | on | the topic has a writer and a reader where the writer's rank is below the reader's | each writer and each reader of such a pair |
| `types` (R504) | error | on | the topic's `types` holds two or more names | every writer; every reader |
| `duplicate` (R505) | warning | on | the node's `participants` holds two or more ids. The subject is the node id | none; none; the node's participants |
| `unclaimed` (R506) | info | on | the topic has an endpoint whose `node` is null | those writers; those readers; their distinct participants |
| `near-name` (R507) | info | on | the topic is read-only, and a write-only topic shares a type with it and either is one edit away or has the same last part. The subject is the read-only topic | the related topics' writers; the subject's readers; none |
| `dead-end` (R508) | info | off | the topic is write-only or read-only | its writers; its readers; none |

Near-name rules (R507):

- One edit away: the other name results from one insert, one delete or one change of one character. A name list of
  any length is compared through its delete keys (the name, and each name with one character left out): two names
  are one edit apart when their key sets meet and the names differ. So the cost grows with the total name length,
  not with the number of pairs.
- The same last part: the text after the last `/` is equal and the names differ, as `/cmd_vel` and
  `/robot1/cmd_vel`.
- `related` holds every write-only topic that meets the rule, sorted. One read-only topic gives one finding.

Why the limits: without "write-only next to read-only", the 300-node fixture gives 15111 pairs, since every name
there is `/topic_N`. Without "shares a type", two unrelated dead ends with near names would pair up; a typo keeps
the type.

### Report (R509)

```python
@dataclass(frozen=True)
class Report:
    source: Source
    checks: tuple[CheckName, ...]  # the checks that ran, in CHECKS order
    findings: tuple[Finding, ...]  # sorted: severity (SEVERITIES order), check (CHECKS order), subject
    hidden: int                    # findings the infrastructure rule left out

def diagnose(snapshot: Snapshot, checks: Collection[str] = DEFAULT_CHECKS, show_hidden: bool = False,
             pattern: str | None = None, ignore: tuple[str, ...] = ()) -> Report: ...
```

`diagnose` raises `ValueError("unknown check 'NAME'")` for a name outside `CHECKS`. Otherwise:

1. It runs each check of `checks` once, in `CHECKS` order, whatever order `checks` has.
2. Where `pattern` is given, it keeps a finding only when its subject or a related name matches by the name rule
   (`query.name_matches`, [ADR-030](../docs/decisions/ADR-030-name-patterns.md)).
3. It drops a finding whose subject or a related name matches a pattern of `ignore` by the same rule
   ([ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md)).
4. While `show_hidden` is false, it leaves out an info finding whose subject is infrastructure
   (`query.is_infrastructure`, with the check's `subject_kind`: `node` for `duplicate`, `topic` for the rest) and
   counts it in `hidden`. An error
   or a warning always stays: a durability fault on `/tf_static` is a real fault.
5. It sorts what is left.

### Text and JSON (R510, R511, R517)

`finding_detail` and `severity_counts` live in `doctor.py`, `doctor_text` in `text.py` and `doctor_json` in
`messages.py`. The text follows the table rules of [SPEC-cli.md](SPEC-cli.md): columns padded to the longest cell,
two spaces between columns, no trailing space, ASCII program text, no final newline. `severity_counts(report)` gives
the number of findings of each severity, keyed in `SEVERITIES` order; the answer line and the message's `counts`
both read it.

`finding_detail(finding, index) -> str` gives the facts after the subject, read from a `GraphIndex`
([SPEC-cli.md](SPEC-cli.md), R701, R726): it calls the `detail_NAME` function of
the finding's check, one row of the table below. `W` and `R` are node lists
([SPEC-cli.md](SPEC-cli.md), Text conventions: node ids sorted, `?` for an endpoint with no node, ` (+N)` after
three, `-` for none) of the finding's writers and readers. A process label is `NAME[PID] on HOST` with its fallbacks;
an id missing from `participants` prints as its first 8 characters.

| Check | Detail | Example |
|---|---|---|
| `reliability` | `best_effort W -> reliable R` | `best_effort /robot/lidar -> reliable /robot/slam` |
| `durability` | `DW W -> DR R`; `DW` and `DR` are the distinct durabilities of the writers and of the readers, by rank, joined by `/` | `volatile /map_server -> transient_local /rviz` |
| `types` | per type of the topic, sorted: `TYPE W -> R` over the writers and readers of that type, joined by `; ` | `sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam` |
| `duplicate` | `N processes: LABEL, LABEL`, the labels in participant id order | `2 processes: talker[11] on robot, talker[12] on robot` |
| `unclaimed` | `N writers, M readers with no node, in LABEL, LABEL` | `1 writer, 0 readers with no node, in python[492308] on robot` |
| `near-name` | `no writer; written: NAME (RULE)`, one per related name joined by `, `; `RULE` is `one edit apart` or `same last part`; one edit wins when both hold | `no writer; written: /joint_states (one edit apart)` |
| `dead-end` | `W -> R`, as a topic row of `ls` | `/robot/state_publisher -> -` |

`doctor_text(report, index) -> str`:

- Line 1, the answer: the source label, the counts and what was checked, with two spaces between items:
  `LABEL  N errors  N warnings  N info  (N nodes, N topics, N checks)`. The counts use the singular for 1 (`1 error`);
  `info` has one form. The node and topic counts are every node and topic of the snapshot.
- Then one section per severity that has findings, in the order error, warning, info. A section starts with
  `ERRORS N`, `WARNINGS N` or `INFO N`. Each row is indented by two spaces: check, subject, detail. The rows of one
  section form a table.
- Then, when `hidden` is not 0: `hidden: N findings (--all shows them)`, with the singular for 1.

Real output of `doctor_text` for `scenario_doctor.json` with `dead-end`; F510 checks it line for line.

```text
fake  1 error  0 warnings  3 info  (7 nodes, 4 topics, 7 checks)
ERRORS 1
  types  /scan  sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam
INFO 3
  near-name  /joint_state   no writer; written: /joint_states (one edit apart)
  dead-end   /joint_state   - -> /robot/viz
  dead-end   /joint_states  /robot/state_publisher -> -
```

`doctor_json(report, index) -> str` writes the doctor message with the shared writer `messages.message`. `roslurk doctor
--json` prints it, and `serve` sends it to the page (R518 in [SPEC-web.md](SPEC-web.md)). The snapshot does not
change; the message is a new `type`, as `selection` and `scan` were
([ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)).

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"doctor"` |
| 2 | `schema` | integer | 1 |
| 3 | `source` | Source object | The snapshot's source |
| 4 | `checks` | array of string | `Report.checks` |
| 5 | `counts` | object | `error`, `warning`, `info`: the number of findings of each severity, in this key order |
| 6 | `hidden` | integer | `Report.hidden` |
| 7 | `findings` | array of Finding object | In `Report.findings` order |

A Finding object holds the seven fields of `Finding` in their order, each tuple as an array, then `detail`, the text
of `finding_detail`. Example:

```json
{"type":"doctor","schema":1,"source":{"transport":"fake","domain":null},"checks":["reliability","durability","types","duplicate","unclaimed","near-name"],"counts":{"error":1,"warning":0,"info":1},"hidden":0,"findings":[{"check":"types","severity":"error","subject":"/scan","related":[],"writers":["010f0000000000000000000000000103"],"readers":["010f0000000000020000000000000104","010f0000000000040000000000000104"],"participants":[],"detail":"sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam"},{"check":"near-name","severity":"info","subject":"/joint_state","related":["/joint_states"],"writers":["010f0000000000050000000000000103"],"readers":["010f0000000000060000000000000104"],"participants":[],"detail":"no writer; written: /joint_states (one edit apart)"}]}
```

The endpoint ids are the ones the scenario loader gives for `scenario_doctor.json` ([SPEC-web.md](SPEC-web.md),
Doctor on the page). F511 checks that `doctor_json` writes this text byte for byte.

F517 checks that this page names every field of `Finding` and `Report` in backticks, as F22 does for the snapshot.

### Command `roslurk doctor` (R512 to R516)

| Positional or option | Meaning |
|---|---|
| `[PATTERN]` | Keep the findings whose subject or a related name matches by the name rule of `ls` |
| `--on ADDR`, `--from FILE`, `--seconds S` | The source options and the source rule of [SPEC-cli.md](SPEC-cli.md) |
| `--json` | One doctor message on standard output |
| `--all` | Also list the info findings on infrastructure names |
| `--check NAME` | Repeatable. Run a check that is off by default: `dead-end` |
| `--skip NAME` | Repeatable. Leave a check out. `--skip` wins over `--check` for one name |
| `--ignore PATTERN` | Repeatable. Drop the findings whose subject or a related name matches |
| `--fail-on LEVEL` | `error` (the default), `warning` or `info`: the lowest severity that makes the exit code 1 |

- The checks that run are `DEFAULT_CHECKS`, plus each `--check`, minus each `--skip`.
- An unknown name in `--check` or `--skip` ends with `roslurk: unknown check 'NAME'; checks are reliability,
  durability, types, duplicate, unclaimed, near-name, dead-end` and exit 2. The name `silent` ends with
  `roslurk: the silent check runs only in the page of roslurk serve` and exit 2
  ([ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)). Both happen before the command observes
  anything.
- A source option, `--json` or `--all` may come before or after the command name, as for `ls`.
- The text or the message goes to standard output; errors and hints go to standard error with `roslurk: `.

Exit codes ([ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md)), which amend ADR-028 for this command only:

| Exit code | Meaning |
|---|---|
| 0 | No listed finding has a severity at or above `--fail-on` |
| 1 | At least one listed finding has a severity at or above `--fail-on` |
| 2 | It could not run: the source rule failed, an unknown check, or an empty graph |

A finding that `diagnose` hides or ignores is not listed and does not count. An empty graph, with no participant and
no node, prints R123's line of [SPEC-cli.md](SPEC-cli.md) on standard error and returns 2. With `--json` the
command first prints the doctor message with no finding.

Real output, 2026-11-23:

```text
$ pixi run roslurk doctor --from tests/fixtures/snapshot_small.json; echo $?
fake  0 errors  0 warnings  0 info  (5 nodes, 4 topics, 6 checks)
0
$ pixi run roslurk doctor --check dead-end --fail-on info --from tests/fixtures/snapshot_300.json > /tmp/roslurk-doctor-300.txt; echo $?; head -2 /tmp/roslurk-doctor-300.txt
1
fake  0 errors  0 warnings  74 info  (300 nodes, 1000 topics, 7 checks)
INFO 74
```

The README (R516) gets a section on `doctor`: the checks with their severities, `--fail-on error` for CI, `--skip` and
`--ignore`, and one row in its exit-code table that says what 1 means for `doctor`.

### Zenoh snapshots (R1120, `zenoh`)

Specified 2026-12-01 ([ADR-152](../docs/decisions/ADR-152-doctor-qos-checks-are-quiet-on-zenoh.md), proposed). The
checks `reliability` and `durability` find pairs that DDS never matches. rmw_zenoh matches any pair. Its design
document, `docs/design.md` on the `jazzy` branch, section "Quality of Service": "In Zenoh, there are essentially no
"incompatible" Quality of Service settings." and "This means that any publisher can match any subscription." Read on
2026-12-01, and measured the same day by S1120 on the bench: a reliable `ros2 topic echo --once` on rmw_zenoh printed
the message of a best_effort `ros2 topic pub`.

- On a snapshot whose `source.transport` is `"zenoh"`, `check_reliability` and `check_durability` return no finding.
  The check list, the counts and the JSON keep both names, so `--check reliability` runs and finds nothing.
- The other checks, and the page's `silent`, run as on DDS.
- `doctor --from FILE` of a Zenoh snapshot reads the source from the file, so it is quiet on QoS too.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1120 | **Quiet QoS checks on Zenoh.** If the snapshot's `source.transport` is `"zenoh"`, then `check_reliability` and `check_durability` SHALL return no finding, and every other check SHALL run as on DDS. Example: a best_effort publisher and a reliable subscriber on `/doctor_rel` give no `reliability` error on `zenoh:71` | F1120, S1120 | built, passing (2026-12-01); S1120 saw the reliable echo get the best_effort publisher's messages |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1120 | the F502 and F503 snapshots with `Source("zenoh", 71)`; the same with `Source("dds", 71)`; a Zenoh snapshot with two types on one topic | `check_reliability`, `check_durability`, `check_types`; `main(["doctor", "--from", path])` of the Zenoh F502 snapshot | no finding for either QoS check on Zenoh; F502's and F503's findings on DDS; the `types` error on Zenoh; exit 0 for the file | R1120 |
| S1120 | the Zenoh bench of [SPEC-observer.md](SPEC-observer.md); `ros2 topic pub --qos-reliability best_effort /doctor_rel std_msgs/msg/String` and `ros2 topic echo --qos-reliability reliable /doctor_rel --no-daemon`, both on rmw_zenoh with the bench's router | `roslurk doctor --on zenoh:71:127.0.0.1:17447 --seconds 4`; read the echo's output | the echo prints messages; doctor reports no `reliability` finding on `/doctor_rel` | R1120 |

### Import boundaries

| Module | May import from roslurk |
|---|---|
| `doctor.py` | `model`, `query`, `labels`; `messages` for the type `CheckName` only, under `TYPE_CHECKING` |
| `text.py` | adds `doctor` |
| `messages.py` | adds `doctor`, for `doctor_json` |
| `server.py` | adds `doctor` and `messages` (R518 in [SPEC-web.md](SPEC-web.md)); from `trace`, `query` for `index`; never `text` |

### Risks

| Risk | Cost if it bites | Mitigation |
|---|---|---|
| A system sets a deadline, liveliness or lease that blocks a pair | The pair gets no finding | ROS logs its own warning on both sides; the policies are parked with spike 6's facts ([ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md)) |
| A restarted node reads as a duplicate in `serve` | A warning that goes away by itself within about 20 s | The page holds `duplicate` back for 25 s (R522). A one-shot command never saw it in spike 6 |
| A non-ROS DDS program on the domain | One `unclaimed` info line per topic it uses | Info, `--skip unclaimed`, `--ignore` |
| A typo two edits away, or one that changed the type too | No `near-name` finding | `--check dead-end` lists every dead end |
| A vendor version that matches differently from Jazzy's Fast DDS and Cyclone DDS | A wrong error | Spike 6 names what was tested; S501 runs on the bench at each change |
| A user's own `ros2 topic echo` with a reliable reader on a best_effort topic | An error on the user's tool | Correct: that echo receives nothing |

## Code Style

- `doctor.py` holds pure functions of one snapshot. It reads no network, file, environment or stream.
- The words of a finding are built in `doctor.py` (`finding_detail`), from the label rules of `labels.py`. The
  terminal layout is built in `text.py` and the JSON in `messages.py`, never in `doctor.py`.
- Docstrings and comments state present facts about the code. They cite no spec, step or date.
- The shared quality bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md).

## Testing Strategy

- **Fast tests** (`pixi run test`) build small snapshots by hand in `tests/test_doctor.py` (`Snapshot`, `Topic`,
  `Endpoint` and `Node` dataclasses), since the fixtures hold no QoS mismatch, no duplicate and no unclaimed endpoint.
  The command tests write such a snapshot with `to_wire` to a temporary file and run `main(["doctor", "--from",
  path, ...])`. They also read `snapshot_small.json`, `snapshot_300.json` and the snapshot of `scenario_doctor.json`
  (`load_scenario`, then `assemble`).
- **Slow test** S501 (`pixi run -e bench test-slow`) starts mismatched pairs with `ros2 topic pub` and `ros2 topic
  echo --no-daemon` on domain 71, and asserts on its own topic names only. It leaves no bench process.
- **Owner check** H501 runs on the owner's live system; the builder runs the command and the owner reads it.
- Test ids: F501 to F517, S501, C501, H501; F1120 and S1120 (`zenoh`). The page's ids, F518, S502, W501 to W508, B501 to B504 and H502, are in
  [SPEC-web.md](SPEC-web.md).

## Boundaries

- **Always:** keep `doctor.py` pure; run every error and warning check on infrastructure names too; print one JSON
  document with `--json`, even with no finding; check option names before observing.
- **Ask first:** a new check or a new severity; a change to the doctor message; a `doctor` line in the bare summary
  (a text layout change of an existing command); reading a QoS policy the snapshot does not hold.
- **Never:** subscribe, publish, call a service or set a parameter
  ([ADR-001](../docs/decisions/ADR-001-observe-only.md), [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md));
  read or write an ignore file ([ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md)); change `SCHEMA`
  or a field of the snapshot; start a test node on domain 0 or 77.

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R501 | **Check list.** `doctor.py` SHALL define `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS` and `SEVERITIES` as Design says | F501 | built, passing (F501, 2026-11-23) |
| R502 | **Reliability.** `check_reliability` SHALL return one error per topic that has a best_effort writer and a reliable reader, naming those writers and readers | F502, S501 | built, passing (F502, S501, 2026-11-23) |
| R503 | **Durability.** `check_durability` SHALL return one error per topic that has a writer whose rank is below a reader's, naming each writer and reader of such a pair | F503, S501 | built, passing (F503, S501, 2026-11-23) |
| R504 | **Types.** `check_types` SHALL return one error per topic whose `types` holds two or more names, naming every writer and reader | F504, S501 | built, passing (F504, S501, 2026-11-23) |
| R505 | **Duplicate.** `check_duplicate` SHALL return one warning per node with two or more participants, with the node id as subject and its participants | F505 | built, passing (F505, 2026-11-23) |
| R506 | **Unclaimed.** `check_unclaimed` SHALL return one info finding per topic that has an endpoint with no node, naming those endpoints and their participants | F506 | built, passing (F506, 2026-11-23) |
| R507 | **Near name.** `check_near_name` SHALL return one info finding per read-only topic that shares a type with a write-only topic one edit away or with the same last part, with those write-only topics in `related` | F507 | built, passing (F507, 2026-11-23) |
| R508 | **Dead end.** `check_dead_end` SHALL return one info finding per write-only or read-only topic. It SHALL NOT run unless named | F508 | built, passing (F508, 2026-11-23) |
| R509 | **Diagnose.** `diagnose` SHALL run the named checks, keep the pattern's findings, drop the ignored ones, hide the info findings on infrastructure names unless `show_hidden` and count them, sort the rest, and raise `ValueError` for an unknown check | F509, C501 | built, passing (F509, C501, 2026-11-23) |
| R510 | **Text.** `finding_detail` and `doctor_text` SHALL print the details and the layout of Design | F510 | built, passing (F510, 2026-11-23) |
| R511 | **Message.** `doctor_json` SHALL write the doctor message with keys in table order and each finding's `detail` | F511 | built, passing (F511, 2026-11-23) |
| R512 | **Command.** When the user runs `roslurk doctor [PATTERN]`, the command SHALL get its snapshot by the source rule, run `diagnose` with the checks, pattern, ignore list and `--all` given, and print `doctor_text` or, with `--json`, `doctor_json` | F512, S501; H501 | built, passing (F512, S501, 2026-11-23); H501 open: neither z1 nor b2 ran on 2026-11-23 |
| R513 | **Exit.** `roslurk doctor` SHALL return 1 when a listed finding has a severity at or above `--fail-on`, and 0 otherwise | F513, S501 | built, passing (F513, S501, 2026-11-23) |
| R514 | **Option errors.** If `--check` or `--skip` names an unknown check, or `silent`, then the command SHALL print the line of Design and return 2 before it observes | F514 | built, passing (F514, 2026-11-23) |
| R515 | **Empty graph.** If the snapshot has no participant and no node, then `roslurk doctor` SHALL print R123's line and return 2; with `--json` it SHALL first print the doctor message with no finding | F515 | built, passing (F515, 2026-11-23) |
| R516 | **README.** `README.md` SHALL show `roslurk doctor --fail-on error`, each check name, `--skip` and `--ignore`, and what exit code 1 means for `doctor` | F516, F150 | built, passing (F516, F150, 2026-11-23) |
| R517 | **Field document.** This page SHALL name every field of `Finding` and `Report` | F517 | built, passing (F517, 2026-11-23) |

Tests:

| ID | Setup | Action | Expected | Requirement |
|---|---|---|---|---|
| F501 | none | read the constants | 7 checks in the order of Design; `dead-end` is the only one outside `DEFAULT_CHECKS`; three errors, one warning, three info | R501 |
| F502 | a snapshot with `/a`: best_effort writer, reliable reader; `/b`: reliable writer, best_effort reader; `/c`: reliable to reliable; `/d`: two best_effort writers, one reliable and one best_effort reader | `check_reliability` | findings for `/a` and `/d` only; `/d` names both writers and the reliable reader only | R502 |
| F503 | `/a`: volatile to transient_local; `/b`: transient_local to volatile; `/c`: transient to persistent; `/d`: transient_local to transient_local; `/e`: a volatile and a transient_local writer, a transient_local reader | `check_durability` | findings for `/a`, `/c` and `/e`; `/e` names the volatile writer only | R503 |
| F504 | `/a` with a `std_msgs/msg/String` writer and a `std_msgs/msg/Int32` reader; `/b` with one type | `check_types` | one error for `/a`, every endpoint named | R504 |
| F505 | node `/talker` with two participants; node `/listener` with one | `check_duplicate` | one warning, subject `/talker`, both participant ids sorted | R505 |
| F506 | `/x` with one writer of node null; `/rosout` with one reader of node null; `/y` all claimed | `check_unclaimed`; then `diagnose` | findings for `/x` and `/rosout`; `diagnose` keeps `/x`, hides `/rosout` with `hidden` 1 | R506, R509 |
| F507 | read-only `/joint_state` and write-only `/joint_states`, both `JointState`; read-only `/robot1/cmd_vel` and write-only `/cmd_vel`, both `Twist`; read-only `/scan` (`LaserScan`) and write-only `/scan2` (`PointCloud2`); written-and-read `/odom` and `/odom2`; then `snapshot_300.json` | `check_near_name` | `/joint_state` related `/joint_states`; `/robot1/cmd_vel` related `/cmd_vel`; nothing for `/scan` or `/odom`; 0 findings on the fixture | R507 |
| F508 | `snapshot_300.json`; `snapshot_small.json` | `diagnose(..., checks=CHECKS)`; `diagnose` with the defaults | 74 dead-end findings; none with the defaults; on the small fixture `/rosout` is hidden (`hidden` 1) and shows with `show_hidden` | R508, R509 |
| F509 | the snapshot of `scenario_doctor.json` | `diagnose` with `checks=CHECKS`; with `pattern="joint"`; with `pattern="/joint"`; with `ignore=("/joint_states",)`; with `checks=("nosuch",)` | the order: `types /scan`, `near-name /joint_state`, `dead-end /joint_state`, `dead-end /joint_states`; `joint` keeps the last three; `/joint` keeps none, since a leading `/` matches at part boundaries; the ignore drops the near-name finding (its related name matches) and `dead-end /joint_states`; `ValueError` | R509 |
| F510 | the reports of F502, F505, F506, F507 and the `scenario_doctor.json` report with `dead-end` | `finding_detail`; `doctor_text` | the details of the Design table; the expected text of Design line for line; every character ASCII; no line ends with a space | R510 |
| F511 | the `scenario_doctor.json` report with the default checks | `doctor_json` | the example of Design with the real ids; keys in table order; each `detail` equals `finding_detail` | R511 |
| F512 | `snapshot_small.json` | `main(["doctor", "--from", path])`; `main(["--from", path, "doctor", "--json"])`; `main(["doctor", "--check", "dead-end", "--all", "--from", path])` | return 0 and one line, `fake  0 errors  0 warnings  0 info  (5 nodes, 4 topics, 6 checks)`; one doctor message with no finding; return 0 and an `INFO 1` section with a `dead-end  /rosout` row | R512 |
| F513 | a saved snapshot with one error; one with one warning only; one with one info only | `doctor` with no `--fail-on`, `--fail-on warning`, `--fail-on info` | error: 1, 1, 1; warning: 0, 1, 1; info: 0, 0, 1. The error file with `--skip reliability` (its only check): 0 | R513 |
| F514 | `cli.observe` replaced by a function that fails the test if called | `doctor --check nosuch`; `doctor --skip silent`; `doctor --fail-on bad` | 2 with the unknown-check line and empty standard output; 2 with the silent line; argparse's exit 2 | R514 |
| F515 | the empty snapshot file of F128; `cli.observe` returning the empty snapshot of domain 71 | `doctor --from path`; `doctor --on 71 --json` | 2 with `the snapshot is empty`; 2 with `nothing seen on dds:71 in 4 s` and a doctor message with no finding | R515 |
| F516 | `README.md` | search the text | `roslurk doctor --fail-on error`, the seven check names, `--skip`, `--ignore`, and a doctor exit-code line all appear | R516 |
| F517 | this page | walk the fields of `Finding` and `Report`, scan for each name in backticks | every field is found | R517 |
| C501 | `snapshot_300.json` | time `diagnose(s, CHECKS, show_hidden=True)` in the test process, mean of 10 | under 50 ms; record the number | R509 |
| S501 | the bench on domain 71: `/doctor_rel` Fast DDS best_effort writer to Cyclone reliable reader; `/doctor_dur` Cyclone volatile writer to Fast DDS transient_local reader; `/doctor_types` `String` writer to an `Int32` reader; `/doctor_ok` reliable to reliable. Every side sets reliability and durability | `roslurk doctor --on 71 --seconds 6 --json` as a child process, 6 s after the start; then the same with `--skip reliability --skip durability --skip types` | exit 1; errors `reliability /doctor_rel`, `durability /doctor_dur`, `types /doctor_types`; no finding on `/doctor_ok`; then exit 0. No bench process is left | R502 to R504, R512, R513 |
| H501 | the owner's live system (z1 on domain 0, or b2 on `77:lo`) | the builder runs `pixi run roslurk doctor --on ADDR > /tmp/roslurk-h501.txt 2>&1; echo "exit $?" >> /tmp/roslurk-h501.txt`, then the same with `--check dead-end`, and hands the file over | z1 today: line 1 with 0 errors, 0 warnings, 0 info and exit 0; with `dead-end` about 41 info rows and exit 0. The owner says whether each line reads clearly and whether a finding is wrong or missing | R512 |

The builder never marks H501 as passed; the owner reports it.

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C501 | ms for `diagnose` with every check on the 300-node fixture, in process | under 50 | 0.82, mean of 10 (spike 6's prototype: 0.7) | 2026-11-23 |

## Out of Scope (Deferred)

- Deadline, liveliness kind and lease, and ownership: parked; the snapshot does not hold them
  ([ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md)).
- A silent-topic check in the CLI (`doctor --listen`): rejected; the page has one
  ([ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)).
- An ignore file: rejected for now ([ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md)).
- A `doctor: N errors` line in the bare summary: a text layout change of an existing command (Ask first). Parked.
- A reader here whose writer runs on another domain the scan sees. Spike 6 saw the case: `/b2_viser_remote` on
  domain 0 reads seven b2 topics while b2 is off. Parked.
- Service and action checks: a client with no server, two servers for one service. Parked.
- "A node whose every read topic has no writer": tried in spike 6 and rejected; 5 normal hits on z1.
- Zenoh systems: specified in `zenoh` (R1120): the QoS checks are quiet, the others run. A Zenoh-only check, such as
  a publisher whose congestion control blocks, is not planned.
- A type-hash clash: one type name, two definitions. The snapshot holds no hash. Parked.

## Open Questions

| Question | State | Fallback |
|---|---|---|
| How many findings does each check give on b2? | Open. b2 did not run during spike 6; the owner chose to go on with z1 | H501 on `77:lo` when b2 runs |
| Does a Fast DDS 3.x or a Connext endpoint match as spike 6 found? | Untested | S501 names what it ran on |
| Should `near-name` keep the "same last part" rule? | Spec writer's rule, open for the owner (Builder's rules below) | Strike it from R507; F507 loses one case |

### Builder's rules (Q)

The spec writer's rules, 2026-11-23, where the owner's answers are silent. Each binds until the owner changes it. The
page's rules are [Q14 of SPEC-web.md](SPEC-web.md#q14-gaps-in-the-doctor-text). The builder adds each rule of its own
here, in this form.

| Gap | Rule | Cost if wrong |
|---|---|---|
| One finding per pair, or per topic? | Per topic per check, naming every writer and reader involved | A topic with six bad pairs reads as one line; its detail names the nodes |
| `near-name` also on the same last part (U16's namespace case)? | Yes, with the same limits: read-only next to write-only, a shared type. 0 on z1 (14 pairs without the limits), 0 on the 300-node fixture | The owner approved "one edit apart"; this widens it. Strike it if unwanted |
| `near-name` needs a shared type? | Yes | A typo that also changed the type gives no `near-name`; it is two faults, and `dead-end` shows both topics |
| The subject of `near-name` | The read-only topic: its readers are the ones that get nothing | None: the detail names the written topic |
| Infrastructure | An info finding on an infrastructure name hides unless `--all`; an error or a warning never hides | An error from a user's `ros2` tool on `/rosout` prints by default; that tool does get nothing |
| An empty graph | Exit 2 with R123's line, also in ADR-072 | A script cannot tell "not up" from "bad address" by the code alone; the line says which |
| Every check skipped | Runs, prints line 1 with `0 checks`, exits 0 | None |
| `--check X --skip X` | `--skip` wins | None |
| `unclaimed` per topic or per process? | Per topic, so `--ignore TOPIC` works as for every other check | A non-ROS program with 50 topics gives 50 info lines; `--skip unclaimed` |
| `doctor.py` imports `query.py` | Yes, for the infrastructure rule and the name rule | None: `query.py` imports `model` only, so the server loads nothing new |
| The ranks of `transient` and `persistent` | DDS's order: volatile, transient_local, transient, persistent | Not measured: ROS tools set neither. A non-ROS program on one vendor may match otherwise |
| C501's threshold | 50 ms: the server runs `diagnose` once per new snapshot, inside its event loop | None at 0.7 ms |
| Where a finding's words are written | `doctor.finding_detail`, once; the message carries them as `detail` | None |
| Delete keys also meet for two names that differ by a swap of two neighbours (`/cmd_vle`, `/cmd_vel`) or by one character moved further | The builder keeps the key rule as written: such a pair counts as `one edit apart` | A pair that is two plain edits apart reads `one edit apart`; info only. A strict check of one insert, delete or change would drop the swap typos too |
| `doctor --fail-on` and the empty graph | The empty-graph exit 2 wins over every finding; with `--json` the message comes first, then the line on standard error | None: an empty graph holds no finding |

## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md) Observe only
- [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md) The wire schema is the boundary; a new message is a new `type`
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md) No saved context
- [ADR-028](../docs/decisions/ADR-028-exit-codes.md) Exit codes; amended by 072 for `doctor`
- [ADR-030](../docs/decisions/ADR-030-name-patterns.md) Name patterns
- [ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md) Seven checks: three errors, one warning, three info
- [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md) The CLI first, then the page; the checks live once, in Python
- [ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md) 0 clean, 1 findings at or above `--fail-on`, 2 could not run
- [ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md) Silence by flags and URL parameters; no file
- [ADR-074](../docs/decisions/ADR-074-no-more-qos-policies-yet.md) No more QoS policies yet
- [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md) The `silent` check in the page only
- [ADR-152](../docs/decisions/ADR-152-doctor-qos-checks-are-quiet-on-zenoh.md) On a Zenoh snapshot the QoS checks find nothing (`zenoh`, proposed)
