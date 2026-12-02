# Architecture decision records

An ADR (architecture decision record) records one choice: its context, the options we rejected and what the choice
costs if it is wrong. ADRs are never deleted. A changed decision gets a new ADR that supersedes the old one.

Each file uses the template of the `documentation-and-adrs` skill: Status, Date, Context, Decision, Alternatives
Considered, Consequences. The specs in [../../spec/](../../spec/capability-map.md) link here for the reasons.

## Product and process

| ADR | Decision | Status | Date |
|---|---|---|---|
| [001](ADR-001-observe-only.md) | Observe only: no node, no publish, no subscription, no service call, no parameter set | Accepted; amended by 052 and 056 | 2026-11-19 |
| [002](ADR-002-cli-first.md) | The CLI comes first; the browser is a second reader of the same snapshot; `clickable-graph` waits for `find-and-look` | Accepted | 2026-11-20 |
| [003](ADR-003-first-cli-slice.md) | The first CLI slice is `find-and-look`: `scan`, `env`, summary, `ls`, `show`, `--json`, `--from` | Accepted | 2026-11-20 |
| [004](ADR-004-fresh-code.md) | Fresh code: copy nothing from `ros2graph_explorer`, use it as a feature checklist only | Accepted | 2026-11-19 |
| [005](ADR-005-spec-driven-docs.md) | Docs follow the spec-driven layout: `spec/`, `tasks/`, `docs/decisions/`, `docs/research/`, `CONSTRAINTS.md` | Accepted | 2026-11-21 |
| [048](ADR-048-inspect-after-readable-graph.md) | `inspect` comes right after `readable-graph`, ahead of `doctor` and `trace`; it needs nothing from `trace` | Accepted; order amended by 058 | 2026-11-21 |
| [052](ADR-052-subscribe-to-named-topics.md) | In `inspect`, `serve` subscribes to the topics the page names, best effort and with no node, only while the page names them; amends 001 | Accepted; amended by 069; extended to Zenoh by 147 | 2026-11-22 |
| [058](ADR-058-networks-next-zenoh-parked.md) | `networks` comes right after `inspect`; `networks-and-zenoh` splits, and Zenoh is parked; amends the order of 048 | Accepted; superseded in part by 143 | 2026-11-22 |
| [076](ADR-076-product-named-roslurk.md) | The product is `roslurk`: the command, the package, the page and every doc; `roseye` is retired with no alias | Accepted | 2026-11-23 |
| [077](ADR-077-groundwork-before-trace.md) | A slice `groundwork` runs before `trace`: phases A, B and C of the two design audits now, phase D inside the slice that first uses each item | Accepted | 2026-11-25 |

## Backend and snapshot

| ADR | Decision | Status | Date |
|---|---|---|---|
| [006](ADR-006-native-observers.md) | Python backend with pixi; native observers (a plain Cyclone participant, later a plain Zenoh session), no rclpy | Accepted; PID point answered by 149 | 2026-11-19 |
| [007](ADR-007-wire-schema-boundary.md) | The wire schema is the boundary between backend and readers | Accepted; open point answered by 146 | 2026-11-19 |
| [008](ADR-008-full-snapshot-per-change.md) | The server sends a full snapshot per change, at most one per 250 ms | Accepted | 2026-11-19 |
| [009](ADR-009-node-id-is-full-name.md) | A node id is its fully qualified name; duplicates merge into one node with several participants | Accepted | 2026-11-19 |
| [010](ADR-010-poll-alive-set.md) | The observer polls the alive set every 200 ms | Accepted | 2026-11-19 |
| [011](ADR-011-never-drop-node-claims.md) | The observer never drops a node claim | Accepted; in part superseded by 109 (proposed) | 2026-11-19 |
| [012](ADR-012-no-participant-index.md) | The observer takes no participant index (`ParticipantIndex none`) | Accepted; scoped to DDS by 148 | 2026-11-19 |
| [013](ADR-013-loopback-systems.md) | Systems bound to `lo` are read by an observer bound to `lo` with a `localhost` peer | Accepted; amended by 041 | 2026-11-19 |
| [014](ADR-014-aiohttp.md) | `aiohttp` serves HTTP, WebSocket and static files | Accepted | 2026-11-19 |
| [025](ADR-025-shared-fixtures.md) | Fixtures come from one Python generator and both sides test against them | Accepted | 2026-11-19 |
| [041](ADR-041-lo-keeps-pinging.md) | Bound to `lo`, the observer never prunes its initial peers and pings them every second; amends 013 | Accepted | 2026-11-21 |
| [056](ADR-056-page-names-topics-on-ws.md) | The page names its selected and visible topics on `/ws`; the server takes these two message kinds and discards every other; amends 001 | Accepted | 2026-11-22 |
| [057](ADR-057-rates-only-to-a-naming-page.md) | The server sends `rates` only to a socket that has named topics; the page names its topics on every open | Proposed (builder's ruling) | 2026-11-22 |
| [059](ADR-059-address-in-the-url.md) | The page's URL names the address; `serve` runs one observer per named address, one config per domain; the scan runs in a child process | Accepted; amended by 067 | 2026-11-22 |
| [067](ADR-067-idle-hub-gives-way.md) | A hub that no page uses gives its domain at once to a page that names another address; `busy` waits 1 s for the holder's last socket; amends 059 | Accepted | 2026-11-23 |
| [093](ADR-093-read-both-gid-sizes.md) | The observer reads `ros_discovery_info` with 16-byte Gids and with Humble's 24-byte Gids, told apart by the bytes | Proposed (builder's ruling) | 2026-11-30 |

