# Spec: roslurk cli

`roslurk` is the command line tool. Every graph command reads one address (`--on`) or a saved snapshot (`--from`) and
prints text or one JSON document. Exit codes: 0 found, 1 found nothing, 2 could not run. The commands are the bare
summary, `ls`, `show`, `dump`, `serve`, `env`, `scan` ([SPEC-scan.md](SPEC-scan.md)), `doctor`
([SPEC-doctor.md](SPEC-doctor.md), own exit codes, ADR-072), and the trace commands `graph`, `path`, `diff`, `watch`
and `wait`. `query.py` filters one snapshot with pure functions, `text.py` writes terminal text, and `messages.py`
([SPEC-snapshot.md](SPEC-snapshot.md)) writes the JSON of `--json`. The user guide is [../README.md](../README.md).

Open: the owner checks H1, H102, H103, H701, H702 and H1127 (end of Requirements); the first CI and publish runs on
GitHub (R909); the README as PyPI and GitHub draw it (R907, R992, R1090); the upstream licence files of the message
packages (R906); the owner's look at the GIFs (R990, R993).

## Objective

The CLI comes first; the browser is a second reader of the same snapshot (ADR-002, ADR-003). User stories and what
answers each: U3 size and make-up (bare `roslurk`); U4 what exists (`ls`); U5 who publishes a type, what is under a
namespace (`ls /perception --type PointCloud2`); U6, U7 all about a node or topic, with QoS (`show`); U8, U10 what
feeds a node and what is downstream (`graph /node --up 2 --down 1`, `--up 0 --down all`); U9 how data gets from A to B
(`path`, every shortest path, ADR-082); U11 a diagram (`graph --mermaid`); U23, U26 joins and leaves, logged
(`watch`, `watch --json`; the time is when roslurk saw it); U24, U29 before and after, release to release (`dump`,
`diff`); U25 block until up (`wait`); U30, U34 the process, PID and host of a node (the process label; on rmw_zenoh
the PID only for roslurk's own user on its host, R1117 of SPEC-observer); U35 counts per namespace (the summary); U37
infrastructure hidden unless asked (`--all`); U38 one filter (`PATTERN --type GLOB`); U39 JSON (`--json`); U40 the
picture (`serve`, [SPEC-web.md](SPEC-web.md)); U41 the same networks in `ros2` (`env`); U42 no ROS sourced, any distro
and vendor (true for DDS; Zenoh measured on Jazzy only, rmw_zenoh 0.2.11 on the bench, 0.2.13 on the owner's stack,
ADR-143). The scan stories U1, U2, U43, U44 are in SPEC-scan; the doctor stories U12 to U17 and U28 in SPEC-doctor.

## Tech Stack

- Python `>=3.12,<3.14`; standard library `argparse`, `difflib`, `fnmatch`, `json`, `shlex`. No rclpy (ADR-006).
- `cyclonedds>=11.1,<11.2` and `eclipse-zenoh>=1.10,<2` through `sources.open_observer`
  ([SPEC-observer.md](SPEC-observer.md)); `aiohttp>=3.9`, loaded only inside `serve` (ADR-014).
- Entry point `roslurk = "roslurk.cli:entry"`; `python -m roslurk.cli` runs the same. Slow tests use the `bench`
  environment (ROS 2 Jazzy from robostack).

## Commands

```sh
pixi run test                       # fast tests, no network; `-k readme` runs F150
pixi run -e bench test-slow         # slow tests; ROS test nodes on domains 71 to 73
pixi run roslurk ls /demo --from tests/fixtures/snapshot_small.json
pixi run roslurk dump --on 77:lo > robot.json
pixi run roslurk diff robot.json --on 77:lo; echo $?   # 0 same, 1 differ
pixi run roslurk wait /talker --on 71 --timeout 30
pixi run -e release build           # page, sdist, wheel and their checks (R908)
```

## Project Structure

| File | What it holds |
|---|---|
| `src/roslurk/cli.py` | The parser, one `cmd_NAME(args) -> int` per command, the source, output and error rules, `observe`, `env_text`, `scan_command`, `main`, `entry`. `scan` follows SPEC-scan (R129, R130, R405); `doctor` SPEC-doctor (R510, R512 to R515; README R516) |
| `src/roslurk/query.py` | `Selection`, `Counts`, `Summary`, `GraphIndex`, `select`, `counts`, `hidden_counts`, `summarize`, `describe`, `index`, `there` |
| `src/roslurk/trace.py` | `Link`, `Reach`, `Step`, `Walk`, `Paths`, `PATHS_MAX`, `links`, `walk`, `shortest_paths` |
| `src/roslurk/text.py`, `labels.py` | Terminal text, no I/O; `labels.py` holds the label rules that `doctor.finding_detail` shares |
| `src/roslurk/messages.py` | SPEC-snapshot's; this spec owns `message`, `ascii_json`, `summary_json`, `selection_json`, `graph_json`, `paths_json`; `changes_json` is R714 there |
| `src/roslurk/follow.py` | `Batch`, `settle`, `batches`, `wait_for`: the loops of `watch` and `wait`; prints nothing |
| `src/roslurk/changes.py`, `feed.py` | SPEC-snapshot's `diff`, `listed`, `folded`, `Follower` (R711 to R715) |
| `tests/test_cli.py` | Most F1xx tests; also F12 (SPEC-observer) and F135, F143, F144 (SPEC-scan) |
| `tests/test_trace.py`, `test_watch.py`, `test_release.py`, `slow/test_trace.py` | F701 to F710, F726, F727, C7xx; F717 to F724; F901 to F910; S701 to S703 |

## Design

### Terms

| Term | Meaning |
|---|---|
| Source options | `--on ADDR`, `--from FILE`, `--seconds S` |
| Infrastructure | Names every ROS system has, hidden unless `--all` (rule below) |
| Selection | The nodes, topics, services and actions that pass a filter |
| Source label | `dds:DOMAIN` for DDS, otherwise the transport name, such as `fake` |
| Bench | `tests/slow/bench.py`: a Fast DDS `talker` and a Cyclone `listener` |

Snapshot, participant, observer, tranche and address: [capability-map.md](capability-map.md).

### Commands

| Command | Positional | Options |
|---|---|---|
| `roslurk` | none | source options, `--json`, `--all` |
| `roslurk ls` | `[PATTERN]` | source options, `--type GLOB`, `--json`, `--all` |
| `roslurk show` | `NAME` | source options, `--json`, `--all`, `--cmdline` |
| `roslurk dump` | none | `--on`, `--seconds` |
| `roslurk serve` | none | `--on`, `--source`, `--host`, `--port` (8767), `--scan-seconds` (10), `--rate-msgs` (5000 msg/s), `--rate-bytes` (4000000 B/s), `--msgs DIR` (repeatable), `--no-subscribe`, `--history N` (1000; 0 keeps none), `--record FILE` (with `--on`; a new file), `--from FILE` (a recording); hidden `--scan-file PATH`, `--scan-file-pause S`. SPEC-web: R316, R337, R807, R811, R812, R1030 to R1036 |
| `roslurk scan` | none | `--seconds` (10), `--passive`, `-v`, `--json`, `--stream` (R1026) |
| `roslurk env` | `ADDR` | none |
| `roslurk doctor` | `[PATTERN]` | source options, `--json`, `--all`, `--check`, `--skip`, `--ignore` (repeatable), `--fail-on LEVEL` |
| `roslurk graph` | `[PATTERN]` | source options, `--json`, `--all`, `--up N`, `--down N`, `--mermaid` |
| `roslurk path` | `FROM TO` | source options, `--json`, `--all` |
| `roslurk diff` | `OLD [NEW]` | `--on`, `--seconds`, `--json`, `--all`, `--processes`, `-v` |
| `roslurk watch` | `[PATTERN]` | `--on`, `--seconds`, `--json`, `--all`, `-v` |
| `roslurk wait` | `NAME...` | `--on`, `--seconds`, `--timeout S`, `--gone` |

There is no `--domain` or `--iface` (ADR-026). The address grammar is in SPEC-scan. With no `--on`, roslurk follows
`ROS_DOMAIN_ID`, `CYCLONEDDS_URI` and `RMW_IMPLEMENTATION` as `ros2` does. No state file, no daemon (ADR-027).
`build_parser` binds each `cmd_NAME` (`cmd_summary` for the bare command) with `set_defaults(run=...)`; `main` calls
`args.run(args)`.

`print_answer(args, document, text, found=..., empty=..., empty_code=1)` is the output rule of the bare command, `ls`,
`show` and `doctor`: with `--json` print the document; then `empty()` (`warn_if_empty`, or `warn_if_unnamed` for
`show`); if it warned, print no text and return `empty_code` (2 for `doctor`); else print the text when `found` and
return 0, or 1. Document and text are functions, so only the printed one is built.

### Source rule

`--seconds` defaults to 4.0.

1. `--on` with `--from`: exit 2, `give --on or --from, not both`.
2. `--from FILE`: `model.from_wire` of the file (`-` is standard input), no network. An `OSError` or `ValueError` gives
   `cannot read a snapshot from NAME: ERROR`. Only `type` `"snapshot"` is accepted (ADR-031).
3. Otherwise `parse_address` of `--on`; with none, `Address("dds", ROS_DOMAIN_ID or 0, ())`, or `"zenoh"` when
   `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp`. The command observes it for `--seconds` and takes the last snapshot.

`roslurk --on 77` is the summary. Source options, `--json` and `--all` may stand before or after the command name;
their subcommand copies use `default=argparse.SUPPRESS`, else the subcommand default overwrites the earlier value.
`--from` has `dest` `from_file`.

### Output streams and exit codes

Exit codes follow ADR-028: 0 found and printed; 1 ran and found nothing; 2 could not run (bad address or interface,
unreadable file, wrong schema, bad arguments, unexpected error). `doctor`: 0 clean, 1 a finding at or above
`--fail-on`. `diff`: 0 no listed change, 1 a listed change. `wait`: 1 when the timeout passes (ADR-085, ADR-086).
Ctrl-C ends the process by SIGINT (a shell reads 130); `serve` exits 0 (ADR-078).

Results go to standard output; errors, hints and progress to standard error, each line starting `roslurk: `, except
the `export CYCLONEDDS_URI=` line of `dump`. With `--json`, standard output is one JSON document and a newline, also
when nothing was found; `watch --json` prints one per line. All text is ASCII (ADR-029, ADR-107).

### Errors

- A `CliError` under `main` prints one `roslurk: MESSAGE` line, exit 2. `resolve_address` turns the `ValueError` of
  `parse_address` into one.
- Any other exception (R601): its traceback, then `roslurk: unexpected error: NAME: MESSAGE`, exit 2.
- `KeyboardInterrupt` (R602): nothing printed, `main` returns 130; `cli.entry` restores the default SIGINT handler and
  sends SIGINT to itself, so a calling shell loop stops too. `serve` stops inside aiohttp's `run_app` and exits 0.
- A `ROS_DOMAIN_ID` that is not a whole number from 0 to 232 (`address.MAX_DOMAIN`): `ROS_DOMAIN_ID is 'VALUE'; it
  must be a number from 0 to 232`, checked after parsing. `default_domain(environ)` is `int(ROS_DOMAIN_ID or 0)`.
- `no interface NAMES on this host; it has KNOWN`; `no address A on this host; it has B, C` (sorted as text);
  `unknown source 'X'; use 'dds' or 'fake:PATH'`. A bad argument ends in `argparse`'s usage line, exit 2.
- Closed pipe (R977): `main` flushes; on `BrokenPipeError` it points standard output at `/dev/null` and returns the
  command's code if it had returned, else `args.answer` (set before writing by `diff`, `doctor`, `scan` and every
  `print_answer` command), else 0.

