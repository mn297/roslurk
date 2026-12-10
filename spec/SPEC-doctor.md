# Spec: roslurk doctor

`roslurk doctor` flags wiring mistakes in one snapshot: QoS pairs that never match, one topic with two types, one
node name in two processes, endpoints no node claims, a topic name that looks like a typo of another. The checks live
once, as pure functions in `doctor.py` (ADR-071); `roslurk doctor` prints them with an exit code, and `serve` sends
them to the page ([SPEC-web.md](SPEC-web.md), R518 to R527).

## Objective

A pair whose QoS cannot match is silent: the reader gets nothing, and only its own log may say why. A reader of
`std_msgs/msg/Int32` on a topic written as `std_msgs/msg/String` gets 0 messages and logs nothing, on every vendor
mix. User stories: U12 (QoS that cannot match), U13 (dead ends, ADR-070), U14 (two types), U15 (one name twice), U16
(`/scan` versus `/scan_raw`, `/cmd_vel` versus `/robot1/cmd_vel`), U17 (unclaimed endpoints), U28 (fail CI on a
mismatch, ADR-072).

## Commands

Standard library only in `doctor.py`; S501 runs in the `bench` environment (ROS 2 Jazzy).

```sh
pixi run pytest tests/test_doctor.py
pixi run roslurk doctor --from tests/fixtures/snapshot_small.json  # one line, exit 0
pixi run -e bench test-slow -k s501                               # the bench mismatches on domain 71
```

## Project Structure

`src/roslurk/doctor.py` holds the checks, `diagnose`, `finding_detail` and `severity_counts`. This spec also owns
`doctor_text` in `text.py` (R510), `doctor_json` in `messages.py` (R511) and the `doctor` subcommand in `cli.py` (R512
to R515). Tests: `tests/test_doctor.py`, `tests/test_readme.py` (F516), `tests/slow/test_doctor.py`, where
`Bench.pub` and `Bench.echo` take QoS flags. `tests/fixtures/scenario_doctor.json` (a type clash, a near name, a
silent topic) belongs to [SPEC-web.md](SPEC-web.md) (F518, B501 to B504); F509 reads it too.

## Design

Severity: `error`, the pair never delivers (proven on the bench); `warning`, certain, but data may still flow;
`info`, may be normal. Durability rank: `volatile` 0, `transient_local` 1, `transient` 2, `persistent` 3. A write-only
topic has writers (`publishers`) and no reader (`subscribers`); a read-only topic the reverse.

### Facts the design rests on

- On all four Fast DDS and Cyclone mixes, best_effort to reliable and volatile to transient_local deliver nothing;
  the reverse pairs deliver. DDS matches when the writer's durability rank is at least the reader's (transient and
  persistent read from DDS 1.4, not measured).
- The snapshot holds no deadline, liveliness or lease, which also block a pair.
- The observer drops its own endpoints, so roslurk never flags its own taps; another roslurk's tap has no node.
- After a `kill -9` and a restart under one name, a running observer lists two participants until the old lease ends:
  about 9 s on Cyclone, 20 s on Fast DDS. So the page holds `duplicate` back 25 s (R522).
- On z1 (26 nodes, 55 user topics) the default checks find 0 and `dead-end` 41. Without the read-only and write-only
  limit, "one edit apart" pairs 15111 names of the 300-node fixture.

### Checks (R501 to R508)

