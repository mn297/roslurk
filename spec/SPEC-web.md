# Spec: web

The `web` module serves snapshots to browsers and draws them as a live graph. `src/roslurk/server.py` answers HTTP,
pushes each new snapshot, doctor message, history change and rate over a WebSocket, and serves the built page. `web/`
turns a snapshot into cards, frames, boxes and lines, lays them out with ELK, flow columns or tiles, and draws them with
React Flow. The page sends only `inspect` and `watch`; `serve` then taps the named topics, best effort, with no node
(ADR-001, ADR-052, ADR-056).

## Tech stack

| Part | Choice | Version |
|---|---|---|
| Server | Python with `aiohttp` for HTTP, WebSocket, files and the test client (ADR-014) | 3.12; `aiohttp>=3.9` |
| Node runtime | `nodejs` from conda-forge through pixi | `22.*` |
| Language, bundler, unit tests | TypeScript, Vite, Vitest | `^5.6`, `^8.3.8`, `^5.1.1` |
| UI | React, React DOM | `^19.3.1` |
| Drawing | `@xyflow/react` (React Flow) (ADR-015) | `^12.12.1` |
| Layout | `elkjs` (ADR-015) | `0.12.1`, pinned exact |
| Message decoding | `@foxglove/rosmsg`, `rosmsg2-serialization`, `rosmsg-msgs-common`, `cdr`, all MIT (ADR-053, ADR-054); dev: `@foxglove/message-definition` types | `5.0.5`, `3.1.2`, `3.3.0`, `3.5.1`, `0.5.0`, pinned exact |
| Browser tests | `@playwright/test` on the installed Chrome, `channel: 'chrome'` (ADR-024) | `^1.65.1` |

Scripts in `web/package.json`: `"test": "vitest run"`, `"build": "tsc --noEmit && vite build"`, `"dev": "vite"`.

Facts the stack rests on:

- `elkjs/lib/elk.bundled.js` runs in Node without a Worker, so W13, W14, W211, C203 and C204 run under Vitest.
- The page loads ELK with `import workerUrl from 'elkjs/lib/elk-worker.min.js?url'` and `new ELK({ workerUrl })`; the
  `vite/client` types in `tsconfig.json` let `tsc` accept `?url`.
- Vite 8 transforms JSX with oxc (`oxc: { jsx: { runtime: 'automatic' } }`, no React plugin); it ignores `esbuild`
  options, and `tsc` rejects that key (TS2769).

## Commands

Run from the repository root. Every command goes through pixi.

```bash
pixi install && pixi run web-install        # Python env, Node 22, web/node_modules
pixi run test                               # every fast Python test, the server's in tests/test_server.py
pixi run web-test                           # web unit tests; prints W14, C203 and C204
(cd web && pixi run npx tsc --noEmit)       # type check; prints nothing when clean
pixi run web-build                          # writes web/dist/index.html (runs tsc first)
pixi run e2e                                # builds, starts the fake servers, runs the B tests, prints C3, C4, C201, C202
pixi run -e bench test-slow -k end_to_end   # S7 on bench domain 71
pixi run web-build && pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767
pixi run roslurk serve --on 71 --port 8767  # a real domain; open http://127.0.0.1:8767
```

Without `web/dist`, `/` answers `Web UI not built. Run: pixi run web-build`. `pixi run npm run dev` in `web/` serves
the page with hot reload and proxies `/api` and `/ws` to `serve`'s default port 8767 (R425). If Playwright cannot
find Chrome, run `npx playwright install chromium` in `web/` and remove `channel` from `playwright.config.ts`.

## Project structure

Each `web/src/X.test.ts` tests `X.ts` in Node. "Pure" means it imports no React, React Flow, elkjs or `@foxglove`
package (Code style).

Server:

- `src/roslurk/server.py`: `make_app`, `run`, `child_scanner`, the request guard; `_Hub` (one observer, its
  `SnapshotFeed`, its sockets), `_TapDesk` (admission, `rates`, `definitions`, samples), `_Hubs` with the `_Ledger` of
  caps across hubs, `_Outbox`, `_Recorder`, `_Replay`. R16 to R20, R310 to R316, R410 to R416.
- `src/roslurk/budget.py`: `admit`. R311. `definitions.py`: `find_definitions`. R315, R335 to R337.
- `src/roslurk/ros_msgs.json.gz`: the built-in type database, written by `tools/build_msgdb.py` (`pixi run msgdb`).
  R336.
- `src/roslurk/demo/`: the bundled mock robots `turtlesim.json` and `amr.json`, with `samples/`. R1077 to R1079.
- `src/roslurk/cli.py` (`serve`, R21, R43) and `messages.py` belong to SPEC-cli and SPEC-snapshot.
- `tests/test_server.py` (F15 to F21; `INTERVALS` shortens every server's periods), `test_budget.py`,
  `test_definitions.py`, `test_wire_parity.py` (F603); `tests/helpers.py`, `conftest.py`: shared fakes and fixtures.
- `tests/slow/`: `test_end_to_end.py`, `test_type_hashes.py` with `type_hashes.py`, `test_msgdb.py`,
  `test_timeline.py`, `helpers.py`.
- `tests/fixtures/`: `snapshot_*.json`, `scenario_*.json`, `scan_*`, `samples/`, `type_hashes.json`,
  `recording_old.ndjson`.

Web config: `web/package.json` and `package-lock.json`; `tsconfig.json` (`strict`, `noUnusedLocals`,
`noUnusedParameters`, includes `src`, `e2e`, `promo`); `vite.config.ts` (oxc JSX, dev proxy, Vitest on `src/` and
`promo/` only, `test.silent: false`); `playwright.config.ts` (viewport 1600 by 1000, one worker, 60 s, one server
per `SERVERS` row, stopped with SIGINT); `index.html` and `src/main.tsx`, the page shell. `.gitignore` holds
`web/test-results/`, `web/playwright-report/`, `node_modules/` and `dist/`.

`web/src/`, React:

- `App.tsx`: the left systems panel and `GraphPage` (settings, selection, fold, search, drawing; rebuilds the view
  only when a `VIEW_FIELDS` field changes). R34, R37, R40, R41, R207, R212, R214 to R224.
- `CardCanvas.tsx`: React Flow, `toFlow`, the start zoom, one `LayoutScheduler`. R212, R213, R218, R224.
- `canvasNodes.tsx`, `LineEdge.tsx`, `MiniNode.tsx`: nodes, lines, mini-map rectangles. R37, R215, R223.
- `StatusBar.tsx`, `AddressPicker.tsx`: the header and its address picker. R41, R216, R219, R429, R430.
- `SystemsList.tsx`: the systems list and its address form. R417 to R420.
- `TopicTable.tsx`: the topic table. R221, R222, R1057 to R1063.
- `SettingsPanel.tsx`, `LegendPanel.tsx`: settings by `GROUPS`; one legend entry per drawn mark. R214, R217.
- `InspectPanel.tsx`, `PanelBlock.tsx`, `MessageBlock.tsx`, `TypeBlock.tsx`, `CallBlock.tsx`: the inspect panel. R317
  to R319, R325, R1040 to R1043, R1091, R1148. `encode.ts`, `calls.ts` (pure): R1146, R1147, R1149.
- `DoctorPanel.tsx`: the findings list. R518 to R527, R604.
- `TimelineStrip.tsx`, `useTimeline.ts`: the timeline strip, its keys, `at`. R807 to R822.
- `ResizeHandle.tsx`, `useSession.ts` (`useGraphSession`, the `Stores` context).
- `styles.css`, `fonts/` (Inter, IBM Plex Sans, licences): theme tokens, `--k0` to `--k9`, `--hl`. R42, R1048,
  R1051 to R1056.

`web/src/`, no React:

- `wire.ts`: message types, guards, `READS`, the facts copied from Python. R22, R603. `connection.ts`: R33.
- `session.ts`: `GraphSession`, owner of the socket and the stores. `requests.ts`, `samples.ts`, `rates.ts`,
  `definitionStore.ts`, `timelineStore.ts`, `tfStore.ts`, `emitter.ts`: stores and asks. R320, R325, R326, R1257.
- `tf.ts` (pure): the TF table's rows, cells and counts. R1258 to R1260, R1268.
- `settings.ts` (pure): `DEFAULTS`, `CHOICES`, `GROUPS`, `parseSettings`, `settingsQuery`. R201, R217, R225, R329.
- `url.ts`: `readPage`, `writePage` and the `with*` writers. R605.
- `cards.ts` (pure): `buildCards`, `foldedSet`, `ColourRegistry`, `VIEW_FIELDS`. R202 to R210. `ids.ts`: id
  constructors, `parseId`.
- `names.ts`, `order.ts` (pure): name rules, `sourceLabel`, `visibleCounts`; `OrderRegistry`. R23, R24.
- `lights.ts`: pure light rules, `hoverLights`, `LightStore`. R215, R222, R223, R331.
- `legend.ts`, `topicRows.ts`, `selection.ts`, `viewport.ts` (pure). R217, R218, R220, R221.
- `cardGeometry.ts` (px sizes, R210), `cardLayout.ts` (`layoutCards`, `layoutBounds`, `pageRects`; R211, R218),
  `flowColumns.ts` (`layoutView`, `ELK_OPTIONS`; R30 to R32), `tileLayout.ts` and `channelRouter.ts` (R226 to R228),
  `elkGlue.ts`, `layoutScheduler.ts` (one layout at a time, the newest view next, 4 kept).
- `facts.ts`, `watch.ts`, `messageView.ts` (pure); `decode.ts`, `typeTree.ts`. R317 to R325.
- `doctor.ts` (R518 to R527, R604), `timeline.ts` (pure, R807 to R822), `systems.ts` and `scanStream.ts` (R417 to
  R420, R1030 to R1036), `panels.ts`, `text.ts`, `testHook.ts` (`window.__roslurk`).
- `testFixtures.ts`: shared test helpers; ships in no build.

Elsewhere:

- `web/e2e/`: `servers.ts` (`SERVERS`), `helpers.ts` (`hook`, `cardDrawn`, `select`, `shot`, ...), `serve.py` (four
  invented interfaces), and one `.spec.ts` per area: `live`, `interaction`, `cards`, `inspect`, `systems`, `early`,
  `doctor`, `timeline`, `table`, `look`, `security`. A spec that imports another runs its tests again.
- `web/promo/`: the README GIF scenes, run by `tools/promo.py`.
- `docs/shots/`: the screenshots git tracks.

## Design

### Server

`server.py` serves the page, the snapshots and the socket over aiohttp (R16 to R21), and is the only importer of
`aiohttp` (`cli.py` imports it inside `serve`). It imports no `scan` and no `cli`: observers come from the opener, the
env text from `env`, the scan from the scanner. `budget.py` and `definitions.py` import the standard library and
`roslurk.messages`, `roslurk.model`, `roslurk.observer` only.

| Route | Response |
|---|---|
| `GET /`, other paths | A file of the web folder (R20), `index.html` for `/`; one catch-all handler. No `index.html`: 200 `Web UI not built. Run: pixi run web-build`. 404 for a missing file, a path outside the folder, or one `Path.resolve` cannot read, such as `/%00` (R956) |
| `GET /api/start` | 200, `start` |
| `GET /api/scan` | 200, one scan message; 503 `scan is off for this serve`; 502, the scan's error. `Accept: application/x-ndjson` streams (R1030) |
| `GET /api/env?on=ADDR` | 200, what `roslurk env ADDR` prints; 400, the error |
| `GET /api/snapshot?on=ADDR&seq=N` | ADDR's hub's newest snapshot or history entry `N` (R809). 404 with no hub or entry, or a `seq` over 20 digits (R975). No `on`: the start hub |
| `GET /api/doctor?on=ADDR&seq=N` | That entry's doctor message, every check (R809) |
| `GET /ws?on=ADDR` | The socket of ADDR's hub; no `on`, the start hub |

`default_web_dir(package)` is `package/web` when it holds `index.html` (a wheel), else `web/dist` two folders up
(R902, R903, ADR-101).

#### Hubs (R410 to R416)

A hub holds one observer, its snapshot and `seq`, its sockets and its taps; one per address key
`format_address(parse_address(text))` (`fake` for a fake source). The start hub is `serve --on`'s or the fake
source's. `serve` passes `make_app` an opener (address to observer) and a scanner; `observer` is None on the systems
list. Intervals: `throttle` 0.25, `rates_every` 1.0, `samples_every` 0.1 s. Observer threads hand raw graphs over with
`loop.call_soon_threadsafe`.

A socket picks its hub (R411, ADR-059, ADR-067): no `on`, the start key (none: `no_address`); a bad address:
`bad_address`; an open hub of the key: that hub; no opener: `one_address`. An open hub of another key on the same
domain (equal `sources.exclusive_key`: Cyclone holds one config per domain per process) gives way at once with no
socket (R432); with a socket, wait up to `BUSY_WAIT_SECONDS` = 1.0 s and retry (R433), else `busy` (R412). Else a new
hub from `opener`; a `ValueError` is `bad_address`. A hub other than the start hub stops `HUB_LINGER_SECONDS` = 10 s
after its last socket (R413). `refused` (`text` cut to 400 characters) closes the socket (R416):

| Reason | `text` | Code |
|---|---|---|
| `busy` | `domain D is open as HELD in another page` | 4409 |
| `bad_address` | the error, as `bad address 'abc': domain must be a number from 0 to 232` | 4400 |
| `no_address` | `this serve opens on the systems list; name an address with ?on=` | 4404 |
| `one_address` | `this serve shows KEY only` | 4403 |

#### Frames

- **Snapshot (ADR-008).** A raw graph starts a 250 ms timer if none runs; then the `SnapshotFeed` (R606) assembles
  the newest. If `to_wire`, `seq` aside, differs from the last (first the empty snapshot), `seq` rises and every
  socket gets it. Page messages other than `inspect`, `watch` and `define` are discarded.
- **Doctor (R518, ADR-071).** After each numbered snapshot the hub sends `doctor_json(diagnose(snapshot, CHECKS,
  show_hidden=True), snapshot)`, computed once; the page filters (R520).
- **History (R807, R808, ADR-088).** A `feed.History` per hub keeps each numbered snapshot, its text and time
  (`--history N`, default 1000, 0 off; 128 MB cap). A new socket gets `history`; each later snapshot brings `changes`.
  Messages: R801 to R806 of SPEC-snapshot.md; change record R711 to R714.
- **Stale (R810, ADR-091).** Every second a hub checks this host's participants by `host.pid_alive` (`/proc/PID`,
  true with no `/proc`). A PID seen alive and then gone is stale and gets a note (time, nodes, label), kept while the
  history holds an older entry. On a change, and to a new socket, the hub sends `stale` (`messages.stale_json`).
- **Programs (R931, ADR-103 to ADR-105).** A hub reads its processes once (`make_app(processes=...)`, else
  `host.processes_of(observer)`) for its feed's `local` section (R921 of SPEC-snapshot.md, R924 to R927 of
  SPEC-observer.md) and its `StaleLook`. A replay reads no `/proc`.
- New socket order: snapshot, doctor, `history`, `stale`, `recording`.
- **Outbox (R955, ADR-108).** One sending task per socket. A waiting `snapshot`, `doctor`, `rates`, `stale`, `tf` or
  `definitions` (per type) is replaced in place. `history`, `changes` and `recording` are never dropped; past
  `CHANGES_BACKLOG` = 100 `changes` the socket closes with 1013 `slow reader`. One sample in flight (R314).

#### Taps (R310 to R316, R414, ADR-052, ADR-055, ADR-056)

Each socket keeps its newest selected topic (`inspect`) and window list (`watch`) (R310). `budget.admit` is pure and
returns the wanted set and one state per topic (R311), each second and on each change:

1. Candidates: selected topics in socket order, then window topics; each name once.
2. Not in `tap_topics` (the snapshot's topics and the status topics, R1200) or no publisher: `no_writer`. Selected:
   tapped outside the rate caps; a status topic's tap is latched.
3. A window topic of `sensor_msgs/msg/Image`, `CompressedImage`, `PointCloud2`, `PointCloud` or
   `nav_msgs/msg/OccupancyGrid`, or `mean_size` over 64 KiB: `large`.
4. Others take their `hz` and `bytes_per_s` from what the caps leave, else `over_budget`; both marks hold while asked.
5. At most 200 taps, 50 new per round (`waiting`); an unasked tap lingers 5 s; `--no-subscribe`: `off`.

Tap state: `counting` with an `hz`; else after 5 s `unmatched` (`matched` 0) or `silent`; else `waiting`.
`observer.set_taps` runs only on a change (`TapSpec`: first type, `selected`, `latched`; R312, R608). `rates` every 1 s
and on each request change (R313). Every 0.1 s a binary `sample` goes when `received` rose (R314), with the sample's
send time and roslurk's take time in its header (R1209). Caps cover all hubs: a
`_Ledger` subtracts the others' last use (R414). Options (R316): `--rate-msgs` 5000, `--rate-bytes` 4000000, `--msgs
DIR`, `--no-subscribe`.

#### Scanner (R415)

`scan_command` runs `roslurk.cli scan --json --stream --seconds S --drop-pid PID` (R405) as a child. Exit 0 or 1 with
one scan message: 200; else, or no end in `seconds + 30` s: 502 and the last 20 stderr lines. Concurrent requests
share one scan; the last is kept (R1031, R1032). `--scan-file PATH` starts no child.

#### Record and replay (R811, R812, R976, ADR-087)

`serve --on ADDR --record FILE` writes the `recording` line, then one flushed `frame` line per numbered snapshot. No
`--on`, a fake source or `--from`: exit 2; an existing `FILE`: exit 2 `FILE exists; name a new file`. A hub that
gives its domain away stops recording. `serve --from FILE` opens no observer: a `_Replay` hub holds every frame, its
pages get `recording`, open on the last frame as a past view (R822), and the status bar reads `replay: ADDRESS
recorded from TIME DATE`. `feed.recording_lines` unpacks gzip. Faults
exit 2 with `roslurk: cannot read a recording from PATH: TEXT`:

- `line 1 is not the recording line of roslurk serve --record`
- `line 1 is a recording of schema N; this roslurk reads schema 1; a newer roslurk wrote it`
- `line 1 names a bad address: ERROR` (cut to 200 characters)
- `line N is a frame of schema M; this roslurk reads schema 1`
- `line N is not a whole frame` (any line but the last)

#### Access checks (R951 to R958, R974, ADR-106)

`serve` has no login; one middleware keeps out other sites' pages.

- **Host (R951, R974).** Allowed: `127.0.0.1`, `localhost`, `[::1]` or `--host`, each with the port; no case; no port
  is 80. With `--host` `0.0.0.0` or `::` any IP literal passes. Else 403 `roslurk: refused: the Host header names no
  address this serve listens on. Open the page by the machine's IP address, or start serve with --host set to the
  name in the address bar`. Host names stay refused (DNS rebinding).
- **Origin (R952).** `/ws` with `Origin` not `http://` plus `Host`: 403 `roslurk: refused: a WebSocket from another
  origin`. `/api/*` with `Sec-Fetch-Site` not `same-origin` or `none`: 403 `roslurk: refused: a request from another
  site's page`. A missing header passes. `web/vite.config.ts` proxies to `http://127.0.0.1:8767` with `changeOrigin`.
- **Bind (R953).** A non-loopback `--host` prints `roslurk: serve listens on HOST with no login; anyone who can reach
  port PORT can read the graph, subscribe to its topics and call its services` on stderr.
- **Socket (R954).** `PAGE_TEXT_MAX` 256 KiB (larger: 1009), heartbeat 30 s.
- **Headers (R957).** All: `X-Content-Type-Options: nosniff`, `Content-Security-Policy: default-src 'self';
  base-uri 'none'; object-src 'none'; form-action 'none'; frame-ancestors 'none'`. `Cache-Control: no-cache` on
  `index.html` and `/api/*`. `.woff2` is `font/woff2` (Python 3.12 lacks it).
- **Texts (R958).** `parse_address` echoes at most 200 characters and refuses domains over three digits before
  `int`. `/api/env` cuts its 400 text to 400.

Default bind `127.0.0.1:8767` (R21, R425, ADR-063): `foxglove_bridge` takes 8765. No `--on` opens the systems list
(ADR-060).

Open: the flush runs on the event loop (audit item P16), 29.2 ms on 300 nodes plus 3.7 ms of history. C802 records
it; over 50 ms, move pack and diff to a thread or trim the doctor message with R726's index.

| ID | Rule | Tests |
|---|---|---|
| R902 | Page from `web` beside `server.py`, else `web/dist` | F902, R908's install check |
| R931 | Feed and `StaleLook` share the hub's processes | F931 |
| R951 | Disallowed `Host`: 403, route not run | F951 |
| R952 | Foreign `Origin` or `Sec-Fetch-Site`: 403 | F952 (on F16's app), B951 |
| R953 | Non-loopback bind warns on stderr | F953 |
| R954 | 256 KiB frames, 30 s pings | F954 |
| R955 | Newest frame per kept kind; past 100 `changes` close; no `changes` dropped | F955 |
| R956 | Unreadable path: 404 | F956 (on F20's app) |
| R957 | `nosniff` and CSP everywhere; `no-cache` on `index.html` and `/api/*` | F957, B952 |
| R958 | Echo at most 200 characters; texts at most 400 | F958 |
| R974 | The Host 403 names the IP address and `--host` | F974 |
| R975 | `seq` over 20 characters: 404 | F975 |
| R976 | Reads gzip; names each fault above | F976 |

### Message definitions

After an `inspect`, the hub sends `definitions` for the topic's first type, once per socket and type, and again when
it changes (R315). The type comes from the snapshot, never from the page, so a page cannot name a file. Results are
kept per type and hashes.

- **Writer's texts (R340, ADR-069).** The writer's own texts (R339) beat every folder, which may hold an older
  version: `source` `the type the writer announces`, `announced` true.
- **Sources with no hash (R335 to R337).** Each `--msgs DIR`, then `<entry>/share` of `AMENT_PREFIX_PATH`; `pkg/msg/
  Name` is `<folder>/pkg/msg/Name.msg`. A `--msgs DIR` with no `<pkg>/msg/` stands for `DIR/share`, then each
  `DIR/<pkg>/share` (colcon, R337, ADR-065). Last, the built-in `src/roslurk/ros_msgs.json.gz`, read once. Each type
  and nested type comes from the first source that holds it. A nested type is a non-primitive field type, array marks
  cut; `pkg/Name` is `pkg/msg/Name`; a bare `Name` is in the same package. At most 100 types; files over 64 KiB are
  skipped. None found: `source` null, empty `texts`. A `ValueError` on a path counts as unreadable (R959).
- **Built-in set (R336, R1006, ADR-113).** JSON `schema` 2: `distros` (`humble`, `jazzy`, `kilted`, `lyrical`),
  `packages` (version, licences, urls per distribution), `types` (`pkg/msg/Name` → entries of `text` and `in`:
  distribution → RIHS01 hash, null for Humble). `builtin_choice(ros_type, hashes)`: the distributions giving a
  writer's hash, oldest first; an unknown hash, the newest holding the type; no hash, the oldest. Nested types come
  from the same distribution. `source`: `roslurk's built-in set (Jazzy, Kilted, Lyrical)`. Generated by
  `pixi run msgdb` (`tools/build_msgdb.py part DISTRO` per distribution, then `merge`), never edited. It reads files
  whole (a `#` can sit in a string constant) and writes sorted gzip with time 0: the same packages give the same
  bytes. `pixi.toml` adds turtlesim's packages (R1079).
- **Unitree packages (R1269, R1270; notices R1271 in SPEC-cli; ADR-166).** The built-in set also holds `unitree_api`,
  `unitree_go` and `unitree_hg` (8, 24 and 11 types) from `https://github.com/unitreerobotics/unitree_ros2`, folder
  `cyclonedds_ws/src/unitree/`, at the pinned commit `668d1ec5a05d1c38d3306bdca7d59f2ba3581a88` (2026-07-02). RoboStack
  does not package them, so `pixi run msgdb` first fetches that commit into `build/unitree_ros2/` and stops unless `git
  rev-parse HEAD` gives the pinned hash (`msgdb-fetch`). Each distribution's `part` then adds the three packages' `.msg`
  texts, hashed with that distribution's own `rosidl_adapter` and `rosidl_generator_type_description` (RoboStack's
  `ros2-rosidl-adapter` and `ros2-rosidl-generator-type-description`, pinned in its msgdb feature), as colcon hashes
  them; Humble has no hash, as for every other type. In `packages`, each of the three gives the commit's first 7
  digits as its version (its `package.xml` says `0.0.0`), its `package.xml` licence name `BSD 3-Clause License`, the
  repository URL at the commit, and `rights`, the copyright line of the repository's `LICENSE`. A type of these
  packages names its origin in `source`, `roslurk's built-in set (unitree_ros2 668d1ec)`, in place of the
  distributions (`definitions.PINNED`). The robot-only types a Unitree B2 carries
  (`unitree_go/msg/SymState`, `unitree_api/msg/RequestSlam`, `unitree_interfaces/msg/*` and others) have no public
  source and stay out. A Unitree SDK program is a plain DDS writer and is decoded from the type it announces (R340),
  never from these texts. A Humble writer announces no hash, so a node built from another version decodes with
  upstream's text unchecked: the `SportModeState` of one B2's on-board workspace adds a `PathPoint path_point` field
  that upstream lacks.
- **Candidates (R983, ADR-117).** `find_definitions(ros_type, msgs, environ, hashes=())`, with the tap's
  `type_hashes`. With a hash: one candidate per source holding the type, in order `--msgs` folders, the built-in set
  (when `builtin_match` gives a distribution with the hash), `AMENT_PREFIX_PATH` folders. A folder's candidate takes
  types from itself first; the built-in one takes nested types from `--msgs`, then its distribution, never
  `AMENT_PREFIX_PATH`. The first 4 with distinct texts are kept: the first is `source` and `texts`, the rest `others`
  (`Texts`). `definitions_json` writes schema 2.
- **Services and actions (R1040 to R1042, ADR-129).** `part_types` (`definitions.PARTS`): `srv/X` has `request`
  and `response`; `action/X` has `goal`, `result` and `feedback`, whose hashes come from `X_SendGoal_Request`,
  `X_GetResult_Response` and `X_FeedbackMessage`. A folder part is a section of `X.srv` or `X.action` split at `---`
  lines. `assemble.announced_hashes(raw)` collects `RawEndpoint.type_hash`. On `define {ros_type}` the hub sends one
  `definitions` per part, if a service or action of its snapshot has the type; it opens no tap.

| ID | Rule | Tests |
|---|---|---|
| R959 | A type name that raises `ValueError` on a path counts as unreadable | F959 |
| R983 | Candidates in order; the page takes the first hash match; no hash keeps R335 and R1006 order | F983, W983 |
| R1040 | Parts and their nested types are found in folders and the database | F1040 |
| R1041 | The database holds every part, `std_srvs` included | F1041, F320, S308, S1011, S1040 |
| R1042 | `define` sends one `definitions` per part of a snapshot type, by announced hash | F1042, F1043, F1044, S1040 |
| R1079 | The set holds `turtlesim` (Humble, Jazzy) and `turtlesim_msgs` (Kilted, Lyrical); the notices name both | F1079, F320, F906 |

### Inspect panel

- **Program (R932).** `processBlock` in `facts.ts` adds `exe` when not null, and `command` (`commandText(argv)`, as
  `shlex.join`) when `argv` differs from `[exe]`; absent fields keep old facts equal (W301). While `panelProcess` is
  on, the panel shows `executable EXE` and `command WORDS` (`data-testid` `exe`, `command`).
- **Versions (R933).** `READS.snapshot` of `wire.ts` is `[1, 2]`; `definitions` reads 1 and 2.
- **Definitions.** `DefinitionStore.choose` tries the server's candidates, then the page's bundle, with
  `pickDefinition`: the first whose hash equals the announced one; with none, the first. The panel names the source.
- **Parts (R1043).** With `panelType` on, an action's panel ends with `goal`, `result`, `feedback` blocks (type,
  tree with closed folds; `no field` when empty). A part's type line holds its source as its `title`; the source
  draws as a line under the type only while the page checks the definition or has none. In a node's panel one
  `services` block lists the services under the labels `serves N` and `calls N` (`data-services`; a list with no
  service draws no label), and each entry folds `request` and `response`. In a fold, the name of a part stands in a
  64 px column beside its tree, and an open fold has a 2 px `--accent` rule down its left side. The page sends
  `define` when a block first draws and after each reopen.
- **Type (R1091, ADR-134).** Names 12 px `--text`, details 11 px `--text-muted` (`--text` on a lit entry), head
  13 px weight 600, type tree 11 px. A 1 px `--box-border` line tops each block. `roslurk-fact-wide` blocks (message,
  definition, `services`) span the width; others use a 76 px name column. `lineParts` mutes a message line's
  name up to its first `: `.
- **Decode (R960).** `decode.ts` wraps `CdrReader.prototype.sequenceLength` of `@foxglove/cdr` 3.5.1 at import: a
  count over the bytes left fails with `sequence of N elements in M bytes` before allocation.

| ID | Rule | Tests |
|---|---|---|
| R932 | A kept program shows `executable` and a differing `command` | W932, B932 (written, not run) |
| R933 | The page reads snapshot schema 1 and 2 and refuses others | W933, W1, F801 |
| R960 | A sequence count over the bytes left fails before allocation | W951 |
| R1043 | Action and service parts draw as above; `define` is resent after a reopen | W1040, W1041, B1040 |
| R1091 | No detail larger than its name; wide blocks keep their shape; message names muted | W1091, B1091, B1040, H1091 (open; seen in `dark` and `light` only) |

### Service calls (R1145 to R1149, ADR-155)

The page calls a service by hand. The page writes the request bytes and reads the response bytes; the server only
passes them on, as it passes a topic's samples (ADR-053). Messages: `call` and `reply`, R1144 of
[SPEC-snapshot.md](SPEC-snapshot.md); transports and forms: R1140 to R1143 of [SPEC-observer.md](SPEC-observer.md).

- **Server (R1145).** `_TapDesk` answers each `call` with one `reply` frame through the page's outbox, kind
  `reply ID`. It checks the newest snapshot with `calls.call_form` and the bytes with `check_request`, then runs the
  observer's `call` in a worker thread (`loop.run_in_executor`) with `CALL_SECONDS`, so the event loop keeps serving.
  `ros_type` in the header is `TYPE_Response`; `type_hash` the first hash the endpoints announce for it
  (`announced_hashes`), else null. Refused before any thread starts, with the text as `error`: each `CallFailed` of
  `call_form`; `this source takes no call` for an observer with no `call` (a recording, R816's past snapshots stay the
  page's affair); `another call runs on this system` while one call of this hub is in flight. An exception of the
  call other than `CallFailed` is logged and reads `the call failed: TEXT`. A page that closed gets nothing. `serve
  --no-subscribe` changes nothing here: a call is no subscription. R953's warning names the calls.
- **Encode (R1146).** `encode.ts` (pure, beside `decode.ts`) gives `encodeMessage(definitions, rosType, value) ->
  Uint8Array`: little-endian plain CDR with the header `00 01 00 00`, written by `MessageWriter` of
  `@foxglove/rosmsg2-serialization` after `encode.ts` has checked the value itself, the inverse of `decodeSample`
  for the primitives, `string`, nested types, fixed arrays, bounded and unbounded sequences, `time` and `duration`.
  A 64-bit integer takes a number up to 2^53, a `bigint` or a decimal string, so `"9007199254740993"` keeps its
  last digit; a number past 2^53 is refused, as `JSON.parse` has already rounded it. It throws `Error` naming the
  field path, an unknown key before a missing field: `c: no such field`, `a: missing`, `a: not an int64`, `a: V is
  out of range for TYPE`, `a: N items, not M` (fixed array), `a: N items, over the bound B`, `a: N bytes, over the
  bound B` (a string, in UTF-8 bytes), `a: not an object`, and `a: wstring is not supported` (its CDR form differs
  between vendors, and neither the writer nor the reader has one). `decodeSample(encodeMessage(v))` gives `v` back
  (W1146).
- **Prototype (R1147).** `prototype(definitions, rosType)` gives the value a new request starts as: each field its
  `.msg` default when it has one, else 0, `false`, `""`, an empty sequence, a fixed array of that length, a nested
  prototype; 64-bit integers as numbers, or past 2^53 as decimal strings. `encodeMessage` takes every prototype
  that holds no `wstring`.
- **Call block (R1148).** With `panelCall` on (Inspect group, `true` first, text `Call a service by hand`), each
  `serves` and `calls` entry of a node's panel that is a service with a server holds, under its `request` and
  `response` parts, a block `data-testid="call"` with `data-service="NAME"`: a `<textarea data-testid="call-request">`
  holding the prototype as JSON with 2 spaces, a `<button data-testid="call-send">Call</button>`, a `<button
  data-testid="call-reset">Reset</button>` that puts the prototype back and is off while the text is the prototype,
  and `data-testid="call-result"`. The block sits in the service's fold, so `panelType` off hides it too. The request is
  written with the texts `serve` sent for `TYPE_Request` only, never the page's bundled set: no hash on the page
  checks a request's definition, and a wrong one would command the robot with wrong bytes. The button is off, with
  the first of these reasons in `data-testid="call-off"` beside it (`callOff`): the page shows a past snapshot or a
  recording (`calls need the live system`); the socket is not live (`no connection to serve`); the request's
  definitions have not come or hold no text (`no definition of the request; start serve with --msgs DIR`); the
  textarea is not JSON (`not JSON: MESSAGE`). While this block's call is in flight the button is off and reads
  `Calling...`. A press encodes the value (an encode error, or `the request is N bytes; a call takes at most 65536`
  over `CALL_MAX`, shows in `call-result` and sends nothing), sends `call` with the next id, and
  on the `reply` with that id shows: an `error` as text; else the response decoded with the `TYPE_Response`
  definitions in the message tree of a topic's panel (`msgView`, `arrayCap`), above one line `reply in N ms`, and
  when `matched` is false also `first reply after the request; a Fast DDS reply names no caller` plus, when the
  service has clients, `other clients: NODE LIST`. A reply that does not decode shows `the response does not decode:
  MESSAGE` and its size. An action entry holds no call block. The text and the last result stay by service name
  until a reload, so the panels of a server and of a client of one service show one block state.
- **Store (R1149).** `CallStore` (`calls.ts`, pure) numbers the calls from 1, keeps each block's text, state and
  last reply by service name, and drops a reply whose id no call waits for. A socket that closes fails the waiting
  calls with `the connection closed before the reply`. `wire.ts` gives `callText(id, service, rosType, bytes)`, with
  the bytes in base64, and `parseReplyFrame(buffer)`, which returns null for another header type; `READS.reply` is
  `[1]`; `CALL_MAX` copies `messages.CALL_MAX` (F603). `connection.ts` hands a binary frame to `parseSampleFrame`,
  then to `parseReplyFrame`.

| ID | Rule | Tests |
|---|---|---|
| R1145 | The hub answers each `call` with one `reply`: the bytes of the observer's reply, or each refusal's text; the loop serves other pages meanwhile | F1145, S1142 |
| R1152 | **Service lines.** With `services` on (on by default), `buildCards` gives each service that the infrastructure rule shows a link of kind `service` from its clients' cards to its servers', with rows, a table entry and the tag `SRV`; its line is dotted; a click on it opens the service's name, types, servers and clients. With `services` off the view is the same as before | W1152, B1152 |
| R1153 | **Service count.** With `showServices` on (off by default), a card's `counts` ends with `N srv`, the services its node serves that the infrastructure rule shows, when N is 1 or more, joined by ` · ` after the in and out counts; a folded box's `foot` gains `N services`, the sum over its nodes | W1153 |
| R1146 | `encodeMessage` writes what `decodeSample` reads back, for every field kind, and throws by field path | W1146 |
| R1147 | `prototype` gives defaults, and every prototype encodes | W1147 |
| R1148 | The call block draws, stays off for each reason of Design, sends one `call` per press and shows the reply | W1148, B1148, H1140 |
| R1149 | `CallStore` pairs replies with calls by id; `callText` and `parseReplyFrame` match the server's frames | W1149, F801 |

### Goals (R1200 to R1205, ADR-160, ADR-161)

A click on an action shows its live goals. An action server writes a `GoalStatusArray` on `A/_action/status` at each
status change: every goal it still holds, each with its id, its acceptance stamp and its status. The writer is
reliable, transient local, keep last 1, so it keeps its last array for a reader that comes late. The server taps the
topic and forwards the bytes with their send time (ADR-053, ADR-161); the page decodes them and keeps the rows. The
taps: R1206 to R1208 of [SPEC-observer.md](SPEC-observer.md); the header: R1209 of [SPEC-snapshot.md](SPEC-snapshot.md).

- **Status topic (R1200).** `budget.tap_topics(snapshot)` gives the snapshot's topics, then for each action with a
  server one made-up `Topic` `A/_action/status` of type `STATUS_TYPE` = `action_msgs/msg/GoalStatusArray`, with one
  publisher per server node (`Endpoint` id and participant `""`, reliable, transient local). Assembly rule 6 of
  [SPEC-snapshot.md](SPEC-snapshot.md) keeps the real status topic out of `snapshot.topics`, so a name in the list that
  ends in `/_action/status` is always made up (`is_status_topic`). `_TapDesk.round` hands the list to `admit`, and
  `_send_definitions` looks the selected topic up in it. `admit` gives a selected status topic
  `TapSpec(STATUS_TYPE, selected=True, latched=True)`, the only latched tap; an action with no server gives
  `no_writer`. No other code reads the list, since its made-up endpoints are not discovered ones.
- **Ask (R320).** `askedTopic(facts, settings)` (`facts.ts`) gives the topic the page asks for: a selected topic's name
  while `panelMessage` or `panelRate` is on; the status topic of a selected action with a server while `panelMessage`
  is on; else null.
- **Rows (R1201).** `goals.ts` is pure. `GoalRow` holds `id` (the 32 hex digits of `goal_info.goal_id.uuid`), `status`
  (the code 0 to 6, named by `STATUS_NAMES`: `UNKNOWN`, `ACCEPTED`, `EXECUTING`, `CANCELING`, `SUCCEEDED`, `CANCELED`,
  `ABORTED`), `start` (`goal_info.stamp` in s since 1970: the server's clock when it accepted the goal), `end` (s or
  null), `bound` (true when `end` is only an upper bound) and `gone`. `goalRows(previous, value, at, first)` takes the
  decoded array, `at = {sent, got}` (the sample's send time or null; the page's clock when the sample arrived) and
  whether this is the first array since the action was selected. It gives the rows, newest `start` first:
  - A goal in the array takes its status. A goal that left the array keeps its last row with `gone` true. It left
    because the server forgot it, `result_timeout` after its end (10 s by default), which says nothing of how it
    ended. No row goes for its absence alone, since each of two servers of one name writes its own array.
  - `end` is set once, when the row first reads `SUCCEEDED`, `CANCELED` or `ABORTED`. A goal that does so in the first
    array may have ended long before the click: the stored array keeps it until the next status change (120 s in the
    bench spike). Its `end` is `sent` with `bound` true: exact for the goal whose change wrote the sample, an upper
    bound for the others. With `sent` null it gets no `end`. A goal that turns terminal in a later array ends at
    `sent`, else at `got`, with `bound` false. The page clock never ends a goal of the first array.
  - At most `GOALS_MAX` = 400 rows; past that the oldest `start` goes.
  - Duration (`goalDuration(row, now)`): `end - start`; for a running goal, the page's clock less `start`; none for
    a terminal goal with no `end`.
- **Block (R1202).** While `panelMessage` is on, the panel of an action with a server shows a `caller` row and then
  `data-testid="goals"` after `clients` (`GoalsBlock.tsx`). The caller is the action's `clients` less its servers: one
  name, `one of N` with the names as its title, or `none`; roslurk does not guess which. Before the first array the
  block reads `waiting for the status`. Then one row per goal, newest first, in aligned columns:
  - the first 6 hex digits of its id, with all 32 as the row's title;
  - its status name, coloured: `ACCEPTED`, `EXECUTING` and `CANCELING` `--accent`, `SUCCEEDED` `--state-live`,
    `CANCELED` `--text-muted`, `ABORTED` `--state-lost`, `UNKNOWN` `--text`;
  - its start, `HH:MM:SS.d` in the browser's time zone, muted;
  - its duration: a running goal counts in tenths (`13.7 s`), redrawn every 0.1 s while one runs; a finished one reads
    `8.0 s`, a `bound` one `≤ 2.0 s`, and a terminal goal with no `end` `ended before the click`.

  Under each row a 4 px bar shows when the goal ran within the last 60 s: `--accent` while it runs, dashed when its end
  is a bound. A row whose status the newest array changed lights `--hl` and fades over 1.4 s; under
  `prefers-reduced-motion` it does not light. `gone` rows stay muted and fold under one `N forgotten` line (a closed
  `<details>`). The rows reset when the selected action changes, and `serve` keeps none.
- **Stats (R1203).** `goalStats(rows, slowAfter, now)` gives `calls`, `running`, `ok` (`SUCCEEDED`), `canceled`,
  `failed` (`ABORTED`) and `slow`, and over the finished rows whose `end` is exact, `avg`, `p95` (nearest rank: index
  `max(0, ceil(0.95 n) - 1)` of the sorted durations) and `max`; with no such row, no timing. `statsText` gives one
  line under the goals: `4 goals · 1 running · 1 ok · 1 canceled · 1 failed · avg 2.83 s · p95 6.00 s · max 6.00 s`.
  It covers the goals seen while the action is selected.
- **Slow (R1204).** `slowAfter` in the Inspect group: 5, 10, 30, 60, 0 (s; 0 is never). A row is `slow` when
  `slowAfter` is over 0 and its duration exceeds it (`isSlow`). The page adds one info finding of check `slow` per slow
  running goal of the selected action (`slowFindings`): subject the action, detail `goal 467971 running for 12.3 s,
  over 5 s`. `GoalsBlock` hands them to `DoctorStore.setGoals` after each draw, and none as it unmounts.
  A slow running goal's duration reads in `--doctor-warning`. The finding opens no tap and goes when the goal ends,
  leaves the rows or the selection changes, as `silent` does (R521).
  `subjectKind` of `slow` is null, as its subject is an action; a click selects the action's link.
- **Age (R1205).** The message block's head shows `ageText(sent, seen)` (`messageView.ts`) after `received N`, 11 px `--text-muted`: nothing for a `sent` of null; `source clock ahead by
  N ms` for a `sent` after `seen`; `clocks differ by N s` when `seen - sent` is over `CLOCK_SKEW_S` = 5 s; else `age N
  ms`. `seen` is roslurk's clock at the tap's poll, every 20 ms, so an age is up to 20 ms too large: it tells whether
  a message is stale, not the latency. Only the status tap is latched, and the goals block shows its samples, so no
  message block shows a stored sample.

| Case | Effect |
|---|---|
| The page gets the newest sample every 0.1 s | A state shorter than 0.1 s may never show. On Zenoh the array at acceptance already read `EXECUTING` (one goal on the bench), so `ACCEPTED` may never be sent; DDS not checked. No goal is lost: each array holds every goal |
| A goal ended before the click | The stored array keeps it until the next status change, past `result_timeout`; it shows with its true start and an end bounded by the send time |
| The server forgot a goal before the last array was written | Never seen |
| A running goal's duration | Counted on the page's clock: off by the skew between the browser's host and the server's host |
| Two servers of one name | Each writes its own array; rows key by goal id |
| A sample with no send time (a fake source; an rmw_zenoh sample with no attachment) | A goal terminal in the first array shows no end |

| ID | Rule | Tests |
|---|---|---|
| R1200 | A selected status topic of an action with a server gets one latched tap and its `definitions`; an action with no server reads `no_writer` | F1200, F1201, S1202 |
| R1201 | `goalRows` keys rows by goal id, keeps a row that leaves, ends a goal once by the rules above, and keeps at most 400 | W1201, W1202, W1203 |
| R1202 | The goals block shows each row of the selected action, newest first, with its caller, and resets with the selection | B1200, H1200 |
| R1203 | `goalStats` counts the rows and times the exact finished ones; `statsText` writes the line | W1204, B1200 |
| R1204 | A row over `slowAfter` is slow; each slow running goal is one `slow` finding while it runs | W1205, B1201 |
| R1205 | `ageText` gives the four texts above | W1206, S1202 |

### TF tab (R1256 to R1268, ADR-162 to ADR-164)

The TF tab shows every transform of the system as a tree table. Each row says which node writes the transform, how
often and how fresh it is, what feeds that node, and the transform's value. Faults go to the doctor list. The server
builds the tree (R1247 to R1250 of [SPEC-snapshot.md](SPEC-snapshot.md)); the taps are R1242 to R1246 of
[SPEC-observer.md](SPEC-observer.md); the checks are R1251 to R1255 of [SPEC-doctor.md](SPEC-doctor.md). `tf.ts` is
pure; `TfTab.tsx`, `TfDetail.tsx` and `TfWriters.tsx` draw.

- **Tab (R1256).** While `table` is on, the drawer under the canvas starts with a 30 px tab strip (`role="tablist"`):
  `Topics` and `TF`, setting `bottomTab` (`topics`, `tf`). `Topics` shows the topic table as before. `TF` shows the
  TF table (`data-testid="tf"`). The strip shows, on the TF tab, `12 frames · 11 transforms · 4 writers` in
  `--text-muted` and, at its right end, the `Tree` | `By writer` switch (R1260). The `resize-bottom` handle (R1047)
  sizes the drawer for both tabs. Before the first `tf` message, and when `state` is not `counting`, the TF tab shows
  one line: `waiting for /tf`, `no TF topic in this system`, `off: serve runs with --no-subscribe` or `no taps in a
  replay`.
- **Taps (R1257, ADR-162).** While the TF tab is shown, the page sends `tf_view` `open: true`, and `open: false` when
  the tab is hidden, the drawer closes or the page goes. In `budget.admit` a socket with `tf_view` open adds, after its
  selected topic, each topic of type `tf2_msgs/msg/TFMessage` in `tap_topics` with a publisher. Such a topic is tapped
  outside the rate caps, as a selected topic is, with `every` true. Its tap is `latched` when every publisher of the
  topic is reliable and one is transient local. A TF topic with no publisher reads `no_writer`. Under `--no-subscribe`
  it reads `off`. Each hub folds `take_every` into its `FrameTree` every 0.1 s and sends `tf` to each socket with
  `tf_view` open: at once on the open, then every `TF_SECONDS` = 1 s. A waiting `tf` is replaced in place (R955).
  When no socket of the hub has `tf_view` open, the taps linger 5 s, close, and the hub calls `clear()`.
- **Table (R1258).** One row per frame in tree order. Roots come in `roots` order, children by name. Each frame row
  shows the transform that has it as its child; a root's row reads `root` in Kind and leaves the other cells empty. A
  frame with two parents gets a row under each. Columns, left to right, under a band of group names:

  | Group | Column | Unit | Cell |
  |---|---|---|---|
  | | Frame | | Tree guide (`├─`, `└─`, `│ `, monospace, `--edge`), a fold toggle (`▸`/`▾`) when the frame has children, the name in 600 weight; a root in 700. Width fits the longest guide and name, at most 360 px; a longer name ends in `…` with the full name as title |
  | Transform | Kind | | `static` or `dynamic`, muted |
  | | Topic | | The topic, monospace, muted |
  | Timing | Rate | Hz | Each writer's `hz` joined by ` + `: one decimal under 10 Hz, whole numbers above; `—` for a static transform or a null `hz` |
  | | Age | ms | `age` in whole ms with `,` thousands; `latched` (muted) for a static transform; a `tf-stale` transform's age in `--doctor-warning`, 700 weight |
  | | Delay | ms | `delay` in whole ms; `—` when null; `clocks differ` (muted) when over `CLOCK_SKEW_S` = 5 s either way, as under sim time |
  | Who | Writer | | Each writer's node name, after an 8 px dot in its process colour (`--k0` to `--k9`, R1048); a writer whose node left the snapshot reads `gone`, muted; a null endpoint reads the topic's publishers as `one of N` with their names as title. Two writers or more are in `--doctor-error` |
  | | Fed by | | The writer nodes' subscribed topics, by name, joined by `, `; infrastructure topics only with `infra`; `—` when none |
  | Value | x, y, z | m | `xyz`, 3 decimals |
  | | roll, pitch, yaw | deg | `rpyOf(q)`, 1 decimal |
  | | Findings | | One pill per TF finding on the row: `2 writers` and `2 parents` in `--doctor-error`, `stale 12.4 s` and `second root` in `--doctor-warning` |

  Numbers are monospace, right-aligned, with `−` (U+2212) for a minus. `rpyOf(q)` gives roll, pitch and yaw in
  degrees by the ZYX rule tf2's `getRPY` uses, the sine of pitch clamped to −1 to 1. A click on the fold toggle
  folds or opens the frame's subtree; the folded set is kept per tree and frame while the page lives. A tree other
  than `/` starts with a 28 px row `tree /robot1 · N frames`.
- **Look (R1259).** Rows 26 px, header 22 px plus the 18 px group band. The header shows each column's name and, after
  it in `--text-muted`, its unit. Every second row takes `--group`. A Kind, Topic, Writer or Fed by cell that equals
  the cell above in the same tree or group drops to 40% opacity. The Frame column and the header stay put on scroll
  (`position: sticky`), the Frame column with a 1 px `--box-border` shadow on its right. A row's ground follows the
  topic table (R1055): selected; lit `--hl`; a TF finding's `--doctor-error` or `--doctor-warning` at 16% with a 3 px
  bar; zebra. No line between rows.
- **By writer (R1260).** `tfMode` (`tree`, `writer`), set by the switch. `writer` lists one 28 px group row per writer
  node, sorted by name: the dot, the node name, then muted `process P · writes N`; under it each transform it writes,
  sorted, its Frame cell `parent → child` with no guide. A transform with two writers is listed under each.
  Transforms with no named writer come last, under `writer unknown`.
- **Detail (R1261).** A click on a row selects the transform (id `tf:TREE:PARENT>CHILD`; a root row `tf:TREE:FRAME`).
  While `panel` is on, the inspect panel (R317) shows it (`data-testid="tf-detail"`, `TfDetail.tsx`):
  - the title `PARENT → CHILD`, monospace, 14 px;
  - lines: Topic; Writer (`/ekf_filter_node at 50 Hz, /diff_drive_controller at 30 Hz`); Age; Delay; xyz (`1.200 0.400
    0.000 m`); rpy (`0.0 0.0 45.0 deg`); q (`0 0 0.382683 0.92388`);
  - `Who is responsible`: per writer, its subscribed topics as `/odometry/wheel  from /diff_drive_controller` (12 px,
    muted), then `↓ /ekf_filter_node  (process ekf_node)` in 700 weight, then `↓ odom → base_footprint on /tf` in
    `--accent`. Each name is a button that selects its card or link (R331);
  - one note per TF finding on the transform, boxed in its severity's colour: `tf-two-writers` reads `A and B both
    write this transform, so tf2 keeps whichever sample came last and the pose jumps between the two.`; `tf-stale`
    reads `No sample for 12.4 s, after 50 Hz. A lookup through PARENT fails with an extrapolation error. Look first at
    what feeds WRITER: TOPICS.`; `tf-two-parents` reads `CHILD is the child of A and of B; tf2 keeps the newest, so
    CHILD jumps between two trees.`; `tf-roots` reads `ROOT has no parent, so no lookup joins its N frames to FIRST.`;
  - the readers line, 12 px muted: `/tf and /tf_static are read by N nodes here. Every tf2 listener reads the whole
    tree, so which frames a node looks up is not on the wire: roslurk shows who writes each transform, never who uses
    it.` N counts the distinct subscriber nodes of the tree's TF topics.
- **Findings (R1262).** Each `tf` message hands its `findings` to `DoctorStore.setTf`; a hidden TF tab hands none.
  `checksOn(ran, filters, tf)` (R520) adds the four `tf-` checks, after `silent` and `slow`, while `tf` says the TF tab
  is shown. `subjectKind` of a `tf-` check is `transform`. A click on one shows the TF tab and selects its row: the transform, the child frame's first row
  (`tf-two-parents`) or the root's row (`tf-roots`). Marks (R523) apply to the TF rows on the writers' cards (R1266).
- **Node block (R1263).** The node panel of a node that publishes a TF topic shows `Transforms it writes · N` after
  `publishes` (`data-testid="node-tf"`). With TF data, one button per transform it writes: `parent → child`, then
  muted `static` or `50 Hz`, then its finding pills. A click shows the TF tab and selects the transform. With no TF
  data, one muted button, `open the TF tab to read them`, shows the tab.
- **Writers panel (R1264).** While the TF tab is shown and `panel` is on, the side column shows `Who writes what`
  (`data-testid="tf-writers"`) under the doctor list: per writer node, sorted by name, a button with the dot and the
  name, which selects the card, then a muted monospace line of its transforms, `odom → base_footprint, map → odom`.
  `writer unknown` comes last when some transform names no writer.
- **Lighting (R1265).** Lighting gains two rules, by `tfLit`, which `lightState` adds to `litSet` for the selection
  and the hover while the TF tab is shown. A selected transform lights its writers' cards and boxes, and the rows of
  the other transforms those writers write. A selected card lights the rows of the transforms its node writes.
  `hover` lights the same sets. With `focus=fade`, the TF rows do not fade.
- **Card rows (R1266).** While the TF tab is shown, the card of a node that publishes a TF topic shows that topic's
  row on its out side, even with `infra` off. The row draws no line, as every tf2 listener reads it, and selects the
  topic as any row does: `buildCards` takes `tf`, true while the tab is shown, and makes such a topic a `bus` link of
  its writers only. A TF topic with no infrastructure name, such as `/cell/tf`, keeps its rows and lines either way.
- **Card badge (R1267).** While the TF tab is shown, a writer's card head shows one pill per `tf-` check that names
  one of its endpoints: `2 writers`, `2 parents`, `stale` (error pills before warnings). The node name ends in `…`
  before a pill is cut.
- **Pure parts (R1268).** `tf.ts`: `rpyOf`, `tfRows(message, mode, folded, {snapshot, infra})` (rows in order, with
  guide, kind and cells; the snapshot names the writers and what feeds them), `dimRepeats(rows)`, `tfCounts`,
  `tfStateLine(message)`, `tfDetail(message, id, {snapshot, infra})` (the detail's title, lines, chains, notes and
  readers line), `tfLit(selected, message, snapshot, view)` (the cards, or the boxes that stand for them, and the rows
  a selection lights), `tfBadges(message, snapshot)` (each writer card's pills), `writersOf(message, snapshot)` and
  `fedBy(node, snapshot, infra)`. The session keeps the newest `tf` message in its `TfStore` while the tab is shown, and forgets it when the
  tab closes; `PageRequests` sends `tf_view` again after a reconnect while the tab is shown.

| Case | Effect |
|---|---|
| A Zenoh system (R1244) | A sample names its writer by the gid of its attachment. A sample from a writer whose token roslurk has not seen yet names none; on a topic with one publisher it takes that one |
| A static writer whose publisher is volatile | Its transforms show only when it sends again |
| A static writer that sent several messages | Its writer keeps one (depth 1), so roslurk sees its last, as a late tf2 listener does |
| Sim time | Delay reads `clocks differ`; Age and `tf-stale` use roslurk's clock and still hold; a paused simulation makes every dynamic transform stale |
| `/tf` faster than the taps poll | Each poll takes up to 1000 samples per tap, every 20 ms: 50000 samples/s. Past `EVERY_MAX` between two folds, `dropped` counts |
| Which frames a node reads | Not on the wire; the readers line says so |
| A replay (`--from`) | A recording holds no samples; the tab reads `no taps in a replay` |

| ID | Rule | Tests |
|---|---|---|
| R1256 | The drawer has `Topics` and `TF` tabs by `bottomTab`; the TF tab shows the counts, the switch, or one line for each state that is not `counting` | B1242, W1242 |
| R1257 | `tf_view` open taps every TF topic with a publisher outside the caps, `every`, latched by the publishers' QoS; the hub sends `tf` at once and each second; 5 s after the last close the taps go and the tree clears | F1254, F1255, S1207 |
| R1258 | `tfRows` lists frames in tree order with guides, roots, two-parent rows, folds and the cell texts of the column table | W1243, W1244, B1242 |
| R1259 | The TF table has the band, units, zebra, dimmed repeats, a sticky Frame column and header, and finding grounds | W1245, B1243 |
| R1260 | `tfMode` `writer` groups the transforms by writer node, a transform under each of its writers, `writer unknown` last | W1246, B1244 |
| R1261 | A selected transform's detail shows its lines, who is responsible, a note per finding and the readers line | W1247, B1245, H1239 |
| R1262 | `tf-` findings join the doctor list while the TF tab is shown; a click selects their row | W1248, B1246 |
| R1263 | The node panel lists the transforms the node writes, or offers to open the TF tab | B1247 |
| R1264 | `Who writes what` lists each writer node and its transforms while the TF tab is shown | W1249, B1247 |
| R1265 | A transform lights its writers' cards and their other transforms; a card lights its transforms | W1250, B1248 |
| R1266 | While the TF tab is shown, a TF writer's card shows its TF topic rows with no line, `infra` off | W1251, B1249 |
| R1267 | A TF writer's card shows a pill per `tf-` finding naming it | W1252, B1249, H1240 |
| R1268 | `rpyOf` gives ZYX degrees, clamped at ±90° pitch | W1253 |

### Topic table

- **On (R1045).** `table` (R201) defaults to `true`; promo scenes open with `table=false`.
- **Height (R1047).** Handle `resize-bottom` (as R428) on the top edge: start 360 px, bounds 120 to 900 px, arrow
  keys 16 px, double click resets. Not in the URL.
- **Sort (R1057, ADR-136).** `tableDir` (`natural`, `reverse`) follows `tableSort`, group `Topic table`, outside
  `VIEW_FIELDS`. `tableRows(view, sort, dir)` reverses R221's order, ties included. Clicking the current header flips
  it; another header sets `tableSort` and `natural` (R217). `aria-sort` and the title's `↑`/`↓` show it.
- **Keys (R1058).** The rows' box: role `grid`, name `Topic table`, `tabindex="0"`, `aria-activedescendant`. `stepRow`
  handles ArrowDown, ArrowUp, Home and End. A key selects as a click
  (R222) and scrolls into view. ArrowLeft and ArrowRight go to the timeline (R815).
- **Double click (R1095).** A double click or Enter moves the canvas over 200 ms to the drawn ends of the topic, 30%
  margin, zoom at most 1. One click only selects.
- **Look (R1055, R1059).** Body rows 17 px, header 22 px.
  Rows carry `data-state`, `data-silent` (rate `silent`) and, with `doctorMarks`, `data-doctor` (worst of `error`,
  `warning` from `topicSeverities` in `doctor.ts`, which counts a finding's topic subject and a `near-name` or
  `dead-end`'s related topics). Grounds, strongest first: lit `--hl`; `error` and `warning` (`--doctor-*` 16%, with a
  3 px bar); `silent` (`--doctor-info` 14%); `loose` (`--state-lost` 10%); `bus` (`--text-muted` 10%); every second
  row `--group`. A hover adds `--group` as a background image. Text on `silent`, `warning` and `error` takes `--text`.
  The header bar is `color-mix(in srgb, var(--text) 9%, var(--box))`.
- **Filter (R1046, R1060 to R1062, ADR-137).** Field `table-filter` and count `table-count` (`N of M topics`) over
  the headers; Escape empties it. It hides rows only, apart from the search (R216). `parseFilter` reads terms parted
  by spaces, all must match: `WORD` (name or type), `topic:`, `type:`, `writers:`, `readers:`, `node:` (substring);
  `writers`/`readers` with `:N`, `<N`, `>N` (counts); `state:` (`linked`, `bus`, `loose`); `qos:` (`ACT`, `BE`,
  `SRV`, `TL`); `rate:`/`<`/`>` (Hz; `silent` is 0; no rate matches none); `doctor:` (`error`, `warning`, `info`); `-`
  negates; quotes hold spaces; no case. A bad term filters nothing; reasons `unknown field`, `not a number`, `nothing
  to negate`, `no value`, `state takes linked, bus or loose`, `type takes : only`, `no closing quote`. The field is
  `data-parse="ok"` on `--state-live` 14%, or `bad` with `aria-invalid` on `--state-lost` 14% and a note
  `table-filter-error` (`rate<x: not a number`) (R1061). The URL key `tableFilter` holds the text, written with
  `replaceState` and kept across address switches (R1062).
- **Cell menu (R1063).** A right click on a cell with a term, or Shift+F10 on the box, opens `cell-menu` with `filter
  by this value` and `hide this value`, which append `cellTerm(column, entry, tag)` (`writers:0` with no writer; the
  pointed QoS tag) or its negation. No term: the browser's menu. Arrow keys, Enter, Space; Escape, Tab or outside
  close it and refocus the box.

| ID | Rule | Tests |
|---|---|---|
| R1045 | No `table` shows the table; `table=false` hides it | W201, B1045 |
| R1046 | The filter shows only kept rows with the count; Escape empties it; it lights nothing | W1046, B1046 |
| R1047 | The handle sets the height within 120 to 900 px, 16 px per key, 360 px on a double click | W1047, B1047 |
| R1055 | 17 px rows, grounds by the order above, hover on every row | B1055 |
| R1057 | The current header reverses; another sorts naturally; `aria-sort` shows it. Supersedes Q10's "no reverse order" | W1057, B1057 |
| R1058 | Arrow keys, Home and End select and scroll; Left and Right step the timeline | W1058, B1058 |
| R1059 | Doctor and `silent` grounds; text keeps 4.5:1 in each theme | W1059, B1059 |
| R1060 | Rows must match every good term; a bad term filters nothing | W1060, B1061 |
| R1061 | Green field while the text parses, red with the first bad term and reason | B1059, B1061 |
| R1062 | `tableFilter` holds the text across loads and address switches | W1062, B1062 |
| R1063 | The cell menu appends the term or its negation | W1063, B1063 |
| R1095 | Double click or Enter frames the topic's ends, zoom at most 1 | B1095 |

Owner check H1057 (open) covers R1057 to R1063.

### Theme, font and look

- **Theme (R1048, R1093, ADR-131 to ADR-133).** `theme`: `system` (default), `light`, `dark`, `sepia`, `sequoia`;
  after `density`, group `View`, outside `VIEW_FIELDS` (W201 and W224 list it). `<html data-theme>`. Each R42 colour
  token is `light-dark(LIGHT, DARK)` under `color-scheme: light dark`; `light`/`sepia` force `light`, `dark`/`sequoia`
  `dark`. `styles.css` holds each theme's ten tokens (`--bg` to `--hl`); `--k0` to `--k9`, `--state-*`, `--doctor-*`
  keep R42's values. Text and muted text reach 4.5:1 on `--bg` and `--box`; some process colours do not reach 3:1,
  so every card names its process in text. The status bar's tools start with an unseen `<select data-testid="theme">`
  over a button titled `theme: VALUE` that shows a sun icon and the word `theme`. Under a 1068 px bar, where the
  search field takes its smallest width, the word goes and the sun stays.
- **Font (R1051, ADR-135).** `--font-mono` is always `ui-monospace, 'DejaVu Sans Mono', monospace` (cards, names,
  code, message body). `font` (after `theme`, group `View`, outside `VIEW_FIELDS`, `<html data-font>`) sets
  `--font-ui` (body, panels, headers) and `--font-table` (body rows): `mono` (default) mono and Inter; `inter` both
  Inter; `plex` both IBM Plex Sans; `system` both `system-ui`. `CHAR_PX` stays 6.82 px.
- **Shipped fonts (R1052).** `web/src/fonts/`: latin Inter and IBM Plex Sans at 400, 600, 700 from `@fontsource`
  5.3.0, OFL-1.1, `font-display: swap`; see R904, R905, R906. No mono font ships.
- **Fixed look (R1053, R1054).** UI text 13 px; card text and body rows 11 px. `legend`, column headers,
  `.roslurk-fact-key`, systems `th`: uppercase 10 px, weight 600, `0.06em`. `tabular-nums` on `body`. Card and box
  heads sit on `color-mix(in srgb, var(--tint, var(--edge)) 16%, transparent)`.
- **Panel heads (R1056).** Side panel and systems list heads wrap (`flex-wrap`, min 24 px, 32 px for systems) at
  their minimum widths (200 px, 240 px).

| ID | Rule | Tests |
|---|---|---|
| R1048 | `theme` sets the tokens and `color-scheme`; `system` follows the browser | W1048, B1048, B8, H1048 (open) |
| R1093 | A keyboard-reachable list named `theme` over a button with a sun and the word `theme`, the sun alone on a narrow bar; one pick sets it | B1093 |
| R1051 | UI, table and card text use their variables; `font` never changes the card layout | W1051, B1051 |
| R1052 | Both fonts ship as `font/woff2` with their licences | B1052, F904, F905, F906 |
| R1053 | UI 13 px, cards 11 px, small-capital headings, one-width digits | B1053, H1053 (open, R1053 to R1056) |
| R1054 | Card and box titles sit on a strip of the card's colour | B1053 |
| R1056 | At minimum width no head part overlaps or leaves its head | B1056 |

### Status bar

One flex row, 32 px, no wrapping (R991). Left to right: `roslurk`, `Systems`, the address picker, a pill that holds
the state and the counts (`· N nodes · N topics · N processes`), the notice, the doctor's badge, the subscribed text,
the search field, the selection, then the tools: theme, `settings`, `fit`. The search field stands in the middle of
the room left (auto margins) until a selection takes that room; the selection's 16 px gap is a margin inside it. When
narrow, the counts are cut first, then the subscribed text; the badge and the buttons keep their words, but for the
theme button, which keeps only its sun under 1068 px. The search field is 320 px wide, 180 px under a 1400 px bar and
60 px under 1068 px (container queries). Under about 920 px the
tools leave the window; open. On a demo the picker reads the word (unbroken) and the state reads `not a live system`
with the `connecting` dot (R1078).

- **Scan dot (R1232).** While a scan runs, `Systems` holds a 6 px `--accent` dot, `data-testid="scanning"`,
  `aria-label="scanning"`, that blinks once a second, and stays lit under `prefers-reduced-motion`.
- **Search key (R1233).** While the search field shows, `/` pressed outside a text field, with no Ctrl, Alt or Meta,
  focuses it; the empty, unfocused field shows `/` at its right end (`<kbd class="roslurk-key">`).

| ID | Rule | Tests |
|---|---|---|
| R991 | No part wraps; the counts end in an ellipsis when narrow; `fit` stays in a 960 px window | B991 |
| R1078 | A demo's live view reads `not a live system` with the `connecting` dot and keeps R991 | B1078, H1078 (open, with R1077 and R1074) |
| R1232 | A dot blinks on `Systems` while a scan runs, and only then | B411 |
| R1233 | `/` focuses the search field, but not while a text field has the focus | B1230 |

### Quick filters

`FilterStrip.tsx` floats a toolbar (`data-testid="filters"`, `role="toolbar"`) over the canvas's top left corner, 10 px
down and 12 px in, above React Flow (`z-index: 6`), on `--box` with a 1 px `--box-border` frame; it wraps inside the
canvas. It shows while the canvas draws a graph. Three groups, each a muted 11 px label centred on its buttons' line:

| Group | Buttons (`data-testid="filter-FIELD"`) |
|---|---|
| `show` | `services N`, `srv count N` (`showServices`), `actions N`, `infra N`, `doctor marks` (`doctorMarks`) |
| `layout` | `full` and `condensed` (`view`); `process`, `ns`, `none` (`frameBy`); `flow` and `tiles` (`layout`) |
| `panels` | `table`, `timeline`, `mini-map` (`minimap`), `legend` |

A toggle is `aria-pressed` while its field is true and a click flips the field; a segment button is pressed while its
value is the field's and a click picks it. Each writes the field through the settings panel's setter, so the URL
keeps it. `filterCounts(snapshot, infra)` (`names.ts`) gives N: `services`, the snapshot's services but, with `infra`
off, the infrastructure ones (both service buttons show it); `actions`, the actions with no hidden part, all with
`infra` on; `infra`, the nodes and topics the rule hides plus the infrastructure services.

| ID | Rule | Tests |
|---|---|---|
| R1230 | The strip's three groups draw over the canvas; each button shows and writes its field; labels sit centred on their line | B1230 |
| R1231 | `filterCounts` counts as above | W1230, B1230 |
| R1234 | The start zoom (R218) and `fit` place the graph in the canvas below the strip: `startZoom` takes the covered height (`filterInset()`, the strip's bottom edge) off the window's top; `fit` pads the top by it plus 16 px and each other side by React Flow's default 0.1 | W1231, B1056 |

### Timeline strip

The axis ends at `timeline.axisEnd(now, newest, marks, viewed, replay)`: the latest of now, the last mark and the
viewed entry; on a replay, without now (R982). A change mark opens its own entry as a past view; a stale note's mark
opens the newest entry at or before it; `markEntry` returns null when the history lost it (R1049). Open: on an
hour-long live history, marks within about 25 s share one 7 px place.

| ID | Rule | Tests |
|---|---|---|
| R982 | On `serve --from` the axis ends at the newest entry, not now | W982, B982 |
| R1049 | A change mark draws its own entry; a stale mark the newest at or before it. Supersedes the mark-click half of R815 | W1049 (on W814's marks), B1049 (on B801's page) |

### Systems list demos

Under the scanned rows two `demo-row` rows (`data-demo`): `demo` `mock turtlesim, not a live system`, then `demo-amr`
`mock AMR, not a live system` (R1077, ADR-138, ADR-139). Each links to `/?on=WORD&systems=1`, other keys kept (R427,
R430). They have no `data-address`, are not in `systemRows`, show with the scan off, and `nextAddress` never picks
one (R1044). The demo words are R1072 to R1076 of SPEC-cli.md.

| ID | Rule | Tests |
|---|---|---|
| R1077 | The two demo rows end the table; the scan never touches them | B1077, B1044, H1078 (open) |

### Canvas

When the canvas draws a new layout over a shown one, `heldViewport` (`viewport.ts`) holds one element still on the
screen: the just-toggled frame or box, else the shown selected card, else the shared card nearest the window's
centre; the zoom stays (R1094, ADR-142). No shared card: the view stays. The first picture (R215) is unchanged. Other cards still
move: ELK runs anew per layout key; model order (ADR-016) keeps order, not places.

| ID | Rule | Tests |
|---|---|---|
| R1094 | A new layout keeps one element's screen place | W1094, B1094, H1094 (open); B4 holds the toggle |

### Doctor ignore patterns

`doctor.ts` matches `ignore` patterns without a RegExp (R961): tokens of a character, `?`, a bracket set (`!`
negates, `a-z` range, a reversed range matches nothing, an unclosed `[` is literal) and `*`, matched by the
two-pointer wildcard algorithm (at most name × pattern steps). A leading `/` matches the name or its subtree; else
anywhere.

| ID | Rule | Tests |
|---|---|---|
| R961 | Matching never backtracks past the last `*` | W952 |

### Wire types and the connection

`wire.ts` holds the message types of SPEC-snapshot.md with the same snake_case names, and the guards (`isRates`,
`isDefinitions`, `isDoctor`, `isStart`, `isScan`, `isRefused`, `parseSampleFrame`). `isSnapshot` checks the envelope
only: `type` `snapshot`, `schema` 1 or 2 (R933), an integer `seq`, an object `source`, five arrays (R22). The server is
local and tested on the same fixtures, so elements go unchecked (ADR-025). `source.transport` is `dds`, `fake` or
`zenoh` (R1122).

`connect(url, onSnapshot, onState, WebSocketImpl, more)` (R33; W16, W17) opens `/ws` on the page's origin (`ws:` or
`wss:` to match, `?on=ADDR` when the page has an address). It reports `live` on open and `disconnected` on close, and
reopens after `RECONNECT_MS` = 2000 ms; the page starts in `connecting`. A binary frame goes to `parseSampleFrame`; a text
frame that is no JSON or passes no guard is ignored. `more` holds one handler per message kind, `onOpen` and
`onRefused`. The returned stop function carries `send(text)`, which drops text while the socket is closed.

**Refused (R422, R434).** On `refused` the page draws no graph and shows `data-testid="refused"` with the `text` and a
button `Systems list`. For `busy` it keeps reconnecting every 2 s, adds `; waiting for it to close`, and reports
`waiting` (bar: `waiting for the domain, retrying every 2 s`) until a snapshot removes the notice. Any other reason
stops the reconnects.

**Requests (R320).** `inspect` goes at once when the asked topic changes: while `panel` is on, `askedTopic` (Goals):
the topic of a selected row, port line or link id while `panelMessage` or `panelRate` is on, the status topic of a
selected action with a server while `panelMessage` is on, else none. `watch` goes 500 ms after the last change
of the canvas window or view, when its list changed: `visibleTopics` (R321) while `showRate`, or `table` and
`tableRate`, is on, else empty. Each open sends both again.

### Settings

`settings.ts` holds `CHOICES`, `parseSettings` and `settingsQuery`. Every look choice is a URL setting (R201,
ADR-044).

| Group | Fields, default first |
|---|---|
| View | `view` (`full`, `condensed`), `frameBy` (`process`, `namespace`, `none`), `colourBy` (`process`, `namespace`, `package`, `none`), `linked` (`rows`, `pills`, `pairs`; the last two are parked, ADR-051, and draw as `rows`), `lineName` (`each`, `once`, `fit`, `none`), `lineShape` (`ortho`, `curved`), `layout` (`flow`, `tiles`; ADR-049), `loose` (`all`, `cap3`, `count`, `hide`), `quiet` (`card`, `merge`, `hide`), `clip` (34, 48, 0 = never), `density` (`normal`, `compact`), `theme` (`system`, `light`, `dark`, `sepia`, `sequoia`; R1048), `font` (`mono`, `inter`, `plex`, `system`; R1051) |
| Cards | `focus` (`highlight`, `fade`); `actions`, `legend`, `showProcess`, `showCounts`, `showType`, `showQos`, `showRate`, `relNames`, `listNodes`, `hover`, `selectColour`, `search` (`true` first); `infra`, `services`, `showServices`, `shortIds` (`false` first) |
| Table | `table` (R1045), `tableState`, `tableType`, `tableWriters`, `tableReaders`, `tableQos`, `tableRate` (`true` first); `tableSort` (`name`, `type`, `state`, `writers`, `readers`); `tableDir` (`natural`, `reverse`; R1057); `bottomTab` (`topics`, `tf`; R1256) |
| Mini-map | `minimap`; `minimapCorner` (`bottom-right`, `bottom-left`, `top-right`, `top-left`); `minimapSize` (`medium`, `small`, `large`: 200 × 150, 140 × 105, 300 × 225 px) |
| Inspect (R329) | `panel`, `panelProcess`, `panelQos`, `panelServices`, `panelRate`, `panelMessage`, `panelType`, `panelCall` (R1148), `panelLit` (`true` first); `panelWidth` (`medium`, `narrow`, `wide`: 380, 300, 520 px); `msgView` (`tree`, `json`); `arrayCap` (20, 100, 0 = all); `slowAfter` (5, 10, 30, 60, 0 = never; s; R1204) |
| Doctor (R526) | `doctorMarks`, `doctorList`, `doctorBar`; `doctorMin` (`info`, `warning`, `error`) |
| TF (R1260) | `tfMode` (`tree`, `writer`) |
| Timeline (R821) | `timeline`, `pastTint`, `pastNext`, `staleMarks`; `timelineSide` (`bottom`, `top`) |

- `parseSettings(query)` takes a field when the query holds one of its values and ignores the rest. With no `view`,
  `expand=all` gives `full` and `expand=none` `condensed` (ADR-023). `settingsQuery` writes the non-default fields in
  table order; `parseSettings(settingsQuery(s))` equals `s`.
- The panel `data-testid="settings"` lists the fields by group. A change rebuilds the view and writes the URL with
  `history.replaceState`, with no reload (R217). `withSettings` (`url.ts`) keeps every other key as it is, repeats
  included (R605): `on`, `systems` (R423), `check`, `skip`, `ignore` (R520), `at` (R818).

Tests: W201 to W210, W212, W506, W507.

### Card view

A *card* is one ROS node, or one process whose endpoints have no node; a *row* is one topic, action or service end
on it; a *link* is one visible topic, action or service; a *box* is a folded frame. The *writer* is a publisher, or
a client of an action or a service.

`buildCards(snapshot, settings, toggled, order, colours)` in `cards.ts` returns a `CardView`; the field comments of
its types there are the contract. `VIEW_FIELDS` lists the fields it reads; the page rebuilds the view only when one
changes.

- **Infrastructure** (ADR-021, `names.ts`): `/rosout`, `/parameter_events`, `/clock`, `/tf`, `/tf_static`, and any
  name with a segment that starts with `_`. A service is infrastructure when its name has such a segment or its last
  part is one of `PARAMETER_SERVICES` (`wire.ts`, copies `query.PARAMETER_SERVICES`; `isInfraService`, ADR-022). Endpoints
  of a hidden node are ignored. `visibleCounts` and `sourceLabel` (`dds:77`, `zenoh:80`, `fake`) live there too.
- **Links (R202).** Visible by that rule and `infra`; no action without `actions`; no service without `services`
  (R1152, ADR-021): a service is a link of kind `service` from each client's card to each server's, tag `SRV`, and
  a service with no client is `loose`. An endpoint's card is
  `node:<node id>`, or `proc:<participant id>` with no node. Pairs are (writer card, reader card) with two different
  cards. With a pair a link is `bus` when it is infrastructure or has over 12 pairs, else `linked`; with none, `loose`.
- **Rows (R203, R204).** `in` rows, then `out`; in a side `linked`, `bus`, `loose`, then by name. A label over `clip`
  keeps `ceil(clip / 2) - 1` characters, `…`, and the last `floor(clip / 2)`; `relNames` shows `~` for the card's own
  prefix. `type` is the last segment of the first type, cut at 22. `tags`: `ACT`, `BE` (any endpoint best effort),
  `TL` (any transient local). `counts` count rows before trimming. A `title` is the node name under
  `frameBy=namespace`, else the full name without its first `/`; `shortIds` cuts a trailing `_` plus 6+ digits or 10+
  hex to `_…` and the last 4. `sub` is `<process name> · pid <pid>` outside a process frame.
- **Loose and quiet (R205).** `loose`: `all`; `cap3` shows 3 and `+<n - 3> more loose <side>` when n > 4; `count`
  shows `<n> loose <side>`; `hide`. A *quiet* card has no row: `quiet=card` keeps its header, `merge` lists the quiet
  cards of a frame in `quiet:<frame id>` (or `quiet:root`), `hide` drops them.
- **Frames (R206, R207).** `process`: `pg:<participant id>` per participant with two or more nodes, labelled with its
  process line, tail `<n> ROS nodes`. `namespace`: nested `ns:<path>` frames, labelled with the last segment. A node
  with several participants belongs to the first (ADR-009). `foldedSet(frameIds, view, toggled)` folds a frame when
  `view=condensed` differs from its membership in `toggled`. Condensed makes every participant a frame; `frameBy=none`
  counts as `process` there. A folded frame is one box and hides the frames inside it.
- **Lines (R208).** A card's *rep* is the card or its outermost folded frame. Per pair of a `linked` link: two cards
  give a port line `line:<kind>:<name>:<writer>><reader>`; reps that differ with a box give the pair line
  `line:pair:<writer rep>><reader rep>` listing every link it carries; one box for both draws nothing and counts the
  link inside.
- **Colour (R209).** `ColourRegistry` gives each key an index 0 to 9 for the page's life: first by card count, then by
  key; a later key takes the next free index; past ten, null. Keys: participant id, namespace, or (`package`) the
  first segment of the link's first type, which colours lines and rows only. A line takes its writer's colour; frames
  take a colour only when `frameBy` matches `colourBy`.
- **Order and sizes (R210).** Lists sort by `OrderRegistry` rank (`order.ts`): an id keeps its rank for the page's
  life, new ids rank kind by kind, by id inside a kind, so ELK's model order stays stable. Text is 11 px mono at
  6.82 px a character. Row: name, +10 and type, +12 and text per tag, + `8 + RATE_SLOT × 6.82` with a rate slot;
  16 px high, 14 compact. Card: widest of title × 1.08 + counts + 34, `sub` + 20, widest row + 30, 110; header 21 (36 with `sub`), 12, rows, 5 between sides,
  4. Box: widest text + 24; 24, lines, 8 and foot, 6.
- **Topic list (R220).** `view.topics`: one `TopicEntry` per visible topic, action or service with a card, by name,
  `action`, then `service`, then `topic` on a tie, with every type and tag in full and `ends`, the reps of its cards. Only `infra`, `actions`, hidden
  nodes and (for `ends`) the fold change it.
- **Process name (R1130).** `processName`: the `process_name`, else the host beside a known PID
  (`robot · pid 1201`), else the first 8 characters of the participant id. Card `sub`, process frame label, legend
  swatch, process card title and panel all read it.

| ID | Rule | Tests |
|---|---|---|
| R1130 | Name a process by `process_name`, else by host beside a known PID, else by the first 8 characters of its participant id, wherever a process is named | W1130 |

### Layout

`layoutFor` runs `layoutCards` (`layout=flow`) or `layoutTiles` (`tiles`), R225. Both return `rects` relative to each
element's frame and `routes` in page px, and take the ELK instance as an argument: `elk-api` with the worker in the
browser, `elk.bundled.js` in tests.

- **One pass (R211, ADR-045).** Up to 150 lines: one ELK layered pass, frames as compound nodes (padding top 30, sides
  12), ports fixed at their rows (`WEST` in, `EAST` out), `INCLUDE_CHILDREN`, `ORTHOGONAL`, model order, `BRANDES_KOEPF`.
  A line with room kept for its name carries an inline label. Spacing normal / compact: layers 56 / 36, nodes 16 / 10,
  edges 9 / 7, edge to node 14 / 10.
- **Flow columns (R30, R31; ADR-042, ADR-047).** Over 150 lines: `layoutView(flowInput(view))` in `flowColumns.ts`; a
  line is two points with no name. A container with no container child and at most 150 edges of its own goes to ELK
  with `ELK_OPTIONS`, all in one call. Any other container is placed in TypeScript: a child's rank is one more than
  the highest that feeds it (a loop shares one); a rank's n children deal into `max(1, round(sqrt(n / 2)))` columns,
  14 px apart vertically, 48 px between columns. Padding top 32, sides 12. Never `INCLUDE_CHILDREN` or interactive
  strategies here: slow and unstable at 300 nodes. W14: one new node on the 300-node namespace view moves under 10%
  of the cards more than 180 px.
- **Key.** `cardLayoutKey(view, density, layout)` is the JSON of what the layout reads: density, layout, ids, frames,
  sizes, header widths, ports in row order, and each line's ends, ports and name size.
- **Tiles (R226).** A tile is an open frame with no open frame inside, or an element in no such frame; a frame with
  frames inside packs its own tiles first. ELK lays out each frame tile alone (one-pass options, `FIXED_SIDE`), with
  one port per row whose line leaves the tile and a leg to it. ELK `rectpacking` packs tiles in view order to the
  ratio 1568 : 968, 64 px apart with 64 px padding (ADR-050), never resizing one.
- **Router (R227).** `routeChannels(obstacles, requests)` in `channelRouter.ts` (pure) gives `paths` and `failed`. It
  keeps 4 px clear round tiles and a 24 px outer margin, and runs A* over free cells per request in id order: distance,
  plus 30 px per jog, plus 6 px per path through a border. Overlapping runs take tracks 4 px apart (upright) or 18 px
  (level). With no free cell at an end, a straight line, listed in `failed`.
- **Names between tiles (R228).** Under `each` or `once`, a name sits on a level run at the first place, from the
  middle of the longest run outward in 8 px steps, that covers no line, name, element or frame header (top 30 px);
  else none. No room is kept for it.

### Canvas

`CardCanvas.tsx` draws one React Flow node per frame, card, box and quiet list and one edge per line (R212). A frame's
fold toggle sits in a second node, `<frame id>#header`, so a lifted line cannot steal its clicks.

- **Layout runs (R34).** `layoutScheduler.ts` keeps one layout in flight (a newer view drops the old result), lays out
  only when `cardLayoutKey` changes, keeps the last `LAYOUT_CACHE_SIZE` = 4 layouts by key, and logs
  `roslurk: layout failed` without retrying that key.
- **Look (R212).** Corners of 5 px; one bezier for `curved` or two points; a closed arrowhead; actions dashed, services dotted
  (`isDotted`). A row
  mark: filled triangle `linked`, hollow circle `loose`, filled square `bus`. `out` rows align right. `tiles` uses the
  same types (R229).
- **Fold (R37, R207).** `data-testid="group-toggle"` reads `v` open, `>` folded; a click toggles the frame in
  `toggled` (never pruned), does not select, and keeps the viewport.
- **Start zoom (R218).** After the first layout with a card, `startZoom` (`viewport.ts`) shows the whole graph if its
  11 px text stays at 10 px or more, at most 1.25×; else the top left at 10 px text. Then the viewport stays (R34).
  `fit` shows the whole graph.
- **Mini-map (R223).** React Flow's `MiniMap` (`roslurk-minimap`, `rf__minimap`) at `minimapCorner` and `minimapSize`:
  one rectangle per frame, card, box and quiet list with `data-mini` and `data-mini-kind`, never `data-kind`. Cards and
  boxes fill with their colour and take `lightClass`. Drag pans, wheel zooms, a click centres.
- **No layout (R224, R330, R527).** Table, mini-map, panel, rates, samples, doctor messages and fields outside
  `VIEW_FIELDS` keep `cardLayoutKey`; `showRate` runs one layout.
- **Colours (R42).** Tokens `--bg`, `--box`, `--box-border`, `--group`, `--text`, `--text-muted`, `--edge`,
  `--accent`, `--process`, `--hl` and `--k0` to `--k9`, valued per theme by R1048; React Flow's pane is transparent
  (B8). `--state-live` `#2da44e` / `#3fb950`, `--state-connecting` `#d4a72c` / `#d29922`, `--state-lost` `#cf222e` /
  `#f85149` (light / dark).
- **Empty states.** `Waiting for the first snapshot...`, `Cannot reach the roslurk server.`, and with no visible
  node or topic `Nothing seen on <source> yet.` and a hint (`Looking for a system that is running.` while R1044
  seeks). Title: `roslurk - <address>`.

**Page hooks (R35, R213).** Elements carry `data-view-id` and `data-kind` (`frame`, `card`, `box`, `quiet`, `line`);
rows `data-row` and `data-state`; faded ones the class `faded`. After each drawing `window.__roslurk` (`testHook.ts`)
holds `seq`, `layoutMs`, `layouts`, `cards`, `frames`, `boxes` (folded), `quiet`, `lines`, `loadedAt`, plus `samples`,
`subscribed`, `decodedAt` and `doctor`. The page fits before it sets the hook (B2). `SHOTS=1 pixi run e2e` writes
screenshots to `docs/shots/`.

### Lighting

A click on a card, row, line or box selects it; the background clears it (R38, R215); the live view drops a selection
the new view lacks. `lights.ts`:

- `litSet(view, selected)`: a row or line lights every row and line of its topics with their cards and boxes; a card or
  box lights itself, its lines and their far ends; a link id (R222) lights its topic's rows and lines and its `ends`.
- Lit: `roslurk-lit` (line 3 px, row on `--hl`, card 2 px `--accent`); selected: `roslurk-selected`; `focus=fade` gives
  everything else `faded` (opacity 0.12).
- `hover` lights the pointer's set on a row, line, table row or panel entry until it leaves.
- **Search (R216).** `searchSet(view, text)`: rows and lines whose topic holds the text, any case, with their cards
  and boxes, lit as a selection. Field `data-testid="search"`.
- `lightState` lights the link id of every topic with a lit row or line, so the canvas lights the table.
- **Selected colour (R332).** With `selectColour`, the selected card's 2 px outline and a 3 px 35% halo take its own
  colour (`--tint`), else `--accent`.

### Status bar

`StatusBar.tsx`, `data-testid="status-bar"`, in order (R41, R219): `roslurk`; the address picker (R429); `Systems`
(R421); the state (a `--state-*` dot with `connecting`, `live`, `disconnected, retrying every 2 s` or the `waiting`
text) or the past line (R816); a notice (R822); `N nodes · M topics · K processes` by `visibleCounts(snapshot, infra)`;
the doctor counts (R525); `subscribed` (R328); the selection, `data-testid="selection"`; theme, search, `settings`,
`legend`, `fit`. `cardSelectionText` (`selection.ts`) names a row, port line or link id by topic and types, a pair
line by its ends and `N links`, a card or box by its title. The page is not bound by ADR-029's ASCII rule.

### Legend

`legendEntries(view, settings)` (`legend.ts`) gives one entry per mark the view draws and none for others (R214),
shown in `data-testid="legend"` while `legend` is on: each colour in use with its key; the triangle, circle and square;
`BE`, `TL`, `ACT`, `SRV`; solid, dashed and dotted lines; `~/`; a frame; the dashed quiet list. With `showRate`: `Hz` and each rate
word shown (R326). With `doctorMarks`: one entry per severity marked (R526).

### Topic table

While `table` is on, `data-testid="topic-table"` sits under the canvas, 360 px high at the start, resized by a drag on
its top edge (R221, R1047). `tableRows(view, sort)` (`topicRows.ts`) orders by name; type, then name; state (`linked`,
`bus`, `loose`), then name; or most writers or readers first. Rows carry `data-link`, role `row` and `data-state`
(R1055). Columns (`data-column`), each while its setting is on: `state`, `topic` (always), `type`, `writers`, `readers`
(`-` when none), `qos`, `rate` (R327). A header click sets `tableSort` (not `qos`, `rate`); the current header has
`aria-sort` (`ascending`, or `descending` for writers and readers). A cut cell holds its text in `title`. A row click
selects its link id; a new selection scrolls the first lit row into view, a hover or search never does (R222).
`view.topics` lists every topic, action and service with a writer or a reader, whatever `services`, `actions` and
`infra` hide on the canvas: `buildCards` builds it from a second `scan` with all three on (R1241). An entry's `ends`
hold only the cards and boxes the canvas draws, so a row of a hidden link lights the drawn cards at its ends, and a
click opens its panel. A writer or reader with no card sorts after the drawn ones, by id, so the table ranks no
hidden card and the layout order stays the same.

### Inspect panel

While `panel` is on and something is selected, the side column shows `data-testid="inspect"` at `panelWidth`, above
the doctor list, settings and legend (R317). `close-inspect` clears the selection; the panel holds no state.
`panelFacts(view, snapshot, selected, settings)` (`facts.ts`, pure) picks what to show, or null (W301, W302, W313): a
node card the node panel; a `proc:` card the process block and its node-less topics; a `pg:` box the process block and
node titles; an `ns:` box the namespace and node titles; a topic's row, port line or link id the topic panel; an
action's or a service's the name, types, servers and clients; a pair line one button per link.

- **Process block** (`panelProcess`): per participant the name (R1130), `pid`, host, vendor, participant id, a kept
  program's `executable` and `command` (R932), and `duplicate name: N participants` (ADR-009).
- **Node (R318).** `nodeFacts`: full id, namespace, process block, `publishes` and `subscribes` (type, QoS with
  `panelQos`, link id, rate), and with `panelServices` the services and actions it serves and calls.
- **Topic (R319).** `topicFacts`: full name, every type, the view's link state, writers and readers (card title,
  process line, QoS). `panelRate`: `<rate> · <bytes>/s · N writers matched`. `panelMessage`: R325. `panelType`: R333;
  actions and services, R1043.
- **Linked (R331).** An entry naming a canvas element is a button with `data-select`: topics and pair-line links select
  their link id, endpoints their card or its folded box. A click selects it, `hover` lights it, and with `panelLit` an
  entry takes `roslurk-lit` while the pointer's set lights its id (`hoverLights`).
- **Type tree (R333).** `data-testid="type-tree"`: the full type, `from <source>` or `from the bundled Jazzy set`, and
  `RIHS01 checked`, `unchecked: the writers announce no hash` or `not checked: no message yet`. `typeTree`
  (`typeTree.ts`) gives one line per field in `.msg` order, nested types as open `<details>` down to primitives, each
  with `data-field` (`header.stamp.sec`); constants and defaults muted. It opens no tap.

### Messages and rates

- **Window (R321).** `visibleTopics(view, layout, window, snapshot)` (`watch.ts`): topics with a row on an open card
  whose centre is in the window, no `more` or action row, a publisher in the snapshot; nearest the centre first, then
  by name, at most `WATCH_MAX` = 1000.
- **Decode (R322, ADR-053).** `decode.ts` parses with `@foxglove/rosmsg` (`definitionsFromTexts` from the server's
  texts, `definitionsFromBundle` from the Jazzy set, loaded at first need) and decodes with `decodeSample`.
- **Hash (R323).** `typeHash` gives REP 2011's RIHS01 by SHA-256; `tests/fixtures/type_hashes.json` holds the bench's
  203 Jazzy hashes (`pixi run -e bench type-hashes`).
- **Pick (R324).** `pickDefinition(announced, candidates)` tries the server's `texts`, then the bundle: the first whose
  hash matches (`checked`); with no announced hash the first (`unchecked`); else none, `no definition for <type> with
  hash <hash>; add its share/ folder with serve --msgs DIR`. `definitionStore.ts` picks once per type and hash;
  `SampleStore` keeps only the asked topic's newest sample.
- **Message (R325).** `data-testid="message"`: `received N`, the check word, and `pause` / `resume` (paused, the count
  goes on). `msgView=tree` gives `messageLines`: `name: value` 2 spaces deeper per level, strings quoted, 64-bit
  integers in decimal, arrays `name [n]` capped by `arrayCap` with `+<n - cap> more`, a `uint8`/`int8` array over 16 as
  `<n> bytes` and 16 hex bytes. `json` gives `JSON.stringify(value, null, 2)`. No definition: size and 256 hex bytes.
- **Wrap and height (R1240).** The message text sits in a box with a `--box-border` border on `--bg`, light grey in
  `light`. The box is as tall as its text up to 420 px, then scrolls. The head holds `wrap` (`aria-pressed`, on at the
  start; on, a long line breaks instead of scrolling sideways), `copy`, `reset size` and `pause`, kept together on one
  line. `copy` writes the box's text, as shown, to the clipboard and reads `copied` for 1 s; with no clipboard API (a
  page served over plain http from another host) it selects that text instead. A row-resize handle
  (`resize-message`, `ResizeHandle` with `PANELS.message`) lies over the box's bottom border and sets the box's height
  in 60 to 2000 px; a drag starts from the height the box shows. `reset size`, disabled until a resize, and a double
  click on the handle return the box to fit its text. Both hold for one topic: another topic starts wrapped and
  fitted. Not in the URL. No other panel block resizes.
- **Rates on rows (R326).** With `showRate`, every topic row keeps a `RATE_SLOT` = 8 character slot after its type,
  known or not, so cards never resize. `rateText` (`rates.ts`): `counting` as `9.9 Hz`, `50 Hz`, `1.2k Hz`, `12k Hz`;
  `silent` `0 Hz`; `waiting` `…`; `over_budget` `budget`; `large` `large`; `unmatched` `no match`; `no_writer`, `off`
  or none blank. The slot has `data-rate` and a `title` that explains the word. `RateStore` feeds each slot through
  `useSyncExternalStore`, so a `rates` message redraws only slots.
- **Subscribed (R328, ADR-034).** With `subscribed` ≥ 1, `data-testid="subscribed"` reads `subscribed to N topics`,
  titled with the budget used; with `subscribing` false, `not subscribing`; with 0, nothing.

### Systems list

The page reads `GET /api/start` once before any socket; if it fails, the page opens `/ws` with no left panel (R417).
With `on=ADDR` the page shows ADDR. The panel shows by default on a server that scans (`start.scan`), so every
launch of a live `serve` opens with the systems list; `systems=0` hides it, and `systems=1` shows it on any server
(R1154). A shown panel starts the first scan. With no `on` and a null `start.address`, it rewrites the
URL to `on=<shell>&systems=1` with `history.replaceState` and opens the shell (R431, ADR-066; `dds:0` in a bare shell).
With no `on` and a start address, it opens the start hub.

**Move to activity (R1044, ADR-130).** A page opened by R431 seeks until it shows a node or topic or the person acts.
After 2 s of an empty or refused view it moves to `nextAddress(rows, tried)`: the untried row with the most processes;
with none left and no scan running, the shell.

**The list (R418, R419, R420).** `data-testid="systems"`, top to bottom:

1. `roslurk systems`, then `v` and `start.version` muted (`data-testid="version"`, R1235), and `Scan` / `Scan again`, disabled with a filling bar over `start.scan_seconds` while a scan
   runs. With `start.scan` the first show or picker open starts one (R429); else `scan is off for this serve`.
2. `scanSentence`: `Listened S s on 233 domains and N interfaces`, `; skipped A, B`, `; probed dds:D on A, B`,
   `; probed local domains A, B on lo` (R1035).
3. `data-testid="scan-age"` (`ageSentence`, R1034); `N min` from 120 s.
4. `data-testid="systems-table"` (`systemRows`): `Address`, `Processes`, `Hosts`, `Vendors`, `Found by`. First the
   shell row (`this shell`, `-`, `shell`), unless a tranche holds the shell's address and takes the tag; then the
   tranches as the scan text of R129, `Processes` a `<details>` of `NAME[PID] on HOST`. An address links to
   `/?on=ADDR&systems=1`; a plain click switches in place.
5. Unread domains and servers in R406's words; `not checked: ...`.
6. `data-testid="address-form"`: `Domain` (0 to 232), one checkbox per interface (` (virtual)` marked; physical and
   `lo` checked first, `startPicks`), the address `dds:D[:names]` (`formAddress`; the page never parses one), the env
   of `GET /api/env?on=` 200 ms after the last change (a 400 disables `Open`), `Copy` (`Copied` for 2 s) and `Open`.
   It writes DDS only, also from a Zenoh shell (R1123).

**Reading the stream (R1033).** `useScan` reads `GET /api/scan` as ndjson (`scanStream.ts`, `takeScan`). The scan
ends on `done` true or absent with no `age`, or on `scan_failed` (`scanEnded`); else `the scan's answer ended before
the scan did`.

**Header and picker (R421, R429).** The address button `data-testid="address"` opens a `combobox` field and
`address-options` (`pickerOptions`): one option per table row (`ADDR · this shell`, `ADDR · N processes`), then the
page's address if no row holds it. Text filters; arrows move; Enter picks or opens the typed text; Escape closes.
During a scan `Systems` holds the scan dot (R1232). `Systems` (`aria-pressed`) toggles the panel and writes `systems=1` or `systems=0`.

**Switch in place (R427, R430).** A row click, `Open` or a pick pushes the URL, closes the socket and restarts the
graph with no selection, fold or search; settings, scan and form stay. Row and `Open` write `systems=1`; the picker
keeps it as it was (R423). `popstate` follows the URL. The old hub stops 10 s later (R413); one domain gives way at
once (R432, R433).

**Panels (R428).** Each side has a 6 px `separator` handle (`resize-left`, `resize-right`). Left: 440 px in 240 to
900. Right: `panelWidth` with the inspect panel, else 260, in 200 to 900. Drag, arrows (16 px), double click to reset
(`dragWidth`, `keyWidth`); kept for the page's life, not in the URL.

Tests: W401, W403, W405, W406, W407; B401 to B411.

| ID | Rule | Tests |
|---|---|---|
| R1033 | Read the stream by line; each scan message replaces the held one, except a partial with no tranche over a remembered scan. The bar runs until the final message, a failure or the end | W1020, W1021, B1020 |
| R1034 | While the held scan is remembered, say `Rows from a scan N s ago.`, plus `A new scan is running.` while one runs | W1022, B1021 |
| R1035 | The sentence reads `Listening`/`probing` for a partial result and `Listened`/`probed` for a final one, and names the quick look | W1023, B1020 |
| R1123 | A Zenoh tranche is a row with its vendor count and `router`, linked to its address, tagged `this shell` when it is the shell's; the form writes DDS only | W1123, B1123 |
| R1124 | A typed Zenoh address opens; an invalid one shows the server's `bad_address` text | B1124 |

### Scan stream

`serve` keeps one scan run, its newest partial result, and the remembered scan (the last run that ended well, and
when), in memory only. `GET /api/scan` with `Accept: application/x-ndjson` answers one JSON line each: the remembered
scan with `age` added (seconds, one decimal, never below 0), the run's partial result, each later one (a busy stream
skips to the newest), then the final message or `{"type":"scan_failed","schema":1,"text":TEXT}`, and ends. With no
scanner it answers 503 `scan is off for this serve`. `child_scanner` reads lines up to 16 MiB; a line that is no scan
message, or no final message, fails as `the scan printed no scan message`. `scan_command` adds `--stream` and
`--drop-pid <serve pid>`. `--scan-file-pause` is hidden, default 0. Partial results: R1020 to R1026 of SPEC-scan.md.

| ID | Rule | Tests |
|---|---|---|
| R1030 | Stream the newest partial result at once, each later one, then the final message or one `scan_failed` line; every request shares one run; without the header answer as R415; a request that leaves does not end the run | F1030, F1031, F1035, S1022 |
| R1031 | Keep the last scan that ended well, in memory; each stream opens with it and its `age` | F1032, S1022 |
| R1032 | A scanner takes `report` and returns the final text; `child_scanner` reports each `done` false line as it comes | F1033, F415 |
| R1036 | A `--scan-file` of several lines reports each but the last, waits `--scan-file-pause` s after each, returns the last | F1034, F418, B1020 |

S1022 fails when the first domain-71 row takes over 3 s (C1021 measured 0.4 to 0.5 s).

### Zenoh hubs

A `zenoh:` socket opens a hub by R411 with `sources.open_observer`, which gives a `ZenohObserver` (R1104 to R1117 of
SPEC-observer.md; snapshot R1118, R1119). `sources.exclusive_key` is the full Zenoh address, so `busy` stays a DDS
case, and one router's spellings (R1100) share one hub. Hubs stop 10 s after their last socket; nothing caps them. QoS
checks are quiet on Zenoh (R1120). A Zenoh shell gives `shell` `zenoh:80` (R1125); `GET /api/env` answers R1127's
lines (R426); scan rows are R1102. A fake source plays its scenario for any address, so browser tests open no Zenoh
session. F1121 builds on F411's app. A Zenoh PID is checked on the bench (S1117): the stack's processes run as root.

| ID | Rule | Tests |
|---|---|---|
| R1121 | Open a hub for a `zenoh:` address with `sources.open_observer`; never refuse it as `busy` or make another hub give way unless the address is the same; one hub per router; run snapshots, taps, rates, samples and doctor as for DDS | F1121, S1121, H1121, H1113, H1114 |
| R1122 | `sourceLabel` gives `zenoh:D`; `isSnapshot` accepts `source.transport` `zenoh` | W1122 |

### Doctor findings

The page reads `serve`'s doctor message (R518, ADR-071; checks in SPEC-doctor.md). `connection.ts` hands it to
`DoctorStore` (`doctor.ts`); rows, titles, the list and the bar read it through `useSyncExternalStore` (R519).

**Shown (R520, R604).** `check`, `skip` and `ignore` are comma lists in the URL, kept known or not (ADR-073,
ADR-080). `shownFindings(message, silent, filters, settings, held)` keeps a finding when its check is on
(`checksOn`: the server's checks, `silent`, `slow`, the four `tf-` checks while the TF tab is shown (R1262), other `check` names, `dead-end` only when named, minus `skip`); no
`ignore` pattern matches its subject or related names (`nameMatches`, ADR-030); it is an error or warning, its subject
is not infrastructure, or `infra` is on; its severity reaches `doctorMin`; and it is not held. Order: severity, check,
subject. `subjectKind`: `duplicate` is `node`, `no-server` and `slow` (R1204) are null (the subject is a service or an action), a `tf-` check is `transform` (R1262), other
known checks `topic`, an unknown check by the name it matches. A click on a `no-server` selects the card of its first
client (`findingTarget`, R1151 of [SPEC-doctor.md](SPEC-doctor.md)).

**Silent (R521, ADR-075).** `silentFindings(snapshot, rates)`: one info finding per topic whose rate reads `silent`
with a volatile writer, `no message for 5 s from W`. It opens no tap; non-volatile writers may have sent before the tap.

**Duplicate hold (R522).** A `duplicate` shows after `DUPLICATE_HOLD_MS` = 25000 ms in every message (a Fast DDS hard
restart reads as one for up to about 20 s).

**Marks (R523).** With `doctorMarks`, rows and card titles get `data-doctor` (worst severity) and a 3 px left bar
(`markedIds`): endpoint rows of `writers` and `readers`; the card title for `duplicate`; the card title of each client
for `no-server`; every row of the subject and
related topics for `near-name`; the topic's rows for `dead-end`. Colours: error `#d62728`, warning `#e69f00`, info
`#56b4e9`, 20% lighter in dark.

**List and bar (R524, R525).** `data-testid="doctor"`: `doctor` with `1 error · 0 warnings · 2 info` or `no finding`;
per finding severity, check, subject, `ignore` (adds the subject to `ignore` with `withIgnore`) and the detail. A click
selects `findingTarget`. The bar reads `doctor: 1 error, 2 info` or `doctor: clean`.

`scenario_doctor.json` (port 8794) gives `types /scan` (error), `near-name /joint_state` (info) and a silent `/odom`.
Tests: W501 to W508, W1151, F518, S502, B501 to B504.

### Timeline

An *entry* is one kept snapshot of the hub's history; a *past view* draws one (ADR-088, ADR-090, ADR-091).

- **Store (R813).** `GraphSession` (`session.ts`) holds a `TimelineStore`: `history` entries, appended `changes`,
  trimmed to `limit`; a new `history` replaces them.
- **Strip (R814).** A time axis from the oldest entry to now. An entry gets a mark when it holds a shown change (not
  infrastructure, not folded, R713), never the first; a stale note gets its own mark. Hover names the changes in the
  page's words (ADR-094); `timeline.ts` copies `changes.folded`, kept equal by `changes_fold.json` (F823, W823). A
  `changed` node reads `restarted` when one process went and one came (ADR-083, S702). The page reads the `changes`
  message as F714 fixes it. Whether Fast DDS restarts should show `?` lines waits on H702.
- **Scrub (R815, R1049).** A mark's click opens its entry; arrows and two buttons step; past the newest returns live.
  A past view reads `GET /api/snapshot?on=ADDR&seq=N` and `/api/doctor?...`.
- **Frozen (R816).** No rate or message; the bar reads `not live:` and the time; `watch` and `inspect` go out empty;
  `silent` stops.
- **Live (R817).** Esc or `live` returns. A new mark in a past view keeps the view.
- **URL (R818).** `at=TIME`; on load the newest entry not after it, else live with `at` dropped.
- **Selection (R819).** Kept when the past snapshot holds it, else `not in the graph at TIME`.
- **Stale (R820).** With `staleMarks`, a node whose every participant is stale carries `data-stale` and reads
  `process ended, still announced` over its process line (`staleCards`).
- **Lost (R822).** A 404 or a closed socket returns live with `the history no longer holds TIME`. A
  `serve --from FILE` page opens on the last frame with no `live` and names the file.
- The hub flush stays on the event loop while C802 stays under 50 ms.

### End to end (R43)

S7 runs `serve --on 71` as a child without `CYCLONEDDS_URI` or `ROS_LOCALHOST_ONLY` (as S5), expects the bench nodes
within 10 s of the socket's open and `/late_listener` within 10 s of its start, then SIGINT and exit 0. `Bench(domain)`
in `tests/slow/bench.py` has `start`, `stop` and `stop_all`.

### Owner checks

Only the owner passes an H check; each starts from `pixi run web-install && pixi run web-build`.

- H1 (R45, SPEC-cli.md): follow the README from a fresh clone; `/talker` and `/listener` linked by `/chatter`.
- H2 (R37, R38, R40 to R42): on the 300-node fake, fold, select, switch theme; "look accepted" or what is ugly.
- H3 (R43): `serve --on 77:lo` on b2 matches `ros2 node list`; record `layoutMs`.
- H301: on b2, the panel and message match `ros2 node info` and `ros2 topic echo --once`, `RIHS01 checked`.
- H302: rates within 5% of `ros2 topic hz`; one best-effort subscription while open, none 10 s after; CPU noted.
- H303 (optional): two rates on a second host over Wi-Fi.
- H401: `serve` with b2 up: the list, `dds:77:lo` and its graph, both handles, `Systems`, the copied env.
- H402 (optional): two rows on domain 77. H403 (optional): a discovery server on 11811; the unread and server lines.
- H502: a `/doctor_rel` reliability mismatch on 71 marks red and reads `doctor: 1 error`; verdict per doctor field.
  H501 is in SPEC-doctor.md.
- H801: `kill -9` the bench talker; scrub its mark and back; verdict per `Timeline` field. H802: the card reads
  `process ended, still announced` within 2 s.
- H1102: `roslurk scan` shows the `bev_ws` stack as `zenoh:80`, found by `router`. H1121: `serve` in a Zenoh shell
  opens `zenoh:80` with the stack's nodes. H1113: `/tf` shows messages and a rate. H1114: 5 min open, Foxglove and
  the stack unharmed, no new node. H1117 and H1127 (optional) belong to SPEC-observer.md and SPEC-cli.md.
- H1140: a press of `Call` on `/add_two_ints` of the bench shows the sum; a read-only service of the owner's own
  system decodes.
- H1200: on the robot, a click on `move_action` lists the goals that `ros2 topic echo --once
  /move_action/_action/status` prints, each with the same id and status, and the servers and clients of `ros2 action
  info /move_action`.

H4 checked `topicShape.ts` (R27), which is deleted.

Other tests: B4, B5, B6, B7 (fold, focus, `infra`, status bar on the card page), B207, B212, B214, B406 (screenshots).

## Requirements

| ID | Rule | Tests |
|---|---|---|
| R16 | **Latest snapshot.** `GET /api/snapshot` answers the latest snapshot; before any raw graph, the empty snapshot with `seq` 0 | F15 |
| R17 | **Push.** When `/ws` opens, the server sends the latest snapshot at once, and each new snapshot to every open connection | F16, F17 |
| R18 | **Throttle.** In a burst of raw graphs, the server sends at most one snapshot per 250 ms, built from the newest. `seq` rises by 1 per snapshot whose content differs from the last | F18 |
| R19 | **Inbound.** A `/ws` message that `read_page_message` does not read as `inspect` or `watch` is discarded; the connection stays open (ADR-056) | F19, F308 |
| R20 | **Static files.** The server serves the web folder at `/`, and the build hint (Design, Server) when `index.html` is missing | F20 |
| R21 | **Bind.** `serve` binds `127.0.0.1`, port `8767`, unless options say otherwise (R425 of SPEC-cli) | F21 |
| R22 | **Wire types.** `isSnapshot` accepts both fixture snapshots and rejects a `schema` other than 1 or 2 (R933) | W1, W933 |
| R30 | **Layout.** `layoutView` takes a `FlowInput` and returns one box per view node, each child inside its parent, with Design's ELK options. A container with more than 150 edges of its own gets flow columns (ADR-047, ADR-079) | W13 |
| R31 | **Stability.** When one node with three topic links is added to the 300-node view, fewer than 10% of the existing boxes move more than 180 px | W14, C204 (under 10%), C210 (`layout=tiles`; no threshold while `tiles` is not the default) |
| R33 | **Connection.** When the WebSocket closes, `connect` reports `disconnected` and opens a new one after 2 s. It reports `live` on each open and passes each valid snapshot to `onSnapshot`. `GraphSession` calls `connect` and holds its state | W16, W17, W613 |
| R34 | **Live drawing.** When a snapshot arrives, the page draws its card view without a reload and lays out only when `cardLayoutKey` changed; `layoutScheduler.ts` keeps the last four layouts by key. The zoom stays; when a layout runs, R1094 moves the view with the card it holds. The one fit is R218's start zoom | B1, B2, W606, W607, W608 |
| R35 | **Test hook.** After each snapshot is drawn, the page sets `window.__roslurk` and the element attributes of R213 | B1, B2 |
| R37 | **Toggle.** A click on a frame's toggle folds or opens it (R207) and lays out again | B4, H2 |
| R38 | **Clear.** A click on the background clears the selection. Under `focus=fade` a selection fades the rest (R215) | B5, H2 |
| R40 | **Infrastructure toggle.** The settings panel's `infra` checkbox rebuilds the view with that value | B6, H2 |
| R41 | **Status bar.** The status bar shows the source as the CLI names it, the connection state, the counts of visible nodes, topics and processes, and the selection's label and types | B7, B9, W21, H2 |
| R42 | **Theme.** The page uses Design's tokens, with the dark values when the browser prefers a dark scheme | B8, H2 |
| R43 | **End to end.** `roslurk serve --on N` on the bench sends a snapshot with the bench nodes within 10 s, and one with a later node within 10 s of its start (ADR-026) | S7, H3 |
| R201 | **Settings.** `parseSettings` returns Design's defaults for an empty query, takes each field and value Design lists, and ignores every other key and value. `settingsQuery` writes only fields that differ from the default; `parseSettings(settingsQuery(s))` equals `s` | W201, W219, W225 |
| R202 | **Links.** `buildCards` classes each visible topic and action `linked`, `bus` or `loose` by Design's rule | W202 |
| R203 | **Cards.** `buildCards` makes one card per visible node and one per participant with a visible endpoint and no node, with one `in` row per link it reads and one `out` row per link it writes, in Design's order | W203 |
| R204 | **Row text.** A row carries the label, type and tags Design gives for `relNames`, `clip`, `showType` and `showQos`; a card carries Design's title, process line and counts | W204, W205 |
| R205 | **Loose and quiet.** `buildCards` trims loose rows by `loose` and keeps, merges or hides quiet cards by `quiet`, as Design defines | W205 |
| R206 | **Frames.** `buildCards` frames cards by OS process, by namespace or not at all, by `frameBy`; a process frame only around two or more nodes | W206 |
| R207 | **Fold.** `foldedSet` folds a frame when (`view` is `condensed`) differs from its membership in `toggled`. `buildCards` draws a folded frame as one box with Design's lines and foot | W207, B3, B4, B202 |
| R208 | **Lines.** While `linked` is `rows`, `buildCards` draws one port-to-port line per pair of a linked link between two open cards, joins a pair with a folded end into the pair line of its two reps, and draws no line for a loose or bus link | W208 |
| R209 | **Colour.** `buildCards` colours cards, boxes, frames, lines and rows by `colourBy` per Design's table; a key keeps its palette index for the life of the page | W209 |
| R210 | **Order.** `buildCards` returns a frame before what it holds and sorts by `OrderRegistry` rank, so one snapshot gives one view | W210 |
| R211 | **Card layout.** `layoutCards` returns one rectangle per frame, card, box and quiet list, each inside its frame, no two cards of one frame overlapping, and per port line a path from the writer's row to the reader's row. W211 also covers the one-pass path, the flow-column path, the frame header width and `cardLayoutKey` | W211, C201 (300 ms), C203 |
| R212 | **Card drawing.** When a snapshot arrives, the page draws its card view without a reload: frames, cards with rows and marks, boxes, quiet lists, and lines with arrowheads, action lines dashed | B201, B202, B207, H201 |
| R213 | **Card hooks.** Each drawn frame, card, box, quiet list and line carries `data-view-id` and `data-kind`; each row carries `data-row` and `data-state`; `window.__roslurk` holds Design's counts | B201 |
| R214 | **Legend.** `legendEntries` returns an entry for each mark the view draws and none other. While `legend` is on, the page shows them | W213, B204 |
| R215 | **Focus.** While an element is selected, its lit set (Design) gets `roslurk-lit`. Under `focus=highlight` nothing else changes; under `focus=fade` the rest gets `faded`. While `hover` is on, the set of the row or line under the pointer lights | W212, W218, B205, B5, C205 |
| R216 | **Search.** While the search field holds text, every row and line whose topic name contains it, ignoring case, lights through `searchSet` | W216, B206 |
| R217 | **Settings panel.** A setting change rebuilds the view and writes `settingsQuery` to the URL without a reload, keeping every key outside the settings table (R605). On load the page reads its settings from the URL | B203, W601 |
| R218 | **Zoom.** After the first layout of a snapshot with a card, the page shows the whole graph if its 11 px text stays at 10 px or more; else the top left with 10 px text | W215, B2 |
| R219 | **Status bar.** The status bar keeps R41's row with the counts of `visibleCounts(snapshot, settings.infra)`, and names a selected row, line, card or box as Design says (`cardSelectionText`) | W217, B205 |
| R220 | **Topic list.** `buildCards` returns one topic entry per visible topic and action with a writer or reader card, with Design's fields (Topic list). The fold and `loose`, `quiet`, `clip`, `relNames`, `showType` and `showQos` do not change which entries it holds | W220 |
| R221 | **Topic table.** While `table` is on, one row per topic entry shows under the canvas, in `tableRows` order for `tableSort`, with the columns whose settings are on. A click on a sortable header sets `tableSort` to its order; on the current order's header it reverses it (R1057) | W221, B208, B212, C206 |
| R1241 | **Table lists all.** `view.topics`, and so the table, holds every topic, action and service with an end, whatever `services`, `actions` and `infra` say; `ends` holds drawn cards and boxes only; the canvas, the watched topics and the layout order stay as the three settings make them | W1241, B1241 |
| R222 | **Table lighting.** A click on a table row selects its link id and lights its topic and ends, as a click on one of its rows does. A table row takes `roslurk-lit` while its topic is lit anywhere, and `faded` under `fade` while not. The status bar names a selected table row by its name and types | W222, B209, C208 |
| R223 | **Mini-map.** While `minimap` is on, the canvas shows a mini-map at the corner and size the settings give: one rectangle per frame, card, box and quiet list, lit and faded as the canvas. A click on it centres the canvas on that point and keeps the zoom | B210, B212, C208 |
| R224 | **No layout from the table and the mini-map.** Opening, closing or changing the table or the mini-map, and a click or hover on a table row, keep `cardLayoutKey`, so no layout runs. A settings change outside `VIEW_FIELDS` keeps the card view | W223, W224, B211 |
| R225 | **Layout setting.** `parseSettings` takes `layout` = `flow` or `tiles`, default `flow`. `tiles` lays out with `layoutTiles`, else `layoutCards`. `cardLayoutKey` differs between the two and equals the old key for `flow` | W225, B213, H202 |
| R226 | **Tiles.** `layoutTiles` returns one rectangle per frame, card, box and quiet list, each inside its frame, no two cards of one frame and no two tiles overlapping, placed and packed by Design (Tiles), and per line a route from the writer's row to the reader's row | W226 |
| R227 | **Routing between tiles.** Every line between tiles runs at right angles; no segment passes through a card or box it does not end on | W227, W228 |
| R228 | **Names between tiles.** With `lineName` `each` or `once`, a line between tiles carries its name on a level run only where the name covers no other line, name, card, box, quiet list or frame header; else no name. Inside a tile, names follow R211 | W229 |
| R229 | **The tile page.** With `layout=tiles` the page draws every card, box, quiet list and line as laid out; a switch of `layout` runs the layout once | B213, B214, H202 |
| R310 | **Requests.** A valid `inspect` or `watch` stays that socket's selected topic or window list until the next message of its kind or until the socket closes | F308, S304 |
| R311 | **Budget.** `admit` gives each asked topic one state of Design (Server for `inspect`), taps the selected topics outside the rate caps, and keeps the counted window topics under `--rate-msgs`, `--rate-bytes` and 200 readers, by Design's nine rules | F309, S304, H302, H303 |
| R312 | **Taps follow.** When `admit`'s wanted set differs from the last, the server passes it to `set_taps`. With `--no-subscribe`, or an observer with no `set_taps`, it opens no tap | F310 |
| R313 | **Rates.** Every 1 s, and at once after a socket's request changes, the server sends that socket a `rates` message with an entry per topic it asks for | F311, S304 |
| R314 | **Samples.** Every 100 ms, the server sends a socket one `sample` frame of its selected topic when the tap holds a newer sample than the last sent to it; a socket that did not select the topic gets none | F312, S304, C303 |
| R315 | **Definitions.** After an `inspect`, the server sends that socket one `definitions` message per type, with the texts found in Design's folders, then in the built-in database (R335) | F313, F317, S304 |
| R316 | **Serve options.** `serve` takes `--rate-msgs N` (default 5000), `--rate-bytes N` (default 4000000), `--msgs DIR` (repeatable) and `--no-subscribe`; a negative cap exits 2 | F314 |
| R317 | **Panel.** While `panel` is on and an element is selected, the page shows its inspect panel per Design's table; the close button clears the selection | B301, W313, B307, H301 |
| R318 | **Node panel.** `nodeFacts` returns the node's process block, its topics with type, QoS and link id, and its services and actions, each part only while its setting is on | W301, B301 |
| R319 | **Topic panel.** `topicFacts` returns the topic's types, state, and writers and readers with their QoS; the panel adds the rate line and the message block while `panelRate` and `panelMessage` are on | W302, B302, B306 |
| R320 | **Page messages.** The session sends `inspect` at once when the asked topic (`askedTopic`) changes, `watch` 500 ms after the window or the view settles when the list changed, and both again after each socket open | W303, W304, W615, W1200 |
| R321 | **Window topics.** `visibleTopics` returns the topics with a publisher and a row on an open card whose centre lies in the window, nearest the window's centre first | W305 |
| R322 | **Decode.** `decodeSample` decodes a sample's bytes with the definitions from the server's texts or the bundle, to the values the writer sent; each sample once, outside the render | W306, W610, B302, B303, C304, C305 |
| R323 | **Type hash.** `typeHash` returns the REP 2011 RIHS01 hash of a parsed type and its nested types | W307, S305 |
| R324 | **Which definition.** `pickDefinition` uses the first candidate whose hash equals the announced hash; with no hash announced, the first marked `unchecked`; else none. One pick per type, hash and texts serves both blocks | W308, W609, B306 |
| R325 | **Message view.** The message block shows the selected topic's newest sample per `msgView` and `arrayCap`, with the count and the check word, holds it while paused, and shows hex when no definition is used. The store keeps the asked topic only and wakes one topic's listeners | W309, W611, W612, B302, B303, B306, B307 |
| R1240 | **Message wrap and height.** The message text sits in a grey box; `wrap`, on at the start, breaks its long lines; `copy` puts its text on the clipboard; the handle on its bottom border sets its height in 60 to 2000 px from the height it shows, 16 px per key; `reset size` and a double click fit it to its text again, up to 420 px | W1240, B1240 |
| R326 | **Rates on rows.** While `showRate` is on, each topic row keeps an 8-character slot with `rateText` of its topic's latest entry, the state in `data-rate` | W310, W312, W213, B304, B307, H302 |
| R327 | **Rates in the table.** While `table` and `tableRate` are on, the table shows a `rate` column after `qos` | B305 |
| R328 | **Subscribed notice.** While the latest `rates` says roslurk holds one or more taps, the status bar says `subscribed to N topics`; with `subscribing` false, `not subscribing` | B304, H302 |
| R329 | **Inspect settings.** `parseSettings` takes Design's twelve fields (Inspect panel) with their values and defaults; the settings panel lists ten in the group `Inspect`, and `showRate` and `tableRate` beside `showQos` and `tableQos` | W311, B203 |
| R330 | **No layout from rates and the panel.** A `rates` message, a `sample` frame, the panel and the eleven fields outside `VIEW_FIELDS` keep `cardLayoutKey`, so no layout runs | W312, B304, B301, B309 |
| R331 | **Linked panel.** A panel entry that names a canvas element selects it on a click and, while `hover` is on, lights it under the pointer. While `panelLit` is on, an entry takes `roslurk-lit` while the element under the pointer lights its id; the selection alone lights no entry | W314, B308 |
| R332 | **Selected card colour.** While `selectColour` is on, the selected card or box draws its outline and a halo in its own colour, and a lit unselected card keeps the `--accent` outline; with it off, the selected card keeps `--accent` | W315, B309 |
| R333 | **Type tree.** While `panelType` is on, a topic's panel ends with its type as a tree of fields, each nested type a fold open at the start, down to the primitives, with the definition's source and check, drawn before the first message | W316, B310 |
| R335 | **Built-in database.** `find_definitions` searches the built-in database (Design, Server for `inspect`) after every folder, takes a type from it only when no folder holds the type, and reads its file at most once per process, only when a type is in no folder (ADR-065). `source` names the chosen distributions (R1006) | F317, F318, F319, S309 |
| R336 | **Database file.** The package carries `src/roslurk/ros_msgs.json.gz` (R1006); each entry holds the whole `.msg` text and a `RIHS01_<64 hex>` hash, and every nested type of an entry is an entry | F320, F321, S308 |
| R337 | **Install folders.** A `--msgs DIR` with no `<pkg>/msg/` folder stands for `DIR/share` when it exists, then for each `DIR/<pkg>/share` by name; a `DIR` with none stays as given | F322, S309 |
| R340 | **The writer's own type.** If the tap report holds `.msg` texts for the selected topic's type, the server sends them as that socket's `definitions` with `source` `the type the writer announces` and `announced` true, in place of any folder's texts, and again if it sent a folder's texts first | F324 |
| R341 | **Exact.** For a definition from texts with `announced` true and no announced hash, the message block reads `exact: the type the writer announces` and the type tree's head `from the type the writer announces`; the page picks the definition again when a later `definitions` for the type has another source | W317, H304 (also R338) |
| R410 | **Routes.** The server answers `GET /api/start`, `GET /api/scan`, `GET /api/env?on=ADDR`, `GET /api/snapshot?on=ADDR` and `GET /ws?on=ADDR` per the routes table (Design, Server for `networks`); every Server route keeps its answer | F410, F411, F417 |
| R411 | **Hubs.** The server opens a socket on a hub by Design's seven steps (Server for `networks`), builds at most one observer per address key, and sends a hub's snapshots only to its own sockets | F411, S403, C402 |
| R412 | **Busy.** If a socket names an address on a domain that an open hub with another key holds, and R432 and R433 do not free it, the server sends `refused` with reason `busy` and the holding key, and closes with code 4409 | F412, S403, B404 |
| R413 | **Linger.** A hub other than the start hub stops its observer `linger` s after its last socket closes, unless a socket names it in that time. The start hub runs until the app's cleanup or until it gives way (R432) | F413 |
| R414 | **Caps across hubs.** Each hub round admits with the `serve` caps minus the last use and tap count of every other open hub; `rates` counts `subscribed` and `used` over every hub | F414 |
| R415 | **Scan.** `GET /api/scan` returns the scan message of one scanner run; concurrent requests share one run. The `dds` scanner runs `scan_command(seconds, pid)` as a child, with `--stream` after `--json`, and answers 502 on a failed or late child. Each scanner takes `report`; the server keeps the last finished scan (R1030 to R1032) | F415, S403, C401 |
| R416 | **Refused.** For a bad address, a missing address with no start hub, and a second address with no opener, the server sends `refused` with the refused table's reason and `text`, then closes with its code | F416, B404 |
| R417 | **Load rule.** The page reads `/api/start` once, then shows the left panel and the main area by the load table (Systems list; ADR-064); when `/api/start` fails it opens `/ws` as before | W404, B401, B405, H401 |
| R418 | **Rows.** The systems list shows the shell row first, tagged `this shell`, then one row per tranche with Systems list's five cells, a `<details>` of process labels, and an address link that keeps every other URL key | W401, B401, B402, B406, H401 |
| R419 | **Scan block and lines.** The list starts a scan the first time it shows, when the header picker opens (R429) and on the button; it disables the button while a scan runs and shows the scan sentence, the unread lines, the server lines and the not-checked line in Systems list's words. It fills from the stream; a running scan's sentence reads `Listening` (R1033 to R1035) | W403, B401, H401 |
| R420 | **Address form.** The form offers a domain and one checkbox per interface, the physical ones and `lo` checked at the start, shows the `/api/env` text of the picked address with a `Copy` button, and switches to it with `Open` | W402, B403, H401 |
| R421 | **Header.** The graph page shows its address in the header picker (R429) and a `Systems` button that shows and hides the left panel | B402, B405, H401 |
| R422 | **Refused notice.** On `refused` the page shows its `text` and a button that shows the left panel; for `busy` it keeps reconnecting, for any other reason it stops | W404, B404, B406 |
| R423 | **URL keys.** The page keeps `on` and `systems` in its URL through a settings change; a row link, `Open` and the header picker keep every other key; a row link and `Open` set `systems=1` (R430) | W405, B402 |
| R427 | **Switch in place.** A click on a row's address with no modifier key, or `Open`, pushes the new URL, starts that address's graph beside the left panel without a reload, and keeps the panel's scan; Back and Forward show their URL's address | B402, B406, B408, H401 |
| R428 | **Resizable panels.** The left panel and the right side column each have a drag handle that sets the width within the bounds of Panels, moves it 16 px per arrow key, and returns it to its start width on a double click | W406, B407, H401 |
| R429 | **Header picker.** The header shows the address as a button that opens a text field and a list whose top choices are the systems table's rows. It switches the graph in place to a picked option, or to typed text on Enter, stays usable while a scan runs, and starts the first scan when it opens | W407, B410, B411 |
| R430 | **The panel stays.** A click on a row's address or `Open` keeps the left panel shown, also on a page that had no address | B409 |
| R1154 | **Panel by default.** The systems list shows when the URL holds `systems=1`, hides when it holds `systems=0`, and with neither shows exactly when `start.scan` is true; the toggle writes `systems=1` or `systems=0`, so a reload keeps the choice | W405, B1154 |
| R1235 | **Version.** The systems list's head shows `v` and `start.version`, the version of the roslurk that serves the page | F409, F410, B1235 |
| R431 | **Open on the shell.** When a page with no `on` loads on a `serve` whose `start.address` is null, it rewrites its URL in place to `on=<start.shell>` and `systems=1` and shows the graph of `start.shell` beside the systems list | B409, B412 |
| R432 | **Give way.** If a socket names an address on a domain held by an open hub with another key and no socket, the server stops that hub at once and opens the named address; a later socket on the start key reopens it as the start hub (ADR-067) | F420, S404, B413 |
| R433 | **Busy wait.** If that hub has a socket, the server waits up to `BUSY_WAIT_SECONDS` for its last socket to close and opens the named address when it does, before it answers `busy` | F421, B413 |
| R434 | **Waiting state.** From a `busy` frame to the next snapshot, `connect` reports `waiting` and the status bar reads `waiting for the domain, retrying every 2 s` | W408 |
| R518 | **Doctor message.** After a hub sends a snapshot, it sends that snapshot's doctor text (`doctor_json` of `diagnose` with every check and `show_hidden`) to the same sockets; a new socket gets it right after its first snapshot | F518, S502 |
| R519 | **Store.** The page keeps the latest message `isDoctor` accepts in `DoctorStore`; every doctor view reads it there | W501, B501 |
| R520 | **What shows.** `shownFindings` keeps a finding by Design's five rules (Doctor on the page) and sorts them; the page reads `check`, `skip` and `ignore` from its URL and keeps them there | W502, W507, B503 |
| R521 | **Silent.** `silentFindings` gives one info finding per topic whose rate entry reads `silent` and that has a volatile writer, and opens no tap. The doctor store reads the rate store itself | W503, W614, B504 |
| R522 | **Duplicate hold.** A `duplicate` finding shows only after it has stood in every doctor message for 25 s | W504 |
| R523 | **Marks.** While `doctorMarks` is on, each row and card title a shown finding names carries `data-doctor` with the worst severity and a bar in its colour | W505, B501, H502 |
| R524 | **List.** While `doctorList` is on, the side column shows the findings list; a click on an entry selects its subject, and its `ignore` button adds the subject to `ignore` in the URL | W506, B502, H502 |
| R525 | **Status bar.** While `doctorBar` is on, the status bar shows a badge, `data-testid="doctor-bar"`, with the counts of the shown findings (`doctor: 1 error, 2 info`), or `✓ doctor`, framed and written in the colour of the worst severity, `--state-live` while clean; it is `aria-pressed` while `doctorList` is on, and a click flips `doctorList` | B501, B503, H502 |
| R526 | **Settings and legend.** The settings hold Design's four fields in the group `Doctor`; while `doctorMarks` is on, the legend names each severity the view marks | W507, B503, H502 |
| R527 | **Layout.** No doctor setting or message changes a card's width, a row's height or the layout | W508; W14 and C204 under 10% |
| R603 | **Copied facts.** The page holds each fact it copies from Python once, in one block of `wire.ts` whose every line names the constant it copies: the check names (`doctor.CHECKS`), the infrastructure topics (`query.INFRA_TOPICS`), a tap's quiet time (`budget.QUIET_SECONDS`), the most topics one `watch` names (`messages.WATCH_MAX`) and the number of domains a scan reads (`address.MAX_DOMAIN` + 1). Each page text that states one reads the copy. One fast test reads both sides and fails when a copy differs (ADR-080) | F603 |
| R604 | **Unknown checks.** The page takes its check list from the `doctor` message's `checks`, plus its own `silent` and `slow`, with `dead-end` on only when `check` names it. A finding of an unknown check is listed and counted like any other; its subject is marked by the one rule `subjectKind` (Design, Doctor on the page), which the infrastructure rule, the marks and the list's click all read. A check name in `check`, `skip` or `ignore` stays in the URL, known or not (ADR-080) | W502, W602, W603, W604 |
| R605 | **Kept keys.** On a setting change, `writePage` rewrites only the settings table's keys and keeps every other key as it is, in its order, repeats included. A kept `expand` gets `view` written beside it, so the URL reads back as the shown view (ADR-080) | W605, W507 |
| R807 | **History in the hub.** Each hub adds each snapshot it numbers to one `History`, with its wire text and the flush time; `serve --history N` sets the count for every hub | F807, C802 (one flush under 50 ms) |
| R808 | **History on the socket.** A new socket gets the `history` message after its first snapshot and doctor frames; every socket gets one `changes` message after each later snapshot and its doctor frame | F808, S801 (`removed` node within 5 s) |
| R809 | **Past snapshot.** `GET /api/snapshot` with `seq=N` answers the wire text of kept entry `N`, else 404; `GET /api/doctor` with `seq=N` answers that snapshot's doctor message | F809, S801 |
| R810 | **Stale.** Once per second each hub marks stale each participant on its own host whose PID it saw alive and no longer sees, and sends the `stale` message when that set changes | F810, S802 (`stale` within 3 s, `removed` in 15 to 25 s), H802 |
| R811 | **Record.** `serve --on ADDR --record FILE` writes one `recording` line, then one `frame` line per snapshot of the start hub; if `FILE` exists, it returns 2 and writes nothing | F811 |
| R812 | **Replay.** `serve --from FILE` opens no observer and fills its start hub's history from the file's frames, each at its own time | F812, W822 |
| R813 | **History store.** The session holds the `history` message's entries, appends each `changes` message, and drops the oldest entries beyond the message's `limit` | W813 |
| R814 | **Timeline strip.** While `timeline` is on, the page draws one mark per entry holding a change it shows and one per stale note, each at its time | W814, F823, W823, B801, H801 |
| R815 | **Scrub.** The arrow keys step one entry back or forward, to the live view after the newest; a past entry draws its snapshot with that snapshot's findings. A mark click follows R1049 (ADR-133; W1049, B1049) | W815, B801, H801 |
| R816 | **Frozen live parts.** While a past view shows, the page shows no rate and no live message, shows `not live:` with the entry's time, and names no topic to the server | W816, B802 |
| R817 | **Back to live.** Esc or a click on `live` returns to the live view; in a past view a new change adds its mark and does not move the view | W817, B802 |
| R818 | **URL.** A past view writes `at=TIME` to the URL; a page loaded with `at` opens the newest entry not after that time, or the live view with `at` dropped when there is none | W818, B803 |
| R819 | **Selection.** In a past view the page keeps a selection the past snapshot holds, and says `not in the graph at TIME` for one it does not | W819 |
| R820 | **Stale look.** While `staleMarks` is on, a node whose every participant is stale carries `data-stale` and the words `process ended, still announced` | W820, B804, H802 |
| R821 | **Settings.** The settings hold Design's five fields in the group `Timeline`; no timeline setting or message changes a card's size or the layout | W821, H801; W14 and C204 under 10% |
| R822 | **Lost history.** If a past snapshot answers 404 or the socket closes, the page returns to the live view and says so once | W822, B803 |
| R1006 | **Four distributions.** The package carries `src/roslurk/ros_msgs.json.gz`, written by `pixi run msgdb` from the pinned RoboStack packages of Humble, Jazzy, Kilted and Lyrical, the same bytes each run, in Design's layout. `find_definitions` takes a built-in text by the hashes the topic's writers announce (`builtin_choice`, Design), takes every nested type from the same distribution, and names the chosen distributions in `source`. The server passes the tap's hashes and resends the definitions when they change (ADR-113) | F1003, F1004, F1005, F320, F321, S308, S1010, S1011 |
| R1269 | **Unitree types.** `ros_msgs.json.gz` holds every `.msg` type of `unitree_api`, `unitree_go` and `unitree_hg` at the pinned commit (Design), each with a RIHS01 hash in Jazzy, Kilted and Lyrical and none in Humble; `pixi run msgdb` stops when the fetched commit is not the pinned one. The page's RIHS01 code gives each Unitree text its stored Jazzy hash | F1256, W1254 |
| R1270 | **Unitree source.** When no folder holds a Unitree type, `find_definitions` takes it from the built-in set, with `source` `roslurk's built-in set (unitree_ros2 668d1ec)`; with an announced hash, the built-in candidate is the text with that hash. A hash no Unitree text has gets no built-in candidate beside a folder's; with no folder, the built-in text is the last resort, as for every type (R983), and the page refuses it by its hash. A `--msgs` folder that holds the type still comes first (ADR-166) | F1257, H1241 |
| R1044 | **Move to activity.** A fresh page whose view stays empty moves in place to the busiest system of the scan it has not shown, by Design's rules; it stays after a click or a key press, or once its view is not empty | W1044, B1044 |

Retired ids (never reuse): H4, R23, R24, R25, R26, R27, R28, R29, R32, R36, R39, W2, W3, W4, W5, W6, W7, W8, W9, W10, W11, W12, W15, W18, W19, W20, W22, W23, W214.

Other tests: C3 (300 cards, `?expand=all`, 2000 ms), C4 (`?view=condensed&frameBy=namespace`, 300 ms), C202 (full
card view, 2000 ms, ADR-046's condition), C207 (C3 and C4 with the table open), C209 (`layoutTiles` in Node, against
2000 ms) and C211 (`?layout=tiles`, against 2000 ms) check the layout time of CONSTRAINTS.md; tiles with
`frameBy=namespace` take 1877 to 2005 ms, at the bound. C301 (CPU of `serve` with a page watching 50 topics at 100 Hz;
ADR-055; no threshold). H1 (SPEC-cli; checks R45). H402, H403 (optional owner checks of SPEC-scan R401, R403, R404).

Open owner checks: H2, H3, H201, H202, H301, H302, H303 (optional), H304, H401, H402, H403, H502, H801, H802, H1200, H1241.

## Testing strategy

| Level | Ids | Runs with |
|---|---|---|
| Fast Python | F15 to F21, F308 to F314, F317 to F322, F410 to F417, F518, F603, F807 to F809, F823, F1030 to F1035, F1121, F1145, F1200, F1201, F1256, F1257 | `pixi run test` |
| Web unit | W1, W13, W14, W16, W17, W21; W201 to W229, C203, C204, C209, C210; W301 to W314; W401 to W407; W501 to W508; W601 to W615; W813 to W823; W1020 to W1023; W1122, W1123, W1130; W1146 to W1149; W1200 to W1206; W1230, W1231; W1254 | `pixi run web-test` |
| Browser | B1 to B9, C3, C4; B201 to B214, C201, C202, C205 to C208, C211; B301 to B308, C304, C305; B401 to B411; B501 to B504; B801 to B804; B951, B952; B1020, B1021; B1123, B1124; B1148; B1200, B1201; B1230, B1235 | `pixi run e2e` |
| Slow, bench domain 71 | S7; S304, S305, S308, S309, C301, C303; S403 (port 8795), C401, C402; S502; S802, C802; S1121 (Zenoh bench); S1142; S1202 (domain 73) | `pixi run -e bench test-slow` |
| Owner, open | H2, H3, H201, H202; H301, H302, H303 (optional); H401, H402, H403 (optional); H502; H1102, H1113, H1114, H1121, H1140, H1200, H1241 | by hand; the builder never marks one passed |

Ids in other specs: S2, S3, S4, R303, F301 to F307, S301 to S303, C302 (SPEC-observer); F9, F11, F22, R408, R409,
F409 (SPEC-snapshot); H1, R424, R601, R602, F601, F602 (SPEC-cli); F404 (SPEC-scan); R501 to R517, F501 to F517,
S501, C501, H501 (SPEC-doctor).

- **Fixtures.** Web tests read `snapshot_small.json` and `snapshot_300.json` through `testFixtures.ts`; one Python
  generator writes them (ADR-025). Other snapshots are literals (`cardSnapshot()`) or edited copies (`withLateNode`,
  `withOneMoreNode`, `firstNodes`); no second generator. `ManualObserver` gives the server tests raw graphs and tap
  reports on demand.
- **W14** is a normal `test()` that prints its percentage. It adds `/perception/unit0/node_new` to the card view of
  `snapshot_300.json` with `frameBy=namespace`.
- **Fake servers:** one per row of `SERVERS`, ports 8788 to 8799, all on `web/dist`. The inspect server's `/lowstate`
  runs at 500 Hz with no definition, so `--rate-msgs 100` keeps it `over_budget`.
- **Processes.** After a slow run, `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0.
- **Screenshots.** B8, B207, B212, B214, B307, B406 and B501 save PNG files into `web/test-results/shots/`, or with
  `SHOTS=1 pixi run e2e` into `docs/shots/`, the copies git tracks.
- **Next free ids:** W24, B10; R230, W230, B215, C212, H203; R342, F325, S311, W318, B311, C306, H305; R438, F426,
  S405, W409, B414, C403, H405; R528, F519, S503, W509, B505, C502, H503; W616.

Guards:

- The 300-node fixture may read pessimistic (70% of subscribers in the publisher's namespace); H3 times a real system.
  S7 asserts on named nodes, since other traffic may share domain 71.
- A best-effort tap reads low on a lossy network: the slot's `title` and the legend say so (R326); H303 records it.
  The caps are `serve` options; C301 records `serve`'s CPU at the cap, H302 on the owner's system.
- W307 checks the page's RIHS01 code against the 203 hashes of the bench install; S305 keeps that table current.
- The tap reads an XTypes writer with the writer's own type (R338, S310, ADR-069); a failed fetch reads `no match`
  (R311, R326, B304).

## Boundaries

**Always**

- Keep the pure modules pure (Code style), and pass ELK into `flowColumns.ts`, `cardLayout.ts` and `tileLayout.ts`.
- Give every drawn element `data-view-id` and `data-kind`.
- Print the W14 percentage on every run.
- Let the server open a tap only through `admit` (R311). Demos use port 8767.

**Ask first**

- A threshold (10%, 180 px, 300 ms, 2000 ms), R31, or W14's added namespace.
- The layout rule (ADR-042) or `ELK_OPTIONS`.
- The R41 text or B7.
- A new dependency in `web/package.json` or `pixi.toml`.
- A cap of `admit` (5000 msg/s, 4 MB/s, 200 readers, 50 new taps per round, 64 KiB, 5 s) or the list of large types.
- The wire schema (ADR-007).

**Never**

- Send a page message other than `inspect`, `watch`, `define` and `call` (ADR-056, ADR-155), or a `call` the user
  did not press for: no call on load, on a timer or on a retry.
- Take a type, a file or a folder from a page message, or tap a name the snapshot does not hold as a topic.
- Use ELK's interactive strategies, or `INCLUDE_CHILDREN` on a view of more than 150 lines (ADR-045).
- Pick a passing namespace for W14, or mark an owner check passed.
- Stop a process the tests did not start.

## Code style

- In `src/`, only `server.py` imports `aiohttp`. The CLI calls `server.run(observer, host, port, web_dir, ...)`.
- Pure, tested in Node, importing no React, React Flow or elkjs: `names.ts`, `order.ts`, `viewport.ts`,
  `selection.ts`, `legend.ts`, `topicRows.ts`, `settings.ts`, `cards.ts`, `timeline.ts` and the rules of `lights.ts`.
- `facts.ts`, `watch.ts`, `messageView.ts`, `rates.ts`, `wire.ts`, `requests.ts` and `samples.ts` also import no
  `@foxglove` package: only `decode.ts` does, and `typeTree.ts` for types. The layout files import elkjs types only.
- `layoutScheduler.ts`, `definitionStore.ts` and `session.ts` import no React and no elkjs. The scheduler takes the
  function that runs ELK; the definition store decodes through `decode.ts`; the session takes the WebSocket class and
  the test hook's writer, so it touches no DOM.
- Ids come from the constructors of `ids.ts` and are read by `parseId` only.
- `wire.ts` keeps wire fields in snake_case, and the facts copied from Python in one block, each line ending in
  `// copies <module>.<constant>`.
- CSS classes start with `roslurk-`; colours come from the theme tokens only.
- Comments and docstrings state present facts; they cite no spec, step or date.

## Out of scope

- History: a base snapshot plus changes, a history in the page only or one that outlives its hub (ADR-088); live
  rates or messages over a past graph, a past graph beside the live one (ADR-090); a recording by default or with
  messages (ADR-087); a stale mark for a remote or frozen process (ADR-091); a doctor finding as a timeline mark.
  `serve` keeps no sample and no rate history.
- A Zenoh choice in the address form; the router's name in `sourceLabel`.
- Two systems on one domain at once in one `serve`: one Cyclone config per domain per process (ADR-059).
- Parameter values read by roslurk itself (a user reads them by a call of `get_parameters`, R1148); the calls of
  other nodes; an action's feedback and result (its goals come from its status topic, R1200); rates on lines, a message history, field plots, topic recording.
- Duplicate nodes told apart in the drawing, which merges them (ADR-009).
- TF: the tree in a recording or replay; which frames a node reads (not on the wire); the frames drawn in 3D; TF
  checks in `roslurk doctor`.
- Parked: process CPU and memory, a per-host agent, bag replay, saved layouts, dragged
  boxes, delta messages (ADR-008), and styles B and C of `linked` (`pills`, `pairs`, ADR-051), which the panel lists
  disabled and which draw as `rows`.

## Open questions

- Q6. Above how many writer-reader pairs does a topic become a bus? `BUS_PAIRS` in `cards.ts` is 12, a guess.
- Q9. Should search also show its first match, or a count? Should a selected card look different from a lit card at
  the far end (both a 2 px `--accent` border)?
- Q10. Should the mini-map hide when the graph fits the window? Does C206's budget, 100 ms from a header click to the
  next frame at 1000 topics (40 to 45 ms measured), enter CONSTRAINTS.md?
- Q11. May `tiles` become the default once a packer keeps the old places (R31)? Pack tiles in data-flow order? Keep
  room for a name on a line between tiles? Aim the packer at the live window's ratio?
- Q12. Should table rows in view count as visible topics? Rates on lines? A message that folds per field? A look in
  `/opt/ros/<distro>/share` when no ROS is sourced? The byte cap from H302's run, in place of the 4 MB/s guess?
- Q13. Accept ADR-063 (port 8767)? Keep the address form's start picks? Scan again on a timer while the list is open?

### Builder's rules

Each binds until the owner changes it. Design states the rest.

- Q2: The counts follow `infra` (`visibleCounts`), so they match what the canvas draws.
- Q3: The page clears the selection when the selected element is not in a newer view.
- Q7: A process card under `colourBy=namespace` counts as the root namespace `/`.
- Q7: A box takes a colour only when `colourBy` names its own kind. `ColourRegistry` keeps one table per `colourBy`.
- Q7: In the condensed view a toggled one-card process stays a frame around its card, so its toggle can fold it again.
- Q7: A box foot counts distinct loose links per side, before R205 trims.
- Q7: A pair line that carries actions only is dashed (`isDashed`); one with a topic is solid.
- Q7: The legend has a `box` entry when the view has a box; an infrastructure action shown with `infra` on is a bus.
- Q7: `BE` and `TL` come from the endpoints the link counts, not from a hidden node's.
- Q7: An `in` row with no other writer, on a card that writes and reads the topic, stays `linked` with `port` null.
- Q8: `layoutCards(view, elk, density)` gives `{ rects, routes }`: rects relative to their frame, routes in page
  coordinates (`elk.json.edgeCoords: ROOT`) from writer to reader, with the rectangle kept for the name or null.
- Q8: A line ends at its row's middle height on the card's right edge (`out`) or left edge (`in`): 8 px above the
  first row and under the last, 5 px between the `in` and `out` blocks (`rowCentres`).
- Q8: A pair line's name shows every link while 4 or fewer, else the first 3 and `+<n> more links`; its SVG title lists
  all.
- Q8: A `fit` name sits on the route's longest level segment when that is at least the name's width plus 12 px; else
  the line has no name.
- Q9: The settings panel is closed at load; its open state stays out of the URL. The search text stays out too, and is
  ignored while `search` is off.
- Q9: A settings change writes `settingsQuery` for the keys of `CHOICES` and keeps every other key in place; a kept
  `expand` gets `view` beside it (R605). The page writes nothing at load.
- Q9: The page lights the union of selection, hover and search; with `focus=fade` the rest fades, unless nothing is
  lit.
- Q9: A selected card's rows do not fade; a faded row on a faded card keeps the card's opacity (`.faded .faded`).
- Q9: A selected row or line names its topic's types joined by `, `; a row whose name is no topic takes the action's.
- Q9: The canvas sets an edge click handler so lines take clicks; a line's `<g>` carries `data-view-id`, `data-kind`
  and the classes.
- Q10: The table lists every visible link with a writer or reader card. `infra`, `actions` and hidden nodes act as on
  the cards; the fold, `loose`, `quiet`, `clip`, `relNames`, `showType` and `showQos` do not.
- Q10: `name`, `type` and `state` sort up; `writers` and `readers` most first; ties by name. QoS and rate do not sort.
- Q10: Every row stays in the DOM: CSS grid rows with `content-visibility: auto` and ARIA table roles.
- Q10: A row click selects `link:<kind>:<name>`, which lights its rows, the link and its `ends`, so a folded or trimmed
  topic still lights its card or box. A topic and an action with one name light together.
- Q10: A selection change scrolls the first lit table row into view (`block: nearest`); a hover or a search never does.
- Q11: R31, W14 and C204 bind `layout=flow`; C210 records the share on `tiles`, with no threshold.
- Q11: Tiles keep view order: each takes the place of its first element in cards, then boxes, then quiet lists.
- Q11: `lineName` acts inside a tile as in R211's one pass, with no cap; the packer's width is ELK's own.
- Q11: A row with lines to several tiles gets one port on its frame's edge; the fan-out happens between tiles.
- Q12: `admit` is greedy: a topic that does not fit is left out, and the next may still fit. A dropped topic stays out
  while any page asks for it.
- Q12: The selected topic, one per page, is outside the caps. Asked topics take reader slots first; a lingering tap
  keeps its slot only while slots are left.
- Q12: A topic with two types gets one tap, on the first type in sort order. A `sample` header's `type_hash` is the
  first of the tap's hashes in sort order.
- Q12: Only a socket that sent a valid `inspect` or `watch` gets `rates` (ADR-057).
- Q12: A page skips a sample while its last is still being sent. `definitions` for a type not yet in the snapshot go
  at the next round that finds it.
- Q12: `admit`'s clock is the tap report's `at`.
- Q12: `Definitions` carries the fields declared `byte`; for the bundle, four Jazzy fields (`DiagnosticStatus.level`,
  `ParameterValue.byte_array_value`, `Byte.data`, `ByteMultiArray.data`). W307 fails when list and bundle part.
- Q12: The side column holds, top down, the inspect panel, the doctor list, the settings panel and the legend.
- Q12: Lines, boxes and table rows do not count for the window list; a table cell shows a rate only for a counted
  topic.
- Q12: A topic row keeps an 8-character rate slot while `showRate` is on, so a rate never changes a card's width.
  `showRate` and `tableRate` are on by default.
- Q12: A row names a topic when the view's topic entry of that name ends on the row's card, else the action.
- Q13: The address form starts with the physical interfaces and `lo` checked; a scan row keeps its own interfaces.
- Q13: `GET /api/snapshot?on=` with no address answers 404. `GET /api/env` answers 503 `env is off for this serve`
  without `env`, 400 without `on`.
- Q13: A 502 from the child scanner holds one line that names the failure, then at most 20 lines of its stderr.
- Q13: `--scan-file` replaces the child scanner with the `dds` source too.
- Q13: A refused socket opens, takes the `refused` frame, then closes with the reason's code and word.
- Q13: A hub whose observer fails in `start` never joins the registry; the socket gets `refused`, `bad_address`,
  `cannot open KEY: ERROR` (`test_an_observer_that_fails_to_start_holds_no_domain`, no spec id).
- Q13: A named fake hub takes its address key's domain, so two fake addresses on one domain are `busy` (B404).
- Q13: A hub's caps are the `serve` caps minus the other hubs' last use, cut to whole msg/s and bytes/s.
- Q13: A refusal other than `busy` sets the state `refused`: the header reads `refused by the server`, the page stops
  and draws no graph.
- Q13: An address switch keeps the left panel, its scan and form, the widths and the settings; the graph page starts
  afresh.
- Q13: A typed address goes as typed; the page never parses an address. The picker filters by substring, case as
  typed.
- Q14: The server sends every check's findings, infrastructure included; the page filters by the rule of `names.ts`,
  which equals `query.py`'s (ADR-022).
- Q14: A socket gets the hub's newest doctor text after each snapshot frame; `next_snapshot` in `tests/test_server.py`
  requires the doctor frame right after the snapshot.
- Q14: Repeated `check`, `skip` and `ignore` parameters all count, split on commas, empty items dropped; `withIgnore`
  merges them into one list through `URLSearchParams`.
- Q14: Before the first doctor message the page shows no list, count, mark, legend entry or `silent` finding.
- Q14: Only drawn card rows and titles get marks; a folded box and the table rows get none.
- Q14: A `silent` finding's `readers` and `participants` are empty; `silent` sorts after `dead-end`.
- Q15: The history's clock is the server's wall clock at the flush; the page sorts by `seq`. `at` holds the entry's
  time, not its `seq`.
- Q15: A past view's findings are computed on request from the kept text, not kept.
- Q15: A past view closes the taps, drops `rates` and `sample`, keeps the newest doctor message for the return, and
  draws no stale mark.
- Q15: A hub checks PIDs once a second, in its own loop, page or not.
- Q15: "This host" is a participant `host` equal to `socket.gethostname()`. A reused PID reads alive; a zombie (state
  `Z`) reads ended.
- Q15: Only the start hub of `--on ADDR` records. `--record` on an existing file, `--record` with `--from`, and
  `--from` with `--on` or `--source` are refused with one line and exit 2.
- Q15: The page copies `changes.folded` for a mark's words (ADR-094); F823 and W823 fail until both match.
- Q15: A link change with no node gets a mark, until H702 says otherwise.
- Q15: The pack and diff run in the hub's flush on the event loop, while C802 stays under 50 ms.
- Q15: A `changes` before the socket's `history` waits for it, then counts if its `seq` is newer; a `changes` whose
  `seq` is not newer than the newest entry drops.
- Q15: A stale note stays while its participant is stale or the history holds an older entry.
- Q15: A hub checks the `processes` its observer carries, else this host's name and `/proc`; `FakeObserver` carries
  `fake-host` and the scenario's `ended`.
- Q15: A click on a stale mark shows the newest entry at or before the note; a step back from live, the entry before
  the newest.
- Q15: `pastNext` lights the cards of the nodes the next entry names.
- Q15: An address switch drops `at`; the page keeps `at` until the `history` message names an entry, or none.
- Q15: A replay sends its `recording` line after `history`; the status bar reads `replay: <address> recorded from
  <time>`; the first view is the last frame, with no `live` button; a replay keeps every frame.
- Q15: A socket state other than `live` ends a past view with the lost-history line.