### Observe and config (R104, R105)

- `cli.observe(address, seconds, environ, cmdline=False)` runs the observer of `cli.open_observer` (which wraps
  `sources.open_observer` and keeps each observer by address, for `answered`) for `seconds` with `feed.watch_for`
  (R606), and returns `assemble` of the last raw graph with `seq=1`, or the empty graph with `seq=0`, stamped with the
  `local` section of `host.processes_of(observer)` read after the stop (R928).
- `dds_config(interfaces, environ)` checks each name against `host.interface_names()` and each IPv4 entry against
  `host.read_addresses()` (R435), and returns `interface_config` of them, or `pick_config(environ)` with none. With
  `CYCLONEDDS_URI` set, `pick_config` returns `None` and Cyclone reads the variable. Named interfaces win over it.
- `dump` prints `to_wire(observe(...))` as one line. For a DDS address with interfaces it first prints
  `export_line(config)` on standard error: `export CYCLONEDDS_URI=` and `shlex.quote` of `shell_config(config)`.

### serve

The server is SPEC-web (R21). The command line side:

- `cli.py` imports `roslurk.server` and `roslurk.scan` only inside `serve`. No module `cli.py` imports at its top
  loads `cyclonedds`: only `sources.py` imports `roslurk.dds_observer`, inside the opening call (R607).
- `serve` alone subscribes: to the topics an open page names, best effort, no node, inside the rate budget (ADR-052,
  ADR-055). `--msgs DIR` is searched before `AMENT_PREFIX_PATH` (ADR-054); a `DIR` with no `<pkg>/msg/` stands for its
  `share/` and each `<pkg>/share/`, so a colcon `install/` works (R337); then the built-in database (R335, ADR-065).
- `--host` and `--port` go to `make_app`, which allows only that port and loopback or the `--host` value (R951); a
  non-loopback `--host` prints a warning (R953). No login (ADR-106). A DDS address with interfaces prints
  `export_line` on standard output.
- `--from FILE` refuses `--on`, `--source`, `--record` and `--history`: `--from shows a recording; give no --on,
  --source, --record or --history with it`, exit 2.
- `scan_command(seconds, pid)` is `[sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds",
  S, "--drop-pid", PID]` (R415, R1032).