## Browser page

| ADR | Decision | Status | Date |
|---|---|---|---|
| [015](ADR-015-elk-and-react-flow.md) | ELK.js for layout, React Flow for drawing, TypeScript and Vite | Accepted | 2026-11-19 |
| [016](ADR-016-per-group-layout.md) | Each namespace group is laid out on its own, with ELK's model order kept fixed | Accepted; amended by 045 | 2026-11-19 |
| [017](ADR-017-proxy-edges.md) | ELK gets proxy edges between groups | Superseded by 042 | 2026-11-19 |
| [018](ADR-018-readability-in-first-browser-slices.md) | Readability rules ship in the first browser slices: collapsed start over 30 nodes, bundles, focus fade | Accepted; amended by 044 and 046 | 2026-11-19 |
| [019](ADR-019-bundle-collapsed-ends.md) | A topic with any collapsed end is bundled for all its pairs | Accepted | 2026-11-19 |
| [020](ADR-020-topic-drawing.md) | One publisher and one subscriber give an edge; more give a dot; the shape rule is a placeholder the owner writes | Superseded by 043 | 2026-11-19 |
| [021](ADR-021-default-view.md) | Default view: topics, actions as edges, services not drawn, infrastructure behind one toggle | Accepted | 2026-11-19 |
| [022](ADR-022-infrastructure-rule.md) | The infrastructure rule is the web rule plus seven parameter services | Accepted | 2026-11-20 |
| [023](ADR-023-expand-url-parameter.md) | URL parameter `expand=all` or `expand=none` overrides the start rule | Accepted; amended by 046 | 2026-11-19 |
| [024](ADR-024-playwright-installed-chrome.md) | Browser tests use Playwright with the installed Chrome | Accepted | 2026-11-19 |
| [042](ADR-042-flow-columns.md) | Containers of groups stand in data-flow columns; only containers of nodes go to ELK. W14 3.0% | Accepted; amended by 045 and 047 | 2026-11-21 |
| [043](ADR-043-port-cards.md) | A node is a card with one row per topic; a loose topic and a bus topic get a row and no line | Accepted; amended by 051 | 2026-11-21 |
| [044](ADR-044-settings-frames-and-views.md) | Every look choice is a setting kept in the URL; frames by process, namespace or none; full and condensed views; highlight as the default focus | Accepted; amended by 051 | 2026-11-21 |
| [045](ADR-045-one-pass-for-small-views.md) | A view of at most 150 lines is laid out in one ELK pass with ports; a larger view keeps the flow columns | Accepted; amended by 047 and 049 | 2026-11-21 |
| [046](ADR-046-open-with-the-url-settings.md) | The page opens with the settings of the URL; the 30-node start rule goes if 300 cards lay out in under 2000 ms | Accepted; condition held with 047 | 2026-11-21 |
| [047](ADR-047-flow-columns-for-large-containers.md) | A container with more than 150 lines of its own gets flow columns, not ELK; amends 042 and 045 | Accepted; amended by 049 | 2026-11-21 |
| [049](ADR-049-tile-layout.md) | A tile layout as a value of a new `layout` setting, routed by our own channel router; libavoid-js not used; amends 045 and 047 | Accepted; amended by 050 | 2026-11-22 |
| [050](ADR-050-names-between-tiles-cover-nothing.md) | A name between tiles covers no line, name, card or frame header; tiles stand 64 px apart | Accepted | 2026-11-22 |
| [051](ADR-051-park-styles-b-and-c.md) | Styles B and C are parked; `readable-graph` closes on style A | Accepted | 2026-11-22 |
| [053](ADR-053-decode-in-the-page.md) | The page decodes messages with `@foxglove/rosmsg2-serialization`; the server forwards raw bytes, the type name and the announced type hash | Accepted | 2026-11-22 |
| [054](ADR-054-definitions-install-bundle-paths.md) | Definitions come from named `share/` folders, then a ROS install, then a bundled Jazzy set; a definition whose RIHS01 hash differs is not used | Accepted; amended by 065 and 069 | 2026-11-22 |
| [065](ADR-065-built-in-message-database.md) | roslurk ships a built-in database of 418 RoboStack Jazzy message definitions with their RIHS01 hashes, searched after the folders; `--msgs` takes a whole colcon `install/` folder; amends 054 | Accepted | 2026-11-23 |
| [069](ADR-069-taps-take-the-writers-announced-type.md) | A tap reads a writer that announces its XTypes type with that type, fetched from the writer; the page decodes with its `.msg` spelling, before any folder; amends 052 and 054 | Accepted | 2026-11-23 |
| [079](ADR-079-delete-the-dot-view.md) | Delete the dot view and its tests; the flow-column layout takes its own input; W13 to W15 take a card view | Accepted | 2026-11-25 |
| [080](ADR-080-page-keeps-unknown-names.md) | The page shows a doctor check it does not know and keeps URL keys it does not own; one test checks the five facts the page copies from Python | Accepted | 2026-11-25 |