```python
SEVERITIES = ("error", "warning", "info")   # most severe first

ALL = (  # Check(name, severity, default: runs without --check, subject_kind: for the infrastructure rule, run, detail)
    Check("reliability", "error", True, "topic", check_reliability, detail_reliability),
    Check("durability", "error", True, "topic", check_durability, detail_durability),
    Check("types", "error", True, "topic", check_types, detail_types),
    Check("duplicate", "warning", True, "node", check_duplicate, detail_duplicate),
    Check("no-server", "warning", True, "service", check_no_server, detail_no_server),
    Check("unclaimed", "info", True, "topic", check_unclaimed, detail_unclaimed),
    Check("near-name", "info", True, "topic", check_near_name, detail_near_name),
    Check("dead-end", "info", False, "topic", check_dead_end, detail_dead_end),
)
CHECKS = tuple(c.name for c in ALL)                       # the eight names, in this order
SEVERITY = {c.name: c.severity for c in ALL}
DEFAULT_CHECKS = tuple(c.name for c in ALL if c.default)  # every check but dead-end

@dataclass(frozen=True)
class Finding:
    check: CheckName               # one of CHECKS
    severity: str                  # SEVERITY[check]
    subject: str                   # a topic name; a node id for duplicate; a service or action name for no-server
    related: tuple[str, ...]       # near-name: the write-only topic names; no-server: the client node ids; sorted
    writers: tuple[str, ...]       # endpoint ids of the writers involved, sorted
    readers: tuple[str, ...]       # endpoint ids of the readers involved, sorted
    participants: tuple[str, ...]  # duplicate and unclaimed: participant ids, sorted; else empty
```

A finding's `check`, `severity` and `subject` name its check, that check's severity, and its topic, node, service or
action. `CheckName` in `messages.py` is the `typing.Literal` of the eight names. A new check is one `Check` record with its
`check_NAME` and `detail_NAME` (`-` written `_`); the page keeps its own list in `web/src/doctor.ts`. A check looks at
every topic and node, infrastructure included, and gives one finding per subject naming every endpoint involved
(R502 to R508). A finding has no id.

No server (R1151): one finding per service and per action whose `clients` holds a node and whose `servers` is empty,
`related` the client node ids. A name the infrastructure rule hides gets none: every node holds clients of other
nodes' parameter services, and a warning always stays, so the check itself leaves them out. A client that no node
claims gives none, as the snapshot lists only nodes. A one-shot tool that waits for a server, such as `ros2 service
call`, gives one while it waits.

Near-name rules (R507):

- One edit away: compare delete keys (the name, and each name with one character left out); two names are one edit
  apart when their key sets meet and the names differ. Cost grows with total name length, not with pairs. A swap of
  two neighbours (`/cmd_vle`, `/cmd_vel`) also meets, and counts as one edit apart.
- Same last part: the text after the last `/` is equal and the names differ, as `/cmd_vel` and `/robot1/cmd_vel`.
- `related` holds every write-only topic that meets the rule, sorted: one finding per read-only topic.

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

`diagnose` raises `ValueError("unknown check 'NAME'")` for a name outside `CHECKS`. Otherwise it:

1. Runs each check of `checks` once, in `CHECKS` order. No check at all is allowed: line 1 says `0 checks`.
2. With `pattern`, keeps a finding only when its subject or a related name matches by `query.name_matches` (ADR-030).
3. Drops a finding whose subject or a related name matches a pattern of `ignore` (ADR-073).
4. Unless `show_hidden`, leaves out an info finding whose subject is infrastructure (`query.is_infrastructure` with the
   check's `subject_kind`) and counts it in `hidden`. An error or a warning always stays.
5. Sorts what is left.

### Text and JSON (R510, R511)

`severity_counts(report)` gives the count per severity in `SEVERITIES` order, for line 1 and the message's `counts`.
`finding_detail(finding, index)` calls the check's `detail_NAME` with a `GraphIndex` ([SPEC-cli.md](SPEC-cli.md),
R701, R726). `W` and `R` are node lists (ids sorted, `?` for no node, ` (+N)` after three, `-` for none). `LABEL` is
`NAME[PID] on HOST` with its fallbacks, or the first 8 characters of an id missing from `participants`.

| Check | Detail |
|---|---|
| `reliability` | `best_effort W -> reliable R` |
| `durability` | `DW W -> DR R`, `DW` and `DR` the distinct durabilities by rank, joined by `/` |
| `types` | per type, sorted: `TYPE W -> R`, joined by `; ` |
| `duplicate` | `N processes: LABEL, LABEL`, in participant id order |
| `no-server` | `KIND with no server; clients: R`, `KIND` `service` or `action` |
| `unclaimed` | `N writers, M readers with no node, in LABEL, LABEL` |
| `near-name` | `no writer; written: NAME (RULE)` per related name, joined by `, `; `RULE` is `one edit apart` (wins) or `same last part` |
| `dead-end` | `W -> R`, as a topic row of `ls` |