- `start.shell` is the full form of `resolve_address(None, environ)`; `start.interfaces` lists
  `host.interface_names()` physical first, then `lo`, then by name; `start.scan`, `start.scan_seconds`, `start.version`. With no `--on`
  the page opens the systems list, the shell's address one row (ADR-060, ADR-066, ADR-130; R431, R1044). An opener or
  `env` call on a missing interface raises `ValueError` with the `dds_config` text (R410, R411).

| Mode (R424) | Start hub | `start.address` | Opener | Scanner | Ready-line label |
|---|---|---|---|---|---|
| no `--on` | none | null | `open_observer` | child scan | `systems list` |
| `--on X` | X's observer | X in full | `open_observer` | child scan | X in full |
| `--source fake:PATH` | `FakeObserver(PATH)` | `fake` | `FakeObserver(PATH)`, a demo word's own | `--scan-file` or none | `fake source` |

The ready line is `roslurk: LABEL, http://HOST:PORT` (ADR-059, ADR-063). Start-up (R973): `server.listen(host, port)`
binds one socket per `getaddrinfo(host, port, AI_PASSIVE)` address (`SO_REUSEADDR`, `IPV6_V6ONLY`) before the ready
line, so `--port 0` prints the kernel's port; `server.ListenFailed` becomes a `CliError` in `serve_until_stopped`:
`port 8767 on 127.0.0.1 is in use; stop the program that holds it, or pass another --port`; `--host 192.0.2.1 is no
address of this machine`; `--host NAME names no address: STRERROR`; `cannot listen on HOST port PORT: STRERROR`;
`cannot read the scenario PATH: ERROR`.

### Selection and infrastructure (R108 to R111)

`select(snapshot, pattern=None, type_glob=None, show_hidden=False) -> Selection` (`nodes`, `topics`, `services`,
`actions` in snapshot order). Infrastructure (ADR-022, as `web/src/view.ts`): any name with a part that starts with
`_`; the topics `/rosout`, `/parameter_events`, `/clock`, `/tf`, `/tf_static`; a service whose last part is
`describe_parameters`, `get_parameter_types`, `get_parameters`, `list_parameters`, `set_parameters`,
`set_parameters_atomically` or `get_type_description`.

Name rule (ADR-030, `fnmatch.fnmatchcase`): a `P` starting with `/` matches `N` when `fnmatchcase(N, P)` or
`fnmatchcase(N, P.rstrip("/") + "/*")` (`/perception` matches `/perception/detector`, not `/perception2/x`; `/chat`
not `/chatter`); any other `P` when `fnmatchcase(N, "*" + P + "*")`. Type rule: a type matches `"*" + type_glob + "*"`;
a type filter keeps no node. `hidden_counts` is the `Counts` with `show_hidden` minus those without.

### JSON messages

`messages.message(kind, **fields)` writes `{"type": kind, "schema": 1, ...fields}`, compact, as `to_wire` does.
`selection_json(selection, source)`: `type` `selection`, `schema`, `source`, `nodes`, `topics`, `services`, `actions`,
entries as in the snapshot; not a snapshot, since endpoints point at nodes left out (ADR-031). `summary_json`: `type`
`summary`, `schema`, then the `Summary` fields in order (`visible`, `hidden` four numbers; `vendors`, `groups` lists of
pairs).

### Text

- A table pads each column to its longest cell with two spaces between; numbers align right; no line ends with a
  space; no final newline. A count takes the singular for 1 (`1 topic`, `0 topics`).
- Process label: `NAME[PID] on HOST`; `pid PID on HOST`; `NAME on HOST`; with no name and no PID the first 8
  characters of the participant id; no host, no ` on HOST`.
- Node list: distinct node ids sorted, joined by `, `, ` (+N)` after the third; `?` for an endpoint with no node,
  sorting last; `-` for an empty side.
- Escaping (R965, R979, ADR-116): `printable(text, keep_newline=True)` writes each character outside 0x20 to 0x7E as
  `\xNN` (controls, 0x7F), `\uXXXX`, or `\UXXXXXXXX` above U+FFFF, lower-case hex; a newline stays unless
  `keep_newline` is false. `table` escapes cells, and every text function joins lines through `lines_text`, with
  `keep_newline=False`; so a name never starts a line. `cli.say` writes everything through `printable`; `cli.warn`
  writes one escaped `roslurk: ` line. Only an unexpected error's traceback keeps its newlines. The thread log handler
  that `main` sets with `logging.basicConfig` escapes too, unless the program set up logging first.
- `ascii_json(text)` escapes each character past `~` as `json.dumps(ensure_ascii=True)` would (R966); every printed
  JSON goes through it. `serve`'s page messages and `--record` lines keep `ensure_ascii=False`.

### ls, summary and show (R112 to R123)

`list_text(selection, index)`: sections `NODES 5`, `TOPICS 3`, `SERVICES 2`, `ACTIONS 1` in that order, kinds with no
entry left out, rows indented two forming one table. Node row: id, its participants' process labels, their distinct
vendors. Topic row: name, types, `PUBLISHERS -> SUBSCRIBERS` node lists; service and action rows: `CLIENTS -> SERVERS`.
`hidden_line` gives `hidden: 1 topic, 14 services (--all shows them)` for the non-zero kinds, or nothing.

`Summary`: `source`, `visible`, `hidden`, `processes`, `hosts` (sorted), `vendors` (vendor, participant count),
`groups` (first-level namespace, visible counts; a name with two or more `/` is in `/FIRST`, else in `/`; all-zero
groups left out). `summary_text`:

```text
dds:0  3 nodes  14 topics  1 service  0 actions
3 processes on 1 host (robot)  Cyclone DDS 3
hidden: 7 topics, 14 services (--all shows them)

NAMESPACE  NODES  TOPICS  SERVICES  ACTIONS
/              3      11         1        0
```

Line 2 names at most three hosts, then `, ...`, or reads `N processes, host unknown`. With at most `LIST_NODES = 12`
visible nodes and no `--json`, the bare command adds a blank line and `list_text` (ADR-032).

`detail_text(selection, name, index)`: blocks node, topic, service, action with a blank line between; empty sections
left out; rows in snapshot order, one table per section.

- `node NAME`; `  process  LABEL  VENDOR` per participant, then its program rows indented 4 while a `local` section
  exists; sections `publishes` (topic, type, reliability, durability, `-> ` subscribers), `subscribes` (`<- `
  publishers), `serves`, `calls`, `action server`, `action client` (name, types), headers indented 2, rows 4.
- `topic NAME`, `  type  TYPES`, `publishers`, `subscribers` (node id or `?`, reliability, durability, process label).
- `service NAME` or `action NAME`, `  type  TYPES`, `  servers  NODE LIST`, `  clients  NODE LIST`.

`show` adds a leading `/`. `describe` adds a node's topics, services and actions, hiding infrastructure but an exact
match. Close names: `difflib.get_close_matches(name, candidates, n=5)` over every node id and name. With `--json` the
empty selection prints before the `nothing is named` line.

