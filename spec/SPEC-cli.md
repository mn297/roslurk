# Spec: roslurk cli — V1

`roslurk` is the command line tool. Every graph command takes one address with `--on`, or a saved snapshot with
`--from`, and prints text or one JSON document. Every command reports its result by exit code: 0 found, 1 found
nothing, 2 could not run. The commands are the bare summary, `ls`, `show`, `dump`, `serve`, `env` and `scan`.
From `doctor` (specified 2026-11-23, not built) there is also `roslurk doctor`; its contract and its own exit codes
are in [SPEC-doctor.md](SPEC-doctor.md) ([ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md)).
From `trace` (specified and built 2026-11-29) there are also `roslurk graph`, `path`, `diff`, `watch` and `wait`
(R701 to R710, R717 to R727; Design, Trace). `roslurk diff` has its own exit codes
([ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)).
`query.py` filters one snapshot with pure functions. `text.py` turns values into ASCII text for the terminal;
`messages.py` ([SPEC-snapshot.md](SPEC-snapshot.md)) writes the JSON of `--json`. The module is built
(`skeleton` step 2 for `dump`, `find-and-look` steps 1 to 6 for the rest). Its fast and slow tests pass. Open: the
owner checks H102 and H103 (`find-and-look` step 7), the README requirement R45 (`clickable-graph` step 2) and the
owner check H1 (`clickable-graph` step 3).

The user guide is [../README.md](../README.md). This spec holds the contract.

## Objective

The owner's words: "adoption is higher if we just simple cli tool", and "the UI is just frontend magic but cli always
raw data manip". The CLI comes first, and the browser is a second reader of the same snapshot
([ADR-002](../docs/decisions/ADR-002-cli-first.md)). The first CLI slice is `find-and-look`
([ADR-003](../docs/decisions/ADR-003-first-cli-slice.md)).

One story of what failed before the `find-and-look` slice. The owner's b2 simulation binds Cyclone DDS to `lo`. A
`ros2 node list` in a default shell prints nothing, and nothing says why. roslurk read such a system only when the user
already knew `--domain 77 --iface lo`. After the first answer, the only output was one 700 KB JSON line.

User stories, from the use-case study ([../docs/research/cli-use-cases.md](../docs/research/cli-use-cases.md)). The scan
stories U1, U2, U43 and U44 are in [SPEC-scan.md](SPEC-scan.md).

| ID | The user asks | V1 answer |
|---|---|---|
| U3 | How big is this system and what is it made of? | Bare `roslurk`: counts, processes, hosts, vendors, one row per namespace |
| U4 | What nodes, topics, services and actions exist? | `roslurk ls` |
| U5 | Who publishes `PointCloud2`? What is under `/perception`? | `roslurk ls /perception --type PointCloud2` |
| U6 | Tell me everything about this node | `roslurk show /node`: its process, and each endpoint with its QoS |
| U7 | Who is on this topic, with which QoS? | `roslurk show /topic` |
| U8 | What feeds this node, and what does it feed? | `roslurk graph /node --up 2 --down 1` (`trace`) |
| U9 | How does data get from the lidar driver to the controller? | `roslurk path /lidar_driver /controller`: every shortest path ([ADR-082](../docs/decisions/ADR-082-path-prints-every-shortest-path.md)) |
| U10 | If this node dies, what is downstream? | `roslurk graph /node --up 0 --down all` |
| U11 | Give me this subsystem as a diagram for a doc or a review | `roslurk graph /perception --mermaid` |
| U23 | Tell me when a node joins or leaves | `roslurk watch`: one line per change |
| U24 | What differs between the graph before and after my change? | `roslurk diff before.json after.json` |
| U25 | Block until the system is up, then go on | `roslurk wait /controller --timeout 60` |
| U26 | What died at 14:02? | `roslurk watch --json > log.ndjson`, read later. The time is when roslurk saw the change |
| U29 | Keep the graph of each release and compare releases | `roslurk dump > v1.2.json`, then `roslurk diff v1.2.json v1.3.json` |
| U30 | Which process, PID and host own this node? | `roslurk show /node` and the node rows of `ls`. On rmw_zenoh (from `zenoh`, specified): the host from the router, and the PID only for a process of roslurk's own user on roslurk's host (R1117 of [SPEC-observer.md](SPEC-observer.md)) |
| U34 | Which machine hosts which nodes? | The process label `NAME[PID] on HOST` in each node row. No `--by host` grouping yet |
| U35 | Show counts per namespace, not 300 lines | The namespace table of the summary |
| U37 | Hide `/rosout`, `/parameter_events`, `/clock`, TF and parameter services unless I ask | The default. `--all` shows them |
| U38 | Let one filter work on every command | `ls PATTERN --type GLOB`. No `--host` filter yet |
| U39 | Give me JSON for `jq`, a script or an agent | `--json` on every graph command and on `scan` |
| U40 | Now show me the picture | `roslurk serve` ([SPEC-web.md](SPEC-web.md)) |
| U41 | Let my `ros2` commands see the same networks as roslurk | `eval "$(roslurk env ADDR)"` |
| U42 | Work with no ROS sourced, on any distro, across DDS vendors | True for DDS. Zenoh: built in `zenoh` (R1125 to R1131); measured on Jazzy only, rmw_zenoh 0.2.11 on the bench and 0.2.13 on the owner's stack ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)) |

Done when:

1. The address that `scan` prints, given to `--on` or applied with `roslurk env`, shows the graph of that system.
   Tests: S103, H102, H103.
2. One `roslurk ls` call answers "who publishes this type" on the 300-node fixture in under 1 s. Tests: F112, F114, C101.
3. Bare `roslurk` fits one screen for 300 nodes, and lists every node and topic for a small graph. Tests: F122, F123.
4. Every graph command reads a saved snapshot with no network, and prints one JSON document with `--json`.
   Tests: F116, F118, F124.
5. Every command reports its result by exit code: 0 found, 1 found nothing, 2 could not run. Tests: F107, F117, F127,
   F128, and F135 in [SPEC-scan.md](SPEC-scan.md).
6. `roslurk dump` prints the snapshot of a real DDS domain, read without rclpy and without changing that domain.
   Tests: F13, and S5 in [SPEC-observer.md](SPEC-observer.md).
7. A new user finds every command, the address form and the limits of the scan in one file. Tests: F150, H1.
8. `roslurk graph` and `roslurk path` print who feeds what on the bench and on the 300-node fixture. Tests: S701,
   F705, F710, C701, C702; H701. (`trace`; H701 open.)
9. `roslurk watch`, `diff` and `wait` report changes, with exit codes for scripts. Tests: S702, S703, F719, F724;
   H702. (`trace`; H702 open.)

## Tech Stack

- Python 3.12 (3.12.16 in the pixi environment, read 2026-11-21). Standard library: `argparse`, `difflib`, `fnmatch`,
  `json`, `shlex`.
- `cyclonedds` 11.1.0 (pypi, pinned `>=11.1,<12`), through `DdsObserver` ([SPEC-observer.md](SPEC-observer.md)). No
  rclpy ([ADR-006](../docs/decisions/ADR-006-native-observers.md)).
- `aiohttp` 3.14.5 (pinned `>=3.9`), loaded only inside `roslurk serve`
  ([ADR-014](../docs/decisions/ADR-014-aiohttp.md)).
- pytest 9.2.0. The slow tests use the `bench` environment (ROS 2 Jazzy from robostack).
- The entry point is `roslurk = "roslurk.cli:main"` in `pyproject.toml`. The module also runs as `python -m roslurk.cli`.

## Commands

```sh
pixi run test                                          # every fast test, no network (100 passed, 2026-11-21)
pixi run pytest tests/test_cli.py tests/test_query.py tests/test_text.py tests/test_readme.py  # 39 passed, 2026-11-21
pixi run test -k readme                                # F150 alone
pixi run -e bench test-slow                            # every slow test, S103 included; ROS test nodes on 71 to 73
pixi run roslurk --from tests/fixtures/snapshot_300.json             # summary of the 300-node fixture
pixi run roslurk ls /demo --from tests/fixtures/snapshot_small.json  # list with a pattern
pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json
pixi run roslurk env 72:lo                              # shell lines for an address
pixi run roslurk dump --on 77:lo > robot.json           # save a snapshot of a live system
# from `trace`:
pixi run roslurk graph /perception --from tests/fixtures/snapshot_small.json   # who feeds what, one hop each way
pixi run roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json
pixi run roslurk diff robot.json --on 77:lo; echo $?    # a saved snapshot against the live graph; 0 same, 1 differ
pixi run roslurk watch --on 71                          # one line per change until Ctrl-C
pixi run roslurk wait /talker --on 71 --timeout 30      # 0 when the node is there, 1 after 30 s
```

## Project Structure

| File | What it holds |
|---|---|
| `src/roslurk/cli.py` | `CliError`, `default_domain`, `dds_config`, `resolve_address`, `build_parser`, `observe`, `read_source`, `warn_if_empty`, `warn_if_unnamed`, `print_answer`, one `cmd_NAME(args) -> int` per command (Commands), `main`, `LIST_NODES`; from `networks`, `env_text` and `scan_command`; `export_line`, which writes the `export CYCLONEDDS_URI=` line of `dump`, `serve` and `env`. The `scan` subcommand in it follows [SPEC-scan.md](SPEC-scan.md) (R130, R405); from `doctor`, the `doctor` subcommand follows [SPEC-doctor.md](SPEC-doctor.md) (R512 to R515) |
| `src/roslurk/query.py` | `Selection`, `Counts`, `Summary`, `is_infrastructure`, `name_matches`, `select`, `counts`, `hidden_counts`, `group_of`, `summarize`, `describe`, `vendor_counts`, which `summarize` and the scan table share |
| `src/roslurk/text.py` | Terminal text only: `table`, `hidden_line`, `list_text`, `summary_text`, `detail_text`. Its `scan_text` and `listening_line` follow [SPEC-scan.md](SPEC-scan.md) (R129); from `doctor`, its `doctor_text` follows [SPEC-doctor.md](SPEC-doctor.md) (R510) |
| `src/roslurk/labels.py` | `plural`, `process_label`, `node_list`, `source_label`: the label rules of Text conventions, which `text.py` and `doctor.finding_detail` share |
| `src/roslurk/messages.py` | Owned by [SPEC-snapshot.md](SPEC-snapshot.md). This spec owns the contract of `message`, `summary_json` and `selection_json` in it (JSON messages); `scan_json` follows [SPEC-scan.md](SPEC-scan.md) and `doctor_json` [SPEC-doctor.md](SPEC-doctor.md) |
| `README.md` | The user guide (R136, and R45 of the `clickable-graph` slice) |
| `src/roslurk/query.py` (`trace`) | Also `GraphIndex`, `index` (R701) and `there` (R723) |
| `src/roslurk/trace.py` (`trace`) | `Link`, `Reach`, `Step`, `Walk`, `Paths`, `PATHS_MAX`, `links`, `walk`, `shortest_paths` (R702, R703, R708) |
| `src/roslurk/text.py` (`trace`) | Also `graph_text`, `mermaid_text`, `paths_text`, `change_lines`, `base_line`, `clock_text` (R705, R707, R710, R717, R720) |
| `src/roslurk/messages.py` (`trace`) | Also `graph_json`, `paths_json` (R706, R710); `changes_json` follows [SPEC-snapshot.md](SPEC-snapshot.md) (R714) |
| `src/roslurk/cli.py` (`trace`) | Also `cmd_graph`, `cmd_path`, `cmd_diff`, `cmd_watch`, `cmd_wait`, `FOLLOW_THROTTLE` |
| `src/roslurk/follow.py` (`trace`) | `Batch`, `settle`, `batches`, `wait_for`: what a running observer's snapshots say over time (R720, R723). It prints nothing |
| `src/roslurk/changes.py`, `src/roslurk/feed.py` | Owned by [SPEC-snapshot.md](SPEC-snapshot.md): `diff`, `listed`, `folded` (R711 to R713) and `Follower` (R715) |
| `tests/test_trace.py` (`trace`) | F701 to F710, F726, F727, C701, C702, C704 |
| `tests/test_watch.py` (`trace`) | F717 to F724 |
| `tests/helpers.py` (`trace`) | Also `ScriptedObserver`: its `source` is the fake source; it delivers given raw graphs from its own thread after given delays, and can then interrupt the main thread as Ctrl-C does, with `signal.pthread_kill(threading.main_thread().ident, signal.SIGINT)`, which lands at once (`_thread.interrupt_main` lands only when the main thread's wait ends). `stop` cancels what it has not yet done |
| `tests/slow/test_trace.py` (`trace`) | S701 to S703. Their child processes and line reads are `run_roslurk`, `start_roslurk` and `LineReader` of `tests/slow/helpers.py` |
| `tests/test_cli.py` | F13, F106 to F108, F114, F116 to F119, C101, F122 to F124, F126 to F129, F142, `test_ls_into_closed_pipe_is_quiet`. It also holds F12 and `test_interface_config_binds_names_and_pings_localhost_for_lo` ([SPEC-observer.md](SPEC-observer.md)) and F135, F143, F144 ([SPEC-scan.md](SPEC-scan.md)) |
| `tests/test_query.py` | F110 to F113, F120, F121, F125 |
| `tests/test_text.py` | F115 |
| `tests/test_readme.py` | F150 |
| `tests/slow/test_scan.py` | S103. The rest of the file belongs to [SPEC-scan.md](SPEC-scan.md) |

The tests read `tests/fixtures/snapshot_small.json` and `tests/fixtures/snapshot_300.json`, which
[SPEC-snapshot.md](SPEC-snapshot.md) owns.

## Design

### Terms

| Term | Meaning |
|---|---|
| Source options | `--on ADDR`, `--from FILE` and `--seconds S`: the options that pick where a graph command gets its snapshot |
| Infrastructure | Names that every ROS system has and that hide the user's own names: `/rosout`, parameter services and others. The rule is below |
| Selection | The nodes, topics, services and actions of a snapshot that pass a filter |
| Source label | `dds:DOMAIN` for a DDS source, otherwise the transport name, for example `fake` |
| Bench | The test ROS nodes of `tests/slow/bench.py`: a Fast DDS `talker` and a Cyclone `listener` |

Snapshot, participant, observer, tranche and address are defined in [capability-map.md](capability-map.md).

### Data flow

```mermaid
flowchart LR
  user["user or script"] -->|"command and address"| cli["cli.py"]
  cli -->|"address text"| addr["address.py"]
  cli -->|"address and seconds"| watcher["dds_observer.py, assemble.py"]
  cli -->|"saved snapshot file"| fromwire["model.from_wire"]
  watcher -->|"one snapshot"| query["query.py"]
  fromwire -->|"one snapshot"| query
  query -->|"selection or summary"| text["text.py"]
  query -->|"selection or summary, with --json"| json["messages.py"]
  cli -->|"scan seconds"| scan["scan.py"]
  scan -->|"probe of local domains"| watcher
  scan -->|"tranche list"| text
  scan -->|"tranche list, with --json"| json
  text -->|"text"| result["stdout"]
  json -->|"JSON"| result
```

### Commands

| Command | Positional | Options |
|---|---|---|
| `roslurk` | none | source options, `--json`, `--all` |
| `roslurk ls` | `[PATTERN]` | source options, `--type GLOB`, `--json`, `--all` |
| `roslurk show` | `NAME` | source options, `--json`, `--all`; from `release`: `--cmdline` (R930) |
| `roslurk dump` | none | `--on ADDR`, `--seconds S` |
| `roslurk serve` | none | `--on ADDR`, `--source`, `--host`, `--port`; from `inspect`: `--rate-msgs N`, `--rate-bytes N`, `--msgs DIR` (repeatable; a `share/` folder or a colcon `install/` folder, R337), `--no-subscribe` (R316 in [SPEC-web.md](SPEC-web.md)); from `networks`: `--scan-seconds S`, `--scan-file PATH` (a test seam that `--help` does not list, R984; from `early-rows` with `--scan-file-pause S`, hidden too, R1036 in [SPEC-web.md](SPEC-web.md)), and `--port` 8767 by default (R425); from `timeline`: `--history N` (default 1000; 0 keeps none), `--record FILE` (with `--on` only; a new file) and `--from FILE` (a recording, with no `--on`) (R807, R811, R812 in [SPEC-web.md](SPEC-web.md)) |
| `roslurk scan` | none | `--seconds S` (default 10), `--passive`, `-v`, `--json`; from `early-rows`: `--stream`, with `--json` (R1026). Contract in [SPEC-scan.md](SPEC-scan.md) |
| `roslurk env` | `ADDR` | none |
| `roslurk doctor` | `[PATTERN]` | source options, `--json`, `--all`, `--check NAME`, `--skip NAME`, `--ignore PATTERN` (each repeatable), `--fail-on LEVEL`. From `doctor`; contract in [SPEC-doctor.md](SPEC-doctor.md) |
| `roslurk graph` | `[PATTERN]` | source options, `--json`, `--all`, `--up N`, `--down N`, `--mermaid`. From `trace` |
| `roslurk path` | `FROM TO` | source options, `--json`, `--all`. From `trace` |
| `roslurk diff` | `OLD [NEW]` | `--on ADDR`, `--seconds S`, `--json`, `--all`, `--processes`, `-v`. From `trace` |
| `roslurk watch` | `[PATTERN]` | `--on ADDR`, `--seconds S`, `--json`, `--all`, `-v`. From `trace` |
| `roslurk wait` | `NAME...` | `--on ADDR`, `--seconds S`, `--timeout S`, `--gone`. From `trace` |

One option, `--on ADDR`, picks the system on every command. It replaced the `skeleton` options `--domain N` and
`--iface A,B`, which are gone ([ADR-026](../docs/decisions/ADR-026-address-option.md)). The address grammar is in
[SPEC-scan.md](SPEC-scan.md). With no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`, as `ros2` does. It
keeps no state file and starts no daemon ([ADR-027](../docs/decisions/ADR-027-no-saved-context.md)). From
`networks`, `serve` with no `--on` opens the page's systems list instead, where the shell's address is one row
([ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md)). A fresh page shows the shell's address
beside the list at once ([ADR-066](../docs/decisions/ADR-066-open-on-the-shell-address.md), R431 in
[SPEC-web.md](SPEC-web.md)), and leaves it for a system with activity while it stays empty
([ADR-130](../docs/decisions/ADR-130-a-fresh-page-moves-to-a-system-with-activity.md), R1044 there).

Each command is one function `cmd_NAME(args) -> int` that returns the exit code: `cmd_summary` for the bare
command, then `cmd_ls`, `cmd_show`, `cmd_doctor`, `cmd_dump`, `cmd_scan`, `cmd_env` and `cmd_serve`; from `trace`,
`cmd_graph`, `cmd_path`, `cmd_diff`, `cmd_watch` and `cmd_wait`. `build_parser`
binds each with `set_defaults(run=...)`, and `main` calls `args.run(args)`. A new command is one function and one
`set_defaults` line.

`print_answer(args, document, text, found=..., empty=..., empty_code=1)` holds the output rule that the bare command,
`ls`, `show` and `doctor` share. With `--json` it prints the document. Then `empty()` runs: `warn_if_empty`, or for
`show` `warn_if_unnamed`, which prints `nothing is named NAME.` with up to five close names. When it warns, the
command prints no text and returns `empty_code`: 1, or 2 for `doctor`. Otherwise, without `--json`, it prints the
text when `found`, and returns 0 found, 1 found nothing. `doctor` then turns 0 into 1 for a finding at `--fail-on` or
worse. The document and the text are functions, so a command builds only the one it prints.

### Source rule

`--seconds` defaults to 4.0. A command with source options gets its snapshot by this rule:

1. If both `--on` and `--from` are given, the command fails with exit code 2: `give --on or --from, not both`.
2. If `--from FILE` is given, the command reads the file as a snapshot with `model.from_wire`
   ([SPEC-snapshot.md](SPEC-snapshot.md)). `FILE` `-` means standard input. No network is used. An `OSError` from the
   read and a `ValueError` from `from_wire` become a `CliError`: `cannot read a snapshot from NAME: ERROR`.
3. Otherwise the address is `parse_address` of `--on`, or `Address("dds", ROS_DOMAIN_ID or 0, ())` when `--on` is
   absent; from `zenoh`, `Address("zenoh", ROS_DOMAIN_ID or 0, ())` when `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp`
   (R1125). The command observes that address for `--seconds` and takes the last snapshot.

`--from` accepts snapshots only. A selection message is rejected, because its `type` is not `"snapshot"`
([ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md)).

Option placement. `roslurk --on 77` with no command is the summary. A source option, `--json` or `--all` may come before
or after the command name: `roslurk --from FILE ls` equals `roslurk ls --from FILE`. The copies of these options on a
subcommand use `default=argparse.SUPPRESS`; without it the subcommand's default silently overwrites the value given
before the command name. `--from` has the explicit `dest` `from_file`. `scan` has its own option rules
([SPEC-scan.md](SPEC-scan.md)).

### Exit codes and output streams

| Exit code | Meaning |
|---|---|
| 0 | The command found what it was asked for and printed it |
| 1 | The command ran and found nothing: no match, no participant, no tranche |
| 2 | The command could not run: bad address, unknown interface, unreadable file, wrong schema, bad arguments |

([ADR-028](../docs/decisions/ADR-028-exit-codes.md).) An unexpected error is a case of 2: its traceback, then one
`roslurk: ` line (R601). Ctrl-C prints no traceback and ends the process by SIGINT, which a shell reads as 130; `serve`
stops on Ctrl-C with 0, as it always did (R602, [ADR-078](../docs/decisions/ADR-078-crash-exits-2-ctrl-c-130.md)).
`roslurk doctor` reads the codes as a linter does: 0 clean, 1 a
finding at or above `--fail-on`, 2 could not run ([ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md),
[SPEC-doctor.md](SPEC-doctor.md)). From `trace`, `roslurk diff` reads them as Unix `diff` does: 0 no listed change,
1 a listed change, 2 could not run; `roslurk wait` returns 1 when its timeout passes; `roslurk watch --json` prints one
JSON document per line ([ADR-085](../docs/decisions/ADR-085-watch-settles-then-prints-changes.md),
[ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)). Results go to standard output. Errors, hints and progress lines go
to standard error, each starting with `roslurk: `. With `--json`, standard output holds exactly one JSON document and
one newline. The command prints this document even when it found nothing, with empty lists, and the exit code still
follows the table. All program text is ASCII ([ADR-029](../docs/decisions/ADR-029-ascii-output.md)). From `release`,
names that come from the watched system print escaped, and every JSON document is ASCII (R965, R966, Text from the
watched system, below; [ADR-107](../docs/decisions/ADR-107-names-print-escaped.md)). Before, they printed as they
came. One line is exempt from the `roslurk: ` prefix: the
`export CYCLONEDDS_URI=` line of `dump`.

### Errors

- `cli.main(argv)` returns the exit code. A `CliError` raised anywhere under `main` becomes one `roslurk: MESSAGE` line
  on standard error and exit code 2. Before `find-and-look`, errors left through `SystemExit("roslurk: ...")` with exit
  code 1.
- `resolve_address` turns the `ValueError` of `parse_address` into a `CliError`. `main` prints `roslurk: ` and the
  parser's message, and adds nothing.
- Any other exception that reaches `main` (R601) prints its traceback on standard error, then one line
  `roslurk: unexpected error: NAME: MESSAGE`, where NAME is the exception's class, and `main` returns 2. A stray
  `ValueError` takes this path too. Before `groundwork` such an exception left as a bare traceback, and Python exited
  1, the code for "found nothing".
- A `KeyboardInterrupt` that reaches `main` (R602) prints nothing, and `main` returns 130. The console entry point,
  `cli.entry`, which `pyproject.toml` names and `python -m roslurk.cli` runs, then restores the default SIGINT handler
  and sends SIGINT to its own process. The process ends by the signal, as Python's default does, so the shell reads
  130 and a calling shell loop stops too. A plain `exit(130)` would let the loop run on. `serve` stops on Ctrl-C
  inside aiohttp's `run_app`, which returns, so `serve` exits 0.
- The default address is resolved after the arguments are parsed. If `ROS_DOMAIN_ID` is set and is not a whole number
  from 0 to 232 (`address.MAX_DOMAIN`), the command fails with
  `ROS_DOMAIN_ID is 'VALUE'; it must be a number from 0 to 232`.
  `default_domain(environ)` itself stays as the `skeleton` slice built it: `int(ROS_DOMAIN_ID or 0)`.
- An unknown interface gives `no interface NAMES on this host; it has KNOWN`.
- An unknown `--source` of `serve` gives `unknown source 'X'; use 'dds' or 'fake:PATH'`.
- A bad argument, such as `--domain`, ends in `argparse`'s usage line and exit code 2.
- `main` flushes standard output. On `BrokenPipeError` it points standard output at `/dev/null` and returns 0. Without
  this, `roslurk ls ... | head -1` printed a `BrokenPipeError` traceback (cost if wrong: a script that reads part of the
  output sees exit 0, not a pipe error). Test: `test_ls_into_closed_pipe_is_quiet`.

### Observe and config (R104, R105)

- `cli.observe(address, seconds, environ) -> Snapshot` runs the `DdsObserver` of `sources.open_observer`
  ([SPEC-observer.md](SPEC-observer.md), Sources) for `seconds` with `feed.watch_for`
  ([SPEC-snapshot.md](SPEC-snapshot.md), R606), and returns `assemble` of the last raw graph with `seq=1`, or of the
  empty graph with `seq=0` when none came. It reads the network and prints nothing. It replaced the `skeleton` function `cli.dump`, which returned wire text.
  The `ValueError` of `open_observer` reaches `main` as a `CliError`.
  From `release` it stamps that snapshot with the `local` section of `host.processes_of(observer)`, this host's
  programs, after the observer stopped (R928): `observe(address, seconds, environ, cmdline=False)`.
- `dds_config(interfaces: tuple[str, ...], environ)` is `dds_config.dds_config` (`sources.py` imports it) with its
  `ValueError` raised again as a
  `CliError`. It checks each name against `host.interface_names()`, and each IPv4
  entry against `host.read_addresses()` (R435 in [SPEC-scan.md](SPEC-scan.md)). With entries it returns
  `interface_config` of them; with none it returns `pick_config(environ)` ([SPEC-observer.md](SPEC-observer.md)). An
  unknown address raises `no address A on this host; it has B, C`, this host's addresses sorted as text.
- With `CYCLONEDDS_URI` set, `pick_config` returns `None` and the Cyclone library reads the variable itself (read in
  `src/roslurk/dds_config.py`; the effect was measured in the `skeleton` slice).
- Named interfaces win over the shell. Measured 2026-11-19: with an `eno1`-only `CYCLONEDDS_URI` in the shell, naming the interfaces `lo,eno1` still
  found all 25 nodes on domain 77.

### dump (R14 of the `skeleton` slice, R107)

`roslurk dump` watches the address for `--seconds` and prints `to_wire(observe(...))`: one snapshot as one JSON line
([SPEC-snapshot.md](SPEC-snapshot.md) has the wire schema). With no raw graph it prints the empty snapshot with `seq`
0. When the address names interfaces, `dump` first prints `export CYCLONEDDS_URI='CONFIG'` on standard error.
`export_line(config)` writes it: `shlex.quote` of the config, as `env` writes its line (R135). A config always holds
`<`, so the value prints as `'CONFIG'`. It prints otherwise only for a config that holds `'`, which an interface name
with a quote gives; the hand-written `'CONFIG'` of before `groundwork` broke the shell line there.

Real output of `find-and-look` step 1, bench on domain 71:

```text
$ pixi run roslurk dump --on 71:lo --seconds 4 | head -c 78
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterf
$ pixi run roslurk dump --on 71:lo --seconds 4 2>/dev/null   # node ids of the snapshot
['/listener', '/talker']
$ pixi run roslurk dump --on zenoh:73; echo "exit $?"
roslurk: bad address 'zenoh:73': zenoh is not supported yet
exit 2
$ pixi run roslurk dump --domain 71; echo "exit $?"
usage: roslurk [-h] {dump,serve} ...
roslurk: error: unrecognized arguments: --domain 71
exit 2
```

The first command ran with `2>&1`, so the export line came first. It is longer than 78 characters, so `head -c 78` ends
inside it. From `zenoh` the third command reads the router at `127.0.0.1:7447` (R1126); this output is from before.

### serve

`roslurk serve` serves the live graph to a browser. Its bind host and port (R21) and everything it sends are in
[SPEC-web.md](SPEC-web.md). Rules of the command line side:

- `cli.py` imports `roslurk.server` only inside `serve`, so the other commands do not load `aiohttp`.
- No module that `cli.py` imports at its top loads `cyclonedds`: only `sources.py` imports `roslurk.dds_observer`,
  inside the call that opens an observer, and `dds_config.py` builds a config with no `cyclonedds`. So the bare
  command, `ls`, `show` and `doctor` with `--from` run on a host without `cyclonedds` (R607).
- `serve` builds its observers with `sources.open_observer`: the `--on` address's, and, as the opener, one for each
  address a page names.
- `--source dds` (the default) watches the `--on` address. `--source fake:PATH` replays a scenario file and ignores
  `--on`.
- When the address names interfaces, `serve` prints its own `export CYCLONEDDS_URI='...'` line, from `export_line`,
  on standard output. No test covers it.
- From `inspect`, `serve` is the one command that subscribes: only to the topics an open page names, best effort,
  with no node, inside the rate budget ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md),
  [ADR-055](../docs/decisions/ADR-055-rate-budget.md)). Its four new options are R316 in [SPEC-web.md](SPEC-web.md):
  `--rate-msgs N` (default 5000 msg/s) and `--rate-bytes N` (default 4000000 bytes/s) cap the counted window topics;
  `--msgs DIR` names one more `share/` folder of message definitions, searched before `AMENT_PREFIX_PATH`
  ([ADR-054](../docs/decisions/ADR-054-definitions-install-bundle-paths.md)); `--no-subscribe` keeps `serve`
  observe-only. From 2026-11-23 `DIR` may also be a whole colcon `install/` folder, merged or isolated, or any
  install prefix: a `DIR` with no `<pkg>/msg/` folder stands for its `share/` folder and each `<pkg>/share/` folder
  (R337 in [SPEC-web.md](SPEC-web.md)), so `--msgs ~/b2_ws/install` reaches every package of a workspace. After
  every folder, the server searches roslurk's built-in database of 418 RoboStack Jazzy types (R335,
  [ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)). No other command subscribes: `dump`, `ls`, `show`, `scan` and `env` stay as they are.