`doctor_text(report, index)` follows the table rules of [SPEC-cli.md](SPEC-cli.md): line 1 with the source label,
the counts (singular for 1; `info` one form) and the whole snapshot's node and topic counts; one section per severity
with findings (`ERRORS N`, `WARNINGS N`, `INFO N`), rows indented two spaces; then, when `hidden` is not 0,
`hidden: N findings (--all shows them)`. Of `scenario_doctor.json` with `dead-end` (F510):

```text
fake  1 error  0 warnings  3 info  (7 nodes, 4 topics, 8 checks)
ERRORS 1
  types  /scan  sensor_msgs/msg/LaserScan /robot/lidar -> /robot/slam; sensor_msgs/msg/PointCloud2 - -> /robot/old_slam
INFO 3
  near-name  /joint_state   no writer; written: /joint_states (one edit apart)
  dead-end   /joint_state   - -> /robot/viz
  dead-end   /joint_states  /robot/state_publisher -> -
```

`doctor_json(report, index)` writes the doctor message, a new `type` (ADR-007), with `messages.message`. Keys, in
order: `type` (`"doctor"`), `schema` (1), `source`, `checks`, `counts` (`error`, `warning`, `info`), `hidden`,
`findings`. A finding holds the seven `Finding` fields in order, tuples as arrays, then `detail`.

### Command `roslurk doctor` (R512 to R516)

`roslurk doctor [PATTERN]` takes the source options of [SPEC-cli.md](SPEC-cli.md), `--json`, `--all` (show hidden
findings), and:

| Option | Meaning |
|---|---|
| `--check NAME` | Repeatable. Run a check that is off by default: `dead-end` |
| `--skip NAME` | Repeatable. Leave a check out; wins over `--check` |
| `--ignore PATTERN` | Repeatable. Drop findings whose subject or a related name matches |
| `--fail-on LEVEL` | `error` (default), `warning` or `info`: the lowest severity that gives exit 1 |

- The checks that run are `DEFAULT_CHECKS`, plus each `--check`, minus each `--skip`.
- Before observing, an unknown name in `--check` or `--skip` ends with `roslurk: unknown check 'NAME'; checks are
  reliability, durability, types, duplicate, no-server, unclaimed, near-name, dead-end` and exit 2; the name `silent` ends with
  `roslurk: the silent check runs only in the page of roslurk serve` and exit 2 (ADR-075); a `tf-` check name
  ends with `roslurk: the tf checks run only in the TF tab of roslurk serve` and exit 2 (R1255).
- A source option, `--json` or `--all` may come before or after the command name. Errors go to standard error.

Exit codes (ADR-072, amending ADR-028 here): 0 clean, 1 a listed finding at or above `--fail-on` (hidden and ignored
ones do not count), 2 could not run (source rule, unknown check, empty graph; 2 wins).

### Zenoh snapshots (R1120)

rmw_zenoh matches any publisher with any subscription (its design document; S1120 confirms; ADR-152, proposed). So
on a Zenoh snapshot the two QoS checks find nothing, but the check list, counts and JSON keep their names. `doctor
--from FILE` reads the transport from the file.

### TF checks (R1251 to R1255, ADR-163)

Four checks read the frame tree of `serve` (R1248 of [SPEC-snapshot.md](SPEC-snapshot.md)), not the snapshot, so they
run only while a page shows its TF tab. `tf.py` writes them as `Finding`s (`tf_findings(tree, now)`), each time it
writes a `tf` message, and the page lists them with the others (R1262 of [SPEC-web.md](SPEC-web.md)). They are not in
`ALL`; `CheckName` holds their names. `roslurk doctor` runs none (R1255).