Program rows (R929, `programs.program_rows(participant, local)`): a kept program gives `executable  EXE` (unless null)
and `command  WORDS` (`shlex.join(argv)`, when not empty and not `[exe]`); otherwise one row `executable  not read:
REASON`, REASON being `no host name`, `not on HOST` (`local.host`), `no PID`, or `/proc/PID is gone, closed, or runs
another program`. `show --cmdline` (R930, ADR-104) makes `observe` keep every command-line word, cut to 512
characters; `--from` reads a file's `local` section as it is, never `/proc`; `watch` and `wait` read none (R921, R923
of SPEC-snapshot; R924 to R927 of SPEC-observer; ADR-103 to ADR-105).

Empty graph (R123): `warn_if_empty` fires on no participant and no node, after the empty document with `--json`;
`show` says `nothing is named` instead; on `zenoh:` see R1128.

### env (R135)

`env_text(address, environ)` is the output of `env` and of the page's `GET /api/env` (R426). DDS: `export
ROS_DOMAIN_ID=N`; with interfaces also `export CYCLONEDDS_URI=VALUE` and on standard error `roslurk: CYCLONEDDS_URI
applies to shells that use rmw_cyclonedds_cpp`. `VALUE` is `shell_config` of the `dds_config` config, without
`<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay>`, which Cyclone DDS 0.10.5 (Humble to Kilted) refuses as
`unknown element` (R1004, ADR-114); `pick_config` puts it back. With `lo` the config also holds
`<SPDPInterval>1 s</SPDPInterval>` (ADR-041). Interfaces are checked before anything prints. `env` never prints `unset`
and prints nothing for Fast DDS or `RMW_IMPLEMENTATION` on DDS (ADR-033). A demo word raises `WORD is a mock robot
built into roslurk; no shell joins it`. Not covered: a system started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`.

### Trace (R701 to R710, R717 to R727)

None of these commands subscribes or opens a tap (ADR-001). The change record is R711 to R716 of SPEC-snapshot. A
link joins two nodes by one topic (publisher to subscriber) or action (client to server), and with `--services` by
one service (client to server, R1150); a hop is one link; a seed is
a node a `graph` pattern matches. Each node writes and reads `/parameter_events`, so N nodes give N x N infrastructure
links; they hide by default. A search for every simple path on the 300-node fixture found none in 5 s, so `path` gives
shortest paths. A hard-killed node leaves late, 20.1 s on Fast DDS and 10.0 s on Cyclone (C1 of SPEC-observer); a Fast
DDS name may arrive after its endpoints, so a change may show `?`.

`query.index(snapshot) -> GraphIndex` holds the `snapshot`, `participants` and `nodes` by id, `topics` by name,
`endpoints` by id, and `published` and `subscribed` (node id to sorted topic names; every node has an entry, an
endpoint with no node none); `label(participant_id)` gives the process label or 8 characters. `list_text`,
`detail_text`, `describe`, `finding_detail`, `doctor_text` and `doctor_json` take it (R726).

`trace.py` imports `model` and `query` only. `Link`: `kind` (`"topic"`, `"action"`, `"service"`), `name`, `types`, `source`,
`target`. `Reach`: `id`, `up`, `down` (hops from the nearest seed; None if not reached that way). `Step`: `link`, `up`,
`down` (its hop; 0 inside the seeds). `Walk`: `seeds`, `up`, `down` (asked; None for all), `nodes`, `steps`.

- `links(index, show_hidden=False, services=False)` (ADR-081): one per publisher and subscriber node of a topic and
  per client and server node of an action; with `services` also per client and server node of a service (R1150);
  none for a nodeless endpoint or a node to itself; without `show_hidden` none with an infrastructure topic, action,
  service or node, so the parameter services give none; once each, sorted by source, target, kind, name.
- `walk(all_links, seeds, up, down)`: breadth first, each node once per direction. A link between two seeds is inside.
  A link is in down hop `d + 1` when its source is `d` hops down and `d < down`, in up hop `u + 1` when its target is
  `u` hops up and `u < up`; it may be in both. A link back to a walked node is kept, so a cycle shows.

#### `graph` (R704 to R707)

`PATTERN` seeds by the name rule over node ids; none seeds every node (all links `INSIDE`). `--up`, `--down`: 0 or
more, or `all`; default 1. `--json` with `--mermaid`: `roslurk: give --json or --mermaid, not both`, exit 2 before
observing. No seed: `roslurk: no node matches PATTERN.` with close node ids, or `roslurk: no node to show (--all shows
hidden ones).`, or with no node at all `roslurk: no node to show.`; exit 1, after an empty message with `--json`.

`graph_text(walk, label, pattern)`: `LABEL  N nodes  N links  (SEEDS, up U, down D)` (`SEEDS` the one id or
`PATTERN: N nodes`; `(every node)` with no pattern); sections `UP n` .. `UP 1`, `INSIDE`, `DOWN 1` .. `DOWN n` titled
with a count; rows source, `->`, target, name (`action NAME`, `service NAME`), types; a link in both directions prints
in both; at most
20 rows, then `  ... N more (--json lists all)`.

```text
$ roslurk graph /perception --from tests/fixtures/snapshot_small.json
fake  3 nodes  2 links  (/perception: 2 nodes, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
INSIDE  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
```