From `networks` (specified and built 2026-11-22; [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md),
[ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md),
[ADR-063](../docs/decisions/ADR-063-default-port-8767.md)), `serve` runs in one of three modes (R424). Each passes
`make_app` the pieces of Server for `networks` in [SPEC-web.md](SPEC-web.md):

| Mode | Start hub | `start.address` | Opener | Scanner | Label of the ready line |
|---|---|---|---|---|---|
| `serve`, no `--on`, source `dds` | none | null | `DdsObserver(a.domain, dds_config(a.interfaces, environ))` | the child scanner | `systems list` |
| `serve --on X`, source `dds` | `DdsObserver` of X, as before | the full form of X | the same as above | the child scanner | the full form of X |
| `serve --source fake:PATH` | `FakeObserver(PATH)`, as before | `fake` | `FakeObserver(PATH)` for every named address | none, or the file of `--scan-file` | `fake source` |

- `start.shell` is the full form of `resolve_address(None, environ)`. `start.interfaces` holds each interface of
  `host.interface_names()` in `host.interface_order`, the scan's order: physical ones first
  (`host.physical_interfaces()`), then `lo`, then the others by name.
  `start.scan` is true when there is a scanner, and `start.scan_seconds` is `--scan-seconds`.
- New options (R425): `--scan-seconds S`, the listening time of each scan in the page (default 10); `--scan-file PATH`,
  a scan message file that the page gets in place of a scan. `--port` defaults to 8767. The ready line reads
  `roslurk: LABEL, http://HOST:PORT`.
- An opener or `env` call on an interface that the host lacks raises `ValueError` with the text of the `CliError` of
  `dds_config`, so the page shows it ([SPEC-web.md](SPEC-web.md), R411 and R410). The opener is `open_observer`, which
  raises that `ValueError` itself.
- `scan_command(seconds, pid) -> list[str]` builds the child's command line (R415 of [SPEC-web.md](SPEC-web.md)).
  From `early-rows` it holds `--stream` after `--json`, and the scanner of `--scan-file` reads a file of several
  lines as partial results and a final one (R1032 and R1036 there).
- `serve` imports `roslurk.scan` only for `physical_interfaces`, inside `serve`.
- From `release`, `run` gets `--host` and `--port` and passes both to `make_app`, whose checks allow only that port
  and the loopback names or the `--host` value (R951 in [SPEC-web.md](SPEC-web.md)). A `--host` that is not
  `localhost` and not a loopback address prints one warning line on standard error (R953 there). `serve` has no
  login ([ADR-106](../docs/decisions/ADR-106-serve-answers-only-its-own-origin.md)).

### Selection and infrastructure (R108 to R111)

`src/roslurk/query.py` holds pure functions of one snapshot. It imports `roslurk.model` and, for the process label of
`GraphIndex.label`, `roslurk.labels`.

```python
@dataclass(frozen=True)
class Selection:
    nodes: tuple[Node, ...]
    topics: tuple[Topic, ...]
    services: tuple[Service, ...]
    actions: tuple[Action, ...]

    @property
    def empty(self) -> bool: ...   # true when all four tuples are empty

@dataclass(frozen=True)
class Counts:
    nodes: int
    topics: int
    services: int
    actions: int

def select(snapshot: Snapshot, pattern: str | None = None, type_glob: str | None = None,
           show_hidden: bool = False) -> Selection: ...
def counts(selection: Selection) -> Counts: ...
def hidden_counts(snapshot: Snapshot, pattern: str | None = None, type_glob: str | None = None) -> Counts: ...
def describe(index: GraphIndex, name: str, show_hidden: bool = False) -> Selection: ...
def summarize(snapshot: Snapshot, show_hidden: bool = False) -> Summary: ...
```

Every tuple of a `Selection` keeps the order of the snapshot.

**Infrastructure rule.** A name is infrastructure when one row holds. The rule for nodes and topics is the same as in
`web/src/view.ts` ([ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md)).

| Kind | Infrastructure when |
|---|---|
| node, topic, service, action | some part of the name between `/` starts with `_`, for example `/_ros2cli_daemon_0_ab12` |
| topic | the name is `/rosout`, `/parameter_events`, `/clock`, `/tf` or `/tf_static` |
| service | the last part of the name is `describe_parameters`, `get_parameter_types`, `get_parameters`, `list_parameters`, `set_parameters`, `set_parameters_atomically` or `get_type_description` |

**Name rule**, for a pattern `P` and a name `N`, with `fnmatch.fnmatchcase`
([ADR-030](../docs/decisions/ADR-030-name-patterns.md)):

| Pattern | Matches when | Example |
|---|---|---|
| starts with `/` | `fnmatchcase(N, P)` or `fnmatchcase(N, P.rstrip("/") + "/*")` | `/perception` matches `/perception/detector`, not `/perception2/x`; `/chat` does not match `/chatter` |
| any other | `fnmatchcase(N, "*" + P + "*")` | `talk` matches `/demo/talker` |

**Type rule.** A topic, service or action passes `type_glob` when one of its types matches `"*" + type_glob + "*"`
with `fnmatchcase`. A type filter keeps no node, since nodes have no type.

**Hidden count.** `hidden_counts` is `counts(select(..., show_hidden=True))` minus `counts(select(...,
show_hidden=False))`, kind by kind, with the same pattern and type. `ls` and the summary share it.

### JSON messages

`messages.message(kind, **fields)` writes every JSON document of the CLI (printed through `ascii_json` from `release`, R966): `{"type": kind, "schema": 1, ...fields}`,
compact, in the form that `to_wire` uses. The selection, summary, scan and doctor messages, and the server's messages,
share this one writer. In `messages.py`, `summary_json(summary)` writes the summary message and
`selection_json(selection, source)` the selection message. A name that ends in `_json` returns JSON; one that ends in
`_text` returns terminal text.

```ts
type SelectionMessage = {
  type: "selection"
  schema: 1
  source: Source
  nodes: Node[]; topics: Topic[]; services: Service[]; actions: Action[]
}
```

`ls --json` and `show --json` print a selection message. Its entries are the same objects as in the snapshot. A
filtered snapshot would hold endpoints that point to nodes left out, so a selection is not a snapshot
([ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md)).

Summary message: `{"type": "summary", "schema": 1, ...}` followed by the fields of `Summary` in order. `source` is an
object. `visible` and `hidden` are objects with four numbers. `vendors` and `groups` are lists of two-element lists.

### Text conventions

`src/roslurk/text.py` turns values into text. It does no input or output. The count, process label, node list and
source label rules below live in `labels.py`, which `doctor.py` also reads for the words of a finding.

- A table pads each column to its longest cell and puts two spaces between columns. Text cells align left. Number
  cells align right. No line ends with a space.
- A count takes the singular for 1: `1 topic`, `2 topics`, `0 topics`.
- **Process label** of a participant: `NAME[PID] on HOST`. With no process name it is `pid PID on HOST`. With a name
  and no PID it is `NAME on HOST`. With no PID and no name it is the first 8 characters of the participant id. With no
  host, the ` on HOST` part is left out.
- **Node list** of one side of a topic: the distinct node ids, sorted, joined by `, `. After the third id it ends with
  ` (+N)` for the N ids left out. An endpoint with no node counts as the id `?`. An empty side is `-`.
- **Source label** of a snapshot: `dds:DOMAIN` for a DDS source, otherwise the transport name.

### Text from the watched system (R965, R966, `release`)

Specified 2026-11-30 on the findings of the security review before the first public release. Every name in a snapshot
comes from a process on the network: node, topic, type, host and process names, and the property values a scan reads.
The decision is [ADR-107](../docs/decisions/ADR-107-names-print-escaped.md), proposed; it supersedes the sentence of
[ADR-029](../docs/decisions/ADR-029-ascii-output.md) that printed them as they came.

- `text.printable(text, keep_newline=True) -> str` writes each character outside printable ASCII, 0x20 to 0x7E, as an
  escape: an ASCII control character (0x00 to 0x1F, 0x7F) as `\xNN`, any other as `\uXXXX`, or as `\UXXXXXXXX`
  above U+FFFF, with lower-case hex digits. A newline stays as it is unless `keep_newline` is false. A backslash
  stays as it is. ESC prints as `\x1b`; `é` prints as `\u00e9`; a tab as `\x09`.
- `table` escapes each cell with `keep_newline=False` before it takes the column widths, so a table stays aligned and
  a name cannot start a new row.
- `cli.py` passes every text it prints, on standard output and standard error, through `printable`: the results of
  each command, the `roslurk: ` lines, the message of a `CliError`, and the traceback and line of an unexpected error.
  `server.run` passes its ready line and its warning through it, and `server.py` its line on a stopped recording.
  So a name escaped by `table` stays as it is, and a name outside a table is escaped once. `cli.say(text, err=False)`
  is the one writer of `cli.py`, beside `cli.warn(text)` for one line on standard error (R979).
- The log lines of roslurk's threads (`observer tick failed`, a tap's `no type from the writer of TOPIC`) go to
  standard error through one handler that `main` sets up with `logging.basicConfig`, whose formatter writes the
  message, and a traceback when there is one, through `printable`. A program that set up logging first keeps its own
  handlers.
- `messages.ascii_json(text) -> str` writes each character of a JSON text past `~` (0x7F and up) as a `\uXXXX`
  escape, a pair of surrogate escapes above U+FFFF, exactly as `json.dumps(ensure_ascii=True)` would have written the
  document: `json.dumps` escapes the characters below 0x20 already, and every other part of a JSON text is ASCII.
  `cli.py` prints every JSON document through it: `--json` of each command, `dump`, `watch --json` and
  `scan --json`. The documents parse back to the same values.
- The messages of `serve` to the page keep `ensure_ascii=False`, and so do the lines of `serve --record`: they are
  not printed to a terminal.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R965 | **Escaped names** (`release`). Every text that roslurk prints SHALL hold only printable ASCII and newlines, with each other character written as the escape of Design | F963 | built, passing (F963) 2026-11-30 |
| R966 | **ASCII JSON** (`release`). Every JSON document that the command line prints SHALL be ASCII and SHALL parse back to the same values | F964 | built, passing (F964) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F963 | a snapshot file whose names hold ESC (`/a\x1b[31mb`), a C1 character (U+009B), a newline, a tab, `é` and an emoji; `printable` alone | `ls --from`, `show` of the ESC node, the bare command, `graph`, `doctor`; a `--from` file whose name holds ESC and does not exist | every character of standard output and standard error is printable ASCII or a newline; `ls` shows `/a\x1b[31mb`, `\u009b`, `\x0a`, `\x09`, `\u00e9` and `\U0001f600`; the `ls` table's columns line up; `printable("\\x1b")` stays `\x1b` | R965 |
| F964 | the snapshot file of F963; the text `json.dumps(value, ensure_ascii=False)` of a value with every kind of character | `ls --json`, `show --json`, `dump` with `observe` stubbed; `ascii_json` of the text | ASCII only, `json.loads` gives the snapshot's names; `ascii_json` gives the bytes of `json.dumps(value, ensure_ascii=True)` | R966 |

### ls (R112 to R116)

Layout of `list_text(selection, index) -> str`:

- A section starts with a header line `NODES 5`, `TOPICS 3`, `SERVICES 2` or `ACTIONS 1`: the kind in capitals and the
  number of rows. Sections come in the order nodes, topics, services, actions. A kind with no entry has no section.
- Each row is indented by two spaces. The columns of one section form a table.
- Node row: node id; the process labels of its participants joined by `, `; the distinct vendors of its participants
  joined by `, `.
- Topic row: name; types joined by `, `; `PUBLISHERS -> SUBSCRIBERS`, each side a node list.
- Service row and action row: name; types joined by `, `; `CLIENTS -> SERVERS`, each side a node list.
- The text has no final newline. The command adds it.

`hidden_line(hidden)` returns `hidden: 1 topic, 14 services (--all shows them)` with only the kinds whose count is not
zero, and the empty text when every count is zero.

Real output, `find-and-look` step 2:

```text
$ pixi run roslurk ls --from tests/fixtures/snapshot_small.json
NODES 5
  /camera/driver        driver[1000] on fake-host    Fast DDS
  /demo/listener        listener[1002] on fake-host  Fast DDS
  /demo/talker          talker[1003] on fake-host    Fast DDS
  /perception/detector  detector[1004] on fake-host  Fast DDS
  /perception/tracker   tracker[1005] on fake-host   Fast DDS
TOPICS 3
  /camera/image_raw  sensor_msgs/msg/Image             /camera/driver -> /perception/detector
  /chatter           std_msgs/msg/String               /demo/talker -> /demo/listener
  /detections        vision_msgs/msg/Detection2DArray  /perception/detector -> /perception/tracker
hidden: 1 topic (--all shows them)
$ pixi run roslurk ls --from tests/fixtures/snapshot_300.json --type PointCloud2 | head -1
TOPICS 204
$ pixi run roslurk ls nosuch --from tests/fixtures/snapshot_small.json; echo "exit $?"
exit 1
```

### Summary and the bare command (R117, R119, R121)

```python
@dataclass(frozen=True)
class Summary:
    source: Source
    visible: Counts
    hidden: Counts
    processes: int                              # number of participants
    hosts: tuple[str, ...]                      # distinct known host names, sorted
    vendors: tuple[tuple[str, int], ...]        # (vendor, participant count), sorted by vendor
    groups: tuple[tuple[str, Counts], ...]      # (first-level namespace, visible counts), sorted by name
```

`summarize(snapshot, show_hidden=False)` takes the same flag as `select`. With the flag true, `hidden` is all zeros.

Group rule: a name with two or more `/` belongs to the group `/` plus its first part. Any other name belongs to the
group `/`. So `/chatter` is in `/`, and `/perception/detector` is in `/perception`. A group with all four counts at zero
is left out.

Layout of `summary_text(summary) -> str`:

```text
dds:0  3 nodes  14 topics  1 service  0 actions
3 processes on 1 host (robot)  Cyclone DDS 3
hidden: 7 topics, 14 services (--all shows them)

NAMESPACE  NODES  TOPICS  SERVICES  ACTIONS
/              3      11         1        0
/camera        0       3         0        0
```

- Line 1: the source label and the four visible counts, with two spaces between items.
- Line 2: `N processes on M hosts (A, B, C)` with the host names sorted. With more than three hosts, the list is the
  first three names and then `, ...`: `(A, B, C, ...)`. With no known host it is `N processes, host unknown`. Then two
  spaces and the vendors as `VENDOR COUNT` joined by `, `.
- Line 3: the hidden line. It is left out when empty.
- One blank line, then the group table.

The bare command prints the summary text. While the graph has at most `LIST_NODES = 12` visible nodes and `--json` is
absent, it then prints one blank line and the `list_text` of the visible selection
([ADR-032](../docs/decisions/ADR-032-summary-lists-small-graphs.md)).

Real output, `find-and-look` step 3:

```text
$ pixi run roslurk --from tests/fixtures/snapshot_300.json
fake  300 nodes  1000 topics  0 services  0 actions
300 processes on 1 host (fake-host)  Fast DDS 300

NAMESPACE      NODES  TOPICS  SERVICES  ACTIONS
/                  0    1000         0        0
/base             48       0         0        0
/diagnostics      48       0         0        0
/manipulation     48       0         0        0
/navigation       48       0         0        0
/perception       60       0         0        0
/simulation       48       0         0        0
```

### show (R118, R120, R122)

`describe(index, name, show_hidden)` finds every entry named exactly `name`. For a node, it also takes the topics,
services and actions that the node touches, without infrastructure unless `show_hidden` is true.

Layout of `detail_text(selection, name, index) -> str`. Blocks come in the order node, topic, service, action,
with one blank line between blocks. A section with no row is left out.

- Node block: `node NAME`. Then `  process  LABEL  VENDOR`, one line per participant. Then the sections `publishes`,
  `subscribes`, `serves`, `calls`, `action server`, `action client`, each header indented by 2 and each row by 4. A
  `publishes` row is one endpoint of this node: topic name, endpoint type, reliability, durability, `-> ` and the node
  list of the topic's subscribers. A `subscribes` row is the same with `<- ` and the publishers. A row of the other
  four sections is the name and the types.
- Topic block: `topic NAME`. Then `  type  TYPES`. Then the sections `publishers` and `subscribers`. Each row is one
  endpoint: node id or `?`, reliability, durability, process label.
- Service block and action block: `service NAME` or `action NAME`, then `  type  TYPES`, `  servers  NODE LIST`,
  `  clients  NODE LIST`.
- The rows of one section form a table. The `process` lines of a node block form one table too.
- From `release`, the facts of each participant's program follow its `process` line, indented by 4, while the
  snapshot holds a `local` section (Programs of local nodes, R929). A snapshot with none, such as
  `snapshot_small.json`, prints as before.
- Rows keep the order of the snapshot: topics, services and actions by name, endpoints by id.

`show` adds a leading `/` to a `NAME` that has none. Close names: the candidates are every node id and every topic,
service and action name of the snapshot, infrastructure included. The call is `difflib.get_close_matches(name,
candidates, n=5)` with its default cutoff. `show NAME --json` with no match prints the empty selection message and the
`nothing is named` line, and returns 1 (cost if wrong: a script gets both a document and a hint).

Real output, `find-and-look` step 3:

```text
$ pixi run roslurk show /perception/detector --from tests/fixtures/snapshot_small.json
node /perception/detector
  process  detector[1004] on fake-host  Fast DDS
  publishes
    /detections  vision_msgs/msg/Detection2DArray  reliable  volatile  -> /perception/tracker
  subscribes
    /camera/image_raw  sensor_msgs/msg/Image  reliable  volatile  <- /camera/driver
$ pixi run roslurk show chattr --from tests/fixtures/snapshot_small.json; echo "exit $?"
roslurk: nothing is named /chattr. Close names: /chatter
exit 1
```

### Empty graph (R123)

`warn_if_empty` checks whether the snapshot has no participant and no node. The bare command and `ls` then print the
hint on standard error and return 1. With `--json`, the command first prints its message: a summary with every count
at zero, or a selection with four empty lists. `show` has no empty-graph hint; it reports `nothing is named NAME.`

### env (R135)

`roslurk env ADDR` prints `export ROS_DOMAIN_ID=N`. If the address names interfaces, it also prints
`export CYCLONEDDS_URI=VALUE` (`export_line`), where `VALUE` is `shlex.quote` of the config that `dds_config` gives, and
one hint line on standard error: `roslurk: CYCLONEDDS_URI applies to shells that use rmw_cyclonedds_cpp`.

From `distros` on (R1004, [ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)) the
exported config is `shell_config(config)`: the same text without `<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay>`.
Cyclone DDS 0.10.5, which Humble, Iron, Jazzy and Kilted ship, stopped at that element with `unknown element`, and
`ros2 node list` then created no node (measured on Iron, Jazzy and Kilted, 2026-11-30). `roslurk dump`'s export
line is the same. When roslurk itself runs with such a `CYCLONEDDS_URI`, `pick_config` hands Cyclone the config
with the element back. Measured with the new lines: each distribution's own `ros2 node list` on
`rmw_cyclonedds_cpp` lists both nodes of a Cyclone system bound to `lo` (S1007, all six). Not covered: a system
started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. Under the env lines `ros2 node list` listed no node of it
on Iron, Jazzy and Kilted and the Fast DDS node only on Lyrical; with that variable in the shell and no
`CYCLONEDDS_URI` it listed both (Task 230).

- `env` checks the interfaces before it prints anything, so `eval "$(roslurk env 77:nosuch0)"` changes nothing. F142
  also asserts the empty standard output.
- `env` prints nothing about `RMW_IMPLEMENTATION` and nothing for Fast DDS shells. Those lines are untested
  ([ADR-033](../docs/decisions/ADR-033-env-prints-two-variables.md)). From `zenoh`, a `zenoh:` address prints
  `RMW_IMPLEMENTATION=rmw_zenoh_cpp` (R1127, [ADR-153](../docs/decisions/ADR-153-env-lines-for-a-zenoh-address.md)).
- `env` never prints `unset`. After `eval "$(roslurk env 72:lo)"`, a later `eval "$(roslurk env 77)"` changes the domain
  and leaves the old `CYCLONEDDS_URI` in the shell. The README names this limit.
- `VALUE` follows `interface_config` ([SPEC-observer.md](SPEC-observer.md)). With `lo` the config also has
  `<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay><SPDPInterval>1 s</SPDPInterval>`
  ([ADR-041](../docs/decisions/ADR-041-lo-keeps-pinging.md)).
- From `networks`, `env_text(address, environ) -> str` builds the standard output of `env`, and both `env` and the
  page's `GET /api/env` use it (R426). It raises `CliError` on an unknown interface before it builds anything.

Real output, `find-and-look` step 5, bench on domain 72 with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, host name
replaced. The hint line printed first because standard output was buffered into the capture file:

```text
$ pixi run roslurk env 72:lo
roslurk: CYCLONEDDS_URI applies to shells that use rmw_cyclonedds_cpp
export ROS_DOMAIN_ID=72
export CYCLONEDDS_URI='<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces></General><Discovery><ParticipantIndex>none</ParticipantIndex><MaxAutoParticipantIndex>32</MaxAutoParticipantIndex><Peers><Peer Address="localhost"/></Peers></Discovery></Domain></CycloneDDS>'
$ eval "$(pixi run roslurk env 72:lo)" && pixi run roslurk ls | head -3
NODES 2
  /listener  listener[996793] on robot  Cyclone DDS
  /talker    pid 996792 on robot        Fast DDS
```

### README (R136, R45 of the `clickable-graph` slice)

The `find-and-look` slice created `README.md`, so R45 of the `clickable-graph` slice means editing that file, not
creating it. The README follows the owner's writing rules: short sentences, active voice, the answer first, each term
defined at its first use. It states:

- that roslurk only listens, and that it joins a domain as a read-only DDS participant;
- that `scan --passive` only listens. Joining a multicast group makes the kernel send an IGMP membership report, so the
  README says "roslurk sends no DDS packet", not "sends nothing" (cost if wrong: none; a stricter reading of "only
  listens");
- that `roslurk env` never unsets `CYCLONEDDS_URI`, so a shell keeps an interface choice until the user unsets it;
- what `scan` cannot hear: Fast DDS Discovery Server, shared-memory-only systems, Zenoh, and local systems of another
  user. From `zenoh` (R1129): Zenoh routers on other hosts or ports, in place of Zenoh. It says "tested on one host";
- the commands: `pixi install`, `pixi run roslurk scan`, `pixi run roslurk --on ADDR`, `ls`, `show`, `dump`, `env`,
  `serve`, and the two test commands; from `doctor`, `roslurk doctor` with its checks, `--fail-on error`, `--skip`,
  `--ignore` and its row in the exit-code table (R516 in [SPEC-doctor.md](SPEC-doctor.md));
- the browser page, written for R45 on 2026-11-21 in "Look at the graph in a browser": the build commands
  (`pixi install`, `pixi run web-install`, `pixi run web-build`), `serve --on ADDR --port 8767` with its real output
  line, the default port 8765 and the `foxglove_bridge` clash, that `serve` joins as one read-only participant and the
  page sends nothing back, what the page does and does not do, the fake source, and the bench on domain 71. The
  Contributing block adds `pixi run web-install` and the `env -u CYCLONEDDS_URI` advice for the slow tests.

The README scan example is one real run with both benches (71 and 72) up at once. The owner's live `dds:0` row is left
out, and `0, ` is cut from the listening line (cost if wrong: the example is trimmed, not a full capture).

F150 reads the subcommand names from `build_parser()` and asserts that `roslurk NAME` appears in the README for each,
that `--on 77`, `77:lo` and `dds:77:lo` appear, and that a table row exists for each exit code 0, 1 and 2.

### Trace: `graph`, `path`, `diff`, `watch`, `wait` (R701 to R710, R717 to R727, `trace`)

Specified 2026-11-29 on the owner's six answers ([ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md)
to [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)) and spike 7
([../docs/research/spikes.md](../docs/research/spikes.md)); built 2026-11-29. `graph` and `path` print who feeds what.
`diff`, `watch` and `wait` report what changed. The change record itself, `changes.py`, the `changes` message and
`feed.Follower` are in [SPEC-snapshot.md](SPEC-snapshot.md) (R711 to R716). No command here subscribes to a topic,
and none opens a tap ([ADR-001](../docs/decisions/ADR-001-observe-only.md)).

Every example below marked "expected" is the output of the spec writer's prototype (`spikes/trace/proto.py` on the
branch `spike/trace`), not of product code. Its test checks it line for line.

| Term | Meaning |
|---|---|
| Link | Two nodes joined by one topic (publisher to subscriber) or one action (client to server) |
| Seed | A node that a `graph` pattern matches |
| Hop | One link. A node 2 hops downstream of a seed is reached over two links |
| Walk | The seeds, the nodes within the asked hops up and down, and the links between them |
| Path | A row of nodes in which each has a link to the next. No node is in it twice |
| Base | The graph `watch` holds when its first `--seconds` end |
| There | A name `wait` asks for is there when a node has that id, or a topic of that name has a publisher, or a service or action of that name has a server |

Facts the design rests on:

| Fact | Tag |
|---|---|
| On the 300-node fixture a breadth-first search finds the 9 shortest paths between the two furthest nodes, 12 hops apart, in under 1 ms; a search for every path with no node twice found none in 5 s | measured 2026-11-29 (spike 7) |
| 288 of the fixture's 300 nodes sit on a cycle, and every other node is downstream of the median node. The fixture is denser than the owner's z1 sim | measured 2026-11-29 (spike 7); the z1 comparison is the plan's risk row, not measured here |
| The fixture holds 1749 links; the prototype built them in 2.7 ms and walked them all in 0.5 ms | measured 2026-11-29 (spike 7) |
| Each ROS node writes and reads `/parameter_events` and writes `/rosout`, so N nodes give N x N links through `/parameter_events` | measured on 2 bench nodes 2026-11-29 (spike 7); 90 000 at 300 nodes is computed |
| A Fast DDS node's name arrived 3.1 s after its endpoints at the first start of a run | measured 2026-11-29 (spike 7), one run |
| A hard-killed node leaves the graph late: 20.1 s for Fast DDS, 10.0 s for Cyclone DDS | measured 2026-11-29 (spike 7); C1 |
| `finding_detail` builds an endpoint table of the whole snapshot for each finding, and `list_text` and `detail_text` each build a participant table | read in `src/roslurk/doctor.py:168`, `src/roslurk/text.py:45`, `:101` |

#### Index (R701, R726)

`query.py` gets one index of a snapshot, built once and read by every command that looks things up (item P17 of
[../docs/research/groundwork/audit-python.md](../docs/research/groundwork/audit-python.md)).

```python
@dataclass(frozen=True)
class GraphIndex:
    snapshot: Snapshot
    participants: Mapping[str, Participant]     # by id
    nodes: Mapping[str, Node]                   # by id
    topics: Mapping[str, Topic]                 # by name
    endpoints: Mapping[str, Endpoint]           # by id: every writer and reader of every topic
    published: Mapping[str, tuple[str, ...]]    # node id -> the names of the topics it writes, sorted
    subscribed: Mapping[str, tuple[str, ...]]   # node id -> the names of the topics it reads, sorted

    def label(self, participant_id: str) -> str: ...   # its process label, or the first 8 characters of an unknown id

def index(snapshot: Snapshot) -> GraphIndex: ...
```

`index` reads the snapshot once. The index keeps the `snapshot` itself and four tables: `participants`, `nodes`,
`topics` and `endpoints`. `published` and `subscribed` hold no entry for an endpoint with no node. From R726,
`text.list_text`, `text.detail_text`, `query.describe` and `doctor.finding_detail` with its `detail_NAME` functions
take a `GraphIndex` in place of a snapshot or a participant tuple, and build no table of their own. Their output does
not change by one byte. `doctor_text` and `doctor_json` take the index too; their callers, `cmd_doctor` and the
server's `page_doctor_json`, build it once per snapshot. `query.py` may import `labels.py` for the process label.