A transform is *live* when it is static, or when one of its samples came in the last `TF_WINDOW` = 5 s. A writer
counts when its samples carry an endpoint id (R1243 of [SPEC-observer.md](SPEC-observer.md)); a sample with no writer
counts for no one. The subject of a transform is `PARENT → CHILD`, and of a frame its name, each prefixed with `TREE: `
when the tree is not `/`. A detail names nodes and frames sorted by name; the former rate of `tf-stale` is the count
of the transform's last gaps over their sum, one decimal under 10 Hz, a whole number above.

| Check | Severity | Finds | Subject | `writers`, `related` | Detail |
|---|---|---|---|---|---|
| `tf-two-writers` (R1251) | error | A live transform with two or more writers that sent it within `TF_WINDOW` (static writers always count) | the transform | its writers; none | `written by /ekf_filter_node and /diff_drive_controller` |
| `tf-two-parents` (R1252) | error | A frame that is the child of two or more live transforms with different parents | the child frame | the writers of those transforms; the parents | `child of odom and map` |
| `tf-roots` (R1253) | warning | A tree with more than one root: one finding per root except the first in `roots` order | the root frame | none; the first root | `no transform joins its 3 frames to map` |
| `tf-stale` (R1254) | warning | A dynamic transform with two samples or more and none for over `max(1 s, 5 × the median gap)` of its last 20 gaps | the transform | its writers; none | `no sample for 12.4 s, after 50 Hz` |

`subject_kind` of the four is `transform` (R1262 of [SPEC-web.md](SPEC-web.md)). Under sim time `tf-stale` still holds,
since it counts on roslurk's clock (`seen`); a paused simulation makes every dynamic transform stale.

### Import boundaries

| Module | May import from roslurk |
|---|---|
| `doctor.py` | `model`, `query`, `labels`; `messages` for `CheckName` only, under `TYPE_CHECKING` |
| `tf.py` | `doctor` (for `Finding`), `rates` (for `RateCounter`); `observer` for `TapSample` only, under `TYPE_CHECKING` |
| `text.py`, `messages.py` | add `doctor` |
| `server.py` | adds `doctor`, `messages`, and `query` for `index`; never `text` |

### Risks

A non-ROS DDS program gives one `unclaimed` info per topic (`--skip unclaimed`, `--ignore`). A typo two edits away,
or one that also changed the type, gives no `near-name`; `--check dead-end` lists both topics.

## Code Style

`doctor.py` is pure: no network, file, environment or stream. A finding's words are built once, in `finding_detail`;
the layout in `text.py`, the JSON in `messages.py`.

## Testing Strategy

- Fast tests build snapshots by hand (the fixtures hold no QoS mismatch, duplicate or unclaimed endpoint) and run
  `main(["doctor", "--from", path, ...])` on them written with `to_wire`. F515 also reads F128's empty snapshot.
- S501 asserts on its own topics on domain 71 and leaves no bench process. The owner runs and reports H501.
- The page's ids F518, S502, W501 to W508, B501, B502 to B504 and H502 are in [SPEC-web.md](SPEC-web.md).

## Boundaries

- **Always:** run every error and warning check on infrastructure names; print one JSON document with `--json`, even
  with no finding; check option names before observing.
- **Ask first:** a new check or severity; a change to the doctor message; a `doctor` line in the bare summary; reading
  a QoS policy the snapshot does not hold.