`graph_json`: `type` `graph`, `schema`, `source`, `pattern`, `up`, `down` (null for `all`), `seeds`, `nodes`
(`id`, `up`, `down`), `links` (the `Link` fields, then the step's `up`, `down`). `mermaid_text`: `flowchart LR`;
`  nI["ID"]` per node in id order; one line per node pair and kind (action first), `  nA -->|"LABEL"| nB` for topics,
`-.->` for actions, `--o` for services, names sorted and joined by `<br/>`, `<br/>+N more` after five; `#` as `#35;`, `"` as `#quot;`
(R980). No namespace boxes. Over 100 links: `roslurk: N links; narrow the pattern or the hops for a readable diagram`.

#### `path` (R708 to R710)

`Paths`: `source`, `target`, `hops` (None if none), `count`, `paths` (sorted, at most `PATHS_MAX` = 1000), `links`
(between neighbours of listed paths). `shortest_paths` (ADR-082): one breadth-first search; `count` adds up paths per
node; paths list next nodes in id order; parallel links are one hop; `A A` is 0 hops, one path. `FROM`, `TO` are node
ids (`/` optional). A bad name: `roslurk: no node is named NAME.` with close ids, one line per name, also on an empty
graph. No path: `roslurk: no path from FROM to TO.`, plus ` There is one from TO to FROM.` if so. Both exit 1, after
the message with `--json`.

```text
$ roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json
fake  /camera/driver -> /perception/tracker  2 hops  1 path
PATH 1
  /camera/driver        /camera/image_raw  sensor_msgs/msg/Image
  /perception/detector  /detections        vision_msgs/msg/Detection2DArray
  /perception/tracker
```

A row lists the link names to the next node and their distinct sorted types, each ` (+N)` after three, `action `
before an action and `service ` before a service. `graph` and `path` take `--services`, which passes `services=True`
to `links`; no other command follows a service. After 20 paths: `... N more paths (--json lists up to 1000)`. `paths_json`: `type` `paths`,
`schema`, `source`, `from`, `to`, `hops`, `count`, `paths`, `links`.

#### Change text, `diff`, `watch`, `wait` (R717 to R724)

`change_lines(changes, old, new, verbose=False)` writes the listed changes (R713 of SPEC-snapshot) as one table, leaving out `changes.folded` unless `verbose`:

- `+ node`/`- node`, id, the process labels from the snapshot that holds the node, then `(N pub, N sub, N server, N
  client)` of its folded links, zeros left out. `~ node`, id, `restarted: OLD -> NEW`, `second process: NEW`,
  `process added: NEW` or `process gone: OLD` (ADR-083).
- `+ pub`, `- sub` and so on: topic, node or `?`, the distinct `RELIABILITY DURABILITY` pairs. `~ pub`/`~ sub`:
  `OLD -> NEW` per differing type, reliability, durability (values joined by `/`), else `N endpoints -> M endpoints`.
- `+ server`, `- client` and so on: name, node, `action` for an action. `~ topic`: `types: OLD -> NEW`; with `verbose`
  `+ topic` and so on with types. An unknown participant id prints 8 characters.

`diff OLD [NEW]`: snapshot files (`-` is standard input), or the live graph of `--on` with no `NEW`. `--processes`
compares processes (ADR-084). It lists `changes.listed(changes.diff(old, new, processes), show_hidden)` under
`OLDLABEL -> NEWLABEL  N added  N removed  N changed` (folded changes counted), then `hidden: N changes (--all shows
them)`. `--json` prints `changes_json`, `time` null for a file `NEW`. Exit 2: `cannot read a snapshot from NAME:
ERROR`; `only one of OLD and NEW may be '-'`; `diff takes its snapshots as OLD and NEW; --from does not apply`; `give
NEW or --on, not both`. An empty live `NEW` prints the R123 line and goes on.

`watch [PATTERN]` (ADR-085) follows the observer in a `feed.Follower` (`cli.FOLLOW_THROTTLE`, 0.25 s) and prints
`changes.listed(changes.diff(before, new), show_hidden, pattern)`. It prints nothing for `--seconds`, then
`base_line`: `LABEL  N nodes  N topics  watching since HH:MM:SS` (visible counts; the R123 line too if empty), then
each snapshot's change lines after `HH:MM:SS` (local, `clock_text`), flushing after each. A batch of folded changes
prints no text. `--json`: line 1 `to_wire(base)`, then one `changes_json` per batch with `time` and `hidden`.

`wait NAME...`: a name is there when a node has that id, a topic has a publisher, or a service or action has a server,
infrastructure included (`query.there`); `/` optional, duplicates once. Exit 0 with `there after S s` once one snapshot
holds all; `--gone` watches `--seconds` first, then exits 0 with `gone after S s` once none is held. `--timeout S`
counts from the observer's start (none: wait until Ctrl-C); then `roslurk: still missing after S s: NAMES` (or
`still there`), exit 1. `--gone` with `--timeout` below `--seconds`: `--timeout T is shorter than --seconds S; a name
cannot be known gone sooner`, exit 2. `--json`, `--all` are ignored.

`watch` and `wait` refuse `--from` (parsed, hidden): `roslurk: watch reads a live system; --from does not apply`
(`wait` likewise), exit 2. Ctrl-C stops the observer and ends by SIGINT.

### Release, demo and Zenoh

- Packaging: `hatch_build.py`'s `PageHook` (`[tool.hatch.build.hooks.custom]`) adds the built page through
  `page_files(root, target, version)` to `build_data["force_include"]`: `roslurk/web` in a standard wheel (R902 of
  SPEC-web), `web/dist` in an sdist, nothing for an editable build. A standard build with no `web/dist/index.html`
  raises `PageMissing` naming `pixi run web-build`, so a git checkout does not `pip install`. `ReadmeHook` sets the
  description with images as `https://raw.githubusercontent.com/mn297/roslurk/main/PATH`. The sdist allow-list is
  `only-include = ["src"]` and `README.md`; hatchling adds `pyproject.toml`, `hatch_build.py`, `.gitignore` and the
  licence files.
- Licences: `license = "Apache-2.0 AND BSD-2-Clause AND BSD-3-Clause AND EPL-2.0 AND ISC AND MIT AND OFL-1.1"`, `license-files =
  ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"]`, `hatchling>=1.27`. `NOTICE` holds "Copyright 2026 The roslurk
  authors" and the three runtime dependencies pip installs (`cyclonedds`, `eclipse-zenoh`, `aiohttp`).
  `pixi run notices` writes the notices: non-`dev` npm entries of `web/package-lock.json`, the fonts of
  `FONTS`, the message-database packages (R1006 of SPEC-web; `4.9.2 (Humble); 5.3.8 (Jazzy)`; a plain `BSD` counts as `BSD-3-Clause`;
  always `https://index.ros.org/p/PKG/`; the three Unitree packages instead give `668d1ec`, Unitree's copyright line
  and the repository URL at the commit, R1271), the ported xxHash of `xxh3.py` (ADR-165; its copyright and BSD-2-Clause
  text read from the module's header), each distinct licence text once, `CHOSEN` for a dual licence (`elkjs`:
  EPL-2.0) and its source paragraph. An unknown text or unchosen dual licence stops it.
- The release audit's server and page rules are R974 to R976, R982 and R983 of SPEC-web.
- Demos (ADR-138, ADR-139; page side R1077, R1078, R1079 of SPEC-web, keys R1070 of SPEC-snapshot and R1071 of
  SPEC-observer): the words `demo` (turtlesim) and `demo-amr` (the `amr` mock robot) of `DEMOS` in `address.py`, each
  `Address(word, -1, ())`, open a `FakeObserver` on `roslurk/demo/turtlesim.json` or `amr.json` (`DEMO_SCENARIOS`),
  host `demo-host`, PIDs from 1001. `python -m tools.demo_scenario` writes them from the tables of
  `tools/demo_systems.py`. Turtlesim is Jazzy turtlesim 1.8.4 with `turtle_teleop_key`: pose and colour at 62.5 Hz,
  `cmd_vel` at 1 Hz, 218 poses of one lap at 2.0 m/s and 1.8 rad/s, no finding. The AMR runs a 90 s loop: the lidar
  driver `sick_scan_xd` in PID 1001 ends at 40 s and returns in a new PID at 60 s; doctor finds `reliability` on
  `/scan` and `near-name` on `/hmi/battery_state`.
- Zenoh (ADR-145, ADR-153, ADR-154; the address form is R1100 of SPEC-scan): the default `zenoh:` address reads the
  router at `127.0.0.1:7447`; roslurk reads no `ZENOH_CONFIG_OVERRIDE` or `ZENOH_SESSION_CONFIG_URI`. `observe` and
  `live_follower` open it through `sources.open_observer` (R1109); `watch`, `wait` and `serve` keep retrying (R1110).
  `serve` writes it as `shell` (R1121). `env` with a router part adds `export
  ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/HOST:PORT"]'` and `roslurk: ZENOH_CONFIG_OVERRIDE was checked on
  rmw_zenoh_cpp 0.2.11; older releases may ignore it`. A missing router is exit 1, not 2.

### Import boundaries