## Command line

| ADR | Decision | Status | Date |
|---|---|---|---|
| [026](ADR-026-address-option.md) | One option `--on ADDR` replaces `--domain` and `--iface`; a bare number is a domain | Accepted; amended by 068, 138 and 144 | 2026-11-20 |
| [027](ADR-027-no-saved-context.md) | No saved context: with no `--on`, roslurk follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI` | Accepted; amended by 060 and 145 | 2026-11-20 |
| [028](ADR-028-exit-codes.md) | Exit codes: 0 found, 1 found nothing, 2 could not run | Accepted; amended by 072 for `doctor`, by 078, by 085 for `watch --json` and by 086 for `diff` | 2026-11-20 |
| [029](ADR-029-ascii-output.md) | All program text is ASCII | Accepted; its sentence on names superseded by 107 (proposed) | 2026-11-20 |
| [030](ADR-030-name-patterns.md) | A pattern with a leading `/` matches at part boundaries; any other pattern matches anywhere | Accepted | 2026-11-20 |
| [031](ADR-031-ls-json-is-a-selection.md) | `ls --json` prints a selection, not a snapshot; `--from` accepts snapshots only | Accepted | 2026-11-20 |
| [032](ADR-032-summary-lists-small-graphs.md) | The summary also lists every node and topic while the graph has at most 12 visible nodes | Accepted | 2026-11-20 |
| [033](ADR-033-env-prints-two-variables.md) | `env` prints `ROS_DOMAIN_ID` and `CYCLONEDDS_URI` only | Accepted; amended by 153 | 2026-11-20 |
| [034](ADR-034-rates.md) | Rates: not in the CLI for now (greenwave_monitor does them); the browser measures visible topics inside a budget | Accepted; amended by 055 | 2026-11-20 |
| [055](ADR-055-rate-budget.md) | The rate budget: the topics in the canvas window, up to 5000 msg/s and 4 MB/s in sum, set by `serve` options; large types on a click; amends 034 | Accepted | 2026-11-22 |
| [060](ADR-060-serve-opens-the-systems-list.md) | `serve` with no `--on` opens the systems list; the shell's address is one row of it; amends 027 for `serve` | Accepted; amended by 064 and 066 | 2026-11-22 |
| [064](ADR-064-systems-list-left-panel.md) | The systems list is a left panel beside the graph; a row switches the graph in place; both side panels are resizable; amends 060 | Accepted | 2026-11-22 |
| [066](ADR-066-open-on-the-shell-address.md) | A fresh page with no address opens the shell's address beside the systems list; amends 060 | Accepted | 2026-11-23 |
| [063](ADR-063-default-port-8767.md) | `serve` listens on port 8767 by default | Proposed (builder's ruling) | 2026-11-22 |
| [078](ADR-078-crash-exits-2-ctrl-c-130.md) | An unexpected error exits 2 with its traceback; Ctrl-C ends a command by SIGINT (130) with no traceback; `serve` keeps 0 on Ctrl-C; amends 028 | Accepted | 2026-11-25 |

## Doctor

| ADR | Decision | Status | Date |
|---|---|---|---|
| [070](ADR-070-doctor-checks-and-severities.md) | `doctor` ships seven checks: `reliability`, `durability`, `types` as errors; `duplicate` as a warning; `unclaimed`, `near-name` and `dead-end` as info, `dead-end` off by default | Accepted | 2026-11-23 |
| [071](ADR-071-doctor-cli-first-then-page.md) | Findings show in `roslurk doctor` first, then on the page; the checks live once, in `doctor.py`; `serve` sends a `doctor` message | Accepted | 2026-11-23 |
| [072](ADR-072-doctor-exit-codes.md) | `roslurk doctor` exits 0 when clean, 1 on a finding at or above `--fail-on`, 2 when it could not run; amends 028 | Accepted | 2026-11-23 |
| [073](ADR-073-silence-by-flags-and-url.md) | A known finding is silenced by `--skip` and `--ignore`, or the URL's `skip=` and `ignore=`; roslurk reads no ignore file | Accepted | 2026-11-23 |
| [074](ADR-074-no-more-qos-policies-yet.md) | The snapshot reads no more QoS policies for now; deadline, liveliness and ownership are parked | Accepted | 2026-11-23 |
| [075](ADR-075-silent-check-in-the-page-only.md) | The `silent` check runs in the page only, on the taps the page already holds; no command but `serve` subscribes | Accepted | 2026-11-23 |

## Trace

| ADR | Decision | Status | Date |
|---|---|---|---|
| [081](ADR-081-links-are-topics-and-actions.md) | `graph` and `path` walk topic links and action links; services wait; the infrastructure rule keeps hidden topics out | Accepted | 2026-11-29 |
| [082](ADR-082-path-prints-every-shortest-path.md) | `roslurk path` prints every shortest path; a path never holds a node twice | Accepted | 2026-11-29 |
| [083](ADR-083-a-restart-is-a-change-on-the-node.md) | A restart is a change on the node, which stays one node; builds on 009 | Accepted | 2026-11-29 |
| [084](ADR-084-a-change-is-one-fact-keyed-by-names.md) | A change is one fact, keyed by names and never by a DDS id; the JSON lists every change and the text folds a node's own links | Accepted; amended by 092 | 2026-11-29 |
| [085](ADR-085-watch-settles-then-prints-changes.md) | `roslurk watch` settles for `--seconds`, prints one base line, then each change; `--json` is one document per line; amends 028 for `watch --json` | Accepted | 2026-11-29 |
| [086](ADR-086-diff-and-wait-exit-codes.md) | `roslurk diff` exits 0 with no change and 1 with a change, as Unix `diff`; `roslurk wait` exits 1 on a timeout; amends 028 for `diff` | Accepted | 2026-11-29 |
| [092](ADR-092-a-second-process-folds-its-endpoint-counts.md) | Under a node whose processes changed, the text folds a link whose endpoint count alone changed; amends 084 | Accepted | 2026-11-29 |

## Timeline

| ADR | Decision | Status | Date |
|---|---|---|---|
| [087](ADR-087-history-in-memory-plus-a-named-file.md) | The timeline keeps its history in memory; `serve --record FILE` writes a file only when the user names one | Accepted | 2026-11-29 |
| [088](ADR-088-history-lives-in-serve-as-packed-snapshots.md) | The history lives in each hub of `serve`, as packed full snapshots, at most 1000 or 128 MB, and ends with its hub | Accepted | 2026-11-29 |
| [089](ADR-089-one-schema-version-per-message-type.md) | Each message type has its own schema version; a snapshot carries no time, the time travels beside it; builds on 007 | Accepted | 2026-11-29 |
| [090](ADR-090-a-past-view-freezes-the-live-parts.md) | While the page shows a past graph, rates and live messages stop, the findings are the past snapshot's, and the URL holds the time as `at=` | Accepted | 2026-11-29 |
| [091](ADR-091-stale-by-pid-on-own-host.md) | `serve` marks a node stale when its process on roslurk's own host has ended; a node on another host is never marked | Accepted | 2026-11-29 |
| [094](ADR-094-the-page-copies-the-fold-rule.md) | The page copies the fold rule under a parity fixture and writes each mark's words itself; the `changes` message stays at schema 1 | Proposed (builder's ruling) | 2026-11-30 |

## Scan

| ADR | Decision | Status | Date |
|---|---|---|---|
| [035](ADR-035-tranche.md) | A tranche is one transport, one domain and one interface set; `scan` prints one row per domain with the vendor as a column | Accepted; amended by 061 | 2026-11-20 |
| [036](ADR-036-scan-probes-local-domains.md) | `scan` probes every local domain by default; `--passive` skips it; the default listen is 10 s | Accepted; amended by 121 and 122 (proposed) | 2026-11-20 |
| [037](ADR-037-row-address-fewest-interfaces.md) | A row's address names the fewest interfaces that reach every process, physical first | Accepted; amended by 068 | 2026-11-20 |
| [038](ADR-038-local-systems-by-port-pairs.md) | Local systems are found with `ss -H -ulnp` and the port-pair rule | Accepted | 2026-11-20 |
| [039](ADR-039-scan-uses-stdlib-sockets.md) | The scan listener uses plain standard-library sockets | Accepted | 2026-11-20 |
| [040](ADR-040-scan-json-without-arrival.md) | The scan JSON has no arrival interface and no time per participant | Accepted | 2026-11-20 |
| [061](ADR-061-split-a-domain-by-reach-groups.md) | `scan` splits a domain into one row per reach group; amends 035 | Accepted; amended by 122 (proposed) | 2026-11-22 |
| [062](ADR-062-discovery-server-named-not-read.md) | `scan` names a Fast DDS Discovery Server and the local domains it cannot read; it does not read them | Accepted | 2026-11-22 |
| [068](ADR-068-address-names-an-ipv4-address.md) | An address may name one IPv4 address of this host; on an interface with two subnets, `scan` names the address on the sender's subnet; amends 026 and 037 | Accepted | 2026-11-23 |
| [121](ADR-121-the-scan-reports-partial-results.md) | The scan reports its result so far each time it changes; a probe reports a participant when it first sees it; the scan message gets `done` and moves to schema 2; `scan --json --stream`; amends 036 | Proposed | 2026-11-30 |
| [122](ADR-122-quick-look-at-the-shells-domain.md) | The scan probes the shell's domain on `lo` and on each physical interface from its first moment, one read-only observer each, by Cyclone's `ExternalDomainId`; amends 036 and 061 | Proposed | 2026-11-30 |
| [123](ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md) | `GET /api/scan` streams the scan as JSON lines when asked by `Accept`; `serve` remembers the last finished scan in memory and the list says its age | Proposed | 2026-11-30 |

## Release

| ADR | Decision | Status | Date |
|---|---|---|---|
| [100](ADR-100-apache-2-0-and-version-0-1-0.md) | roslurk is licensed under Apache-2.0; the first upload is version 0.1.0; one generated file names every bundled component | Proposed | 2026-11-30 |
| [101](ADR-101-a-build-hook-puts-the-page-in-the-wheel.md) | A hatch build hook puts the built page into the wheel as `roslurk/web`, and refuses a build without it | Proposed | 2026-11-30 |
| [102](ADR-102-release-build-from-pixi-and-trusted-publishing.md) | One pixi task builds the release files; a version tag publishes them to PyPI with trusted publishing | Proposed | 2026-11-30 |
| [103](ADR-103-local-programs-travel-in-the-snapshot.md) | The programs of processes on roslurk's host travel in the snapshot as a `local` section; the snapshot moves to schema 2, and readers take 1 and 2 | Proposed (builder's ruling) | 2026-11-30 |
| [104](ADR-104-program-words-by-default.md) | A snapshot holds the words that name a program, cut to 512 characters and escaped to ASCII; the whole command line only for `show --cmdline` | Proposed (builder's ruling) | 2026-11-30 |
| [105](ADR-105-program-checked-by-process-name.md) | A participant's program shows when `/proc` agrees with its announced process name; with no process name it shows unchecked | Proposed (builder's ruling) | 2026-11-30 |
| [106](ADR-106-serve-answers-only-its-own-origin.md) | `serve` answers only a `Host` it serves, a WebSocket only from its own origin and `/api/*` only to its own pages; it has no login, so bind it to loopback | Proposed | 2026-11-30 |
| [107](ADR-107-names-print-escaped.md) | Every character of printed text outside printable ASCII but newline prints as an escape; every JSON document of the command line is ASCII; supersedes one sentence of 029 | Proposed | 2026-11-30 |
| [108](ADR-108-a-slow-page-gets-the-newest-frames.md) | A slow page gets the newest frame of each kind; more than 100 waiting `changes` frames close its socket | Proposed | 2026-11-30 |
| [109](ADR-109-bounded-claims-and-sightings.md) | The observer keeps at most 4096 claims, dropping gone participants' first; the scan keeps at most 10 000 sightings per domain; supersedes 011 in part | Proposed | 2026-11-30 |
| [116](ADR-116-a-newline-in-a-name-prints-escaped.md) | A newline inside a value from the watched system prints as `\x0a`; only the program's own lines break; `graph --mermaid` escapes `"` and `#`; narrows 107 | Proposed (builder's ruling) | 2026-11-30 |
| [117](ADR-117-the-announced-hash-picks-among-every-source.md) | With an announced hash the server sends every candidate definition in order (`--msgs`, the matching built-in text, `AMENT_PREFIX_PATH`) and the page takes the first that matches; amends the order of 054 and 113 | Proposed (builder's ruling) | 2026-11-30 |
| [118](ADR-118-python-3-12-to-3-13-and-cyclonedds-11-1.md) | roslurk installs on Python 3.12 and 3.13 only, with `cyclonedds` 11.1 | Proposed (builder's ruling) | 2026-11-30 |
| [119](ADR-119-one-public-commit-per-release.md) | The public repository gets one commit per release, made by `tools/publish_snapshot.py`, which stops on a home path, the host name or a foreign mail address | Proposed | 2026-11-30 |
| [120](ADR-120-time-budgets-scale-on-a-ci-runner.md) | The workflows multiply the fast tests' time budgets by 3; a plain run keeps them | Proposed | 2026-11-30 |
| [126](ADR-126-readme-gifs-recorded-by-a-script-from-mock-systems.md) | A script records the README's GIFs from the real page on the mock systems; a filter in the recorder replaces this machine's names and drops the scan's other systems; the README links each GIF by an absolute raw URL | Proposed (builder's ruling); amended by 127 and 141 | 2026-11-30 |
| [127](ADR-127-readme-images-by-path-full-urls-in-the-package.md) | The README names each image by its path, which GitHub draws in a private repository; the build gives the package's description full raw URLs for PyPI; replaces one ruling of 126 | Proposed (builder's ruling) | 2026-12-01 |
| [128](ADR-128-gifs-captured-at-2x-with-jetbrains-mono.md) | The README's GIFs are captured at 2x and drawn 1600 px wide; their captions and terminal use JetBrains Mono; adds to 126 | Proposed (builder's ruling); amended by 141 | 2026-12-01 |
| [129](ADR-129-definitions-of-services-and-actions.md) | A service's and an action's parts are types of the built-in database, picked by the hash their endpoints announce; the page asks for them with `define`; amends 056, 065 and 113 | Proposed (builder's ruling) | 2026-12-01 |
| [130](ADR-130-a-fresh-page-moves-to-a-system-with-activity.md) | A fresh page whose view stays empty for 2 s moves to the busiest system the scan found, until a click or a key; amends 066 | Proposed (builder's ruling) | 2026-12-01 |
| [131](ADR-131-topic-table-opens-with-its-own-filter.md) | The topic table opens by default; a filter of its own hides rows, apart from the search, which lights; its height is dragged, 120 to 900 px | Proposed | 2026-12-01 |
| [132](ADR-132-theme-setting.md) | A setting `theme` (`system`, `light`, `dark`, `sepia`, `sequoia`) and a button in the status bar; tokens hold `light-dark()` and `color-scheme` picks them; the owner's new light and dark palettes | Proposed | 2026-12-01 |
| [133](ADR-133-a-mark-click-shows-that-marks-snapshot.md) | A click on a timeline mark shows that mark's own snapshot, the newest one too; supersedes the mark-click rule of R815 | Proposed | 2026-12-01 |
| [134](ADR-134-one-fixed-look-from-the-look-lab.md) | The owner's look-lab picks are one fixed look, not settings: 13 px UI text, small capital headings, tabular digits, title strips, dense shaded table rows with a ground by state, a filled header | Proposed | 2026-12-01 |
| [135](ADR-135-font-setting-and-two-shipped-fonts.md) | A setting `font` (`mono`, `inter`, `plex`, `system`) over three font variables; Inter and IBM Plex Sans ship with the page; no mono font ships, so the card widths stay; relates to 128 | Proposed | 2026-12-01 |
| [136](ADR-136-table-direction-keys-and-row-grounds.md) | A second header click reverses the table (`tableDir`); the keys walk its rows; a `silent` row and a row the doctor names with an error or a warning take a faint ground; adds to 134 | Proposed | 2026-12-01 |
| [137](ADR-137-table-filter-language-in-the-url.md) | The table filter takes field terms joined by "and", lives in the URL key `tableFilter`, and a cell's menu writes its terms; amends 131 | Proposed | 2026-12-01 |
| [138](ADR-138-a-demo-address-plays-a-bundled-mock-robot.md) | The addresses `demo` (turtlesim) and `demo-amr` play mock robots from scenarios in the package, in every command; two rows under the systems list open them, and the status bar reads `not a live system`; amends 026 | Proposed | 2026-12-01 |
| [139](ADR-139-turtlesim-types-in-the-built-in-set.md) | The built-in message set holds turtlesim's types: `turtlesim` for Humble and Jazzy, `turtlesim_msgs` for Kilted and Lyrical; adds to 113 | Proposed | 2026-12-01 |
| [140](ADR-140-readme-badges-are-no-images-of-the-tree.md) | The README's four badges are `<img>` tags from img.shields.io, not Markdown images, so the rules for images of the tree stay; adds to 127 | Proposed | 2026-12-01 |
| [142](ADR-142-a-new-layout-holds-the-read-card.md) | A new layout moves the view with the selected card, or the one nearest the centre, so the card a person reads stays put on the screen | Proposed | 2026-12-01 |
| [141](ADR-141-light-readme-gifs-and-a-dark-set.md) | From 0.2.0 the README shows light GIFs in `docs/media/`, and a dark set of the same scenes stays in `docs/media/dark/`; `promo --theme light\|dark` colours the page, the caption bar and the terminal; replaces one ruling of 126, amends 128 | Proposed | 2026-12-01 |

## Distributions

| ADR | Decision | Status | Date |
|---|---|---|---|
| [110](ADR-110-a-bench-of-each-distributions-own-nodes.md) | "Works with distribution X" is measured on a bench of that distribution's own nodes: one pixi environment each, Docker for Iron, the tests marked `distro` | Proposed | 2026-11-30 |
| [111](ADR-111-readers-announce-no-type.md) | roslurk's readers announce no XTypes type, so they match a writer by name; Kilted's Fast DDS writers announce a type Cyclone refuses | Proposed | 2026-11-30 |
| [112](ADR-112-a-ros-writers-type-is-not-fetched.md) | A tap does not fetch the XTypes type of a writer that announces a ROS type hash; amends 069 | Proposed | 2026-11-30 |
| [113](ADR-113-one-message-database-for-four-distributions.md) | One built-in message database for Humble, Jazzy, Kilted and Lyrical; the announced hash picks the text, and no hash picks Humble's; amends 065 | Proposed | 2026-11-30 |
| [114](ADR-114-two-localhost-configs-and-a-shell-config.md) | The range variable gets a config on the default interface, `ROS_LOCALHOST_ONLY` the `lo` config; the env lines leave out the element Cyclone DDS 0.10 refuses; amends 013 and 041 | Proposed | 2026-11-30 |
| [115](ADR-115-fast-dds-3-machine-id-is-this-host.md) | A Fast DDS 3 process that announces this host's machine ID reads with this host's name | Proposed | 2026-11-30 |

## Zenoh

The `zenoh` slice, specified 2026-12-01.

| ADR | Decision | Status | Date |
|---|---|---|---|
| [143](ADR-143-zenoh-leaves-the-parked-list.md) | `zenoh` leaves the Parked list as slice 15, with the scope of 058; supersedes 058 in part | Accepted (the owner) | 2026-12-01 |
| [144](ADR-144-zenoh-address-names-one-router.md) | A `zenoh:` address names one domain behind one router: `zenoh:D` (router `127.0.0.1:7447`), `zenoh:D:HOST`, `zenoh:D:HOST:PORT`; amends 026 | Proposed (builder's ruling) | 2026-12-01 |
| [145](ADR-145-the-default-address-follows-rmw-implementation.md) | With no `--on`, `RMW_IMPLEMENTATION=rmw_zenoh_cpp` makes the default address `zenoh:<ROS_DOMAIN_ID>`; amends 027 | Proposed (builder's ruling) | 2026-12-01 |
| [146](ADR-146-zenoh-tokens-become-one-raw-graph.md) | A Zenoh observer, a client session with shared memory off, turns the liveliness tokens into one raw graph in DDS spelling; `assemble` has no Zenoh branch; answers 007's open point | Proposed (builder's ruling) | 2026-12-01 |
| [147](ADR-147-zenoh-taps-read-through-a-ring.md) | A Zenoh tap is one plain subscriber per named topic, read through a bounded ring from roslurk's own thread; extends 052 | Proposed (builder's ruling) | 2026-12-01 |
| [148](ADR-148-constraints-a-zenoh-floor.md) | CONSTRAINTS.md gains a Zenoh floor: a client that declares nothing, taps through a ring, an unchanged token set; no test talks to port 7447; scopes 012 | Proposed (builder's ruling) | 2026-12-01 |
| [149](ADR-149-zenoh-processes-from-the-routers-admin-space.md) | A Zenoh process gets its host from the router's admin space and its PID from this host's TCP socket table; no PID is a normal outcome | Proposed (builder's ruling) | 2026-12-01 |
| [150](ADR-150-the-scan-asks-the-local-router.md) | The scan asks the router at `127.0.0.1:7447` for every domain at its start, one row `zenoh:D` per domain, found by `router` | Proposed (builder's ruling) | 2026-12-01 |
| [151](ADR-151-zenoh-in-the-server-and-the-page.md) | `serve` opens a Zenoh address as any other; its exclusive key is the full address; the page needs a label and nothing else | Proposed (builder's ruling) | 2026-12-01 |
| [152](ADR-152-doctor-qos-checks-are-quiet-on-zenoh.md) | On a Zenoh snapshot the doctor checks `reliability` and `durability` find nothing; narrows 070 | Proposed (builder's ruling) | 2026-12-01 |
| [153](ADR-153-env-lines-for-a-zenoh-address.md) | `env` of a Zenoh address prints `RMW_IMPLEMENTATION`, `ROS_DOMAIN_ID`, and for a named router `ZENOH_CONFIG_OVERRIDE`; amends 033 | Proposed (builder's ruling) | 2026-12-01 |
| [154](ADR-154-eclipse-zenoh-is-a-dependency.md) | `eclipse-zenoh>=1.10,<2` is a dependency, imported only when a Zenoh session opens | Proposed (builder's ruling) | 2026-12-01 |