#### Links and walks (R702, R703)

`trace.py` holds pure functions of one index. It imports `model` and `query` only.

```python
@dataclass(frozen=True)
class Link:
    kind: str                 # "topic" or "action"
    name: str                 # the topic or action name
    types: tuple[str, ...]    # the topic's or action's types
    source: str               # node id: a publisher, or an action client
    target: str               # node id: a subscriber, or an action server

@dataclass(frozen=True)
class Reach:
    id: str                   # node id
    up: int | None            # hops from the nearest seed, upstream; None when the walk did not reach it that way
    down: int | None          # the same, downstream

@dataclass(frozen=True)
class Step:
    link: Link
    up: int | None            # the hop this link is in, upstream; 0 inside the seeds; None when it is in none
    down: int | None          # the same, downstream

@dataclass(frozen=True)
class Walk:
    seeds: tuple[str, ...]    # node ids, sorted
    up: int | None            # the hops asked for; None for all
    down: int | None
    nodes: tuple[Reach, ...]  # the seeds and every node a step touches, sorted by id
    steps: tuple[Step, ...]   # in the order of `links`

def links(index: GraphIndex, show_hidden: bool = False) -> tuple[Link, ...]: ...
def walk(all_links: tuple[Link, ...], seeds: Collection[str], up: int | None, down: int | None) -> Walk: ...
```

**Links (R702, [ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md)).** A `Link` has a `kind`, a
`name`, its `types`, a `source` and a `target`. A `Step` is one `link` with its `up` and `down` hops; a `Walk` holds
its `seeds`, the asked `up` and `down`, its `nodes` (each a `Reach` with an `id`) and its `steps`.

- A topic gives one link per pair of a node that publishes it and a node that subscribes to it.
- An action gives one link per pair of a client node and a server node.
- A service gives no link. An endpoint with no node gives no link. A node gives no link to itself.
- While `show_hidden` is false, a link is left out when its topic or action is infrastructure, or when one of its
  two nodes is an infrastructure node (the infrastructure rule above).
- The result holds each link once, sorted by source, target, kind, name.

**Walk (R703).** `walk` searches breadth first from the seeds, downstream along the links and upstream against
them, each up to the asked hops, and visits each node once per direction.

- A link whose two ends are seeds is *inside*: `up` 0 and `down` 0.
- Any other link is in the downstream hop `d + 1` when its source is `d` hops downstream of a seed and `d` is less
  than `down`. It is in the upstream hop `u + 1` when its target is `u` hops upstream of a seed and `u` is less than
  `up`. A link may be in both.
- A link that is in no hop is not in the walk.
- A link from a walked node back to an earlier one is in the walk, so a cycle shows; the search does not follow it
  again.

#### `roslurk graph` (R704 to R707)

| Positional or option | Meaning |
|---|---|
| `[PATTERN]` | The seeds: the nodes whose id matches by the name rule of `ls`. With none, every node is a seed |
| `--up N`, `--down N` | Hops to walk from the seeds. `N` is a whole number from 0, or `all`. Both default to 1 |
| `--mermaid` | Print a Mermaid flowchart in place of the text |
| `--on ADDR`, `--from FILE`, `--seconds S`, `--json`, `--all` | The source options and the source rule; `--all` also walks the infrastructure links and takes infrastructure nodes as seeds |

- `--json` with `--mermaid` ends with `roslurk: give --json or --mermaid, not both` and exit 2, before the command
  observes.
- With no seed the command prints `roslurk: no node matches PATTERN.` on standard error, with up to five close node
  ids as `show` does, and returns 1. With no pattern and no seed, in a graph whose every node is hidden, the line is
  `roslurk: no node to show (--all shows hidden ones).` With `--json` it first prints a graph message with empty
  lists. An empty graph prints R123's line and returns 1; with `--json` the graph message comes first, as
  `print_answer` does for every command.
- Otherwise it returns 0, also when the seeds have no link.

**Text (R705).** `text.graph_text(walk, label, pattern) -> str`:

- Line 1: `LABEL  N nodes  N links  (SEEDS, up U, down D)`. `N nodes` counts `walk.nodes`, `N links` counts
  `walk.steps`. `SEEDS` is the seed's id for one seed and `PATTERN: N nodes` for more. With no pattern the bracket is
  `(every node)`. `U` and `D` are the asked hops, or `all`.
- Then one section per hop that has links, in this order: `UP n` down to `UP 1`, `INSIDE`, `DOWN 1` up to `DOWN n`.
  A section starts with its title and its link count: `UP 1  1 link`.
- Each row is indented by two spaces: source, `->`, target, name, types joined by `, `. An action's name cell starts
  with `action `. The rows of one section form a table.
- A section prints at most 20 rows, then `  ... N more (--json lists all)`.

Expected, `snapshot_small.json`; F705 checks each line for line:

```text
$ roslurk graph /perception/detector --from tests/fixtures/snapshot_small.json
fake  3 nodes  2 links  (/perception/detector, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
DOWN 1  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
$ roslurk graph /perception/tracker --up all --down 0 --from tests/fixtures/snapshot_small.json
fake  3 nodes  2 links  (/perception/tracker, up all, down 0)
UP 2  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
UP 1  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
$ roslurk graph /perception --from tests/fixtures/snapshot_small.json
fake  3 nodes  2 links  (/perception: 2 nodes, up 1, down 1)
UP 1  1 link
  /camera/driver  ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
INSIDE  1 link
  /perception/detector  ->  /perception/tracker  /detections  vision_msgs/msg/Detection2DArray
$ roslurk graph --from tests/fixtures/snapshot_small.json
fake  5 nodes  3 links  (every node)
INSIDE  3 links
  /camera/driver        ->  /perception/detector  /camera/image_raw  sensor_msgs/msg/Image
  /demo/talker          ->  /demo/listener        /chatter           std_msgs/msg/String
  /perception/detector  ->  /perception/tracker   /detections        vision_msgs/msg/Detection2DArray
```

On the 300-node fixture, `graph /simulation/unit1/node_210 --up 0 --down all` reaches all 300 nodes. The furthest node is 12 hops away, and the one link of hop 13 leads back to a walked node. The
prototype printed 197 lines.

**Graph message (R706).** `messages.graph_json(walk, source, pattern) -> str`:

| # | Key | JSON type | Meaning and rule |
|---|---|---|---|
| 1 | `type` | string | `"graph"` |
| 2 | `schema` | integer | 1 |
| 3 | `source` | Source object | The snapshot's source |
| 4 | `pattern` | string or null | The pattern as given |
| 5 | `up`, `down` | integer or null | The asked hops; null for `all` |
| 6 | `seeds` | array of string | `Walk.seeds` |
| 7 | `nodes` | array of Reach object | `id`, `up`, `down`; null for a direction that did not reach the node |
| 8 | `links` | array of object | The five fields of `Link`, then the step's `up` and `down` |

**Mermaid (R707).** `text.mermaid_text(walk) -> str` (idea 10 of
[../docs/research/landscape.md](../docs/research/landscape.md), U11):

- Line 1 is `flowchart LR`.
- Then one line per node of the walk, in id order: `  nI["ID"]`, with `I` counting from 0.
- Then one line per ordered pair of nodes and link kind, sorted by source id, target id and kind, so a pair's
  action line comes before its topic line: `  nA -->|"LABEL"| nB` for topics and
  `  nA -.->|"LABEL"| nB` for actions. `LABEL` is the link names, sorted and joined by `<br/>`. After five names it
  ends with `<br/>+N more`.
- When the walk holds more than 100 links, the command also prints one hint on standard error:
  `roslurk: N links; narrow the pattern or the hops for a readable diagram`.

Expected; F707 checks it line for line:

```text
$ roslurk graph /perception --mermaid --from tests/fixtures/snapshot_small.json
flowchart LR
  n0["/camera/driver"]
  n1["/perception/detector"]
  n2["/perception/tracker"]
  n0 -->|"/camera/image_raw"| n1
  n1 -->|"/detections"| n2
```

#### Paths and `roslurk path` (R708 to R710)

```python
PATHS_MAX = 1000    # paths that `shortest_paths` lists; `count` still holds them all

@dataclass(frozen=True)
class Paths:
    source: str
    target: str
    hops: int | None                        # the links of a shortest path; None when there is no path
    count: int                              # how many shortest paths there are
    paths: tuple[tuple[str, ...], ...]      # each a row of node ids from source to target; sorted; at most PATHS_MAX
    links: tuple[Link, ...]                 # every link between two neighbours of a listed path, in `links` order

def shortest_paths(all_links: tuple[Link, ...], source: str, target: str) -> Paths: ...
```

**Shortest paths (R708, [ADR-082](../docs/decisions/ADR-082-path-prints-every-shortest-path.md)).** One breadth-first
search from `source` gives each node's distance. A path is shortest when each of its nodes is one hop further than
the one before. `count` comes from adding up, per node, the paths that reach it, so it needs no list. The paths are
listed from the source, each node's next nodes in id order, so the listed ones are the first by name order. Two nodes
joined by several links are one hop. `source` equal to `target` gives 0 hops and one path of one node.

| Positional or option | Meaning |
|---|---|
| `FROM`, `TO` | Two node ids; a leading `/` may be left out, as for `show` |
| `--on ADDR`, `--from FILE`, `--seconds S`, `--json`, `--all` | The source options and the source rule; `--all` also follows the infrastructure links |

- A name that is no node ends with `roslurk: no node is named NAME.` on standard error, with up to five close node
  ids, and returns 1.
- With no path the command prints `roslurk: no path from FROM to TO.` on standard error and returns 1. When a path
  runs the other way, the line ends with ` There is one from TO to FROM.`
- With `--json` the paths message comes first in both cases.

**Text and message (R710).** `text.paths_text(found, label) -> str`:

- Line 1: `LABEL  FROM -> TO  N hops  N paths`.
- Then, per path, `PATH I` and a table indented by two spaces. Each row is a node, the names of its links to the
  next node, and their types. The names come in the order of `links`, and the types sorted and distinct; each list is joined by `, ` and ends
  with ` (+N)` after the third. An
  action's name starts with `action `. The last row is the target alone.
- After 20 paths: `... N more paths (--json lists up to 1000)`, where `N` is `count` minus 20.

Expected; F710 checks the first for line for line:

```text
$ roslurk path /camera/driver /perception/tracker --from tests/fixtures/snapshot_small.json
fake  /camera/driver -> /perception/tracker  2 hops  1 path
PATH 1
  /camera/driver        /camera/image_raw  sensor_msgs/msg/Image
  /perception/detector  /detections        vision_msgs/msg/Detection2DArray
  /perception/tracker
$ roslurk path /perception/tracker /camera/driver --from tests/fixtures/snapshot_small.json; echo $?
roslurk: no path from /perception/tracker to /camera/driver. There is one from /camera/driver to /perception/tracker.
1
```

`messages.paths_json(found, source) -> str`: `type` `paths`, `schema` 1, `source`, then `from`, `to`, `hops`,
`count`, `paths` (arrays of node ids) and `links` (Link objects), in this order. `hops` is null with no path.

#### Change text (R717)

`text.change_lines(changes, old, new, verbose=False) -> list[str]` turns listed changes
([SPEC-snapshot.md](SPEC-snapshot.md), R713) into lines. `old` and `new` are the two snapshots, which give the
process labels. It leaves out `changes.folded(changes)` unless `verbose`. The lines form one table; a row has fewer
cells where it has no node or no detail.

| Change | Cells |
|---|---|
| A node `added` or `removed` | `+ node` or `- node`; the node id; then one cell: the process labels of the node's participants, joined by `, `, read from the node in the snapshot that holds it (`new` when added, `old` when removed), not from the change's value, which is empty without `processes`; then two spaces and, unless `verbose`, its folded links counted as `(N pub, N sub, N server, N client)`, with each zero part left out and the bracket left out when all are zero |
| A node `changed` | `~ node`; the node id; one text by the table of [ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md): `restarted: OLD -> NEW`, `second process: NEW`, `process added: NEW` or `process gone: OLD` |
| A publisher or subscriber link `added` or `removed` | `+ pub`, `- pub`, `+ sub` or `- sub`; the topic name; the node id, or `?` for none; the distinct `RELIABILITY DURABILITY` pairs of its endpoints, joined by `, ` |
| A publisher or subscriber link `changed` | `~ pub` or `~ sub`; the topic name; the node id or `?`; for each of type, reliability and durability that differs, `OLD -> NEW`, the distinct values of a side joined by `/` in the order of the fact's value. Two such parts are one cell, with two spaces between them. When only the number of endpoints differs: `N endpoints -> M endpoints`, with `endpoint` for 1 |
| A server or client link | `+ server`, `- server`, `+ client` or `- client`; the service or action name; the node id; `action` for an action, nothing for a service |
| A topic, service or action `changed` | `~ topic`, `~ service` or `~ action`; the name; `types: OLD -> NEW`, each side joined by `, ` |
| A topic, service or action `added` or `removed`, with `verbose` | `+ topic` and so on; the name; its types joined by `, ` |

A participant id that neither snapshot holds prints as its first 8 characters. Expected, from hand-built snapshots;
F717 checks each line:

```text
+ node  /demo/late_node  late_node[1001] on fake-host  (1 sub)

~ pub  /camera/image_raw  /camera/driver       reliable -> best_effort
- sub  /detections        /perception/tracker  reliable volatile
+ sub  /detections_raw    /perception/tracker  reliable volatile

~ node  /perception/detector  second process: detector[4567] on fake-host
~ node  /perception/detector  process gone: detector[1004] on fake-host
~ node  /perception/detector  restarted: detector[1004] on fake-host -> detector[4567] on fake-host
```

The first block with `verbose`:

```text
+ node  /demo/late_node  late_node[1001] on fake-host
+ sub   /chatter         /demo/late_node               reliable volatile
```

#### `roslurk diff` (R718, R719)

| Positional or option | Meaning |
|---|---|
| `OLD` | A saved snapshot; `-` for standard input |
| `[NEW]` | A second saved snapshot. With none, the new side is the live graph of `--on ADDR`, watched for `--seconds` |
| `--processes` | Also compare each node's processes. Off by default: two launches differ in every process |
| `-v`, `--verbose` | Print every change; fold nothing |
| `--json` | One `changes` message |
| `--all` | Also list the changes on infrastructure names |

- Each file is read as the source rule reads `--from`: a fault gives `cannot read a snapshot from NAME: ERROR` and
  exit 2. `-` for both files, and `--from` in any place, end with exit 2: `only one of OLD and NEW may be '-'`, and
  `diff takes its snapshots as OLD and NEW; --from does not apply`.
- The command lists `changes.listed(changes.diff(old, new, processes), show_hidden)`.
- Text: line 1 is `OLDLABEL -> NEWLABEL  N added  N removed  N changed`, the counts of the listed changes, folded
  ones included. Then the lines of `change_lines`. Then, when the infrastructure rule hid some:
  `hidden: N changes (--all shows them)`, with the singular for 1.
- `--json`: `changes_json` of the listed changes. `time` is null when `NEW` is a file, and the time the watch ended
  when it is the live graph.
- A live `NEW` with no participant and no node prints R123's line on standard error, and the command goes on.

Exit codes ([ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)), which amend ADR-028 for this command
only:

| Exit code | Meaning |
|---|---|
| 0 | No listed change |
| 1 | At least one listed change |
| 2 | It could not run |

Expected: `before.json` is `snapshot_small.json`; `after.json` is the rewired snapshot of F712
([SPEC-snapshot.md](SPEC-snapshot.md)). F718 checks it line for line.

```text
$ roslurk diff before.json after.json; echo $?
fake -> fake  2 added  1 removed  1 changed
~ pub  /camera/image_raw  /camera/driver       reliable -> best_effort
- sub  /detections        /perception/tracker  reliable volatile
+ sub  /detections_raw    /perception/tracker  reliable volatile
1
$ roslurk diff before.json before.json; echo $?
fake -> fake  0 added  0 removed  0 changed
0
```

The first header counts 2 added: the subscriber link and the topic `/detections_raw`, whose line is folded.

#### `roslurk watch` (R720 to R722)

| Positional or option | Meaning |
|---|---|
| `[PATTERN]` | Print only the changes whose name or node matches, by the name rule of `ls` |
| `--on ADDR` | The system to watch |
| `--seconds S` | How long to watch before the base is taken (default 4) |
| `-v`, `--verbose` | Print every change; fold nothing |
| `--json` | One JSON document per line |
| `--all` | Also print the changes on infrastructure names |

`watch` follows [ADR-085](../docs/decisions/ADR-085-watch-settles-then-prints-changes.md). It opens the observer of
the address through `sources.open_observer`, inside a `feed.Follower`, and compares each new snapshot with the one
before it: `changes.listed(changes.diff(before, new), show_hidden, pattern)`.

1. For `--seconds` it takes snapshots and prints nothing. The newest snapshot at the end is the base.
2. It prints the base line: `LABEL  N nodes  N topics  watching since HH:MM:SS`. The counts are the base's nodes
   and topics that the infrastructure rule does not hide, or all of them with `--all`. When the base has no
   participant and no node, it also prints R123's line on standard error, and goes on.
3. For each later snapshot with at least one listed change, it prints the lines of `change_lines`, each after
   `HH:MM:SS` and two spaces. A snapshot with no listed change prints nothing.
4. It flushes standard output after the base line and after each snapshot's lines.

`HH:MM:SS` is the local clock time at which the snapshot came out of the `Follower`.
`text.clock_text(at)` writes it from a time in seconds since 1970, and `text.base_line(base, at, show_hidden)` writes
the base line. `cli.FOLLOW_THROTTLE` is the `Follower`'s throttle, 0.25 s; a test lowers it.

With `--json` (R721): line 1 is the base snapshot, `to_wire(base)`. Each later line is one `changes_json` of the
listed changes, with `time` the time the snapshot came out, and `hidden` the number of changes that pass the pattern
and that the infrastructure rule left out.

R722: `--from` in any place ends with `roslurk: watch reads a live system; --from does not apply` and exit 2, before
the command observes. `watch` ends by Ctrl-C, which stops the observer and ends the process by SIGINT (R602). A
closed pipe ends it with 0, by the rule for every command (Errors).

The shape of the output, for the two frames of `scenario_small.json`. The two clock times are illustrative; F720
checks the base line's text with a given time, and the change line with any time:

```text
fake  5 nodes  3 topics  watching since 14:02:01
14:02:03  + node  /demo/late_node  late_node[1001] on fake-host  (1 sub)
```

#### `roslurk wait` (R723, R724)

| Positional or option | Meaning |
|---|---|
| `NAME...` | One or more full names; a leading `/` may be left out |
| `--gone` | Wait until no name is there, in place of until every name is there |
| `--timeout S` | Give up after `S` seconds, counted from the start. With none, wait until Ctrl-C |
| `--on ADDR` | The system to watch |
| `--seconds S` | With `--gone` only: how long to watch before a name counts as gone (default 4) |

A name is *there* in a snapshot when a node has that id, or a topic of that name has at least one publisher, or a
service or an action of that name has at least one server. The infrastructure rule does not apply: `wait /rosout`
works.
`query.there(index, name) -> bool` holds this rule.

- Without `--gone`, `wait` returns 0 as soon as one snapshot holds every name. It does not wait out `--seconds`. It
  prints `there after S s` on standard output, `S` with one decimal.
- With `--gone`, `wait` first watches for `--seconds`, then returns 0 as soon as the newest snapshot holds none of
  the names. It prints `gone after S s`.
- When `--timeout` passes first, it prints `roslurk: still missing after S s: NAMES` on standard error, where `S`
  is the `--timeout` value with one decimal (with
  `--gone`: `still there after S s: NAMES`), the names in the given order joined by `, `, and returns 1.
- With `--gone`, a `--timeout` below `--seconds` ends with exit 2 before the command observes:
  `--timeout T is shorter than --seconds S; a name cannot be known gone sooner`, with `T` and `S` as short as they
  print (`1`, `4`, `0.5`).
- `--from` in any place ends with `roslurk: wait reads a live system; --from does not apply` and exit 2.

Exit codes ([ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md)): 0 the wait ended as asked, 1 the
timeout passed first, 2 it could not run. Ctrl-C ends it by SIGINT (R602).

#### README and field document (R725, R727)

The README (R725) gets one section per new command: `graph` with `--up`, `--down` and `--mermaid`; `path`; `diff`
with its exit codes and the CI line `roslurk diff golden.json`; `watch` with `--json` and the note that a time is
when roslurk saw the change, up to 20 s after a hard kill; `wait` with `--timeout` and `--gone`. Its exit-code table
gets one row for `diff`. F150 then names the five commands too.

F727 checks that this page names every field of `GraphIndex`, `Link`, `Reach`, `Step`, `Walk` and `Paths` in
backticks, as F22 does for the snapshot.

### Release: install, version and licences (R901, R903 to R910, `release`)

Specified 2026-11-30. This is the packaging half of `release`: `pip install roslurk` from PyPI gives a working tool,
the page included. The other half, PID and executable of local nodes, is the subsection Programs of local nodes
below (R928 to R930). The decisions are builder's
rulings, proposed and open for the owner:
[ADR-100](../docs/decisions/ADR-100-apache-2-0-and-version-0-1-0.md) (Apache-2.0, version 0.1.0, the notices),
[ADR-101](../docs/decisions/ADR-101-a-build-hook-puts-the-page-in-the-wheel.md) (how the page gets into the wheel) and
[ADR-102](../docs/decisions/ADR-102-release-build-from-pixi-and-trusted-publishing.md) (the build task and the
publish workflow). The server's side of the page is R902 in [SPEC-web.md](SPEC-web.md).

Terms: a **wheel** is the file pip installs; an **sdist** is the source archive that pip builds a wheel from when no
wheel fits. A **standard** build makes a file to install; an **editable** build makes a link to the checkout, which
is what `pixi install` does.

#### Files

| File | What it holds |
|---|---|
| `pyproject.toml` | The version, the PEP 639 `license` and `license-files`, the sdist allow-list, the hook's registration |
| `hatch_build.py` | `PAGE`, `PACKAGED_PAGE`, `PageMissing`, `page_files(root, target, version)` and the hook class `PageHook` (R903); `RAW`, `absolute_images(text)` and the metadata hook class `ReadmeHook` (R992) |
| `tools/check_dist.py` | `Layout`, `LAYOUTS`, `problems(names, kind, index_html)`, `read_archive(path)` and `check_dist(folder)`: the allow-lists of R904 |
| `tools/publish_snapshot.py` | `tree_problems(repo, home, host)`, `identity_problems(repo)`, `snapshot_commit(repo, remote, version)`, `publish(repo, remote, push, tag)` and `main`: the public commit of R987 |
| `tools/demo_systems.py` | `Node`, `Process`, `System`, `systems(faults)`, `child_env`, `discovery_server`, `run_process` and `main`: the mock systems of R989 |
| `tools/promo.py` | `Scene`, `SCENES`, `THEMES`, `busy_domains`, `media`, `record`, `encode`, `contact_sheet`, `arguments` and `main`: the recorder of R990 and R1092 |
| `web/promo/redact.ts` | `machineFacts`, `rulesOf`, `redact`, `leaks`, `unredactAddress`, `pruneScan` and `scanText`: the privacy filter of R990 |
| `web/promo/stage.ts`, `terminal.ts`, `scenes.spec.ts`, `playwright.config.ts` | The filter on the page's traffic, the caption bar, the pointer, the frames and the colours of each theme (`COLOURS`); the terminal page; one Playwright scene per GIF (R990, R1092) |
| `docs/media/*.gif`, `docs/media/dark/*.gif` | The light GIFs the README shows, one per scene (R990), and the dark set of the same scenes (R1092) |
| `tools/build_notices.py` | `npm_components`, `ros_components`, `licence_of_text`, `notices` and `main`: writes `THIRD_PARTY_NOTICES.md` (R906) |
| `LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` | The three licence files of R905 and R906 |
| `CHANGELOG.md`, `SECURITY.md`, `CONTRIBUTING.md` | The public files of R910 |
| `.github/workflows/ci.yml`, `.github/workflows/publish.yml` | The two workflows of R909 |
| `src/roslurk/cli.py` | Also the `--version` option (R901) |
| `tests/test_release.py` | F901 to F907, F909, F910 |

#### Version (R901)