`query.py`: `model`, `labels`. `labels.py`: `model`. `trace.py`: `model`, `query`. `follow.py`: `model`, `query`,
`changes`, `feed`. `text.py`: `model`, `query`, `address`, `labels`, `doctor`, `trace`, `changes`, `programs`, and
`scan` under `TYPE_CHECKING`; never `messages`. `cli.py`: anything but `dds_observer`; `server` only inside `serve`.

## Code Style

`query.py`, `labels.py`, `trace.py` and `text.py` are pure. Only `cli.py` touches the network, files, environment and
streams. Every user-facing failure is a one-line `CliError`. Scripts should use `--json`, which carries a schema
number; the text layout may change.

## Testing Strategy

- Fast tests need no network: `no_network` makes `cli.observe` fail the test. Most read the fixtures with `--from`;
  F113 and F115 build snapshots by hand. `no_ros_shell` (`tests/conftest.py`) unsets the seven `tests.helpers.ROS_SHELL`
  variables for tests without the `slow` or `distro` mark (R972); a ROS shell once failed F135, F324 and F1005.
- `test_cNNN` budgets scale by `budget_scale` (R988). `watch` and `wait` tests use `ScriptedObserver`
  (`tests/helpers.py`), which interrupts the main thread with `signal.pthread_kill` (`_thread.interrupt_main` lands
  too late), and lower `FOLLOW_THROTTLE` to 0.01 s; no fast test sleeps over 0.5 s.
- Live tests use domains 71 to 73, never 0, and leave no bench process. S103 runs on 72 with
  `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`; the slow suite also holds SPEC-observer's S5 and S9. Owner checks use the
  owner's b2 (`77:lo`, or the domain H101 prints) or z1 (domain 0); only the owner marks one passed. W14 does not run
  here.
- `snapshot_small.json`: 5 nodes, 4 topics (one `/rosout`), no service or action, 5 participants on `fake-host`.
  `snapshot_300.json`: 300 nodes, 1000 topics `/topic_N`, 204 `sensor_msgs/msg/PointCloud2`, 6 namespaces, 60 nodes
  under `/perception`, no infrastructure, 1749 links, 2749 endpoints. F712 of SPEC-snapshot supplies the rewired pair.

## Boundaries

- **Always:** the stream and exit-code rules; ASCII; check an address before printing; one index per command; flush
  each `watch` batch; stop the observer on every exit of `watch` and `wait`.
- **Ask first:** a new command, option or default (`--seconds` 4, `LIST_NODES` 12); a text layout or message change;
  `unset` or DDS `RMW_IMPLEMENTATION` in `env`; a flap hold-back.