- **Never:** subscribe, publish, call a service or set a parameter (ADR-001, ADR-075); an ignore file (ADR-073); a
  change to `SCHEMA` or a snapshot field; a test node on domain 0 or 77.

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R501 | **Check list.** `doctor.py` defines `CHECKS`, `SEVERITY`, `DEFAULT_CHECKS` and `SEVERITIES` as Design says | F501 |
| R502 | **Reliability.** One error per topic with a `best_effort` writer and a `reliable` reader; `writers` the best_effort ones, `readers` the reliable ones | F502, S501 |
| R503 | **Durability.** One error per topic with a writer whose rank is below a reader's; each writer and reader of such a pair | F503, S501 |
| R504 | **Types.** One error per topic whose `types` holds two or more names, naming every writer and reader | F504, S501 |
| R505 | **Duplicate.** One warning per node whose `participants` holds two or more ids; subject the node id, `participants` its participants | F505 |
| R506 | **Unclaimed.** One info per topic with an endpoint whose `node` is null; those endpoints and their distinct participants | F506 |
| R507 | **Near name.** One info per read-only topic (the subject) that shares a type with a write-only topic one edit away or with the same last part; those in `related`, their writers in `writers`, the subject's readers in `readers` | F507 |
| R508 | **Dead end.** One info per write-only or read-only topic; runs only when named | F508 |
| R1151 | **No server.** One warning per service and per action with a client node and no server, `related` its client nodes; none for an infrastructure name; runs by default; detail as Design. The page lists it, marks each client's card and selects the first client on a click | F1151, W1151 |
| R509 | **Diagnose.** Steps 1 to 5 of Report; `ValueError` for an unknown check. Under 50 ms on the 300-node fixture with every check, since `serve` runs it per snapshot in its event loop | F509, C501 |
| R510 | **Text.** `finding_detail` and `doctor_text` print the details and layout of Design | F510 |
| R511 | **Message.** `doctor_json` writes the doctor message, keys in Design order, each finding with `detail` | F511 |
| R512 | **Command.** `roslurk doctor [PATTERN]` gets its snapshot by the source rule, runs `diagnose` with the checks, pattern, ignores and `--all` given, and prints `doctor_text`, or `doctor_json` with `--json` | F512, S501; H501 |
| R513 | **Exit.** 1 when a listed finding is at or above `--fail-on`, else 0 | F513, S501 |
| R514 | **Option errors.** An unknown check or `silent` in `--check` or `--skip` prints the line of Design and returns 2 before observing | F514 |
| R515 | **Empty graph.** No participant and no node: R123's line of [SPEC-cli.md](SPEC-cli.md) on standard error and exit 2; with `--json` the message with no finding first | F515 |
| R516 | **README.** Shows `roslurk doctor --fail-on error`, each check name, `--skip`, `--ignore`, and what exit 1 means for `doctor` | F516, F150 |
| R517 | **Field document.** This page names every field of `Finding` and `Report` in backticks, as F22 does for the snapshot | F517 |
| R1251 | **Two writers.** A live transform sent by two writers within 5 s gives one `tf-two-writers` error naming both; a writer silent for 5 s no longer counts | F1249 |
| R1252 | **Two parents.** A frame that is the child of two live transforms with different parents gives one `tf-two-parents` error | F1250 |
| R1253 | **Roots.** A tree with N roots gives N − 1 `tf-roots` warnings, none for the first root | F1251 |
| R1254 | **Stale.** A dynamic transform with no sample for over `max(1 s, 5 × median gap)` gives one `tf-stale` warning with its age and former rate; a static one never does | F1252 |
| R1255 | **Not in the command.** `roslurk doctor --check tf-stale` (or any `tf-` name in `--check` or `--skip`) prints the line of Design and returns 2 before observing | F1253 |
| R1120 | **Quiet QoS checks on Zenoh.** If `source.transport` is `"zenoh"`, `check_reliability` and `check_durability` return nothing; every other check runs as on DDS. Example: best_effort publisher and reliable subscriber on `/doctor_rel` give no error on `zenoh:71` | F1120, S1120 |

## Out of Scope

- Parked: deadline, liveliness, lease and ownership (ADR-074); a `doctor` line in the bare summary; a reader whose
  writer runs on another domain; a service or action with two servers; a type-hash clash (the snapshot holds no hash).
- Rejected: a silent-topic check in the CLI (ADR-075); an ignore file (ADR-073); "a node whose every read topic has no
  writer" (5 normal hits on z1). Not planned: Zenoh-only checks such as congestion control.

## Open Questions

- How many findings does each check give on b2? H501 on `77:lo` when b2 runs.
- Does a Fast DDS 3.x or Connext endpoint match the same way? Untested; S501 names what it ran on.
- Should `near-name` keep the "same last part" rule? Open for the owner; else strike it from R507 and one F507 case.