`roslurk --version` prints `roslurk X.Y.Z` on standard output and exits 0. It reads the number from the metadata of
the installed distribution, with `importlib.metadata.version("roslurk")`, so `pyproject.toml` holds the only copy.
The option imports `importlib.metadata` only when it is given: that import takes 22 ms, half as long as every
import of `cli.py` together (44 ms; `python -X importtime`, 2026-11-30). Like `--help`, it ends the process from
inside the parser. With no installed distribution it prints `roslurk unknown` (Builder's rules).

#### The page in the wheel (R903)

`hatch_build.py` is a hatch build hook, registered under `[tool.hatch.build.hooks.custom]`, so hatchling runs it for
the wheel and for the sdist. `page_files(root, target, version)` returns what the build adds:

| `target` | `version` | Returns | So that |
|---|---|---|---|
| `wheel` | `standard` | `{root/web/dist: "roslurk/web"}` | an installed `serve` finds the page beside `server.py` (R902) |
| `sdist` | `standard` | `{root/web/dist: "web/dist"}` | the wheel build from the unpacked sdist finds the page where a checkout has it |
| `wheel` | `editable` | `{}` | `pixi install` works before the page is built, and the checkout's `web/dist` is served |

A standard build with no `web/dist/index.html` raises `PageMissing`, whose one line names `pixi run web-build`. The
hook writes the mapping into `build_data["force_include"]`, which also takes files that git ignores.

#### What the two files hold (R904)

`tools/check_dist.py DIR` reads the one wheel and the one sdist in `DIR` and exits 1 with one line per problem.
`ROOT` is `roslurk-VERSION` and `INFO` is `roslurk-VERSION.dist-info`.

| File | Allowed paths | Required |
|---|---|---|
| wheel | `roslurk/*.py`, `roslurk/ros_msgs.json.gz`, from R1075 `roslurk/demo/turtlesim.json`, `roslurk/demo/amr.json` and `roslurk/demo/samples/*.cdr`, `roslurk/web/index.html`, `roslurk/web/assets/*`, `INFO/METADATA`, `INFO/WHEEL`, `INFO/RECORD`, `INFO/entry_points.txt`, `INFO/licenses/{LICENSE,NOTICE,THIRD_PARTY_NOTICES.md}` | `roslurk/web/index.html`, each `assets/` file that `index.html` names, one `roslurk/web/assets/elk-worker.min-*.js`, from R1052 one
`roslurk/web/assets/FONT-*.woff2` for each of the six font files of [SPEC-web.md](SPEC-web.md), the three licence files, `roslurk/ros_msgs.json.gz`, from R1075 `roslurk/demo/turtlesim.json` and `roslurk/demo/amr.json`, the modules `__init__.py`, `cli.py` and `server.py`, and the four `INFO` files |
| sdist | `ROOT/PKG-INFO`, `ROOT/pyproject.toml`, `ROOT/README.md`, `ROOT/hatch_build.py`, `ROOT/.gitignore`, `ROOT/{LICENSE,NOTICE,THIRD_PARTY_NOTICES.md}`, `ROOT/src/roslurk/*.py`, `ROOT/src/roslurk/ros_msgs.json.gz`, `ROOT/src/roslurk/demo/...` as in the wheel, `ROOT/web/dist/index.html`, `ROOT/web/dist/assets/*` | the same files at their sdist paths, with `PKG-INFO`, `pyproject.toml`, `README.md` and `hatch_build.py` in place of the `INFO` files. `.gitignore` is allowed and not required |

The sdist allow-list in `pyproject.toml` stays `only-include = ["src"]`. hatchling adds `pyproject.toml`,
`hatch_build.py`, `.gitignore` and the licence files by itself; the hook adds the page. The allow-list also names
`README.md`: hatchling adds no readme that a metadata hook sets (R992).

#### Licence files (R905) and notices (R906)

- `LICENSE` is the Apache-2.0 text, byte for byte (SHA-256
  `cfc7749b96f63bd31c3c42b5c471bf756814053e847c10f3eb003417bc523d30`).
- `pyproject.toml`: `license = "Apache-2.0 AND BSD-3-Clause AND EPL-2.0 AND ISC AND MIT AND OFL-1.1"`, the
  licences of every file in the wheel (`OFL-1.1` from R1052: the page's two fonts), and `license-files = ["LICENSE", "NOTICE", "THIRD_PARTY_NOTICES.md"]`. The build backend is
  `hatchling>=1.27`, the first with PEP 639.
- `NOTICE` names the product, the holder line "Copyright 2026 The roslurk authors", the notices file, and the two
  runtime dependencies that pip installs and the wheel does not hold.
- `THIRD_PARTY_NOTICES.md` is written by `pixi run -e msgdb notices`, which runs `tools/build_notices.py` in the
  `msgdb` environment after `pixi run web-install`. Its inputs and rules:

| Part | Read from | Rule |
|---|---|---|
| The npm components | every entry of `web/package-lock.json` with no `dev` flag | name, version and declared licence from the lock file; the source from `repository` of the package's own `package.json`, and the lock file's `resolved` URL |
| The fonts (from R1052) | `FONTS` in the script, and each font's licence text in `web/src/fonts/` | one row each in the page's table, as an npm component: the package the files were copied from, its version and declared licence, the package's repository and its npm file; the copyright lines of its licence text. A line that starts with the OFL's term `Copyright Holder` is no copyright line. The OFL text holds the MIT phrase, so `licence_of_text` tries OFL-1.1 first |
| An npm copyright line | the package's licence file in `web/node_modules` | each line that starts with `Copyright`, `(c)` or the copyright sign, as written; none found: "copyright the package's authors" |
| A dual licence | `CHOSEN` in the script | `elkjs`: EPL-2.0. A declared licence with ` OR ` and no entry stops the script |
| The message packages | the package names of the types in `ros_msgs.json.gz` | from the database's `packages` (R1006 in [SPEC-web.md](SPEC-web.md)): the version in each distribution, written as `4.9.2 (Humble); 5.3.8 (Jazzy)` with equal versions joined; the licence names, which must be the same in every distribution; the newest distribution's `repository` or `website` URL when given, and always `https://index.ros.org/p/PKG/`; "copyright the package's authors". Before `distros` these came from the `msgdb` environment's `package.xml` files |
| The licence texts | the npm licence files, the fonts' licence texts, and `LICENSE` for Apache-2.0 | one section per distinct text. Two texts are one when they are equal after the copyright lines and a title line are left out, the case is folded and everything but letters and digits is dropped. A text that `licence_of_text` cannot name stops the script |
| `elkjs` | a fixed paragraph | it is distributed under EPL-2.0, unmodified, as `assets/elk-worker.min-*.js` and inside the main script; its source is `https://github.com/kieler/elkjs` at the tag of its version, compiled from `https://github.com/eclipse-elk/elk` |

The file is the same bytes for the same inputs. It is committed, and the wheel and the sdist carry it as a licence
file. The notices tell the truth where two sources differ: `md5-typescript` declares ISC and ships the MIT text, so
its row gives both.

#### README (R907)

The README is also the page of the project on PyPI, which resolves no relative link. An image is the exception: the
README names it by its path, and the build gives PyPI the full URL (R992, [ADR-127](../docs/decisions/ADR-127-readme-images-by-path-full-urls-in-the-package.md)). Its first section is
`## Install`: `pip install roslurk`, the `pipx` and `uvx` one-liners, Python 3.12 or 3.13 (R971), Linux only (`scan` runs
`ss` and `ip`), and the note on `cyclonedds`: PyPI has wheels of 11.1.0 for Linux x86_64, macOS and Windows and none
for Linux aarch64, where pip builds it from source and needs the Cyclone DDS C library. The pixi commands stay as
the "from source" path. Every link to a file of the repository is
`https://github.com/mn297/roslurk/blob/main/PATH`, or `/tree/main/PATH` for a folder. The footer names the licence
and says that roslurk is not affiliated with or endorsed by Open Robotics, and that ROS is a trademark of Open
Robotics. The examples keep their `pixi run` prefix, the form of a checkout; the Install section says to leave it
out with an installed roslurk.

#### The build task (R908) and the workflows (R909)

`pixi run -e release build` runs, in order: `rm -rf dist`; `web-build`; `python -m build --no-isolation --outdir
dist`, which writes the sdist and builds the wheel from the unpacked sdist; `python -I tools/check_dist.py dist`;
`twine check --strict` on both files. The `release` environment is the default one plus `python-build` and `twine`.

`.github/workflows/ci.yml` runs on a push to `main` and on a pull request: `pixi run test`, `pixi run web-install`,
`pixi run web-test`, `pixi run web-build`, `pixi run -e release build`. `.github/workflows/publish.yml` runs on a tag
`v*`: one job checks the tag against the version of `pyproject.toml`, runs the build task and uploads `dist/` as an
artifact; a second job, with `id-token: write` and the environment `pypi`, hands the artifact to
`pypa/gh-action-pypi-publish`. Neither workflow reads a secret.

#### Public files (R910)

`CHANGELOG.md` has one entry per version, the newest first; the 0.1.0 entry lists every command. `SECURITY.md` asks
for reports through GitHub's private vulnerability reporting. `CONTRIBUTING.md` points at `CONSTRAINTS.md` and the
specs in `spec/` (from the release audit; before, at `START-HERE.md`, the builders' status log, which neither public
file names now). No file of the release holds an e-mail address other than `mn297@users.noreply.github.com`; the
notices file is the exception, because it copies the copyright lines of other projects.

#### Programs of local nodes (R928 to R930)

Specified 2026-11-30. The rulings are [ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md)
to [ADR-105](../docs/decisions/ADR-105-program-checked-by-process-name.md), proposed. What roslurk reads and keeps is
R924 to R927 of [SPEC-observer.md](SPEC-observer.md); the `local` section is R921 of
[SPEC-snapshot.md](SPEC-snapshot.md). The PID already shows in every process label.

**Observe (R928).** Every command that reads a live system through `cli.observe` gets the `local` section of this
host: the bare command, `ls`, `show`, `doctor`, `dump`, `graph`, `path` and `diff` with one live side. `dump`
writes it. `--from` reads a file's section as it is: roslurk never reads `/proc` for a saved snapshot. `watch` and
`wait` read none (R923 of SPEC-snapshot).

**show (R929).** Under each `process` line of a node block, while the snapshot holds a `local` section,
`programs.program_rows(participant, local)` gives the rows of that participant, which form one table indented by 4:

| The snapshot holds | Rows |
|---|---|
| a kept program | `executable  EXE` when `exe` is not null; `command  WORDS` when `argv` is not empty and differs from `[exe]`, where WORDS is `shlex.join(argv)` |
| no kept program, and the participant's `host` is null | `executable  not read: no host name` |
| no kept program, and another `host` | `executable  not read: not on HOST`, HOST being `local.host` |
| no kept program, and no `pid` | `executable  not read: no PID` |
| no kept program for a local participant | `executable  not read: /proc/PID is gone, closed, or runs another program` |
| no `local` section | no row |

Every row is ASCII: the program texts are escaped when read (R924). Expected text, F929's snapshot: the small
fixture with a `local` section on `fake-host` that keeps the talker's C++ program and the listener's Python one, and
the detector's participant moved to the host `robot`. Not measured on a live system:

```text
node /demo/talker
  process  talker[1003] on fake-host  Fast DDS
    executable  /opt/ros/jazzy/lib/demo_nodes_cpp/talker
  publishes
    /chatter  std_msgs/msg/String  reliable  volatile  -> /demo/listener

node /demo/listener
  process  listener[1002] on fake-host  Fast DDS
    executable  /usr/bin/python3.12
    command     /usr/bin/python3 /opt/ros/jazzy/lib/demo_nodes_py/listener
  subscribes
    /chatter  std_msgs/msg/String  reliable  volatile  <- /demo/talker

node /perception/detector
  process  detector[1004] on robot  Fast DDS
    executable  not read: not on fake-host
```

(The detector's block goes on with its topics, as F126 prints them.)

**The whole command line on request (R930).** `roslurk show NAME --cmdline` keeps every word of each local
command line, cut to 512 characters, in the snapshot it prints from
([ADR-104](../docs/decisions/ADR-104-program-words-by-default.md)). `read_source` passes `cmdline=True` to
`observe` only for it, and calls `observe` with three arguments otherwise. With `--from` the option changes nothing.
`show --json` prints a selection, which holds no program. No other command takes the option.

#### Requirements and tests of `release`

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R901 | **Version.** When `roslurk --version` runs, roslurk SHALL print `roslurk X.Y.Z` on standard output, with the version of the installed distribution, and exit 0 | F901 | built, passing |
| R903 | **Page in the wheel.** A standard wheel SHALL hold the built page as `roslurk/web`, and an sdist SHALL hold it as `web/dist`. If `web/dist/index.html` is missing, then a standard build SHALL fail. An editable build SHALL add no page and SHALL NOT need one | F903; the build check | built, passing (2026-11-30; Verification of `release`) |
| R904 | **Nothing else.** `tools/check_dist.py` SHALL exit 1 when the wheel or the sdist lacks a required file or holds a path outside its allow-list | F904; the build check | built, passing (2026-11-30); the six font files required from R1052, 2026-12-01 |
| R905 | **Licence files.** `LICENSE` SHALL be the unmodified Apache-2.0 text. `pyproject.toml` SHALL name the licence of the whole wheel as one SPDX expression, and SHALL list `LICENSE`, `NOTICE` and `THIRD_PARTY_NOTICES.md` as licence files | F905 | built, passing (2026-11-30) |
| R906 | **Notices.** `THIRD_PARTY_NOTICES.md` SHALL name every production package of `web/package-lock.json`, from R1052 each font the page ships, and every package of the message database, each with its version, its licence and its source; SHALL hold each distinct licence text once; and SHALL say that `elkjs` is distributed under EPL-2.0, with its source | F906 | built, passing (2026-11-30): 34 npm packages, 40 message packages, 5 texts, 44 810 bytes; `pixi run -e msgdb notices` wrote the same SHA-256 twice. Open: the upstream licence files of the message packages (Task 193) |
| R907 | **README.** The README's first section SHALL be `Install`, with the `pip`, `pipx` and `uvx` lines, the Python version and the `cyclonedds` note for Linux aarch64. It SHALL hold no relative link; an image names a file of the tree by its path (R992). It SHALL state that roslurk is not affiliated with or endorsed by Open Robotics | F907, F150 | built, passing (2026-11-30); `twine check --strict` renders it. Not seen on PyPI yet (Task 191) |
| R1008 | **Distributions in the README** (`distros`). The README SHALL hold a section `Supported ROS 2 distributions` with one table row per distribution (Humble, Iron, Jazzy, Kilted, Lyrical, Rolling) and RMW vendor (Fast DDS, Cyclone DDS), the date of the measurement, what is not supported (`rmw_zenoh`, Connext, a Discovery Server) and the command that runs the checks again. A paragraph that names `ROS_AUTOMATIC_DISCOVERY_RANGE` SHALL also name Humble's `ROS_LOCALHOST_ONLY` | F1008 | built, passing (F1008) 2026-11-30 |
| R908 | **Build task.** `pixi run -e release build` SHALL build the page, the sdist and, from the sdist, the wheel; run `tools/check_dist.py` and `twine check`; and fail when one of them fails | the build check, the install check | built; both checks pass (Verification of `release`, 2026-11-30) |
| R909 | **Workflows.** A CI workflow SHALL run the fast tests, the web unit tests, the web build and the build task. A publish workflow SHALL run on a version tag, build with the same task and upload with trusted publishing, with no stored token | F909; the first run on GitHub (open) | written, not run: F909 passes on the text, both files parse as YAML, and each command a step runs passes on the checkout (2026-11-30). Open: the first green CI run (Task 186) and the first publish run (Task 191) |
| R928 | **Observe** (`release`). `cli.observe` SHALL return the snapshot with the `local` section of `host.processes_of(observer)`, read after the observer stopped | F928 | built, passing (F928) 2026-11-30 |
| R929 | **Program rows** (`release`). While the snapshot holds a `local` section, `detail_text` SHALL print under each `process` line of a node block the rows of Design (Programs of local nodes), and SHALL print none without that section | F929, F126 | built, passing (F929, F126) 2026-11-30 |
| R930 | **Command line on request** (`release`). `show --cmdline` SHALL keep every word of each local command line; no other command SHALL keep more than the program words | F930 | built, passing (F930) 2026-11-30 |
| R910 | **Public files.** The repository SHALL hold `CHANGELOG.md` with an entry for the current version and the name of every command, `SECURITY.md` and `CONTRIBUTING.md`. No release file but the notices SHALL hold an e-mail address other than the noreply one | F910 | built, passing (2026-11-30) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F901 | the installed distribution of the test environment | `main(["--version"])` | `SystemExit` with code 0; standard output is `roslurk ` plus `importlib.metadata.version("roslurk")` and a newline; the number equals the `version` of `pyproject.toml`; standard error is empty. Then, with `metadata.version` replaced by one that raises `PackageNotFoundError`: `roslurk unknown`, code 0 | R901 |
| F903 | a temp root, first with no `web/dist`, then with `web/dist/index.html` | `page_files(root, target, version)` for the three rows of the table above; `PageHook(root, ..., "wheel").initialize("standard", build_data)` | `PageMissing` for both standard builds while the page is missing, and its text names `pixi run web-build`; `{}` for the editable build both times; then the two mappings; `initialize` adds the mapping to `build_data["force_include"]` and keeps what was there; `pyproject.toml` registers the custom hook | R903 |
| F904 | name lists of a good wheel and a good sdist | `problems` on each; then with one path removed (`index.html`, an asset `index.html` names, the worker, from R1052 a font file, `NOTICE`, the database, `server.py`) or added (a `.map` file in `assets/` is allowed; `tests/test_cli.py`, `dds.json`, `web/node_modules/react/index.js`, `src/roslurk/web/index.html`, a folder inside `assets/`, a screenshot, `.claude/settings.json` are not) | no problem for the good lists; `KIND: missing: PATH` or `KIND: not allowed: PATH` for each bad one | R904 |
| F904, the files | a temp folder with a wheel of the good names and an sdist with one stray `dds.json` | `read_archive`; `check_dist(folder)`; then with the wheel deleted | the wheel's kind, names and `index.html`; return 1 with the `not allowed` line and `check_dist: 1 problem`, all ASCII; return 1 with `expected one wheel and one sdist` | R904 |
| F905 | the repository | read `LICENSE` and `pyproject.toml` | the SHA-256 above; `license` is the expression above; each `license-files` entry is a file; no `License ::` classifier; `requires` asks for `hatchling>=1.27` | R905 |
| F906 | the repository | read `THIRD_PARTY_NOTICES.md`, the lock file and the database | a row with the name and the version of each of the lock file's production packages; a row with the name of each package of the database's types, and its version where the database lists one; the package count, also in `NOTICE`; the sentence on `elkjs` and EPL-2.0 with both source URLs; a row for `@fontsource/inter` and `@fontsource/ibm-plex-sans` 5.3.0 (from R1052); one `text` block each for MIT, ISC, BSD-3-Clause, EPL-2.0, Apache-2.0 and, from R1052, OFL-1.1, which are the six terms of the `license` expression; `licence_of_text` names the six texts and returns `None` for another text | R906 |
| F906, the generator | a temp `web` folder with a lock file of two production packages and one `dev` package, their licence files and `package.json`; a temp `share` with two `package.xml`; a small database | `npm_components`, `ros_components`, `notices` | the two production packages with their versions, declared licences, sources and copyright lines; the two message packages, a doubled licence tag once; one MIT block for two wordings of the MIT text; the same text twice. `SystemExit` for a version that differs from the database's, for an unknown text, and for a dual licence with no choice | R906 |
| F907 | `README.md` | read it | the first `## ` heading is `Install`; that section holds `pip install roslurk`, `pipx run roslurk`, `uvx roslurk`, `Python 3.12`, `Linux`, `aarch64`, `### From source` and `pixi install`; every Markdown link target and every `src` or `href` starts with `https://`, `http://` or `#`; every image target is the path of a file of the tree; each link into the repository names a file with `blob/main/` or a folder with `tree/main/`, and that path exists; the file ends with the Open Robotics sentence, and links `LICENSE` and the notices; it links `CONTRIBUTING.md` and no `START-HERE` | R907 |
| F1008 | the README | read the section `Supported ROS 2 distributions`; read every paragraph outside a code block | a row for each of the six distributions with Fast DDS and one with Cyclone DDS; a date; the words `rmw_zenoh`, `Connext`, `Discovery Server`, both localhost variables and `pixi run test-distro`; no paragraph names the range variable without `ROS_LOCALHOST_ONLY` | R1008 |
| F909 | the two workflow files | read them as text | `ci.yml` runs `pixi run test`, `web-install`, `web-test`, `web-build` and `pixi run -e release build`; `publish.yml` starts on a pushed tag `v*`, holds the line that compares the tag with the version, the build task, `id-token: write` and the publish action; both install pixi with `locked: true`; neither holds `secrets.`, `password` or a `token:` key | R909 |
| F928 | `sources.open_observer` replaced by an observer that delivers one participant on `socket.gethostname()` with this test's PID and no process name, at once | `main(["dump", "--on", "71", "--seconds", "0"])`; then `observe` with `cmdline=True` | schema 2; `local.host` is the host name; one program whose `exe` is `os.path.realpath(sys.executable)` and whose `argv` holds the program words; with `cmdline`, `argv` equals the cut of every word of this process's `cmdline` | R928 |
| F929 | the snapshot of Design (Programs of local nodes); `snapshot_small.json` | `main(["show", NAME, "--from", path])` for the three nodes; `program_rows` of a participant with no host, one with no PID and a local one with no program | the three blocks of Design line for line; `not read: no host name`; `not read: no PID`; `not read: /proc/1003 is gone, closed, or runs another program`; the small fixture prints F126's text. Every character ASCII; no line ends with a space | R929 |
| F930 | `cli.observe` replaced by a recorder | `show /x --on 71 --cmdline`; `show /x --on 71`; `ls --on 71 --cmdline` | the first call passes `cmdline=True`; the second passes three arguments; the third exits 2 with an argparse error | R930 |
| F910 | the repository | read the three files, and scan the release files for e-mail addresses: the README, the three public files, `LICENSE`, `NOTICE`, `pyproject.toml`, `pixi.toml`, `hatch_build.py`, the two tools and the two workflows | the changelog's first `## ` heading is the version of `pyproject.toml`, and the changelog holds `roslurk NAME` for each command of `build_parser()`; `SECURITY.md` names private vulnerability reporting and the advisory URL of the repository; `CONTRIBUTING.md` links `CONSTRAINTS.md` and `spec/capability-map.md` and names no `START-HERE`; the only address found is the noreply one, and an action reference such as `setup-pixi@v0.9.6` is no address | R910 |

Checks that a fast test cannot make, run by the builder and recorded under Verification of `release` below:

- **The build check:** `pixi run -e release build` exits 0 and prints the file lists; with `web/dist` moved away it
  exits non-zero and writes no wheel.
- **The install check:** the wheel installs into a new virtual environment outside the checkout. From a folder that
  is not the checkout: `roslurk --version` prints the version; `roslurk ls /demo --from .../snapshot_small.json`
  prints the two nodes; `roslurk serve --source fake:.../scenario_small.json --port 8791` answers `GET /` with the
  built `index.html` and serves one asset.

#### Verification of `release`

Run by the builder on 2026-11-30, on Linux x86_64 with Python 3.12, hatchling 1.33.0, `build` 1.6.1 and twine 7.0.0.

| Check | Command | Result |
|---|---|---|
| The build check | `pixi run -e release build` | exit 0; `check_dist: 0 problems`; twine `PASSED` for both files |
| The wheel | `dist/roslurk-0.1.0-py3-none-any.whl` | 875 890 bytes, 43 files: 30 `roslurk/*.py`, `roslurk/ros_msgs.json.gz`, `roslurk/web/index.html`, four files in `roslurk/web/assets/` (`elk-worker.min-*.js`, `index-*.css`, `index-*.js`, `index.esm-*.js`), `METADATA`, `WHEEL`, `RECORD`, `entry_points.txt`, and `licenses/LICENSE`, `NOTICE`, `THIRD_PARTY_NOTICES.md` |
| The sdist | `dist/roslurk-0.1.0.tar.gz` | 872 450 bytes, 44 files: `PKG-INFO`, `pyproject.toml`, `README.md`, `hatch_build.py`, `.gitignore`, the three licence files, the 31 files of `src/roslurk/`, and the five files of `web/dist/` |
| The wheel from the sdist equals the wheel from the checkout | `python -m build --no-isolation --wheel`, then `sha256sum` | the same SHA-256 |
| pip builds the wheel from the sdist with no Node | `env -i PATH=EMPTY_DIR pip wheel --no-deps dist/roslurk-0.1.0.tar.gz`, in a virtual environment | `Successfully built roslurk`; the same SHA-256 again |
| No page, no build | `web/dist` moved away, then `python -m build --no-isolation` | exit 1, `hatch_build.py.PageMissing: .../web/dist/index.html is missing; build the page first: pixi run web-build`; no file written |
| An editable build needs no page | `web/dist` moved away, then `hatchling.build.build_editable` | a wheel of five files: the `.pth` file and the metadata |
| The install check, `--version` | `roslurk --version`, from a folder outside the checkout, in a new virtual environment with the wheel | `roslurk 0.1.0`, exit 0 |
| The install check, `ls` | `roslurk ls /demo --from .../tests/fixtures/snapshot_small.json` | `NODES 2`, `/demo/listener` and `/demo/talker`, exit 0 |
| The install check, `serve` | `roslurk serve --source fake:.../tests/fixtures/scenario_small.json --port 8791` | the ready line; `GET /` gives 392 bytes equal to the built `index.html`; the script, the style file and the worker file each answer 200 with the built file's bytes; Ctrl-C exits 0; no listener is left on 8791 |
| The metadata | `METADATA` of the wheel | `Metadata-Version: 2.5`, `License-Expression: Apache-2.0 AND BSD-3-Clause AND EPL-2.0 AND ISC AND MIT` (from R1052 `AND OFL-1.1`), three `License-File` lines. PyPI's upload code lists 2.5 among the versions it accepts (`warehouse/forklift/metadata.py`, read 2026-11-30) |

The build and the install check were run again on the last commit of the packaging half; the sizes are from that
run. The suites the workflows run passed on the checkout: `pixi run test` 269 passed, `pixi run web-test` 129
passed, `pixi run web-build` exit 0.

Not run: the two workflows, an upload, `pipx run roslurk` and `uvx roslurk` (they need the upload), an install on
Linux aarch64, macOS or Windows, the browser tests and the slow tests (another builder held their ports and DDS
domains on that day).

#### Builder's rules for `release`

The builder's rules, 2026-11-30, where the brief is silent. Each binds until the owner changes it. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| The holder line | `NOTICE` says "Copyright 2026 The roslurk authors"; no personal name is written | One line of `NOTICE` |
| `--version` with no installed distribution | It prints `roslurk unknown` and exits 0. This happens only when the source tree is on `PYTHONPATH` with no install | A script that parses the line gets a word, not a number |
| A plain `BSD` in a `package.xml` | The notices keep the word `BSD`; the licence expression counts it as `BSD-3-Clause` | A package under another BSD text lacks its text in the notices (Task 193) |
| The source of a message package with no URL | `https://index.ros.org/p/PKG/`, which answered 200 for `std_msgs` and `pal_statistics_msgs` and 404 for a made-up name on 2026-11-30 | A reader follows one more link to reach the repository |
| A URL of a `package.xml` that is dead | It is printed as declared, beside the ROS Index page. On 2026-11-30, 107 of the 108 source URLs of the notices answered 200; `gps_msgs` declares `https://github.com/swri-robotics/gms_umd`, which answered 404 | One dead link beside a live one |
| Which npm packages are "bundled" | Every lock-file entry without the `dev` flag: 34. Type-only packages (`@types/*`, `csstype`) are among them and add no code to the page | Eight or nine rows too many in the notices; none too few |
| The sdist's `.gitignore` | hatchling puts it in; it stays, because the wheel build from the sdist reads it | One 300-byte file in the sdist |
| `pip install` from a git checkout | It fails with the hook's line: a checkout has no built page | A user who installs from git must clone and use pixi |
| Which versions get security fixes | `SECURITY.md` says: the newest release | A user on an older release gets no fix; the owner may name more |
| The version of the actions and of pixi in the workflows | The newest tag of each action on 2026-11-30 (`actions/checkout@v7`, `prefix-dev/setup-pixi@v0.9.6`, `actions/upload-artifact@v7`, `actions/download-artifact@v8`, `pypa/gh-action-pypi-publish@release/v1`) and pixi 0.84.2, the version that wrote `pixi.lock`. The inputs used were read in each `action.yml` | A step fails at the first run; one line to change |
| Tests in CI | The fast tests, the web unit tests and the two builds. The slow tests need ROS nodes and multicast, the browser tests a Chrome install | A browser or DDS regression shows only on the owner's machine |

### Release audit: the command line (R971 to R973, R977 to R981, R984 to R986, `release`)

Specified 2026-11-30, on the findings of an independent audit of the merged release branch. The server and page
findings are R974 to R976, R982 and R983 in [SPEC-web.md](SPEC-web.md). The rulings are
[ADR-116](../docs/decisions/ADR-116-a-newline-in-a-name-prints-escaped.md) (newlines in values),
[ADR-117](../docs/decisions/ADR-117-the-announced-hash-picks-among-every-source.md) (definitions) and
[ADR-118](../docs/decisions/ADR-118-python-3-12-to-3-13-and-cyclonedds-11-1.md) (Python and `cyclonedds`), each
proposed and open for the owner.

**Python and `cyclonedds` (R971).** `pyproject.toml` asks for `requires-python = ">=3.12,<3.14"` and lists the
classifiers `Programming Language :: Python :: 3.12` and `:: 3.13`. Both `pyproject.toml` and `pixi.toml` ask for
`cyclonedds>=11.1,<11.2`: `dds_readers.py` patches a struct layout read on 11.1.0 only, and PyPI has 11.1.0 wheels
for CPython 3.10 to 3.13 only. The README's Install section says "Python 3.12 or 3.13" and gives a Python 3.14 user
the two lines that run roslurk on a 3.13: `uvx --python 3.13 roslurk scan`, which fetches one, and
`pipx install --python python3.13 roslurk`, which needs one installed.

**Fast tests in a ROS shell (R972).** An autouse fixture of `tests/conftest.py`, `no_ros_shell`, unsets
`AMENT_PREFIX_PATH`, `ROS_DISCOVERY_SERVER`, `ROS_DOMAIN_ID`, `ROS_AUTOMATIC_DISCOVERY_RANGE`, `ROS_LOCALHOST_ONLY`,
`CYCLONEDDS_URI` and `RMW_IMPLEMENTATION` (`tests.helpers.ROS_SHELL`) for every test with neither the `slow` nor the
`distro` mark. A slow test keeps them: S-tests hand the shell's values to the ROS nodes they start. A test that needs
one of them sets it with `monkeypatch`, as before. Measured before the fixture, in a shell with the seven set: 3 of
329 fast tests failed (F135, F324, F1005).

**`serve` cannot start (R973).** `server.listen(host, port)` binds and listens on one TCP socket per address that
`socket.getaddrinfo(host, port, AI_PASSIVE)` gives, as `aiohttp` would bind them: `SO_REUSEADDR` on, and
`IPV6_V6ONLY` on an IPv6 socket. `server.run` calls it first, prints the ready line with the port the first socket
holds, and hands the sockets to `web.run_app`. So the ready line comes only after the bind, and `--port 0` prints the
port the kernel gave. A failed bind raises `server.ListenFailed` with the line below, which
`cli.serve_until_stopped` turns into a `CliError`: one line and exit 2, with no traceback. A test that replaces
`server.run` binds nothing. `--port` takes 0 to 65535; argparse refuses any other number.

| Cause | `OSError` | Line after `roslurk: ` |
|---|---|---|
| The port is taken | `EADDRINUSE` | `port 8767 on 127.0.0.1 is in use; stop the program that holds it, or pass another --port` |
| The host is no address of this machine | `EADDRNOTAVAIL` | `--host 192.0.2.1 is no address of this machine` |
| The host name resolves to nothing | `socket.gaierror` | `--host NAME names no address: STRERROR` |
| Any other | any | `cannot listen on HOST port PORT: STRERROR` |
| The fake scenario cannot be read | `OSError`, `ValueError` | `cannot read the scenario PATH: ERROR` |

**Exit code past a closed pipe (R977).** When standard output closes early, as `roslurk diff a b | head -1` does,
roslurk points standard output at `/dev/null` and exits with the code of the answer it printed: `main` returns the
command's code when the command returned before the flush failed. A command whose answer is known before it prints,
`diff`, `doctor`, `scan` and every command of `print_answer`, also stores it as `args.answer` before it writes, and
`main` returns that when the write itself failed. With neither, the code is 0.

**`--history` with `--from` (R978).** `serve --from FILE` shows every frame of the recording, so it refuses
`--history` with the other options it refuses: `--from shows a recording; give no --on, --source, --record or
--history with it`, exit 2. `--history` defaults to None, which means `HISTORY_COUNT` for a live `serve`.

**A newline inside a value (R979, [ADR-116](../docs/decisions/ADR-116-a-newline-in-a-name-prints-escaped.md)).** Each
text function of `text.py` writes its lines through `lines_text(lines)`, which escapes each line with
`printable(line, keep_newline=False)` and joins them with newlines; `detail_text` joins its blocks with a blank line
after that. `base_line` and `listening_line` escape their one line the same way, and `watch` each change line. `cli.warn(text)` prints one escaped line on standard
error; every `roslurk: ` line of `cli.py` and the line of a `CliError` go through it, and `cmd_diff` joins its lines
with `lines_text`. Only the traceback of an unexpected error keeps its newlines. A newline or a carriage return inside
a node, topic, type, host or process name then prints as `\x0a` or `\x0d`, and no output line starts with text that
came from the network.

**Mermaid labels (R980).** `mermaid_text` writes each node name and each arrow label through `mermaid_label(text)`,
which writes `#` as `#35;` and then `"` as `#quot;`, Mermaid's entity codes. So `/a"b#c` prints as
`n0["/a#quot;b#35;c"]`, and a label cannot end before its closing quote.

**A scan that hears nothing (R981).** When `roslurk scan` finds no tranche, it prints one more line on standard error
after its text, and still exits 1. The README gives "The scan cannot hear" a heading of its own,
`### What the scan cannot hear`, so the line names a heading a reader finds:

```text
roslurk: heard no DDS system in 10 s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses
```

From `zenoh`, this line is the one of `scan --passive`; a scan that asked a Zenoh router starts it with `found no DDS
or Zenoh system` (R1131).

**`--scan-file` (R984).** `serve --scan-file PATH` shows a saved `roslurk scan --json` message in the systems list in
place of a scan. It is a seam for the browser tests (`web/e2e/servers.ts`), so `serve --help` does not list it; the
option still works.

**Disclosure (R985).** A snapshot that `dump` writes, a recording of `serve --record` and the page's snapshots carry
the host name of every participant, and from schema 2 the `local` section with this machine's host name and the
executable path of each local process. `SECURITY.md` says so under "What roslurk opens", and the README says it beside
its advice to save a snapshot.

**The first changelog entry (R986).** The changelog's first entry is headed by the version of `pyproject.toml` and a
date. The entry for 0.1.0 is headed `## 0.1.0 (2026-12-01)`, the day of its upload. It describes the release as it is, with no "no longer" and no "not released yet", and names the timeline
(`--history`, `--record`, `--from FILE`), the executables of local processes and the six distributions.

**Mock systems (R989).** The six systems differ in how a DDS peer finds them, so one `roslurk scan` shows each way.
`amr`, `cell` and `fleet` send multicast. `pendant` binds Cyclone DDS to `lo` on the cell's domain. `hil` starts every
process with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. The processes of `sorter` are Fast DDS clients of a Discovery
Server (`fast-discovery-server -i 0 -l 127.0.0.1 -p 11845`) that the command starts first: the scan names them and
cannot read them. Every process of `cell` runs Cyclone DDS. With a Fast DDS process in the cell the scan printed the
cell and the pendant as one row, `dds:42:IFACE,lo`, since the probe on `lo` reaches a Fast DDS process of the same
host; with Cyclone DDS only it prints `dds:42:IFACE` and `dds:42:lo`. A child that a signal ends, as with `kill -9`,
leaves the others running, so one process can be killed to watch the page mark it stale.

**The promo recorder (R990, [ADR-126](../docs/decisions/ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md)).**
`pixi run -e demo promo [SCENE ...]` records the README's GIFs. For each scene, `tools/promo.py` starts the scene's
mock systems, starts `roslurk serve` for a scene of the page, and runs the Playwright test of that name in
`web/promo/scenes.spec.ts`, which drives the real page in installed Chrome. The scene saves each frame that Chrome
paints as a PNG file with its time; ffmpeg makes `docs/media/SCENE.gif` from them, 1600 px wide, at the first of 12, 10
and 8 frames per second (then 1400 px wide) that gives at most 4 MB. `--base-domain N` moves the systems, `--lock FILE`
holds an exclusive lock on FILE while a scene's systems run, and `--max-load N` waits for a calm machine. The
recorder refuses a scene when a DDS process already holds the first participant port of a domain it needs.

The scenes are `graph`, `inspect`, `search`, `doctor`, `timeline`, `scan` and `cli`. A scene adds three things to
the page: a caption bar under it, a pointer that follows the mouse with a ripple on a click, and the filter.

The `graph` scene, the README's first GIF, adds a camera as well, on the owner's request of 2026-12-01 to open on
the whole tool and then show each part. It lays the page out 1800 CSS px wide and shrinks it into the frame with a
CSS transform on `#root`, so the whole page shows and its status bar reads whole. It then moves that transform, half
a second a move, and Chrome draws the text again at each new scale. The caption bar and the pointer sit outside
`#root` and keep their size. The scene runs on `amr`: it opens on the whole page, its 19 node cards fitted, the topic
table on and Inspect on `/joint_states`; it moves in on `sick_scan`, where a row lights `/scan` and its readers; on
the table, where `type:sensor_msgs` leaves 4 of 37 rows; on the live message and its definition; and back out to the
whole page. Chrome captures
2 device px per CSS px, and the caption bar and the terminal page use JetBrains Mono from the `demo` environment, under
a family name of the recorder's own (R993, [ADR-128](../docs/decisions/ADR-128-gifs-captured-at-2x-with-jetbrains-mono.md)). The
`cli` scene runs `roslurk scan`, `roslurk --on ADDR` and `roslurk doctor --on ADDR`, and replays their text in a page
that looks like a terminal.

The filter of `web/promo/redact.ts` gets every `/api/*` answer and every WebSocket message on its way to the page,
and every line of the `cli` scene. `page.route` hands a page a whole answer at once, so the scan that `serve`
streams goes through a relay in the recorder (`scanRelay`), which filters each JSON line as it comes; the rows then
fill the list while the scan runs, as they do without the recorder. `serve` and the `cli` scene run with
`ROS_DOMAIN_ID` set to the first mock domain, so the scan's quick look joins a mock domain and not domain 0. It replaces the host name with `robot-pc`, the user name with `ros`, the pixi
environment's path with `/opt/ros/jazzy`, the checkout's path with `/opt/roslurk`, the home directory with
`/home/ros`, the machine ID with zeros, each interface but `lo` with `eth0`, `wlan0` or `br0` and so on by its kind,
and each address with one of a documentation block (192.0.2.0/24, 2001:db8::/32). A name is replaced only as a whole
word. From a `scan` message, and from the text of `roslurk scan`, it keeps the tranches, the unread domains and the
Discovery Servers of the mock domains and drops the others, with a quick look at another domain. It reads the real values when a scene starts. After the
replacement, `leaks` looks for each real value of 4 characters or more anywhere in the payload, and for a shorter one
as a whole word; a hit stops the scene. A request of the page gets its real interface names back, so `serve` knows the
address of a clicked row.

#### Requirements and tests of the release audit

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R971 | **Python and `cyclonedds`.** `pyproject.toml` SHALL ask for Python `>=3.12,<3.14` with the 3.12 and 3.13 classifiers and for `cyclonedds>=11.1,<11.2`; `pixi.toml` SHALL ask for the same `cyclonedds`; the README's Install section SHALL say "Python 3.12 or 3.13" and what a Python 3.14 user runs | F971 | built, passing (F971) 2026-11-30; `pixi.lock` changed in the two lines of roslurk's own metadata. The built wheel installs and runs `--version` and `ls --from` on Python 3.12.16 and 3.13.18; pip on 3.14.10 refuses it: `requires a different Python: 3.14.10 not in '<3.14,>=3.12'` |
| R972 | **Fast tests in a ROS shell.** Each test with neither the `slow` nor the `distro` mark SHALL run with none of the seven variables of Design set | F972; the run with the variables set | built, passing (F972) 2026-11-30: `AMENT_PREFIX_PATH=/opt/ros/jazzy ROS_DISCOVERY_SERVER=127.0.0.1:11811 pixi run test` 330 passed, and with all seven set 330 passed |
| R973 | **`serve` cannot start.** If the port is taken, the host is no address of this machine or resolves to nothing, or the fake scenario cannot be read, then `serve` SHALL print one `roslurk: ` line of Design and exit 2 with no traceback. `serve` SHALL print its ready line only after its sockets are bound | F973 | built, passing (F973) 2026-11-30; the three failures also as `pixi run roslurk serve`: exit 2 and one line each |
| R977 | **Exit code past a closed pipe.** When standard output closes before roslurk ends, roslurk SHALL exit with the code of the answer it printed | F977 | built, passing (F977) 2026-11-30 |
| R978 | **`--history` with `--from`.** `serve --from FILE --history N` SHALL exit 2 with one line | F978 | built, passing (F978) 2026-11-30 |
| R979 | **A newline inside a value.** No line that roslurk prints on standard output or standard error, the traceback of an unexpected error excepted, SHALL start inside a value that came from the network or a file | F979 | built, passing (F979) 2026-11-30 |
| R980 | **Mermaid labels.** `graph --mermaid` SHALL write `#` as `#35;` and `"` as `#quot;` inside every label | F980 | built, passing (F980) 2026-11-30 |
| R981 | **A scan that hears nothing.** If `roslurk scan` finds no tranche, then it SHALL print the line of Design on standard error and exit 1 | F981 | built, passing (F981) 2026-11-30 |
| R984 | **`--scan-file`.** `serve --help` SHALL NOT list `--scan-file`, and `serve` SHALL still take it | F984 | built, passing (F984) 2026-11-30 |
| R985 | **Disclosure.** `SECURITY.md` and the README SHALL say that snapshots, `dump` output and recordings carry this machine's host name and the executable paths of its local processes | F985 | built, passing (F985) 2026-11-30 |
| R986 | **The first changelog entry.** The first entry SHALL be headed by the version of `pyproject.toml` and a date. The 0.1.0 entry SHALL be headed `0.1.0 (2026-12-01)`, SHALL NOT say "no longer" or "not released yet", and SHALL name `--history`, `--record`, `--from FILE`, the executables and each of the six distributions | F986 | built, passing (F986, F910) 2026-11-30 |
| R987 | **Public commit.** `tools/publish_snapshot.py REMOTE` SHALL make one commit of the tree of HEAD with the message `roslurk X.Y.Z`, whose parent is REMOTE's `main` or none, and SHALL add no commit when REMOTE's `main` has that tree. It SHALL push only with `--push` (to `refs/heads/main`), `--tag` (also to `refs/tags/vX.Y.Z`) or `--fresh`. With `--fresh` the commit SHALL have no parent and SHALL replace REMOTE's `main`, and the script SHALL refuse a REMOTE that holds a tag. It SHALL exit 1 and push nothing when a tracked file holds this machine's home directory or host name or a mail address outside its allow-list, when the checkout has uncommitted changes, or when the author or committer address is not a GitHub noreply address; a problem line SHALL name the file and the line and not the text found ([ADR-119](../docs/decisions/ADR-119-one-public-commit-per-release.md)) | F987 | built, passing (F987) 2026-11-30 |
| R988 | **Time budgets on a runner.** Each fast test named `test_cNNN` SHALL multiply its time budget by the fixture `budget_scale`, which is 1 or the number in `ROSLURK_BUDGET_SCALE`. The CI workflow and the publish workflow SHALL set the variable to 3 for the fast tests. A plain `pixi run test` keeps each budget as its spec states it ([ADR-120](../docs/decisions/ADR-120-time-budgets-scale-on-a-ci-runner.md)) | F988 | built, passing (F988) 2026-11-30 |
| R989 | **Mock systems.** `tools/demo_systems.py`, run as `pixi run -e demo demo [SYSTEM ...]`, SHALL start `rclpy` nodes that stand for six systems and stop them all on Ctrl-C: `amr` on the base domain (41), `cell` on base + 1, `fleet` on base + 2, `pendant` on base + 1 with Cyclone DDS bound to `lo`, `hil` on base + 3 with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`, and `sorter` on base + 4, whose processes SHALL run Fast DDS as clients of a Discovery Server that the command starts on UDP port 11845. Every process of `cell` SHALL run Cyclone DDS. No child SHALL get a discovery variable of the calling shell. A system without `--faults` SHALL hold no duplicate node name, no topic with two types, no reliable reader of a best-effort writer, and no client without a server except in `pendant`. `--faults` SHALL add a reliable reader of `/scan` to `amr`, a second `/object_detector` to `cell` and a second type on `/amr_03/odometry/filtered` to `fleet`. A child that a signal ends SHALL leave the others running; a child that exits with an error SHALL stop them all. The command SHALL refuse a system on domain 0, 71 to 73 or 77. `--list` SHALL print the systems and start nothing | F989; a run by hand | built, passing (F989) 2026-11-30. By hand, with `--faults --base-domain 51`, since another session's systems held domains 41 and 42: `roslurk scan` printed `dds:51:IFACE` (8 processes, multicast and probe), `dds:52:IFACE` (8), `dds:52:lo` (1, probe), `dds:53:IFACE` (12), `dds:54:lo` (5, probe), `unread: dds:55 is held by` four processes, the `discovery server:` line with UDP ports 7411 and 11845, and the `not checked:` line. `roslurk --on dds:52` read 11 nodes, `--on dds:52:lo` 13 (the pendant and the cell: every local process answers on `lo`), `--on dds:54:lo` 5 and `--on dds:54` none. `doctor` reported `reliability /scan` on 51 and `duplicate /object_detector` on 52; the page listed `types /amr_03/odometry/filtered` on 53 |
| R990 | **Promo recorder.** `pixi run -e demo promo [SCENE ...]` SHALL, for each scene of Design, start the scene's mock systems and `roslurk serve`, run the scene on the real page, stop every process it started and write `docs/media/SCENE.gif` of at most 4 MB. It SHALL refuse a scene when a DDS process already runs on a domain the scene needs. Every `/api/*` answer and WebSocket message that reaches the recorded page, and every line of the `cli` scene, SHALL pass the filter of Design; a payload that holds a real value after the filter SHALL stop the scene, and no GIF is written. The README SHALL show one GIF per scene, each by its path `docs/media/SCENE.gif` (R992) with an alt text of 8 words or more, the `graph` GIF before the first heading; each path SHALL name a file of the tree, and the GIFs SHALL weigh at most 24 MB together | F990, W990; the recording by hand | built, passing (F990, W990) 2026-11-30. Recorded by hand with `--base-domain 51 --lock FILE`, at a load average of 9 to 16: seven GIFs of 960 x 600 px at 12 frames per second, 15.6 to 20.2 s each, 0.21 to 2.0 MB, 5.7 MB in sum. In each page scene, 70 to 98 % of the frames came within 50 ms of the frame before, so the load did not starve the capture. The builder read a contact sheet and eight full-size frames of each GIF: no host name, user name, home path, real interface name or address. Open: the owner's look (Task 262) |
| R992 | **README images.** The README SHALL name each image by its path in the repository, such as `docs/media/graph.gif`, and SHALL hold no `raw.githubusercontent.com` URL: GitHub draws a path in a private repository too, and a full URL into the public repository draws nothing until that repository is public. A build SHALL set the package's description to the README with each such path replaced by `https://raw.githubusercontent.com/mn297/roslurk/main/PATH`, and the sdist SHALL hold `README.md`. `tools/check_dist.py` SHALL report each image of a built archive's description whose target is no `https://` URL | F992; the build by hand | built, passing (F992) 2026-12-01. `pixi run -e release build`: `check_dist: 0 problems`, `twine check` passed, and `METADATA` and `PKG-INFO` each held 7 images, all with the full URL. Before this the owner saw no image on the README of either private repository. Not seen: the README as GitHub draws it, and the page on PyPI (Task 191) R1090 adds four badges as `<img>` tags from img.shields.io: they are no Markdown images, so this row does not reach them |
| R993 | **Sharp GIFs.** `promo` SHALL capture the frames at 2 device px per CSS px and SHALL write each GIF at least 1400 px wide. The caption bar and the terminal page SHALL use JetBrains Mono from the `demo` environment, and a recording SHALL stop when the page has not loaded it. The recorder SHALL leave the fonts of roslurk's own page as they are ([ADR-128](../docs/decisions/ADR-128-gifs-captured-at-2x-with-jetbrains-mono.md)) | F993; the recording by hand | built, passing (F993) 2026-12-01. Recorded again by hand on 2026-12-01 with `--base-domain 51`, in the look of ADR-134 and in both themes (R1092): seven GIFs a theme, 1600 x 1000 px, 14.8 to 21.7 s, at 12 frames per second but the dark `graph` at 10. Light 0.54 to 3.89 MB, 10.5 MB in sum; dark 0.50 to 3.70 MB, 10.7 MB in sum. `graph`, `scan` and `cli` come from the page built at 21:10, the other four from the page built at 20:25. The builder viewed three frames or more of each GIF and one full-size frame of each camera stop of `graph`: text sharp at every zoom. Open: the owner's look (Task 262) |
| R994 | **Browser first.** The README's Install section SHALL hold, after the `pip install` line and before every other way to run roslurk, a section `Open it in a browser` with `roslurk serve`, the URL to open, `uvx roslurk serve`, `--on` and the `ssh -L` line for a robot. That section SHALL show no output of a command, and a block of output anywhere in the README SHALL NOT directly follow a block of commands: GitHub draws both as the same grey box | F994 | built, passing (F994) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F971 | the repository | read `pyproject.toml`, `pixi.toml` and the README's Install section | the range, the two classifiers and no 3.14 one, the `cyclonedds` range in both files, `Python 3.12 or 3.13`, `uvx --python 3.13` and `pipx install --python` | R971 |
| F972 | a fast test, in a shell that sets the seven names | read `os.environ` | none of the seven names is set. The slow suite, which passes the shell's `CYCLONEDDS_URI` on, checks the other half | R972 |
| F973 | a listening socket on `127.0.0.1` that holds a port; `web.run_app` replaced by a recorder | `serve --source fake:SMALL --port P`; `serve --source fake:/missing.json`; `serve --host 192.0.2.1`; `socket.getaddrinfo` replaced by one that raises `gaierror`; `serve --source fake:SMALL --port 0` | 2 and one `roslurk: ` line with no `Traceback` and no ready line, for each of the four failures; for port 0, the recorder gets bound sockets and the ready line names the port the socket holds, printed before the recorder ran | R973 |
| F977 | a fake standard output that fails on the flush, then one that fails on the first write | `diff` of two snapshots that differ; `doctor --fail-on info` with a finding; `ls` | 1, 1 and 0 with either fake | R977 |
| F978 | a recording file | `serve --from FILE --history 5` | 2 and the line of Design; `server.run` not called | R978 |
| F979 | `snapshot_small.json` with a newline after `/demo/talker`, `fake-host` and the process name `talker`, and a carriage return in `/chatter`; a scan result with a newline in a process name | the bare command, `ls`, `show` of the node and the topic, `show` of a near name, `graph`, `graph --mermaid`, `path`, `doctor`, `diff` against the plain file; `scan_text(result, True)`; `base_line` | no line of standard output or standard error starts with `FORGED`; `\x0aFORGED` stands in the output; no carriage return is printed | R979 |
| F980 | a walk whose node names hold `"` and `#` | `mermaid_text` | `n0["/a#quot;b#35;c"]`; the arrow label escaped the same way | R980 |
| F981 | `scan.scan` replaced by one that returns no tranche, then one tranche | `main(["scan", "--passive", "--seconds", "3"])` | 1 and the line of Design with `3 s`; then 0 and no such line | R981 |
| F984 | the parser | `serve --help` text; `parse_args(["serve", "--scan-file", "x"])` | no `--scan-file` in the help; `scan_file` is `x` | R984 |
| F985 | `SECURITY.md`, the README | read them | `SECURITY.md` names the host name, the executable paths, `dump`, `--record` and sharing; the README's text after "Save a snapshot and read it later" names the host name, the executable and `--record` | R985 |
| F986 | `CHANGELOG.md`, `pyproject.toml` | read the first heading and the 0.1.0 entry | the version and a date; the heading `## 0.1.0 (2026-12-01)`; no `no longer` and no `not released yet`; the words of R986 | R986 |
| F989 | `systems()` and `systems(faults=True)`; a shell that sets `ROS_DOMAIN_ID`, `ROS_AUTOMATIC_DISCOVERY_RANGE`, `ROS_DISCOVERY_SERVER` and `CYCLONEDDS_URI` | read each system's nodes; `child_env` of each process; `main(["--list"])`; `main` with a reserved domain | no fault without `--faults` and one of its own per system with it; `hil` alone gets the range variable, `sorter` alone the server's address and Fast DDS only, `pendant` alone the `lo` config, and no child the shell's values; six rows `amr dds:41` to `sorter dds:45`; each reserved domain refused, `sorter --base-domain 67` for domain 71 | R989 |
| F990 | the README, `docs/media/`, `tools/promo.py`, `web/promo/scenes.spec.ts`, `pixi.toml`; a UDP socket bound to port 64660 | read each image of the README; compare the scene names; `busy_domains([229, 228])` | every image target starts with `docs/media/`, names a GIF file of at most 4 MB, 24 MB in sum, and has an alt text of 8 words or more; one GIF per scene and no other; `graph.gif` alone stands before the first heading; the spec file holds one test per scene, in order; `[229]` | R990 |
| W990 | an invented machine: two host names, a user, three paths, four interfaces, three addresses, a machine ID; a snapshot, an env line, a `scan` message and the text of `roslurk scan -v` that hold them and a system on domain 0 | `redact`, `leaks`, `interfaceNames`, `unredactAddress`, `pruneScan`, `scanText` | no real value is left, but inside a longer word, which `leaks` names; `eth0`, `wlan0`, `br0`, `br1` by kind, and no shown name that is a real one; the page's `dds:41:eth0` goes back to the real name; only the tranches, unread domains and servers of domains 41 to 45 stay, and the interface count stays; the scan text keeps its mock rows, padded again for the shown addresses | R990 |
| F992 | a text with an image by path, one with `./`, one with a full URL and a link by path; `README.md`; a folder with a README; `pyproject.toml`; a wheel and an sdist with an image by path and by URL in their metadata | `absolute_images`; `ReadmeHook.update`; `image_problems`, `read_metadata` | the two paths get the raw URL of `main`, the full URL and the link stay; the README's 7 images all get `docs/media/` under it; the hook sets `readme` to that text as Markdown; `dynamic` is `["readme"]`, the metadata hook is set and the sdist names `README.md`; one problem line per image by path, none for a full URL | R992 |
| F993 | `docs/media/`, `tools/promo.py`, `web/promo/playwright.config.ts`, `pixi.toml` | read the width of each GIF and of each encoding; read the config | every width is at least 1400 px; the config sets `deviceScaleFactor` and `--force-device-scale-factor`; `pixi.toml` names `font-jetbrains-mono` | R993 |
| F994 | `README.md` | read the Install section | `pip install roslurk`, then `### Open it in a browser`, then the other `###` headings; the words of R994 in that section and no `text` block; the page's contents link to it; no `text` block directly after an `sh` block | R994 |

### Early rows: what the README and the changelog say (R1037, `early-rows`)

Specified 2026-11-30. `roslurk scan --stream` is R1026 of [SPEC-scan.md](SPEC-scan.md); the stream of `serve` is
R1030 to R1036 of [SPEC-web.md](SPEC-web.md). The rulings are
[ADR-121](../docs/decisions/ADR-121-the-scan-reports-partial-results.md) to
[ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md), proposed.

- The README section "What the scan sends, and what it cannot hear" says that the scan probes the shell's domain on
  `lo` and on each physical interface, what such a probe sends, and that `--passive` sends nothing. Its old sentence
  "nothing leaves the machine" now holds for the probes of the local domains only.
- The README's `serve` section says that the list fills while the scan runs, and that a reload shows the rows of the
  last scan with their age.
- The README names `roslurk scan --json --stream`.
- The changelog's entry `0.1.0 (2026-12-01)` says the same three things in its own words.
- `SECURITY.md` names the probe of the shell's domain on each physical interface under "What roslurk opens", and
  that `scan --passive` sends nothing.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1037 | **Docs of `early-rows`.** The README SHALL name the quick look, what it sends and `--passive` in its scan section, SHALL say that the systems list fills while the scan runs and shows the last scan's rows with their age, and SHALL name `scan --json --stream`. The first changelog entry SHALL name the three, and `SECURITY.md` SHALL name the probe and `scan --passive` | F1037 | built, passing (F1037) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1037 | `README.md`; the changelog's first entry; `SECURITY.md` | read the section "What the scan sends, and what it cannot hear", the section "Look at the graph in a browser", the first entry and `SECURITY.md` | the scan section holds `physical interface`, `ROS_DOMAIN_ID`, `--passive` and `subscribes to no topic`; the browser section holds `while the scan runs` and `Rows from a scan`; the README holds `roslurk scan --json --stream`; the entry holds `--stream`, `physical interface` and `while the scan runs`; `SECURITY.md` holds `physical interface` and `scan --passive` | R1037 |

### Demo network (R1072 to R1076, `release`)

Specified 2026-12-01 on the owner's rulings ([docs/research/polish.md](../docs/research/polish.md), section 4): the
demo is a fake scenario shaped like the `amr` mock robot, not a recording; it shows in the page of a plain
`roslurk serve`, with no flag; nobody may take it for a live system. Added the same day by the owner: a second demo,
turtlesim, comes first, since every ROS 2 beginner has seen its graph; the AMR stays, for the doctor's findings and
the timeline. The rulings are [ADR-138](../docs/decisions/ADR-138-a-demo-address-plays-a-bundled-mock-robot.md) and
[ADR-139](../docs/decisions/ADR-139-turtlesim-types-in-the-built-in-set.md), proposed. The page's rows and mark are
R1077 and R1078 of [SPEC-web.md](SPEC-web.md); turtlesim's types in the built-in set are R1079 there; the scenario
keys the demos need are R1070 of [SPEC-snapshot.md](SPEC-snapshot.md) and R1071 of
[SPEC-observer.md](SPEC-observer.md).

**The words (R1072).** Two more addresses, beside the DDS forms, in `DEMOS` of `address.py`:

| Word | Plays |
|---|---|
| `demo` | turtlesim: `/turtlesim` and `/teleop_turtle`, the turtle driven in a circle |
| `demo-amr` | the `amr` mock robot with its two wiring faults and its story |

`parse_address(word)` returns `Address(word, -1, ())`, and `format_address` prints the word back. Only these two
bare words are addresses: `DEMO`, `demo:1`, `demo:amr` and `dds:demo` stay bad. The word has a hyphen, not a colon,
so it needs no escape in a URL and reads as one name. `exclusive_key` of a demo is its word, which no other address
has: a page on `dds:0` stays open while another page opens a demo, and the two demos open side by side. `env_text`
raises `ValueError` for a demo, `WORD is a mock robot built into roslurk; no shell joins it`, so `roslurk env demo`
exits 2 and `GET /api/env?on=demo` answers 400.

**The opener (R1073).** `sources.open_observer` of a demo word returns a `FakeObserver` on its bundled file,
`roslurk/demo/turtlesim.json` or `roslurk/demo/amr.json` (`DEMO_SCENARIOS`). It opens no DDS participant and sends
nothing on any network. So every command that reads a live graph by `--on` takes the words: `roslurk --on demo`, `ls`,
`show`, `doctor`, `graph`, `path`, `dump`, `watch`, `wait` and `serve --on demo`. Their snapshots carry the fake
source, so the command line names it `fake`. A page of `serve` that names a demo gets it through the same opener.
`serve --source fake:FILE` gives a demo word to that opener too and every other address to FILE, so the browser tests
open the bundled demos beside their own scenario. A replay (`serve --from`) opens no other address, and refuses a
demo as it refuses any.

**The scenarios (R1074).** One source of truth: `tools/demo_scenario.py` builds both from tables of the `System`,
`Process` and `Node` records of `tools/demo_systems.py`: turtlesim from its own `TURTLESIM` table, the AMR from
`amr(faults=True)`, the mock network's own. `python -m tools.demo_scenario` writes `src/roslurk/demo/turtlesim.json`,
`amr.json` and turtlesim's samples; `pixi run -e demo python -m tools.demo_scenario --samples` also writes the AMR's
samples, which needs `rclpy`. Every process runs on the host `demo-host`.

| Part | Rule, both |
|---|---|
| Nodes | Every node of the table, with its process: `pid` 1001 plus the process's index, `process` its name |
| Topics | Each publisher and subscriber, its type as `pkg/msg/Name`, its QoS: `default` reliable volatile, `sensor` best_effort volatile, `latched` reliable transient_local |
| Services and actions | Each served service under `services`. Each action server writes `ACTION/_action/feedback` as `pkg/action/X_FeedbackMessage`; each action client reads it |
| Left out | Service clients, which a scenario cannot script; `/rosout`, `/parameter_events` and the parameter services, as in every scenario |
| Taps | One per topic whose writers send at a rate above 0: `hz` the sum of the writers' rates, a sample file `samples/SYSTEM_TOPIC.cdr` (`/odometry/filtered` of the AMR is `samples/amr_odometry_filtered.cdr`), `type_hash` the Jazzy hash of the built-in database |

| Part | Turtlesim (`demo`) |
|---|---|
| Graph | As `ros2 node info` lists the real Jazzy turtlesim 1.8.4 and `turtle_teleop_key`: `/turtlesim` in `turtlesim_node` reads `/turtle1/cmd_vel` (`geometry_msgs/msg/Twist`), writes `/turtle1/pose` (`turtlesim/msg/Pose`) and `/turtle1/color_sensor` (`turtlesim/msg/Color`), serves `/clear`, `/reset` (`std_srvs/srv/Empty`), `/spawn`, `/kill`, `/turtle1/set_pen`, `/turtle1/teleport_absolute` and `/turtle1/teleport_relative`, and the action `/turtle1/rotate_absolute` (`turtlesim/action/RotateAbsolute`); `/teleop_turtle` in `turtle_teleop_key` writes `/turtle1/cmd_vel` and is the action's client. Every endpoint reliable, volatile |
| Rates | `/turtle1/pose` and `/turtle1/color_sensor` 62.5 Hz, as measured. `/turtle1/cmd_vel` 1 Hz: the real teleop sends only on a key press; the demo drives as the tutorial's `ros2 topic pub --rate 1` does |
| Samples | Written by the tool itself, as `rclpy` serializes them (little-endian CDR, padded to 4 bytes): one lap of a circle at 2.0 m/s and 1.8 rad/s from turtlesim's start `(5.544445, 5.544445)`, as 218 poses at 62.5 Hz in one file (`split` 24); a `Twist` of `linear.x` 2.0 and `angular.z` 1.8; a `Color` of turtlesim's default background `(69, 86, 255)` |
| Story | None: one frame, `loop_seconds` null, a clean doctor |

| Part | AMR (`demo-amr`) |
|---|---|
| Graph | Every node of `amr(faults=True)`. The lifecycle topics `*/transition_event` are left out: each sends one message at start, which a tap never reads, so each would add a `silent` finding |
| Samples | The `filled` message of `demo_systems` for the type, serialized by `rclpy`: the bytes the mock's publisher sends, but with every header stamp 0 |
| Story | A frame at 0 s: every node, the lidar driver `sick_scan_xd` in PID 1001. `ended`: PID 1001 at 40 s. A frame at 60 s: the lidar driver in a new process, the next free PID. `loop_seconds` 90 |
| Faults | `/scan_logger` reads `/scan` reliable while `/sick_scan` writes it best effort: the doctor error `reliability`. `/hmi/battery_monitor` reads `/hmi/battery_state` while `/battery_state` has no reader: the doctor info `near-name` |

What a person sees in the AMR on its loop: at 0 s the full robot, rates on its rows, a message on a click, and the two
doctor findings. At 40 s the lidar driver's node reads stale and `/scan` goes `silent` (the page's own check). At
60 s the timeline gets the restart's mark. At 90 s the loop starts again, with one more mark.

**The wheel (R1075).** The wheel holds `roslurk/demo/turtlesim.json`, `roslurk/demo/amr.json` and every
`roslurk/demo/samples/*.cdr`; the sdist holds them under `src/roslurk/demo/`. `tools/check_dist.py` reports an archive
without one of the two scenarios and allows the samples.

**README (R1076).** The README says how to open the demos in the page, and gives `roslurk --on demo` as a command that
works with no robot.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1072 | **The demo words.** `parse_address` SHALL read the bare words `demo` and `demo-amr` as demo addresses and `format_address` SHALL print them back; `exclusive_key` SHALL give each a key no other address has; `env_text` SHALL refuse them with `ValueError` | F1072 | built, passing (F1072) 2026-12-01 |
| R1073 | **The demos' observers.** `sources.open_observer` of a demo word SHALL return a `FakeObserver` on its bundled scenario and SHALL open no DDS participant; every command that takes `--on` SHALL take the words; the opener of `serve` SHALL open them for a page, with `--source dds` and with `--source fake:FILE` | F1073 | built, passing (F1073) 2026-12-01 |
| R1074 | **The bundled scenarios.** `src/roslurk/demo/turtlesim.json`, `amr.json` and turtlesim's samples SHALL equal what `tools/demo_scenario.py` writes from its tables, by the tables of Design; every sample file a scenario names SHALL exist | F1074 | built, passing (F1074) 2026-12-01 |
| R1075 | **The demos in the wheel.** The wheel and the sdist SHALL carry both scenarios and their samples, and `tools/check_dist.py` SHALL report an archive that lacks a scenario | F1075, F904 | built, passing (F1075, F904) 2026-12-01 |
| R1076 | **README.** The README SHALL say how to open the demos in the page and SHALL give `roslurk --on demo` | F1076 | built, passing (F1076) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1072 | none | `parse_address` of `demo`, `demo-amr`, `DEMO`, `demo:1`, `dds:demo`, `demo:amr`, `demo-`; `format_address` of each word's address; `exclusive_key` of `dds:0` to `dds:232` and of both words; `main(["env", WORD])` for each | the two demo addresses; five `ValueError`s; the words; 235 distinct keys; exit 2 and the refusal on standard error | R1072 |
| F1073 | none | `sources.open_observer` of each word; `main(["doctor", "--on", "demo"])` and `--on demo-amr`; a `serve` app whose opener is that of `--source dds`, with a page that names `demo` | a `FakeObserver` on `turtlesim.json`, then on `amr.json`; exit 0 with no finding; exit 1 with the `reliability` and `near-name` findings; the page gets a snapshot of `/teleop_turtle` and `/turtlesim` on `demo-host` | R1073 |
| F1074 | the bundled files | `scenario_texts()` and `turtle_samples()` against the files; `cdr` of a Pose, a Color and a Twist; `frames`, `taps` and `diagnose` of each scenario | equal texts and bytes; the bytes `rclpy` gave on Jazzy for the same three messages; turtlesim: no finding, 218 distinct poses at 62.5 Hz; the AMR: every sample file starts with a CDR header, two frames at 0 and 60 s, `ended` of PID 1001 at 40 s, `loop_seconds` 90, `demo-host`, the lidar driver in PID 1001 then 1010, the two findings of Design and no other | R1074 |
| F1075 | the good wheel and sdist of F904 | `problems` with `turtlesim.json`, then `amr.json`, taken out; with a turtlesim sample added; with a stray `demo/notes.txt` and `demo/samples/deep/x.cdr` | `missing: .../demo/NAME.json`; no problem; `not allowed` for each stray file | R1075 |
| F1076 | `README.md` | read it | it holds `roslurk --on demo` and the demo rows' words | R1076 |

### The README's badges (R1090, `release`)

Specified 2026-12-01 on the owner's word: a line of badges under the title, as the README of ruff has
([ADR-140](../docs/decisions/ADR-140-readme-badges-are-no-images-of-the-tree.md), proposed). The four badges, in
order: the version on PyPI, the Python versions, the licence as the fixed text `Apache-2.0`, and the state of the `CI`
workflow. The licence badge is fixed text because PyPI's licence field holds the whole expression of `pyproject.toml`,
with the licences of the bundled parts.

A badge is an `<img>` inside an `<a>`, not a Markdown image. So R990 and R992 keep their rule for every Markdown
image: each is a GIF of the tree, and the build aims it at its raw URL. The CI badge links to the workflow's file,
because R907 lets a link into the repository name only a file or a folder of the tree.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1090 | **Badges.** The README SHALL hold, directly under its title, one `<p>` with four badges: `PyPI version`, `Python versions`, `License: Apache-2.0` and `CI status`. Each SHALL be an `<a>` around an `<img>` from `https://img.shields.io/` with that alt text, and SHALL link to the project's page on PyPI or to a file of the repository. No badge SHALL be a Markdown image, and the README SHALL hold no other `<img>` | F1090 | built, passing (F1090) 2026-12-01. Not checked: that the four badges draw, which needs the package on PyPI and the public repository |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1090 | `README.md` | read it up to the first `</p>` | it starts with the title, then the `<p>`; the four alt texts in order; every `src` under `https://img.shields.io/`; every `href` under the PyPI page or the repository; no `![` before the `</p>` and no `<img` after it | R1090 |

### A light and a dark set of GIFs (R1092, `release`)

Specified 2026-12-01 on the owner's ruling: from 0.2.0 the README shows light GIFs, and a dark set of the same scenes
stays beside them for use elsewhere ([ADR-141](../docs/decisions/ADR-141-light-readme-gifs-and-a-dark-set.md),
proposed). `pixi run -e demo promo --theme light` (the default) writes `docs/media/SCENE.gif`, the set the README
shows, so R990, R992 and R993 hold for it as before. `--theme dark` writes `docs/media/dark/SCENE.gif`.

The theme reaches every part of a frame. Each recorded page opens with `theme=light` or `theme=dark` in its URL, so
the page does not follow Chrome's scheme alone; Chrome gets the same scheme. The caption bar and the terminal page of
the `cli` scene take the colours of the theme:

| Part | Light: the page's `light` token | Dark: the colours of ADR-128 |
|---|---|---|
| Caption bar, terminal ground | `--bg` `#f5f5f4` | `#14161a`, terminal `#0d1117` |
| The bar's top line | `--box-border` `#d0d0cd` | `#2a2f3a` |
| Caption, terminal text and command | `--text` `#1a1a19` (16.0:1 on the ground) | `#f1f3f5`, text `#c9d1d9`, command `#f0f6fc` |
| Step count, terminal note | `--text-muted` `#63635f` (5.5:1) | `#8b949e` |
| Prompt | `#1a7f37` (4.7:1); the page's `--state-live` `#2da44e` gives 3.0:1 | `#3fb950` |

The frames and contact sheets of each theme stay apart in `build/promo/THEME/` and `build/promo/sheets/THEME/`. The
sdist takes only `src` and `README.md`, and the wheel only the package, so neither set adds to a built file.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1092 | **A light and a dark set.** `promo` SHALL take `--theme light` or `--theme dark`, `light` by default. It SHALL open each recorded page with that `theme` in the URL and draw the caption bar and the terminal page in that theme's colours of Design. A light recording SHALL write `docs/media/SCENE.gif`, the set the README shows; a dark one SHALL write `docs/media/dark/SCENE.gif`. `docs/media/dark/` SHALL hold one GIF per scene and no other, each of at most 4 MB and at least 1400 px wide, at most 24 MB together | F1092; the recording by hand | built, passing (F1092) 2026-12-01. Every scene recorded in each theme (R993); the builder viewed three frames or more of each GIF. `pixi run -e release build`: `check_dist: 0 problems`, `twine check` passed; the sdist (1 141 917 bytes) and the wheel (1 143 559 bytes) hold no file of `docs/`, and the description names the 7 light GIFs by raw URL |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1092 | `docs/media/dark/`, `tools/promo.py`, `web/promo/scenes.spec.ts` | list the dark GIFs, read each one's header, size and width; parse no option, then `--theme dark`, then `--theme sepia`; read the scenes | one `GIF89a` per scene and no other, each at most 4 MB and at least 1400 px wide, at most 24 MB together; `light` into `docs/media/`, `dark` into `docs/media/dark/`, `sepia` refused; the scenes' URLs carry `theme=${RUN.theme}` | R1092 |

### Zenoh addresses on the command line (R1125 to R1129, R1131, `zenoh`)

Specified 2026-12-01. The owner's stack runs on `rmw_zenoh_cpp`, domain 80; a shell that runs it sets
`RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `ROS_DOMAIN_ID=80`. This section says how the commands take a `zenoh:`
address ([SPEC-scan.md](SPEC-scan.md), R1100) and what `env` prints for one. The rulings are
[ADR-145](../docs/decisions/ADR-145-the-default-address-follows-rmw-implementation.md),
[ADR-153](../docs/decisions/ADR-153-env-lines-for-a-zenoh-address.md) and
[ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md), all proposed.

**Default address (R1125).** `resolve_address(None, environ)`:

- If `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp`, the address is `Address("zenoh", ROS_DOMAIN_ID or 0, ())`: the
  router at `127.0.0.1:7447`. Any other value, or none, keeps `Address("dds", ROS_DOMAIN_ID or 0, ())`.
- The `ROS_DOMAIN_ID` check and its error do not change.
- `serve` writes this address as `shell` in its `start` message, so the systems list tags `zenoh:80` as `this shell`
  and a fresh page opens it ([SPEC-web.md](SPEC-web.md), R1121).
- roslurk reads no `ZENOH_CONFIG_OVERRIDE` and no `ZENOH_SESSION_CONFIG_URI`. A router elsewhere is named in the
  address.

Example: with `RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `ROS_DOMAIN_ID=80`, `roslurk ls` reads `zenoh:80`.

**Every command (R1126).** Each command that takes `--on` takes a `zenoh:` address: the bare command, `ls`, `show`,
`dump`, `doctor`, `graph`, `path`, `diff --on`, `watch`, `wait` and `serve`. `cli.observe` and `live_follower`
open its observer through `sources.open_observer` ([SPEC-observer.md](SPEC-observer.md), R1109); nothing else in a
command changes.

- `dump --on` and `serve --on` print the `CYCLONEDDS_URI` export line for a DDS address only. For a `zenoh:` address
  they print no such line and do not call `dds_config`.
- Empty graph on Zenoh (R1128). When a command that prints the R123 line found nothing on a `zenoh:` address,
  `warn_if_empty` says whether a router answered, from the observer's `answered` (R1109 in
  [SPEC-observer.md](SPEC-observer.md)). The exit code stays 1, as for any empty graph. With the default router and
  `--seconds 4`:

  ```text
  roslurk: nothing seen on zenoh:80 in 4 s; no Zenoh router answered at 127.0.0.1:7447.
  roslurk: nothing seen on zenoh:80 in 4 s; the Zenoh router at 127.0.0.1:7447 answered. Run 'roslurk scan' to find active systems.
  ```

  The first line is for no router, the second for a router whose domain holds no token. `cli.open_observer`, which
  `observe` and `live_follower` call, keeps each observer it opens by address; `warn_if_empty` reads the `answered`
  of the observer of `--on`'s address. The fakes of `observe` keep their three arguments. `watch`, `wait` and `serve` keep
  retrying, as their observer does (R1110 in [SPEC-observer.md](SPEC-observer.md)).
- F107's first case moves to an invalid Zenoh text, since `zenoh:73` now opens a session:
  `roslurk: bad address 'zenoh:73:robot-pc:0': port must be a number from 1 to 65535`.
- The real output of `find-and-look` step 1 above, `zenoh is not supported yet`, is from before `zenoh`.

**env (R1127).** `env_text(address, environ)` for a `zenoh:` address prints, on standard output:

```text
export RMW_IMPLEMENTATION=rmw_zenoh_cpp
export ROS_DOMAIN_ID=80
```

For `zenoh:D:HOST` and `zenoh:D:HOST:PORT` it prints a third line, with the port 7447 when the address names none,
and one hint on standard error:

```text
export ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/robot-pc:7447"]'
roslurk: ZENOH_CONFIG_OVERRIDE was checked on rmw_zenoh_cpp 0.2.11; older releases may ignore it
```

- The value is `shlex.quote` of `connect/endpoints=["tcp/HOST:PORT"]`, as `export_line` quotes a Cyclone config.
- `env` prints no `CYCLONEDDS_URI` line and no `unset` for a `zenoh:` address. The page's `GET /api/env` uses the
  same text ([SPEC-web.md](SPEC-web.md), R426).
- Measured 2026-12-01: the bench's rmw_zenoh nodes connected to `tcp/127.0.0.1:17447` with
  `ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/127.0.0.1:17447"]'`. S1127 checks the lines with `ros2 node list`.
  The bench's `rmw_zenoh_cpp` is 0.2.11 (`share/rmw_zenoh_cpp/package.xml` of the `bench` environment, read
  2026-12-02), so the hint names 0.2.11; the owner's stack runs 0.2.13, where H1127 is open.

**A scan that hears nothing (R1131).** A scan with `passive` false asks the router as well as listening, so when it
finds no tranche the R981 line starts with `found no DDS or Zenoh system` in place of `heard no DDS system`; the rest
of the line does not change. `scan --passive` asks no router and keeps the R981 line. The line names no router: the
`not checked` line above it already says that routers on other hosts or ports were not asked. Real output,
2026-12-02, with no tranche in reach (`ROSLURK_ZENOH_ROUTER` on a closed port, since this host's 7447 is the owner's
router):

```text
roslurk: found no DDS or Zenoh system in 10 s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses
```

**README, NOTICE and CHANGELOG (R1129).** The docs task of `zenoh` (Task 309) changes the README and the CHANGELOG
with the behaviour. `NOTICE` changed in Task 296, with the manifests that make `eclipse-zenoh` a dependency, so it
stays true:

- README: `--on zenoh:80` and `zenoh:80:HOST:PORT`; that roslurk joins a Zenoh system as a client session that
  declares nothing; that `RMW_IMPLEMENTATION=rmw_zenoh_cpp` picks the default; the `env` lines; that `scan` asks the
  router at `127.0.0.1:7447`; and in what `scan` cannot hear, `Zenoh routers on other hosts or ports` in place of
  `Zenoh`. The section `Supported ROS 2 distributions` names `rmw_zenoh_cpp` on Jazzy as measured (0.2.11 on the
  bench, 0.2.13 on the owner's stack), and the other distributions' rmw_zenoh as not measured; the word `rmw_zenoh` stays, so F1008 holds.
- README's install section and `NOTICE`: three runtime dependencies that pip installs and the wheel does not hold,
  `cyclonedds`, `eclipse-zenoh` (EPL-2.0 OR Apache-2.0) and `aiohttp`. `THIRD_PARTY_NOTICES.md` does not change: it
  names what the wheel holds.
- `pyproject.toml` and `pixi.toml` ask for `eclipse-zenoh>=1.10,<2`; F971 checks it beside `cyclonedds`.
- CHANGELOG: one entry for the release that holds `zenoh`.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1125 | **Default address.** If `--on` is absent and `RMW_IMPLEMENTATION` is `rmw_zenoh_cpp`, then the address SHALL be `zenoh:<ROS_DOMAIN_ID or 0>`, and `serve` SHALL write it as `shell` in its `start` message. Otherwise the R104 default SHALL hold. Example: `RMW_IMPLEMENTATION=rmw_zenoh_cpp ROS_DOMAIN_ID=80` gives `zenoh:80` | F1125 | built, passing (2026-12-01) |
| R1126 | **Every command.** Every command that takes `--on` SHALL take a `zenoh:` address, and `dump --on` and `serve --on` SHALL print no `CYCLONEDDS_URI` line for it. Example: `roslurk ls --on zenoh:80` lists the stack's nodes | F1126, S1109 | built, passing (2026-12-01) |
| R1127 | **env of a Zenoh address.** `roslurk env zenoh:D` SHALL print `export RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `export ROS_DOMAIN_ID=D`; with a router part it SHALL also print `export ZENOH_CONFIG_OVERRIDE='connect/endpoints=["tcp/HOST:PORT"]'`, with port 7447 when none is named, and the hint line of Design on standard error | F1127, S1127, H1127 | built, passing (2026-12-01); the hint names the bench's 0.2.11 (2026-12-02); owner check H1127 open |
| R1128 | **Empty graph on Zenoh.** If a command that prints the R123 line found nothing on a `zenoh:` address, then the line SHALL say whether a router answered: `roslurk: nothing seen on LABEL in S s; no Zenoh router answered at HOST:PORT.` when none did, and `roslurk: nothing seen on LABEL in S s; the Zenoh router at HOST:PORT answered. Run 'roslurk scan' to find active systems.` when one did. The exit code SHALL be 1, as R123 says. Example: `roslurk ls --on zenoh:80` with no router prints `... no Zenoh router answered at 127.0.0.1:7447.` | F1128 | built, passing (2026-12-01) |
| R1129 | **Docs and dependency.** The README, `NOTICE`, the install section and the CHANGELOG SHALL say what Design says; `pyproject.toml` and `pixi.toml` SHALL ask for `eclipse-zenoh>=1.10,<2` | F1129, F971, F1008 | built, passing (F1129, F971, F1008, 2026-12-02) |
| R1131 | **A scan that hears nothing names Zenoh.** If `roslurk scan` without `--passive` finds no tranche, then the R981 line SHALL start `roslurk: found no DDS or Zenoh system in S s`; with `--passive` it SHALL stay the R981 line. Example: `roslurk scan --seconds 3` with nothing in reach prints `roslurk: found no DDS or Zenoh system in 3 s. Try a longer --seconds, ...` | F1131 | built, passing (F1131, 2026-12-02) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1125 | `environ` with `RMW_IMPLEMENTATION` `rmw_zenoh_cpp` and `ROS_DOMAIN_ID` 80; with `rmw_zenoh_cpp` and no domain; with `rmw_cyclonedds_cpp` and 80; with no RMW and 80; with `rmw_zenoh_cpp` and `abc` | `resolve_address(None, environ)`; `cmd_serve`'s `start` message with the first `environ` and a stub server | `zenoh:80`; `zenoh:0`; `dds:80`; `dds:80`; the `ROS_DOMAIN_ID` error; `shell` `zenoh:80` | R1125 |
| F1126 | `sources.open_observer` as `cli` imports it replaced by a factory of stand-in observers with `source` `Source("zenoh", 80)` and `answered` true, one of which delivers a graph with one node; `dds_config` replaced by a function that raises if called | `main(["ls", "--on", "zenoh:80", "--seconds", "0"])`; `main(["dump", "--on", "zenoh:80:robot-pc", "--seconds", "0"])`; `main(["serve", "--on", "zenoh:80", ...])` up to its `start` message with a stub server; `main(["dump", "--on", "zenoh:73:robot-pc:0"])` | the node row and exit 0; dump's snapshot with nothing on standard error; serve prints no export line; `dds_config` never called; exit 2 with the port reason (the new first case of F107) | R1126 |
| F1128 | F1126's factory: an observer that delivers nothing with `answered` true; one with `answered` false | `main(["ls", "--on", "zenoh:80", "--seconds", "0"])` with each; `main(["ls", "--on", "zenoh:80:robot-pc:7448", "--seconds", "0", "--json"])` with the second | `roslurk: nothing seen on zenoh:80 in 0 s; the Zenoh router at 127.0.0.1:7447 answered. Run 'roslurk scan' to find active systems.`, exit 1; `roslurk: nothing seen on zenoh:80 in 0 s; no Zenoh router answered at 127.0.0.1:7447.`, exit 1; the selection with four empty lists on standard output, then `... no Zenoh router answered at robot-pc:7448.`, exit 1 | R1128 |
| F1127 | `zenoh:80`; `zenoh:80:robot-pc`; `zenoh:80:10.0.0.5:7448` | `main(["env", ADDR])` with `capsys` | the two lines; three lines with `tcp/robot-pc:7447` and the hint on standard error; three lines with `tcp/10.0.0.5:7448`; each line passes `shlex.split` as one `export NAME=VALUE`; no `CYCLONEDDS_URI` | R1127 |
| F1129 | the repository | read `pyproject.toml`, `pixi.toml`, `NOTICE` and the README | `eclipse-zenoh>=1.10,<2` in both manifests; `NOTICE` and the install section name `eclipse-zenoh` and EPL-2.0 or Apache-2.0 and say three packages; the README names `zenoh:80` and `Zenoh routers on other hosts or ports` | R1129 |
| F1131 | `scan.scan` replaced by one that returns no tranche, then one tranche | `main(["scan", "--seconds", "3"])` and the same with `--passive` | 1 and `roslurk: found no DDS or Zenoh system in 3 s. Try a longer --seconds, ...`; 1 and the R981 line; then 0 and no such line | R1131 |
| S1127 | the Zenoh bench of [SPEC-observer.md](SPEC-observer.md) | `eval "$(roslurk env zenoh:71:127.0.0.1:17447)"` in a bench shell, then `ros2 node list` | the five bench nodes | R1127 |
| H1127 | the owner's stack up; optional | `bash -c 'eval "$(pixi run roslurk env zenoh:80)" && ros2 node list' > /tmp/roslurk-h1127.txt 2>&1` in a shell with a ROS install that has `rmw_zenoh_cpp` | the stack's nodes, `/foxglove_bridge` among them | R1127 |

**Builder's rules for `zenoh` (command line)**

| Gap | Ruling | Cost if wrong |
|---|---|---|
| How `warn_if_empty` learns whether a router answered | The observer's `answered`, handed on by `observe`; the plumbing is the builder's | none: one flag |
| A missing router as an error | No: exit 1 as for any empty graph, with the router named (the brief, D3). Exit 2 was considered and dropped | A script cannot tell "no router" from "empty domain" by the exit code; the line tells it |
| `serve --on zenoh:...` | Prints nothing about the address on standard error | A user who expected an export line sees none; `roslurk env` prints the Zenoh lines |
| The hint's version | rmw_zenoh_cpp 0.2.11, the bench's, where S1127 checks the override | An older rmw_zenoh may read the override; the hint then warns for nothing |

### Import boundaries

| Module | May import from roslurk |
|---|---|
| `query.py` | `model`; from `trace`, `labels` for the process label of `GraphIndex.label` |
| `labels.py` | `model` |
| `trace.py` (`trace`) | `model`, `query` |
| `text.py` | `model`, `query`, `address`, `labels`, and `scan` for types only, under `TYPE_CHECKING`; from `doctor`, `doctor`; from `trace`, `trace` and `changes`; from `release`, `programs` for `program_rows`. Never `messages` |
| `follow.py` (`trace`) | `model`, `query`, `changes`, `feed` |
| `cli.py` | everything but `dds_observer`, which only `sources.py` imports, inside its functions; `server` only inside `serve` |

### Risks

| Risk | Cost if it bites | Mitigation |
|---|---|---|
| The text layout changes after users write scripts against it | Broken scripts | The README says: scripts use `--json`. The JSON has a schema number |

## Code Style

- `query.py`, `labels.py` and `text.py` hold pure functions. Only `cli.py` reads the network, files, the environment and the
  standard streams.
- Text functions return text with no final newline; the command prints it.
- Every user-facing failure is a `CliError` with one line of message.
- Docstrings and comments state present facts about the code. They cite no spec, step or date.
- The shared quality bar is in [../CONSTRAINTS.md](../CONSTRAINTS.md).

## Testing Strategy

- **Fast tests** (`pixi run test`) need no network. The `no_network` fixture replaces `cli.observe` with a function
  that fails the test if a command reaches the network. Most tests read the two snapshot fixtures with `--from`.
  F113 and F115 build a small `Snapshot` by hand, because the fixtures hold no service, no action and no infrastructure
  node.
- F108 and F129 replace `cli.observe` with a function that returns an empty snapshot. F129's function stamps the
  snapshot with the domain it was asked for, as the real `observe` does. With the literal F128 snapshot (domain 0), the
  source label of R123 would print `dds:0`, not the `dds:71` the test expects (cost if wrong: none; the message follows
  R123).
- **Slow tests** (`pixi run -e bench test-slow`): S103 runs on the bench on domain 72 with
  `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST`. S5 ([SPEC-observer.md](SPEC-observer.md)) runs `dump --on 72`. No test
  starts a node on domain 0. A slow run leaves no bench process.
- **Owner checks** H102, H103 and H1 run on the owner's real system. The b2 simulation used domain 77 on `lo` with 25
  nodes and 48 topics on 2026-11-19. Replace 77 with the domain that H101 ([SPEC-scan.md](SPEC-scan.md)) prints if it
  differs.
- The web suite's known failure W14 ([SPEC-web.md](SPEC-web.md)) does not run in these commands.
- Counts: 100 fast tests passed at `find-and-look` step 6, and 14 slow tests at the `find-and-look` step 5 gate. A
  re-run on 2026-11-21 gave 100 passed, 15 deselected; the 15th slow test is the observer's S9
  ([SPEC-observer.md](SPEC-observer.md)). The full slow run of 2026-11-21 passed 15 of 15.
- Test ids: F13, F106 to F108, F110 to F129, C101, F142, S103, F150, H102, H103, H1. From `zenoh`: F1125 to F1129, F1131, S1127, H1127.
- **`trace`.** Every test command that reads a live source passes `--on 71`, so none names domain 0.
  The fast tests F701 to F710, F717 to F727 and C701, C702 and C704 read the two snapshot
  fixtures, hand-built snapshots and the two frames of `scenario_small.json`. The `watch` and `wait` tests replace
  `sources.open_observer` with a `ScriptedObserver` (`tests/helpers.py`), lower `cli.FOLLOW_THROTTLE` to 0.01 s, and
  end a `watch` by interrupting the main thread, as Ctrl-C does. No fast test sleeps more than 0.5 s. The slow tests
  S701 to S703 run the commands as child processes on the bench on domain 71 and leave no bench process. The owner
  checks are H701 and H702.

Fixture facts the tests rely on (measured 2026-11-20): `tests/fixtures/snapshot_small.json` has 5 nodes, 4 topics (one
is `/rosout`), 0 services, 0 actions, 5 participants on `fake-host`. `snapshot_300.json` has 300 nodes, 1000 topics,
204 topics of type `sensor_msgs/msg/PointCloud2`, every topic named `/topic_N`, 6 first-level namespaces of nodes, 60
nodes under `/perception`, and no infrastructure name. Both files end with one newline.

## Boundaries

- **Always:** results on standard output, everything else on standard error with `roslurk: `; one JSON document with
  `--json`, even when nothing is found; the exit code table; ASCII program text; check an address before printing
  anything; write the test first and see it fail.
  From `trace`: build the index once per command; flush after each batch of `watch`; stop the observer on every way
  out of `watch` and `wait`.
- **Ask first:** a new command or option; a change to the text layout of an existing command; a change to the
  selection or summary message; a new default (`--seconds` 4, `LIST_NODES` 12); an `unset` or `RMW_IMPLEMENTATION`
  line in `env`. From `trace`: a new kind of link, such as services; a hold-back for a flapping node; a change to the
  `changes`, `graph` or `paths` message; a change to an example marked "expected" in Design.
- **Never:** publish, subscribe to a user topic, call a service or set a parameter
  ([ADR-001](../docs/decisions/ADR-001-observe-only.md)); write a state file or start a background daemon
  ([ADR-027](../docs/decisions/ADR-027-no-saved-context.md)); add a dependency for the CLI; change `SCHEMA` or any
  field of the snapshot ([SPEC-snapshot.md](SPEC-snapshot.md)); start a test node on domain 0; weaken a test or a
  threshold; keep a real host name, user name or PID in a fixture; open a tap or subscribe to a topic from `graph`,
  `path`, `diff`, `watch` or `wait`.

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R14 | **Dump** (`skeleton`). When `roslurk dump --on ADDR --seconds S` runs, the CLI SHALL watch that address for the given seconds and print the last snapshot as one JSON text. The default domain SHALL be `ROS_DOMAIN_ID` if set, else 0. The `skeleton` slice wrote `dump --domain N`; `find-and-look` replaced the flag with `--on` (R104, [ADR-026](../docs/decisions/ADR-026-address-option.md)) | F13, S5 ([SPEC-observer.md](SPEC-observer.md)) | built, passing |
| R45 | **README** (`clickable-graph`). The file `README.md` SHALL give the verification commands of the `skeleton` and `clickable-graph` slices for install, serve, fake source and tests. R136 already created the file, so R45 means editing it | H1 | built (README edited 2026-11-21; F150 passes); H1 open (`clickable-graph` step 3) |
| R104 | **One option.** The commands `dump` and `serve` SHALL take `--on ADDR` and SHALL NOT accept `--domain` or `--iface`. When `--on` is absent, the address SHALL be domain `ROS_DOMAIN_ID` or 0, with no interface | F107, S5 ([SPEC-observer.md](SPEC-observer.md)) | built, passing; the default is amended by R1125 (`zenoh`): `RMW_IMPLEMENTATION=rmw_zenoh_cpp` gives `zenoh:` |
| R105 | **Config.** When the address names interfaces, `dds_config` SHALL return `interface_config` of those names. When it names none, `dds_config` SHALL return `pick_config(environ)`. If a name is not an interface of this host, then `dds_config` SHALL raise `CliError` that lists the unknown names and the known ones | F106 | built, passing |
| R106 | **Errors.** If a `CliError` or a `ValueError` from `parse_address` reaches `main`, then `main` SHALL print one line `roslurk: MESSAGE` on standard error and return 2 | F107 | built, passing |
| R107 | **Export line.** When the address names interfaces, `dump` SHALL print the line `export CYCLONEDDS_URI='...'` on standard error, as the `skeleton` slice did | F108 | built, passing |
| R108 | **Hide.** While `show_hidden` is false, `select` SHALL leave out every node, topic, service and action that the infrastructure rule names | F110, F113 | built, passing |
| R109 | **Name pattern.** Where `pattern` is given, `select` SHALL keep an entry only if its name matches by the name rule | F111 | built, passing |
| R110 | **Type.** Where `type_glob` is given, `select` SHALL keep a topic, service or action only if one of its types matches `"*" + type_glob + "*"` with `fnmatch.fnmatchcase`, and SHALL keep no node | F112 | built, passing |
| R111 | **All filters.** `select` SHALL keep an entry only if it passes every given filter, and SHALL keep the snapshot's order | F111, F112 | built, passing |
| R112 | **List text.** The function `list_text` SHALL print one section per kind that has entries, in the order nodes, topics, services, actions, by the `ls` layout | F114, F115 | built, passing |
| R113 | **Hidden line.** The function `hidden_line(hidden: Counts)` SHALL return `hidden: 1 topic, 14 services (--all shows them)` with only the kinds whose count is not zero, and the empty text when every count is zero | F114 | built, passing |
| R114 | **ls.** When the user runs `roslurk ls [PATTERN]`, the command SHALL get its snapshot by the source rule, print `list_text` of the selection, and then the hidden line if it is not empty and `--all` is absent | F114, F118, F119, C101 | built, passing; owner check H102 open |
| R115 | **JSON.** Where `--json` is given, `ls` SHALL print the selection message and no other text on standard output | F116 | built, passing |
| R116 | **Exit.** If the selection is empty, then `ls` SHALL return 1, and SHALL print nothing on standard output unless `--json` is given. If the source rule fails, then `ls` SHALL return 2 | F117 | built, passing |
| R117 | **Summarize.** The function `summarize` SHALL return the `Summary` of the summary design for a snapshot | F120, F121 | built, passing |
| R118 | **Describe.** The function `describe(index, name, show_hidden)` SHALL return every node, topic, service and action whose name equals `name`. If a node matches, `describe` SHALL add every topic with an endpoint of that node and every service and action that lists the node, without infrastructure unless `show_hidden` is true. An entry named exactly `name` SHALL stay even if it is infrastructure | F125 | built, passing |
| R119 | **Summary text.** The function `summary_text(summary)` SHALL print the summary layout | F122 | built, passing; owner check H102 open |
| R120 | **Detail text.** The function `detail_text` SHALL print one block per entry named exactly `name`, by the `show` layout | F126 | built, passing; owner check H102 open |
| R121 | **Bare command.** When the user runs `roslurk` with no command, the command SHALL print the summary text, or with `--json` the summary message. While the summary has at most 12 visible nodes and `--json` is absent, the command SHALL then print one blank line and the `list_text` of the visible selection. Where `--all` is given, infrastructure SHALL count as visible | F122, F123, F124 | built, passing; owner check H102 open |
| R122 | **show.** When the user runs `roslurk show NAME`, the command SHALL add a leading `/` to a `NAME` that has none, and print the detail text, or with `--json` the selection message of `describe`. If nothing has that name, then the command SHALL print `roslurk: nothing is named NAME.` on standard error, followed by ` Close names: A, B` when `difflib.get_close_matches` finds up to 5 names, and return 1 | F126, F127 | built, passing; owner check H102 open |
| R123 | **Empty graph.** If the snapshot has no participant and no node, then the bare command and `ls` SHALL print `roslurk: nothing seen on LABEL in S s. Run 'roslurk scan' to find active systems.` on standard error and return 1, where LABEL is the source label and S is the `--seconds` value in the format `g` (4.0 gives `4`). With `--from`, the line SHALL be `roslurk: the snapshot is empty.` | F128, F129 | built, passing |
| R135 | **env.** When the user runs `roslurk env ADDR`, the command SHALL print `export ROS_DOMAIN_ID=N`, and, if the address names interfaces, a second line `export CYCLONEDDS_URI=VALUE`, where `VALUE` is `shlex.quote` of the config that `dds_config` gives. With that second line, it SHALL also print one hint line on standard error: `roslurk: CYCLONEDDS_URI applies to shells that use rmw_cyclonedds_cpp` | F142, S103 | built, passing; owner check H103 open. Amended by R1004 (`distros`): `VALUE` holds the shell form of the config. Amended by R1127 (`zenoh`): a `zenoh:` address prints other lines |
| R1004 | **Shell config** (`distros`). The `CYCLONEDDS_URI` line of `roslurk env` and of `roslurk dump` SHALL hold the config without `InitialLocatorPruneDelay`, the one element Cyclone DDS 0.10 refuses. If `CYCLONEDDS_URI` holds such a config, then `pick_config` SHALL return it with that element back ([ADR-114](../docs/decisions/ADR-114-two-localhost-configs-and-a-shell-config.md)) | F1002, F142, S1007 | built, passing (F1002, F142; S1007 on all six distributions) 2026-11-30. Before, S1007 failed on Kilted with `unknown element` |
| R136 | **README.** The file `README.md` SHALL show, in code, each command name that `cli.build_parser()` defines, the three address forms `77`, `77:lo` and `dds:77:lo`, and the three exit codes | F150 | built, passing |
| R424 | **Serve modes.** The `serve` command SHALL pass `make_app` the start hub, `start` message, opener and scanner of the mode table of serve: none and the systems list with no `--on`; X with `--on X`; the fake source with `--source fake:PATH` | F418 | built, passing (F418) 2026-11-22 |
| R425 | **Serve options.** The `serve` command SHALL take `--scan-seconds S` (default 10) and `--scan-file PATH`, SHALL default `--port` to 8767, and SHALL print `roslurk: LABEL, http://HOST:PORT` with the label of the mode table | F418, F21 | built, passing (F418, F21) 2026-11-22 |
| R426 | **Env text.** `env_text(address, environ)` SHALL return exactly what `roslurk env ADDR` prints on standard output, and `env` SHALL print it | F419 | built, passing (F419) 2026-11-22 |
| F601 | `cli.observe` replaced by a function that raises `RuntimeError("boom")` | `main(["dump", "--on", "71"])` | 2; standard error holds `Traceback` and ends with the line `roslurk: unexpected error: RuntimeError: boom` | R601 |
| F602 | `cli.observe` replaced by a function that raises `KeyboardInterrupt`; then `cli.main` replaced by one that returns 130, and `os.kill` and `signal.signal` recorded | `main(["dump", "--on", "71"])`; then `cli.entry()` | 130 and an empty standard error; then `signal.signal(SIGINT, SIG_DFL)` and `os.kill(os.getpid(), SIGINT)`, in that order | R602 |
| S601 | no bench needed: domain 71 with no process | start `python -m roslurk.cli dump --on 71 --seconds 10`; send SIGINT after 1 s | the process ends by SIGINT (return code `-2`) within 5 s; standard error holds no `Traceback` | R602 |
| R601 | **Unexpected error** (`groundwork`). If an exception other than `CliError`, `BrokenPipeError` or `KeyboardInterrupt` reaches `main`, then `main` SHALL print its traceback and then one line `roslurk: unexpected error: NAME: MESSAGE` on standard error, and SHALL return 2 ([ADR-078](../docs/decisions/ADR-078-crash-exits-2-ctrl-c-130.md)) | F601 | built, passing (F601) 2026-11-25 |
| R602 | **Ctrl-C** (`groundwork`). If a `KeyboardInterrupt` reaches `main`, then `main` SHALL print no traceback and SHALL return 130, and the console entry point SHALL end its process by SIGINT. `serve`, which stops on Ctrl-C inside `run_app`, SHALL exit 0 ([ADR-078](../docs/decisions/ADR-078-crash-exits-2-ctrl-c-130.md)) | F602, S601 | built, passing (F602, S601) 2026-11-25 |
| R607 | **No Cyclone for a file** (`groundwork`). A command that reads its snapshot with `--from` SHALL run on a host without `cyclonedds`: `roslurk.cli` and the modules it imports at their top SHALL NOT import `cyclonedds`, and `sources.py` SHALL import `roslurk.dds_observer` only inside the call that needs a config or an observer | F606 | built, passing (F606) 2026-11-26 |
| R701 | **Index** (`trace`). `query.index(snapshot)` SHALL return a `GraphIndex` that holds every participant, node, topic and endpoint of the snapshot by its id or name and, per node, the sorted names of the topics it writes and of the topics it reads | F701, C704 | built, passing (F701, C704) 2026-11-29 |
| R702 | **Links** (`trace`). `trace.links` SHALL return one link per publisher node and subscriber node of a topic and one per client node and server node of an action, each once and sorted, with none to the same node, none for a service and none for an endpoint with no node; while `show_hidden` is false it SHALL leave out a link whose topic, action or node is infrastructure | F702, C701 | built, passing (F702, C701) 2026-11-29 |
| R703 | **Walk** (`trace`). `trace.walk` SHALL return the seeds, the nodes within the asked hops upstream and downstream, and each link between them with its hop numbers, by the walk rule in Design | F703, C701 | built, passing (F703, C701) 2026-11-29 |
| R704 | **Graph command** (`trace`). When the user runs `roslurk graph [PATTERN]`, the command SHALL get its snapshot by the source rule, take the nodes that match as seeds, walk `--up` and `--down` hops and return 0; if no node matches or the graph is empty, then it SHALL print the line of Design and return 1 | F704, S701; H701 | built, passing (F704, S701) 2026-11-29; H701 open |
| R705 | **Graph text** (`trace`). `graph_text` SHALL print the header, the sections and the rows of Design, with at most 20 rows per section and then a count | F705 | built, passing (F705) 2026-11-29 |
| R706 | **Graph message** (`trace`). With `--json`, `roslurk graph` SHALL print one graph message with the keys of Design in table order, also when no node matches | F706 | built, passing (F706) 2026-11-29 |
| R707 | **Mermaid** (`trace`). With `--mermaid`, `roslurk graph` SHALL print the flowchart of Design; if `--json` is given too, then it SHALL return 2 before it observes | F707 | built, passing (F707) 2026-11-29 |
| R708 | **Shortest paths** (`trace`). `shortest_paths` SHALL return every path with the fewest hops from the source to the target, sorted, at most `PATHS_MAX` of them, with the count of all and the links between their neighbours | F708, C702 | built, passing (F708, C702) 2026-11-29 |
| R709 | **Path command** (`trace`). When the user runs `roslurk path FROM TO`, the command SHALL print the shortest paths and return 0; if a name is no node, or no path exists, then it SHALL print the line of Design and return 1 | F709, S701; H701 | built, passing (F709, S701) 2026-11-29; H701 open |
| R710 | **Path text and message** (`trace`). `paths_text` SHALL print the layout of Design with at most 20 paths and then a count, and `paths_json` SHALL write the paths message | F710 | built, passing (F710) 2026-11-29 |
| R717 | **Change text** (`trace`). `change_lines` SHALL print one line per listed change that is not folded, by the cell table in Design, and one line per change when `verbose` | F717 | built, passing (F717) 2026-11-29 |
| R718 | **Diff command** (`trace`). When the user runs `roslurk diff OLD [NEW]`, the command SHALL read `OLD` and `NEW` as snapshots, or take the live graph of the source rule when `NEW` is absent, and print the header, the change lines and the hidden line, or with `--json` one `changes` message | F718; H702 | built, passing (F718) 2026-11-29; H702 open |
| R719 | **Diff exit** (`trace`). `roslurk diff` SHALL return 0 when it lists no change and 1 when it lists at least one; if a file cannot be read, both files are `-`, or `--from` is given, then it SHALL print the line of Design and return 2 | F719 | built, passing (F719) 2026-11-29 |
| R720 | **Watch** (`trace`). When the user runs `roslurk watch`, the command SHALL print nothing for `--seconds`, then the base line, then the lines of each later snapshot's listed changes with their clock time, and SHALL flush standard output after each | F720, S702; H702 | built, passing (F720, S702) 2026-11-29; H702 open |
| R721 | **Watch JSON** (`trace`). With `--json`, `roslurk watch` SHALL print the base snapshot as line 1 and one `changes` message per later snapshot that has a listed change | F721, S702 | built, passing (F721, S702) 2026-11-29 |
| R722 | **Watch ends** (`trace`). If `--from` is given, then `roslurk watch` SHALL return 2 before it observes; when it ends by Ctrl-C or by an error, it SHALL stop its observer | F722, S702 | built, passing (F722, S702) 2026-11-29 |
| R723 | **Wait** (`trace`). When the user runs `roslurk wait NAME...`, the command SHALL return 0 as soon as one snapshot holds every name by the rule of Design; with `--gone` it SHALL return 0 as soon as, after `--seconds`, the newest snapshot holds none | F723, S703 | built, passing (F723, S703) 2026-11-29 |
| R724 | **Wait timeout** (`trace`). If `--timeout` passes first, then `roslurk wait` SHALL print the names that kept it waiting and return 1; if `--from` is given, or `--gone` with a `--timeout` below `--seconds`, then it SHALL return 2 before it observes | F724, S703 | built, passing (F724, S703) 2026-11-29 |
| R725 | **README** (`trace`). `README.md` SHALL show `roslurk graph`, `path`, `diff`, `watch` and `wait`, the `--mermaid` option, what exit code 1 means for `diff`, and that a change's time is when roslurk saw it | F725, F150 | built, passing (F725, F150) 2026-11-29 |
| R726 | **Readers take the index** (`trace`). `list_text`, `detail_text`, `describe` and `finding_detail` SHALL read a `GraphIndex` and build no participant or endpoint table of their own, and their output SHALL stay byte-equal | F726; F114, F125, F126, F510, F511 and F518 with no change but the index they now pass, and F115, which passes an index built from its hand-built topic; C704 | built, passing (F726, C704) 2026-11-29 |
| R727 | **Field document** (`trace`). This page SHALL name every field of `GraphIndex`, `Link`, `Reach`, `Step`, `Walk` and `Paths` | F727 | built, passing (F727) 2026-11-29 |

Tests:

| ID | Setup | Action | Expected | Requirement |
|---|---|---|---|---|
| F13 | environments with and without `ROS_DOMAIN_ID=42` | `default_domain` | 42; 0 | R14 |
| F106 | `("lo",)`; `()` with `ROS_LOCALHOST_ONLY=1`; `("lo", "nosuch0")` | `dds_config` | `interface_config(["lo"])`; `LOCALHOST_XML`; `CliError` whose text holds `nosuch0` | R105 |
| F107 | `main(["dump", "--on", "zenoh:73"])`; `main(["dump", "--on", "71:nosuch0"])`; `main(["dump"])` with `ROS_DOMAIN_ID=abc`; `main(["dump", "--domain", "71"])` | run with `capsys` | the first three return 2 with one `roslurk: ` line on standard error and nothing on standard output; the first line is `roslurk: bad address 'zenoh:73': zenoh is not supported yet`; the last raises `SystemExit` with code 2. From `zenoh` the first case is `zenoh:73:robot-pc:0`, whose line is `roslurk: bad address 'zenoh:73:robot-pc:0': port must be a number from 1 to 65535` (F1126): `zenoh:73` would open a session on port 7447 | R104, R106 |
| F108 | `cli.observe` replaced by a function that returns the empty snapshot and records its address | `main(["dump", "--on", "71:lo"])`; `main(["dump"])` with `ROS_DOMAIN_ID=42` | the first prints one `export CYCLONEDDS_URI=` line on standard error and one snapshot line on standard output, and `observe` got `Address("dds", 71, ("lo",))`; the second prints no export line, and `observe` got `Address("dds", 42, ())` | R104, R107 |
| F110 | `snapshot_small.json` | `select(s)`; `select(s, show_hidden=True)` | 5 nodes and 3 topics, no `/rosout`; then 4 topics | R108 |
| F111 | `snapshot_small.json` | `select` with `/perception`, `/camera`, `talk`, `/demo/*er`, `/chat` | nodes detector and tracker, no topic; node `/camera/driver` and topic `/camera/image_raw`; node `/demo/talker` only; nodes `/demo/listener` and `/demo/talker`; nothing | R109, R111 |
| F112 | both fixtures | `select(small, type_glob="Image")`; `select(big, type_glob="PointCloud2")`; `select(big, "/topic_1*", "PointCloud2")` | topic `/camera/image_raw` and no node; 204 topics; 25 topics, each name starts with `/topic_1` | R110, R111 |
| F113 | a hand-built snapshot with node `/_ros2cli_daemon_0_ab`, topic `/tf`, services `/talker/get_parameters` and `/add_two_ints`, action `/fibonacci` | `select(s)`; `select(s, show_hidden=True)` | only `/add_two_ints` and `/fibonacci`; then everything | R108 |
| F114 | `snapshot_small.json` | `main(["ls", "--from", path])` | standard output equals the first command of the `ls` real output, line for line; no line ends with a space; every character is ASCII | R112 to R114 |
| F115 | a hand-built topic with 5 publisher nodes, 1 endpoint with no node, and no subscriber | `list_text` | the row ends with the first three node ids, then ` (+3) -> -`; `?` sorts after every node id, so it is among the three left out | R112 |
| F116 | `snapshot_small.json` | `main(["ls", "/demo", "--from", path, "--json"])` | one JSON document; `type` is `selection`, `schema` is 1, `source` equals the snapshot's; 2 nodes; each node object equals the node object of the fixture file | R115 |
| F117 | `snapshot_small.json` | `ls nosuch`; `ls nosuch --json`; `ls --from /nonexistent`; `ls --from path --on 71`; `ls --from FILE` where the file holds `{"type":"snapshot","schema":1}` | 1 with empty standard output; 1 with a selection message of four empty lists; 2; 2; 2 with a `roslurk: ` line and no traceback | R116 |
| F118 | the text of `snapshot_small.json` on standard input | `main(["ls", "--from", "-"])` | the same output as F114 | R114 |
| F119 | `snapshot_small.json` | `main(["--from", path, "ls"])`; `main(["--json", "ls", "--from", path])` | the same output as F114; a selection message | R114 |
| C101 | `snapshot_300.json` | time `main(["ls", "--from", path, "--type", "PointCloud2"])` in the test process | under 1.0 s; record the number | R114 |
| `test_ls_into_closed_pipe_is_quiet` | `python -m roslurk.cli ls --from snapshot_300.json` as a child process whose standard output is closed before it writes | wait for the child | empty standard error; exit 0 | errors design (broken pipe) |
| F120 | `snapshot_small.json` | `summarize` | visible 5, 3, 0, 0; hidden 0, 1, 0, 0; 5 processes; hosts `("fake-host",)`; vendors `(("Fast DDS", 5),)`; groups `/` (0 nodes, 2 topics), `/camera` (1, 1), `/demo` (2, 0), `/perception` (2, 0) | R117 |
| F121 | `snapshot_300.json` | `summarize` | visible 300 nodes and 1000 topics; hidden all zero; 7 groups; the group `/` has 0 nodes and 1000 topics; `/perception` has 60 nodes and 0 topics; the group node counts add up to 300 | R117 |
| F122 | `snapshot_small.json` | `main(["--from", path])` | line 1 is `fake  5 nodes  3 topics  0 services  0 actions`; the group table has 4 rows; the output holds the `/chatter` row of the `ls` output; return 0 | R119, R121 |
| F123 | `snapshot_300.json` | `main(["--from", path])` | at most 20 lines; no line starts with `NODES`; return 0 | R121 |
| F124 | `snapshot_small.json` | `main(["--from", path, "--json"])`; `main(["--from", path, "--all"])` | `type` is `summary` and `visible.topics` is 3; line 1 holds `4 topics` and no line starts with `hidden:` | R121 |
| F125 | `snapshot_small.json` | `describe` of `/perception/detector`, `/chatter`, `/rosout`, `/demo/talker`, `/demo/talker` with `show_hidden`, `/nosuch` | 1 node with topics `/camera/image_raw` and `/detections`; the topic alone; the `/rosout` topic; 1 node with topic `/chatter`; 1 node with `/chatter` and `/rosout`; four empty tuples | R118 |
| F126 | `snapshot_small.json` | `main(["show", "/perception/detector", "--from", path])`; `main(["show", "/chatter", "--from", path])` | the first equals the first command of the `show` real output, line for line; the second has `topic /chatter`, `  type  std_msgs/msg/String`, a `publishers` row with `/demo/talker`, `reliable`, `volatile` and `talker[1003] on fake-host` | R120, R122 |
| F127 | `snapshot_small.json` | `show chatter`; `show chattr`; `show zzz` | 0 and the topic block; 1 with `Close names: /chatter` on standard error; 1 with no `Close names` | R122 |
| F128 | the wire text of `assemble(RawGraph(), Source("dds", 0), 0)`, saved in a temporary file | `main(["--from", path])`; `main(["ls", "--from", path])` | both return 1; standard error holds `the snapshot is empty`; standard output is empty | R123 |
| F129 | `cli.observe` replaced by a function that returns the empty snapshot, stamped with the asked domain | `main(["--on", "71"])`; `main(["--on", "71", "--seconds", "0.5", "--json"])` | both return 1; the first prints `roslurk: nothing seen on dds:71 in 4 s. Run 'roslurk scan' to find active systems.` on standard error; the second holds `in 0.5 s` and prints a summary message with all counts at zero | R123 |
| F142 | none | `main(["env", "77:lo"])`; `main(["env", "77"])`; `main(["env", "77:nosuch0"])` | two lines: `export ROS_DOMAIN_ID=77`, and a `CYCLONEDDS_URI` line whose value, read with `shlex.split`, equals `shell_config(interface_config(["lo"]))` (changed with R1004), plus a standard-error line that holds `rmw_cyclonedds_cpp`; one line and empty standard error; return 2 and empty standard output | R135 |
| F1002 | `interface_config` of `lo`, and of `lo` and `eno1`; of `eno1` alone | `shell_config`; `pick_config` with the result as `CYCLONEDDS_URI`, also with `ROS_LOCALHOST_ONLY=1`; `pick_config` with the full config as the URI | the config without the one element, still valid XML; `pick_config` gives the full config back; `eno1` alone is unchanged and gives None; the full config as the URI gives None | R1004 |
| F418 | `server.run` replaced by a function that records its arguments; `ROS_DOMAIN_ID=5` | `main(["serve"])`; `main(["serve", "--on", "77:lo"])`; `main(["serve", "--source", "fake:tests/fixtures/scenario_small.json", "--scan-file", "tests/fixtures/scan_networks.json", "--scan-seconds", "3"])`; `main(["serve", "--on", "77:nosuch0"])` | port 8767 in each; no observer, `start.address` None, `shell` `dds:5`, an opener, a scanner, label `systems list`; a `DdsObserver` on 77, `start.address` `dds:77:lo`, label `dds:77:lo`; a `FakeObserver`, `start.address` `fake`, `scan_seconds` 3, a scanner that returns the file's text, label `fake source`; return 2 with the interface message | R424, R425 |
| F419 | `ROS_DOMAIN_ID` unset | `env_text(parse_address("77:lo"), environ)` and `env_text(parse_address("77"), environ)`, against the standard output of `main(["env", ...])`; `scan_command(10, 4242)` | equal texts; the list `[sys.executable, "-m", "roslurk.cli", "scan", "--json", "--seconds", "10", "--drop-pid", "4242"]` | R426, R415. Changed 2026-11-30 (R1032 of SPEC-web): the list holds `--stream` after `--json` |
| S103 | the bench on domain 72, both nodes started with `ROS_AUTOMATIC_DISCOVERY_RANGE=LOCALHOST` | run `roslurk env 72:lo`; put its two variables in a child environment; run `roslurk ls --seconds 6 --json` there; also run `roslurk ls --on dds:72:lo --seconds 6 --json` in an environment without `ROS_DOMAIN_ID`, `CYCLONEDDS_URI`, `ROS_AUTOMATIC_DISCOVERY_RANGE` and `ROS_LOCALHOST_ONLY` | both list the nodes `/talker` and `/listener` | R135 |
| F150 | `README.md` and `cli.build_parser()` | search the file | every subcommand appears as `roslurk NAME`; `--on 77`, `77:lo` and `dds:77:lo` appear; a table row exists for each exit code 0, 1 and 2 | R136 |
| F606 | a child Python that sets `sys.modules["cyclonedds"] = None` before it imports `roslurk.cli` | `main(["ls", "--from", "tests/fixtures/snapshot_small.json"])` in that child | exit 0, empty standard error, the lines of F114 | R607 |
| H102 | H101 passed ([SPEC-scan.md](SPEC-scan.md)) | `(pixi run roslurk --on 77:lo; pixi run roslurk ls --on 77:lo; pixi run roslurk show /joint_states --on 77:lo) > /tmp/roslurk-h102.txt 2>&1` | about 25 nodes and 48 topics; a hidden line with about 190 services; the owner can read "who talks to whom" from the topic rows | R114, R119 to R122 |
| H103 | a shell of the b2 workspace that uses `rmw_cyclonedds_cpp`, with no `CYCLONEDDS_URI` set | `eval "$(pixi run --manifest-path REPO/pixi.toml roslurk env 77:lo)"; ros2 node list > /tmp/roslurk-h103.txt 2>&1`, where `REPO` is the folder of this repository | the node names of b2, the same set as H102 | R135 |
| H1 | a fresh clone state: `pixi install`, `pixi run web-install`, `pixi run web-build` | the owner follows the README to run the bench and `serve --on 71` | the owner sees `/talker` and `/listener` linked by `/chatter` | R45 |
| F701 | `snapshot_small.json`; `snapshot_300.json` | `index` | small: 5 participants, 5 nodes, 4 topics, 8 endpoints; `published["/demo/talker"]` is `("/chatter", "/rosout")`; `subscribed["/perception/detector"]` is `("/camera/image_raw",)`; `label` of the driver's participant is `driver[1000] on fake-host`, and of an id of 32 `f` characters `ffffffff`. The 300-node fixture: 2749 endpoints | R701 |
| C704 | `snapshot_300.json` | time `index` in the test process, mean of 10; after R726 also `finding_detail` for the 74 findings of `diagnose(s, CHECKS, show_hidden=True)` with one index | `index` under 20 ms; the 74 details under 5 ms (8.48 ms at `74e1ca8`, the audit's number); record both | R701, R726 |
| F702 | `snapshot_small.json`; a hand-built snapshot: topic `/t` with two writers of `/a`, readers of `/b` and of `/a`, one reader with no node and one of `/_tool`; topic `/tf` from `/a` to `/b`; action `/act` with client `/b` and server `/a`; service `/s` with client `/b` and server `/a` | `links`; `links` with `show_hidden` | small: the three links of the last `graph` example of Design, in that order. Hand-built: `/a -> /b` on topic `/t` and `/b -> /a` on action `/act`; with `show_hidden` also `/a -> /_tool` on `/t` and `/a -> /b` on `/tf`; never a link from `/a` to `/a`, and none for `/s` | R702 |
| C701 | `snapshot_300.json` | time `links(index(s))`, then `walk` from `/simulation/unit1/node_210` with `up` 0 and `down` None, mean of 10 each | 1749 links; 300 nodes; the largest `down` of a node is 12 and of a step 13; under 100 ms in sum; record both (2.7 ms and 0.5 ms in the prototype) | R702, R703 |
| F703 | the links of `snapshot_small.json`; three hand-built links `/a -> /b -> /c -> /a` | `walk` with seed `/perception/detector`, 1 and 1; seed `/perception/tracker`, None and 0; both `/perception` nodes, 1 and 1; every node, 0 and 0; seed `/a`, 0 and None | detector: the `/camera/image_raw` step has `up` 1 and `down` None, the `/detections` step `up` None and `down` 1; the nodes are driver (1, None), detector (0, 0), tracker (None, 1). tracker: `/detections` at `up` 1, `/camera/image_raw` at `up` 2. Both: `/detections` at 0 and 0, `/camera/image_raw` at `up` 1. Every node: three steps at 0 and 0. The cycle: `down` 1, 2 and 3, each node once | R703 |
| F704 | `snapshot_small.json`; the `empty_file` fixture of F128, moved from `tests/test_cli.py` to `tests/conftest.py` | `main(["graph", "/perception/detector", "--from", path])`; `graph nosuch`; `graph /perception/detecto`; `graph nosuch --json`; `graph --up x`; `graph --from` the empty file | 0; 1 with `roslurk: no node matches nosuch.` and empty standard output; 1 with a line that ends `Close names: /perception/detector, /perception/tracker`; 1 after a graph message with empty `seeds`, `nodes` and `links`; `argparse`'s exit 2; 1 with `the snapshot is empty` | R704 |
| F705 | `snapshot_small.json`; a hand-built walk with 25 links in one section and one action link | the four `graph` commands of Design; `graph_text` | each output equals Design line for line; every character ASCII; no line ends with a space. The long section prints 20 rows, then `  ... 5 more (--json lists all)`; the action's name cell is `action /act` | R705 |
| F706 | `snapshot_small.json` | `main(["graph", "/perception", "--json", "--from", path])`; the same with `--up all` | one document, keys in table order; `up` 1, `down` 1; 2 seeds; 3 nodes, the driver as `{"id":"/camera/driver","up":1,"down":null}`; 2 links, `/camera/image_raw` with `up` 1 and `down` null, `/detections` with 0 and 0. Then `"up":null` | R706 |
| F707 | `snapshot_small.json`; `cli.observe` replaced by a function that fails the test if called; a hand-built walk of two nodes joined by 7 topics and one action | `graph /perception --mermaid --from path`; `graph --mermaid --json`; `mermaid_text` | the text of Design line for line; 2 with `give --json or --mermaid, not both`; one `-->` line whose label holds five names and `<br/>+2 more`, and one `-.->` line | R707 |
| F708 | the links of `snapshot_small.json`; hand-built links: `/a -> /b -> /d`, `/a -> /c -> /d`, `/a -> /e -> /f -> /d`, and a second topic from `/a` to `/b` | `shortest_paths` driver to tracker; tracker to driver; `/a` to `/d`; `/a` to `/a` | hops 2, count 1, one path of three nodes, two links; hops None, count 0, no path; hops 2, count 2, the paths `(/a, /b, /d)` and `(/a, /c, /d)`, no path through `/e`, and `links` holds both topics from `/a` to `/b`; hops 0, count 1, the path `(/a,)` | R708 |
| C702 | `snapshot_300.json` | time `shortest_paths` from `/simulation/unit1/node_210` to `/navigation/unit2/node_238`, mean of 10 | hops 12; count 9; 9 paths; under 100 ms; record the number (0.4 ms in the prototype) | R708 |
| F709 | `snapshot_small.json` | `path /camera/driver /perception/tracker`; the same with no leading `/`; the reverse; `path /camera/driver /nosuch`; the reverse with `--json` | 0 and the text of Design; the same; 1 with the `no path` line of Design; 1 with `roslurk: no node is named /nosuch.`; 1 after a paths message with `"hops":null,"count":0,"paths":[]` | R709 |
| F710 | `snapshot_small.json`; hand-built links: `/a` to 25 middle nodes to `/z`; a hop of four topics | `paths_text`; `paths_json` | the first example of Design line for line; `PATH 20` is the last block, then `... 5 more paths (--json lists up to 1000)`; the four-topic cell ends ` (+1)`; the message's keys in the order of Design | R710 |
| F717 | the changes of F712 ([SPEC-snapshot.md](SPEC-snapshot.md)); four node cases built from `snapshot_small.json` and a participant `detector`, PID 4567, on `fake-host`: it joins the old participant of `/perception/detector` (second process); the old one then leaves (process gone); it replaces the old one in one step (restarted); a third participant joins the two (process added); hand-built changes: an action server link of a staying node; a link whose endpoints go from 2 to 1; a topic with `changed` types; a node change that names a participant id in neither snapshot | `change_lines`, plain and with `verbose` | the blocks of Design line for line, and a line with `process added:` for the fourth case; then, each change alone: `+ server  /act  /b  action`; a line that ends `2 endpoints -> 1 endpoint`; `~ topic  /t  types: A -> A, B`; the unknown id as its first 8 characters; every character ASCII; no line ends with a space | R717 |
| F718 | `before.json` and `after.json` of Design in a temporary folder; the restart pair of F712 as two files; `cli.observe` replaced by a function that returns the `after` snapshot | `diff before after`; `diff - after` with `before` on standard input; `diff before after --json`; `diff before after -v`; `diff before` with no second file, then with `--json`; the restart pair plain, then with `--processes` | the first output of Design; the same; one `changes` message with `"time":null` and 4 changes; 4 change lines, one of them the `+ topic` line of `/detections_raw` with its type; the first output again, then a message whose `time` is a number; a header of zeros, then one `~ node` line with `restarted:` | R718 |
| F719 | the files of F718; a pair that differs by one reader of `/rosout` only | `diff before after`; `diff before before`; `diff /nonexistent after`; `diff - -`; `diff before after --from before`; the `/rosout` pair, plain and with `--all` | 1; 0; 2 with `cannot read a snapshot from /nonexistent`; 2 with `only one of OLD and NEW may be '-'`; 2 with `--from does not apply`; 0 with `hidden: 1 change (--all shows them)`, then 1 | R719 |
| F720 | `text.base_line` and `text.clock_text` with `TZ=UTC`; then `sources.open_observer` replaced by a `ScriptedObserver`: frame 1 of `scenario_small.json` at once, frame 2 after 0.3 s, an interrupt after 0.6 s; `cli.FOLLOW_THROTTLE` 0.01 | `clock_text(1795960923)`; `base_line` of `snapshot_small.json` at 1795960921; `main(["watch", "--seconds", "0.1"])`; the same with the pattern `/camera` | `14:02:03`; `fake  5 nodes  3 topics  watching since 14:02:01`; 130, and standard output holds two lines: the base line of 5 nodes, then `HH:MM:SS  + node  /demo/late_node  late_node[1001] on fake-host  (1 sub)`; with `/camera` the base line only | R720 |
| F721 | the scripted observer of F720 | `main(["watch", "--json", "--seconds", "0.1"])` | line 1 parses as a snapshot with 5 nodes; line 2 as a `changes` message with `seq` 2, `counts` of 2 added, and a `time` within 5 s of now; 130 | R721 |
| F722 | an opener that fails the test if called; the scripted observer of F720; an opener that raises `ValueError("no interface nosuch0")` | `watch --from x`; `watch --seconds 0.1`; `watch --on 71:nosuch0` | 2 with `watch reads a live system; --from does not apply`; the observer is stopped after the interrupt; 2 with one `roslurk: ` line | R722 |
| F723 | `query.there` on a hand-built snapshot: node `/n`; topic `/w` with a publisher; topic `/r` with readers only; service `/s` with a server; action `/a` with clients only. Then a `ScriptedObserver`: frame 1 at once, frame 2 after 0.2 s; and one that delivers frame 1, then the empty graph after 0.2 s | `there` for each name; `wait /demo/talker`; `wait demo/late_node /chatter`; `wait /demo/talker --gone --seconds 0.1` on the second observer | true for `/n`, `/w`, `/s`; false for `/r`, `/a`, `/nosuch`; 0 with a `there after` line and a time under 0.2 s; 0 after frame 2, with a time of at least 0.2 s; 0 with `gone after`, and not before 0.2 s | R723 |
| F724 | a `ScriptedObserver` with frame 1 only; an opener that fails the test if called | `wait /nosuch --timeout 0.2`; `wait /demo/talker /nosuch --timeout 0.2`; `wait /demo/talker --gone --seconds 0.05 --timeout 0.3`; `wait /x --from f`; `wait /x --gone --timeout 1` | 1 with `roslurk: still missing after 0.2 s: /nosuch`; the same line, without `/demo/talker`; 1 with `still there after 0.3 s: /demo/talker`; 2 with `wait reads a live system`; 2 with `--timeout 1 is shorter than --seconds 4` | R724 |
| F725 | `README.md` | search the text | `roslurk graph`, `roslurk path`, `roslurk diff`, `roslurk watch`, `roslurk wait`, `--mermaid`, a `diff` row in the exit-code table, and a sentence that a time is when roslurk saw the change | R725 |
| F726 | both snapshot fixtures and the snapshot of `scenario_doctor.json` | `ls`, two `show`s and `doctor --check dead-end --all`, as text and with `--json`, before and after the change: the test holds the SHA-256 of each output, taken before the change, in `tests/test_trace.py`, and no file joins `tests/fixtures`; read `text.py` and `doctor.py`. The `show`s name what each snapshot holds: `/chatter` and `/demo/talker` in the small one, `/topic_0` and `/base/unit0/node_103` in the 300-node one, `/scan` and `/robot/slam` in the doctor's. Before the release audit the last two pairs named `/chatter` and `/demo/talker` too, which neither holds, so four goldens were the SHA-256 of empty output | every output byte-equal; every text answer not empty; neither file builds a table from `snapshot.participants` or from every endpoint | R726 |
| F727 | this page | walk the fields of `GraphIndex`, `Link`, `Reach`, `Step`, `Walk` and `Paths`; scan for each name in backticks | every field is found | R727 |
| S701 | the bench on domain 71: a Fast DDS `talker` and a Cyclone `listener` | `roslurk graph /talker --on 71 --seconds 6 --json`, `roslurk path /talker /listener --on 71 --seconds 6` and `roslurk path /listener /talker --on 71 --seconds 6`, each as a child process | a graph message with a link `/talker -> /listener` on `/chatter`; exit 0 and a `1 hop` header; exit 1 with the `no path` line | R704, R709 |
| S702 | the bench on domain 71 | start `roslurk watch --on 71 --seconds 6 --json` as a child process and read its lines; after line 1, start a second Cyclone `talker` named `/late`; stop it with SIGINT; start it again, `kill -9` it and start it again at once; send SIGINT to `watch` | line 1 is a snapshot that holds `/talker` and `/listener` and not `/late`; within 10 s a `changes` message with an `added` `node:/late`; within 5 s one with a `removed` `node:/late`; after the kill, within 5 s one with a `changed` `node:/late` whose `after` holds two ids, and within 15 s one whose `after` holds one; `watch` ends by SIGINT with no traceback; no bench process is left | R720 to R722 |
| S703 | the bench on domain 71, with no node `/late` | `roslurk wait /late --on 71 --timeout 40` as a child process, and 3 s later a Cyclone `talker` named `/late`; `roslurk wait /nosuch --on 71 --timeout 3`; `kill -9` on `/late`, then `roslurk wait /late --gone --on 71 --timeout 40` | exit 0 within 15 s of the node's start, with a `there after` line; exit 1 with `still missing after 3.0 s: /nosuch`; exit 0 with a `gone after` line | R723, R724 |
| H701 | the owner's live system (z1 on domain 0, or b2 on `77:lo`) | the builder runs `pixi run roslurk graph NODE --up 2 --down 2 --on ADDR`, `pixi run roslurk path A B --on ADDR` for two nodes the owner names, and `pixi run roslurk graph NAMESPACE --mermaid --on ADDR`, with all output in `/tmp/roslurk-h701.txt`, and hands the file over | the owner says whether each link is true, whether a link is missing (a service call, a hidden topic), whether the text reads clearly at this size, and whether the Mermaid text draws in a doc | R704, R709 |
| H702 | the owner's live system | the builder starts `pixi run roslurk watch --on ADDR > /tmp/roslurk-h702.txt` and the owner restarts one node, stops one and starts one; then the builder runs `pixi run roslurk dump --on ADDR > /tmp/a.json`, the owner changes one thing, and the builder runs `pixi run roslurk diff /tmp/a.json --on ADDR; echo $?` | one line per thing the owner did, with no line the owner cannot explain; the owner says whether the restart wording reads right, and whether a line with `?` or a late `process gone` line confuses; `diff` prints the owner's change and exits 1 | R718, R720 |

The builder never marks an H check as passed; the owner reports each as pass or fail.

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C101 | seconds for `ls --type PointCloud2` on the 300-node fixture, in process | under 1.0 | 0.008 to 0.009 (`find-and-look` build); 0.010 and 0.008 (two re-runs) | 2026-11-21 |
| C701 | ms for `links` and for a walk of every hop downstream, on the 300-node fixture, in process | under 100 in sum | 1749 links in 3.0 to 3.3, `index` included; the walk of 13 hops in 1.0 to 3.6 (three runs). 2.7 and 0.5 in the prototype of spike 7 | 2026-11-29 |
| C702 | ms for `shortest_paths` between the two furthest nodes of the 300-node fixture, in process | under 100 | 12 hops, 9 paths, in 0.49 and 0.54. 0.4 in the prototype of spike 7 | 2026-11-29 |
| C704 | ms for `index` on the 300-node fixture; ms for the 74 finding details with one index | under 20; under 5 | `index` 0.51 to 0.65 in eight runs; the 74 details 0.04 in four runs, 8.48 without an index (the audit, at `74e1ca8`). One hub flush on `scenario_300.json`, measured as spike 7 did: 22.1 to 23.5 in three runs, its doctor message 1.7 to 1.9; before R726, on the same machine the same day, 34.6 and 35.6, its doctor message 10.9 and 11.2 (29.1 and 10.3 in spike 7) | 2026-11-29 |
| S702 | s until `watch` prints a Cyclone node that joins, leaves, has a second process after `kill -9` and a start, has one process again | 10; 5; 5; 15 | 0.3; 0.4; 0.4; 9.8, each in three runs | 2026-11-29 |
| S703 | s from a Cyclone node's start until `wait` ends; s that `wait --gone` prints after its `kill -9` | 15; none | 0.4; 4.0 (its `--seconds`), each in three runs | 2026-11-29 |

Verification of `find-and-look` step 6, with a re-run on 2026-11-21 (no network needed):

| Command | Expected | Result, `find-and-look` step 6 | Result, 2026-11-21 |
|---|---|---|---|
| `pixi run test` | every fast test passes | 100 passed | 100 passed, 15 deselected |
| `pixi run -e bench test-slow` | every slow test passes; no bench process left | 14 passed; none left | not run |
| `pixi run roslurk --from tests/fixtures/snapshot_300.json; echo $?` | at most 20 lines; `0` | 11 lines; `0` | 11 lines; `0` |
| `pixi run roslurk ls '/topic_1*' --type PointCloud2 --from tests/fixtures/snapshot_300.json \| head -1` | `TOPICS 25` | `TOPICS 25` | `TOPICS 25` |
| `pixi run roslurk show /chatter --from tests/fixtures/snapshot_small.json` | a `topic /chatter` block | `topic /chatter` block | `topic /chatter` block |
| `pixi run roslurk ls nosuch --from tests/fixtures/snapshot_small.json; echo $?` | `1` | `1` | `1` |
| `git grep -n "\-\-domain\|\-\-iface" -- src` | no line | no line | no line |

## Out of Scope (Deferred)

The build order of the slices is in [../tasks/plan.md](../tasks/plan.md).

- `roslurk doctor`: specified in [SPEC-doctor.md](SPEC-doctor.md) on 2026-11-23 (U12 to U17, U28). `doctor`.
- Service links in `graph` and `path` (`--services`): not now
  ([ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md)). Parked.
- Longer paths than the shortest (`path --longer N`): not now
  ([ADR-082](../docs/decisions/ADR-082-path-prints-every-shortest-path.md)). Parked.
- A hold-back for a flapping node in `watch`, an ignore list for changes, and a `--baseline FILE` for `doctor`: not
  now. Parked.
- `wait` for a subscriber, for a message, or for a rate: not now. A message or a rate needs a subscription, which no
  command but `serve` opens ([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)).
- `watch` over a saved file, and a recording that `serve` replays: `timeline`
  ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md)).
- A stale mark for a node that is dead inside its lease: `timeline`, in `serve` only
  ([ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)).
- Latency along a path (U22). Parked.
- `roslurk check`: expected-versus-actual graph, with a failing exit code for CI (U27). Parked.
- Topic rates in the CLI (`hz`, U18 to U20): greenwave_monitor does them well
  ([ADR-034](../docs/decisions/ADR-034-rates.md)). Parked.
- Message contents (U21): left to `ros2 topic echo`; the browser shows live messages in the `inspect` slice.
- Latency along a chain (U22) and process CPU and memory (U33). Parked.
- Executable and launch arguments of a local node (U32): the `release` slice shows PID and executable, and the
  launch arguments on `show --cmdline` only (R928 to R930).
- `ls --by process` (U31), `ls --by host` (U34), `ls --sort links` (U36), a `--host` filter (U38) and a `--names`
  list for greenwave's launch file. Not built; parked.
- A ROS package and a `ros2 eye` command next to the standalone program. Parked.
- A terminal dashboard. Parked.
- Zenoh addresses: built in `zenoh` (R1125 to R1131)
  ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)).
- `env` lines for Fast DDS shells, and `RMW_IMPLEMENTATION` for a DDS address
  ([ADR-033](../docs/decisions/ADR-033-env-prints-two-variables.md)). Parked. A `zenoh:` address prints it (R1127).
- Asking a running `roslurk serve` for its snapshot instead of waiting `--seconds`. Parked.
- One command that installs and runs roslurk: built in `release` (R901 to R910). `pipx run roslurk` and `uvx roslurk`
  from PyPI are untested until the upload ([../tasks/todo.md](../tasks/todo.md), Task 191).

## Open Questions

- Standalone program or ROS package first? The owner's cut of 2026-11-20 left it open.
- Does roslurk drop `hz` for good and point to greenwave_monitor? [ADR-034](../docs/decisions/ADR-034-rates.md) keeps
  rates out of the CLI for now; the final cut is open.

### Builder's rules for `trace`

The spec writer's rules, 2026-11-29, where the owner's answers are silent. Each binds until the owner changes it.
The rules of the change record are in [SPEC-snapshot.md](SPEC-snapshot.md). The builder adds each rule of its own
here, in this form. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| The default hops of `graph` | `--up 1 --down 1`: a node's direct neighbours | `graph /perception --mermaid` also draws the neighbours outside the namespace; `--up 0 --down 0` cuts them |
| `graph` with no pattern | Every node is a seed, so every link is `INSIDE` and the hops do not matter | None |
| The pattern of `graph` | The name rule of `ls` over node ids: `/perception` is that namespace, `talk` matches anywhere | `graph talker` seeds every node with `talker` in its name. `path` and `show` take exact names |
| A link in an `UP` and a `DOWN` section | Printed in both: each section answers its own question | On a cycle one link prints twice |
| Rows per section | 20, then a count | `--down all` on the 300-node fixture prints 197 lines. A real graph is sparser (not measured) |
| A node that feeds itself | No link | A node that reads its own topic shows no loop |
| Mermaid: one arrow per node pair and kind | The names share one label, five at most | A sixth topic between two nodes shows as `+N more` |
| Mermaid: no namespace boxes | Flat | A large diagram has no grouping. The page draws frames |
| `--mermaid`, not `--format mermaid` | One flag beside `--json`. U11's sketch said `--format` | A third format needs a third flag |
| `path` takes node names only | A topic name is "no node of that name" | "From this topic to that node" needs `show` first |
| Paths listed | 20 in the text, 1000 in the JSON, the full count in both | A graph with more than 1000 shortest paths lists the first 1000 by name order |
| `path A A` | 0 hops, one path, exit 0 | None |
| `diff` with one file | It compares with the live graph: `roslurk diff golden.json` | A user who forgets the second file waits `--seconds` for the network |
| `diff` has no pattern | Its positionals are the two files | Narrow with `--json` and `jq` |
| `diff` compares processes only with `--processes` | Yes ([ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md)) | A restart between two dumps of one run shows nothing by default |
| The header of `diff` counts folded changes | Yes, so it equals the `counts` of the JSON | The header says `2 added` above one `+` line; `-v` shows both |
| The time `watch` prints | `HH:MM:SS`, local, with no date | A text log across midnight is ambiguous; `--json` carries the full time |
| `watch` on an empty base | It prints the base line and R123's hint, and keeps watching | None: a system that comes up later prints as it comes |
| `watch` has no end condition | It ends by Ctrl-C, or by `timeout N roslurk watch` | A script that wants "the next change, then stop" uses `wait` |
| A node that flaps | Each change prints ([ADR-085](../docs/decisions/ADR-085-watch-settles-then-prints-changes.md)) | A node on a bad link fills the log |
| `--seconds` below the 0.25 s throttle | The base may be the empty graph, and every node then prints as added | Only `--seconds 0` and tests do this |
| "There" for a topic | It has a publisher | "A subscriber exists" has no flag. A `--sub` option can follow |
| "There" for a service or an action | It has a server | The same |
| `wait` with no `--timeout` | It waits until Ctrl-C | A CI job that forgets the option hangs until its own time limit |
| What `wait` prints on success | One line on standard output: `there after S s` or `gone after S s` | A script that wants silence adds `> /dev/null` |
| `wait` has no `--json` and no `--all` | The exit code is the answer, and names are exact, so nothing is hidden | An agent parses one text line |
| `--json` or `--all` before `wait` | The shared parser takes them, and `wait` ignores them | None |
| `watch` and `wait` refuse `--from` | Exit 2: a file holds one snapshot and cannot change | A script tested against a file uses `diff` or `ls` |
| Where the code lives | `query.py`: `GraphIndex`, `index`, `there`. New `trace.py`: links, walks, paths. `changes.py` and `feed.Follower`: [SPEC-snapshot.md](SPEC-snapshot.md). `cli.py` keeps one function per command | When `cli.py` passes 600 lines, the builder moves the `watch` and `wait` loops to a new `follow.py` and records it here. Done in Task 147 (the owner's call, 2026-11-29): `cli.py` had 621 lines with `watch`, 609 after the move, and 636 with `wait`. One function per command and its parser keep it above 600 |
| R726 changes signatures of built code | `list_text`, `detail_text`, `describe`, `finding_detail`, `doctor_text` and `doctor_json` take the index; SPEC-doctor's text follows in the same commit | A missed caller fails a fast test at once |
| CONSTRAINTS.md's exit-code row | Not edited: it names ADR-028, which names ADR-086 in its status, as it does ADR-072 for `doctor` | A reader of CONSTRAINTS.md alone does not see that `diff`'s 1 means "differs" |
| A node that writes or reads no topic, in `published` and `subscribed` (Task 138) | It has an entry, the empty tuple; every node of the snapshot is in both tables | None: a reader may index by any node id of the snapshot |
| The close names of `graph` (Task 141) | The call of `show`, default cutoff 0.6, over node ids only, so `/perception/detecto` gives the detector and the tracker. The F704 row said the detector alone; the owner chose Design on 2026-11-29, and the row follows | None: the same list as `show` |
| `graph` with no pattern where no node exists at all, hidden or shown (Task 141) | The line is `roslurk: no node to show.`, without the `--all` hint | None: `--all` would show nothing either |
| `path` with two names that are no node (Task 142) | One `no node is named` line per name | A script that reads one line sees the first name only |
| `path` on an empty graph (Task 142) | `no node is named FROM` and `TO`, as `show` does; no R123 line | A wrong `--on` reads as a wrong name; `roslurk --on ADDR` tells the two apart |
| `path` to or from a node that the infrastructure rule hides (Task 142) | It is a node; with no `--all` it has no link, so the line is `no path` | `path /_tool /a` says `no path` where `--all` would find one |
| The last line of `paths_text` for one path more (Task 142) | `... 1 more path (--json lists up to 1000)`: the singular of Text conventions | None |
| A `changed` link whose endpoints are as many as before, with the same distinct types and QoS in another mix (Task 144) | `N endpoints -> N endpoints` | The line says that something changed and not what; `--json` lists both sides. It needs three or more endpoints of one node on one topic |
| A node that came or went and that its snapshot does not hold, from a hand-built list of changes (Task 144) | The line has no process label | None: `diff` never gives one |
| `diff OLD NEW` with `--on` (Task 145) | Exit 2 with `give NEW or --on, not both`, before it reads a file | A script with a shared `--on` in front must leave it out for two files |
| `diff`, `watch` and `wait` take `--from` in their parser, hidden from `--help`, to refuse it (Task 145) | One line and exit 2, not `argparse`'s usage | None |
| The clock time of the base line (Task 147) | The time at which the base came out of the `Follower`, as for every other line; when none came out, the time the settling ended | `watching since` may read up to `--seconds` before the line prints |
| A batch whose every change is folded, such as a topic that came with hidden links only (Task 147) | The text prints nothing; `--json` prints its `changes` message | The text log shows no sign of that topic without `-v` |
| The start of `--timeout` and of the `S` that `wait` prints (Task 148) | The moment after the observer started, before its first snapshot; `S` ends when the answer is known, so it leaves out the observer's stop | `time roslurk wait` reads longer than the printed `S` |
| A name given twice to `wait` (Task 148) | It counts once, also as `x` and `/x` | None |
| How F726 finds a table in `text.py` and `doctor.py` (Task 149) | It reads each dict comprehension in the source, and fails on one over `participants`, `publishers` or `subscribers` | A table built in a loop passes the test |
| The examples marked "expected" | They are the prototype's output. If product code cannot match one for a good reason, the builder stops and reports; it does not edit the example | A wrong example costs one question to the owner |

## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md) Observe only
- [ADR-002](../docs/decisions/ADR-002-cli-first.md) The CLI comes first
- [ADR-003](../docs/decisions/ADR-003-first-cli-slice.md) The first CLI slice is find and look
- [ADR-006](../docs/decisions/ADR-006-native-observers.md) Native observers, no rclpy
- [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md) The wire schema is the boundary
- [ADR-014](../docs/decisions/ADR-014-aiohttp.md) `aiohttp` serves HTTP and WebSocket
- [ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md) The infrastructure rule
- [ADR-026](../docs/decisions/ADR-026-address-option.md) One option `--on ADDR`
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md) No saved context
- [ADR-028](../docs/decisions/ADR-028-exit-codes.md) Exit codes 0, 1, 2
- [ADR-029](../docs/decisions/ADR-029-ascii-output.md) All program text is ASCII
- [ADR-030](../docs/decisions/ADR-030-name-patterns.md) Name patterns
- [ADR-031](../docs/decisions/ADR-031-ls-json-is-a-selection.md) `ls --json` prints a selection
- [ADR-032](../docs/decisions/ADR-032-summary-lists-small-graphs.md) The summary lists small graphs
- [ADR-033](../docs/decisions/ADR-033-env-prints-two-variables.md) `env` prints two variables
- [ADR-034](../docs/decisions/ADR-034-rates.md) Rates
- [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md) `doctor` findings in the CLI first, then the page
- [ADR-072](../docs/decisions/ADR-072-doctor-exit-codes.md) `roslurk doctor` exits 0 clean, 1 findings, 2 could not run
- [ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md) `--skip` and `--ignore`; no ignore file
- [ADR-081](../docs/decisions/ADR-081-links-are-topics-and-actions.md) Links are topics and actions; services wait
- [ADR-082](../docs/decisions/ADR-082-path-prints-every-shortest-path.md) `path` prints every shortest path
- [ADR-083](../docs/decisions/ADR-083-a-restart-is-a-change-on-the-node.md) A restart is a change on the node
- [ADR-084](../docs/decisions/ADR-084-a-change-is-one-fact-keyed-by-names.md) A change is one fact keyed by names; the text folds
- [ADR-085](../docs/decisions/ADR-085-watch-settles-then-prints-changes.md) `watch` settles, prints a base line, then each change
- [ADR-086](../docs/decisions/ADR-086-diff-and-wait-exit-codes.md) `diff` exits as Unix `diff`; `wait` exits 1 on a timeout
- [ADR-145](../docs/decisions/ADR-145-the-default-address-follows-rmw-implementation.md) `RMW_IMPLEMENTATION=rmw_zenoh_cpp` makes the default address `zenoh:` (`zenoh`, proposed)
- [ADR-153](../docs/decisions/ADR-153-env-lines-for-a-zenoh-address.md) `env` lines for a Zenoh address (`zenoh`, proposed)
- [ADR-154](../docs/decisions/ADR-154-eclipse-zenoh-is-a-dependency.md) `eclipse-zenoh` is a dependency (`zenoh`, proposed)