- **Never:** publish, subscribe outside `serve`, call a service outside a page's Call press (ADR-001, ADR-155); state
  files or daemons
  (ADR-027); change `SCHEMA`; a test node on domain 0; a real host name, user or PID in a fixture.

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R14 | `dump` prints the last snapshot of `--on` after `--seconds` as one JSON text | F13, S5 |
| R45 | The README gives install, serve, fake-source and test commands | H1 |
| R104 | `--on` picks the address; `--domain` and `--iface` are refused; no `--on` gives `ROS_DOMAIN_ID` or 0 (or R1125) | F107, S5 |
| R105 | `dds_config` returns `interface_config` or `pick_config`; an unknown name raises `CliError` naming unknown and known | F106 |
| R106 | A `CliError` or `parse_address` error prints one `roslurk: ` line, exit 2 | F107 |
| R107 | With interfaces, `dump` prints the export line on standard error | F108 |
| R108 | `select` hides infrastructure unless `show_hidden` | F110, F113 |
| R109 | `pattern` keeps names matching the name rule | F111 |
| R110 | `type_glob` keeps topics, services and actions with a matching type, no node | F112 |
| R111 | Every filter applies; snapshot order stays | F111, F112 |
| R112 | `list_text` follows the `ls` layout | F114, F115 |
| R113 | `hidden_line` names the non-zero kinds, or is empty | F114 |
| R114 | `ls` prints `list_text`, then the hidden line unless `--all` | F114, F118, F119, C101 (under 1.0 s, 300 nodes); H102 |
| R115 | `ls --json` prints only the selection message | F116 |
| R116 | An empty selection exits 1 with nothing on standard output but the `--json` document; a failed source exits 2 | F117 |
| R117 | `summarize` returns the `Summary` of Design | F120, F121 |
| R118 | `describe` returns entries named `name`, plus a node's topics, services and actions | F125 |
| R119 | `summary_text` follows the summary layout | F122; H102 |
| R120 | `detail_text` follows the `show` layout | F126; H102 |
| R121 | Bare `roslurk` prints the summary (message with `--json`), then `list_text` for at most 12 visible nodes | F122, F123, F124; H102 |
| R122 | `show NAME` prints the detail or selection; no match prints `roslurk: nothing is named NAME.` and up to 5 ` Close names: A, B`, exit 1 | F126, F127; H102 |
| R123 | An empty graph prints `roslurk: nothing seen on LABEL in S s. Run 'roslurk scan' to find active systems.` (`S` in format `g`), or `roslurk: the snapshot is empty.` with `--from`, exit 1 | F128, F129 |
| R135 | `env ADDR` prints the `ROS_DOMAIN_ID` line, and with interfaces the `CYCLONEDDS_URI` line and hint | F142, S103; H103 |
| R136 | The README shows every command of `cli.build_parser()`, `--on 77`, `77:lo`, `dds:77:lo` and rows for exit codes 0, 1, 2 | F150 |
| R424 | `serve` passes `make_app` the pieces of the mode table | F418 |
| R425 | `serve` takes `--scan-seconds` and `--scan-file`, defaults `--port` to 8767, prints the ready line | F418, F21 |
| R426 | `env_text` equals what `env` prints | F419 |
| R601 | An unexpected exception prints its traceback and `roslurk: unexpected error: NAME: MESSAGE`, exit 2 | F601 |
| R602 | Ctrl-C prints no traceback; `main` returns 130 and `entry` ends by SIGINT; `serve` exits 0 | F602, S601 |
| R607 | `--from` commands run without `cyclonedds` | F606 |
| R928 | `observe` stamps the `local` section, read after the observer stopped | F928 |
| R929 | `detail_text` prints program rows while a `local` section exists, none without | F929, F126 |
| R930 | Only `show --cmdline` keeps every command-line word | F930 |
| R1004 | The `CYCLONEDDS_URI` line of `env` and `dump` drops `InitialLocatorPruneDelay`; `pick_config` restores it | F1002, F142, S1007 |
| R701 | `index` holds every participant, node, topic and endpoint and per node its written and read topics | F701, C704 (under 20 ms) |
| R702 | `links` returns the links of Design, sorted, without infrastructure unless `show_hidden` | F702, C701 |
| R703 | `walk` returns seeds, nodes within the asked hops and each link with its hops | F703, C701 (under 100 ms) |
| R704 | `graph` walks from the matching seeds, exit 0; no seed or empty graph: the line of Design, exit 1 | F704, S701; H701 |
| R705 | `graph_text` prints the header, sections and rows, at most 20 per section | F705 |
| R706 | `graph --json` prints the graph message, keys in order, also with no match | F706 |
| R707 | `graph --mermaid` prints the flowchart; with `--json` exit 2 before observing | F707 |
| R708 | `shortest_paths` returns every fewest-hop path, sorted, at most `PATHS_MAX`, with the full count | F708, C702 (under 100 ms) |
| R709 | `path` prints the shortest paths, exit 0; a non-node name or no path: the line of Design, exit 1 | F709, S701; H701 |
| R710 | `paths_text` prints at most 20 paths, then a count; `paths_json` writes the paths message | F710 |
| R1150 | **Service links.** With `services`, `links` adds one link of kind `service` per client and server node of a service, by the rules of the other links; `graph --services` and `path --services` walk them, name them `service NAME` and draw them `--o` in Mermaid; without the option no output changes | F1150 |
| R717 | `change_lines` prints one line per unfolded listed change, all with `verbose` | F717 |
| R718 | `diff OLD [NEW]` prints header, change lines and hidden line, or one `changes` message | F718; H702 |
| R719 | `diff` exits 0 with no listed change, 1 with one, 2 on the errors of Design | F719 |
| R720 | `watch` is silent for `--seconds`, then prints the base line and each batch with its time, flushing | F720, S702; H702 |
| R721 | `watch --json` prints the base snapshot, then one `changes` message per batch | F721, S702 |
| R722 | `watch --from` exits 2 before observing; every exit stops the observer | F722, S702 |
| R723 | `wait` exits 0 once one snapshot holds every name; `--gone` once, after `--seconds`, none is held | F723, S703 |
| R724 | A passed `--timeout` prints the missing names, exit 1; `--from` or a `--timeout` below `--seconds` with `--gone` exits 2 | F724, S703 |
| R725 | The README shows `graph`, `path`, `diff`, `watch`, `wait`, `--mermaid`, the `diff` exit row, and that a change's time is when roslurk saw it | F725, F150 |
| R726 | `list_text`, `detail_text`, `describe` and `finding_detail` read a `GraphIndex`, build no table of their own and keep their output byte-equal | F726 (SHA-256 goldens; flags a dict comprehension over `participants`, `publishers` or `subscribers`), F114, F115, F125, F126, F510, F511, F518; C704 (74 finding details under 5 ms) |
| R727 | This page names every field of `GraphIndex`, `Link`, `Reach`, `Step`, `Walk` and `Paths` in backticks, as F22 does for SPEC-snapshot | F727 |
| R965 | Printed text holds only printable ASCII and newlines | F963 |
| R966 | Printed JSON is ASCII and parses back to the same values | F964 |
| R973 | A failed bind or unreadable scenario prints one start-up line, exit 2, no traceback; the ready line follows the bind | F973 |
| R977 | Past a closed pipe, roslurk exits with its answer's code | F977, `test_ls_into_closed_pipe_is_quiet` |
| R978 | `serve --from FILE --history N` exits 2 with one line | F978 |
| R979 | No printed line but a traceback's starts inside a network or file value | F979 |
| R980 | Mermaid labels write `#` as `#35;` and `"` as `#quot;` | F980 |
| R981 | `scan` with no tranche prints on standard error `roslurk: heard no DDS system in S s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses`, exit 1 | F981 |
| R984 | `serve --help` hides `--scan-file`; `serve` takes it | F984 |
| R901 | `roslurk --version` prints `roslurk X.Y.Z` of the installed distribution, or `roslurk unknown`, exit 0 | F901 |
| R903 | Standard wheel and sdist carry the page; a standard build fails without it; an editable build needs none | F903; the build check |
| R904 | `tools/check_dist.py DIR` exits 1 with `KIND: missing: PATH` or `KIND: not allowed: PATH` when the wheel or sdist misses a required file (page, named assets, worker, six fonts, licence files, database, demos, `cli.py`, `server.py`) or holds a path outside its allow-list | F904; the build check |
| R905 | `LICENSE` is the unmodified Apache-2.0 text; `pyproject.toml` names one SPDX expression and the three licence files | F905 |
| R906 | `THIRD_PARTY_NOTICES.md` names every bundled npm package, font (R1052) and message package with version, licence and source, each licence text once, and `elkjs` under EPL-2.0 with its source | F906 |
| R1271 | `THIRD_PARTY_NOTICES.md` names `unitree_api`, `unitree_go` and `unitree_hg` with version `668d1ec`, licence `BSD-3-Clause`, the copyright line of upstream's `LICENSE`, `Copyright (c) 2016-2024 HangZhou YuShu TECHNOLOGY CO.,LTD. ("Unitree Robotics")`, and the source `https://github.com/unitreerobotics/unitree_ros2/tree/668d1ec5a05d1c38d3306bdca7d59f2ba3581a88`; `build_notices.py` reads the `package.xml` licence name `BSD 3-Clause License` as `BSD-3-Clause` (ADR-166) | F1258 |
| R907 | The README opens with `Install` (`pip install roslurk`, `pipx`, `uvx`, Python 3.12 or 3.13, Linux and what macOS lacks, the aarch64 `cyclonedds` note, `### From source`), holds no relative link (repository links are `blob/main/` or `tree/main/` URLs that exist), and ends with the Open Robotics disclaimer, `LICENSE`, the notices and `CONTRIBUTING.md` | F907, F150 |
| R908 | `pixi run -e release build` builds page, sdist and wheel from the sdist, runs `check_dist.py` and `twine check --strict`, and fails when one fails | the build and install checks |
| R909 | `ci.yml` runs the fast and web tests, web build and build task; `publish.yml` runs on a tag `v*`, checks it against the version and publishes by trusted publishing; no secret | F909; the first runs (open) |
| R910 | `CHANGELOG.md` (newest first, every command), `SECURITY.md` (private vulnerability reporting) and `CONTRIBUTING.md` (links `CONSTRAINTS.md`, `spec/capability-map.md`) exist; no release file but the notices holds an address other than `mn297@users.noreply.github.com` | F910 |
| R971 | Python `>=3.12,<3.14` with 3.12 and 3.13 classifiers and `cyclonedds>=11.1,<11.2` (ADR-118: a struct layout read on 11.1.0; wheels to CPython 3.13); the README gives 3.14 users `uvx --python 3.13` and `pipx install --python` | F971 |
| R972 | Fast tests run with no `ROS_SHELL` variable set | F972 |
| R985 | `SECURITY.md` and the README say snapshots, `dump` output and recordings carry the host name and local executable paths | F985 |
| R986 | The first changelog entry is headed by the version and a date; the 0.1.0 entry is `## 0.1.0 (2026-12-01)`, says no "no longer" or "not released yet", and names `--history`, `--record`, `--from FILE`, the executables and six distributions | F986, F910 |
| R987 | `tools/publish_snapshot.py REMOTE` commits HEAD's tree as `roslurk X.Y.Z` on REMOTE's `main` (none if unchanged), pushes only with `--push`, `--tag` or `--fresh` (parentless; refused when REMOTE has a tag), and exits 1 without pushing on a dirty checkout, a non-noreply author or committer, or a tracked file with the home, a host name other than a plain one (`localhost`, `ubuntu`, `debian`, `fedora`, `Mac`, case ignored) or a stray mail address, naming file and line only (ADR-119) | F987 |
| R988 | `test_cNNN` budgets multiply by `ROSLURK_BUDGET_SCALE` (default 1); both workflows set 3 (ADR-120) | F988 |
| R989 | `pixi run -e demo demo [SYSTEM ...]` runs six `rclpy` systems until Ctrl-C: `amr` on the base domain (41), `cell` (Cyclone only) and `pendant` (Cyclone on `lo`) on base + 1, `fleet` + 2, `hil` + 3 with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, `sorter` + 4 as Fast DDS clients of a Discovery Server on UDP 11845. Children get no shell discovery variable. Clean without `--faults`; `--faults` adds a reliable `/scan` reader, a second `/object_detector`, a second type on `/amr_03/odometry/filtered`. A signalled child leaves the rest; a failed one stops all. Domains 0, 71 to 73, 77 refused; `--list` starts nothing | F989 |
| R990 | `pixi run -e demo promo [SCENE ...]` (`graph`, `inspect`, `search`, `doctor`, `timeline`, `scan`, `cli`) records each scene on the real page through Playwright and writes a GIF of at most 4 MB (1600 px at 12, 10 or 8 fps, else 1400 px), refusing a scene whose domain is busy (`--base-domain`, `--lock`, `--max-load`). The filter of `web/promo/redact.ts` replaces host, user, paths, machine ID, interfaces and addresses in every `/api/*` answer, WebSocket message and `cli` line; a real value left stops the scene (ADR-126). The README shows one GIF per scene by path, alt text of 8 words or more, `graph` first, 24 MB in sum | F990, W990; owner's look (open) |
| R992 | README images are tree paths, never `raw.githubusercontent.com`; the build's description uses raw URLs; `check_dist.py` reports a description image that is no `https://` URL | F992 |
| R993 | `promo` captures at 2 device px per CSS px, at least 1400 px wide, in JetBrains Mono from the `demo` environment for its own bars, leaving the page's fonts (ADR-128) | F993; owner's look (open) |
| R994 | The Install section puts `### Open it in a browser` (`roslurk serve`, the URL, `uvx roslurk serve`, `--on`, `ssh -L`) right after `pip install`, with no output; no output block follows a command block | F994 |
| R1008 | The README's `Supported ROS 2 distributions` has a row per distribution (Humble to Rolling) and vendor, the date, the unsupported (`rmw_zenoh` beyond Jazzy, Connext, Discovery Server) and `pixi run test-distro`; `ROS_AUTOMATIC_DISCOVERY_RANGE` comes with `ROS_LOCALHOST_ONLY` | F1008 |
| R1037 | The README's scan section names the quick look on `lo` and each physical interface and `--passive`; the browser section says the list fills `while the scan runs` and shows `Rows from a scan`; it names `roslurk scan --json --stream`; the first changelog entry and `SECURITY.md` say the same (ADR-121 to ADR-123) | F1037 |
| R1090 | Under the README title, one `<p>` of four `<a>`-wrapped shields.io badges: `PyPI version`, `Python versions`, `License: Apache-2.0`, `CI status`; no other `<img>` (ADR-140) | F1090 |
| R1092 | `promo --theme light` (default) writes `docs/media/SCENE.gif`, `--theme dark` `docs/media/dark/SCENE.gif`, each page opened with that `theme` and the bars in the theme's `COLOURS` (ADR-141); the dark set holds one GIF per scene, within R990's sizes | F1092 |
| R1072 | `parse_address` reads only the bare words `demo` and `demo-amr`; `format_address` prints them; `exclusive_key` is the word; `env_text` refuses them | F1072 |
| R1073 | A demo word opens a `FakeObserver` on its bundled scenario and no participant, for every `--on` command and `serve`'s opener | F1073 |
| R1074 | The bundled scenarios and samples equal what `tools/demo_scenario.py` writes | F1074 |
| R1075 | Wheel and sdist carry both scenarios and samples; `check_dist.py` reports a missing scenario | F1075, F904 |
| R1076 | The README gives `roslurk --on demo` and how to open the demos | F1076 |
| R1125 | No `--on` with `RMW_IMPLEMENTATION=rmw_zenoh_cpp` gives `zenoh:<ROS_DOMAIN_ID or 0>`, which `serve` writes as `shell` | F1125 |
| R1126 | Every `--on` command takes `zenoh:`; `dump` and `serve` print no `CYCLONEDDS_URI` line and skip `dds_config` | F1126, S1109 |
| R1127 | `env zenoh:D` prints `export RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `export ROS_DOMAIN_ID=D`; a router part adds the override line (port 7447 by default) and the hint | F1127, S1127; H1127 |
| R1128 | An empty `zenoh:` graph prints `roslurk: nothing seen on LABEL in S s; no Zenoh router answered at HOST:PORT.` or `...; the Zenoh router at HOST:PORT answered. Run 'roslurk scan' to find active systems.`, exit 1 | F1128 |
| R1129 | The README, `NOTICE`, install section and CHANGELOG describe Zenoh (`--on zenoh:80`, `zenoh:80:HOST:PORT`, `Zenoh routers on other hosts or ports`, rmw_zenoh measured on Jazzy only); both manifests ask for `eclipse-zenoh>=1.10,<2` | F1129, F971, F1008 |
| R1131 | A non-passive `scan` with no tranche starts the R981 line `roslurk: found no DDS or Zenoh system in S s` | F1131 |

Owner checks, each writing to `/tmp/roslurk-ID.txt`: H1 (follow the README to `serve --on 71`; `/talker` and
`/listener` linked by `/chatter`); H102 (bare command, `ls`, `show` on b2: about 25 nodes, 48 topics, 190 hidden
services); H103 (`ros2 node list` under `roslurk env 77:lo` lists b2); H701 (`graph`, `path`, `--mermaid` read true on a
live system); H702 (`watch` and `diff` report a restart, a stop and a start); H1127 (`ros2 node list` under `roslurk
env zenoh:80` lists the stack, `/foxglove_bridge` among them).

## Out of Scope (Deferred)

The build order is in [../tasks/plan.md](../tasks/plan.md). Parked: longer
paths (ADR-082); a flap hold-back, a change ignore list, `doctor --baseline`; `wait` for a subscriber, message or rate
(needs a subscription, ADR-052); `watch` over a file and in-lease stale marks (the `serve` timeline, ADR-087,
ADR-091); latency (U22); `roslurk check` for CI (U27); rates (`hz`, U18 to U20; greenwave_monitor, ADR-034); message
contents (U21); CPU and memory (U33); launch arguments (U32) beyond `show --cmdline`; `ls --by process` (U31), `--by
host` (U34), `--sort links` (U36), `--host` (U38), `--names`; a ROS package with `ros2 eye`; a terminal dashboard;
asking a running `serve` for its snapshot; Fast DDS `env` lines (ADR-033).

## Open Questions

- Standalone program or ROS package first?
- Does roslurk drop `hz` for good and point to greenwave_monitor (ADR-034)?
