# Spec: roslurk web — V1

The `web` module serves snapshots to browsers and draws them as a live graph. `server.py` answers HTTP, pushes each
new snapshot over a WebSocket and serves the built page. `web/` turns a snapshot into boxes, dots and edges, lays
them out with ELK and with data-flow columns, and draws them with React Flow. Built and passing: the server, the wire
types, the view model, the layout and the live drawing (`skeleton` steps 3 to 5), interaction and look
(`clickable-graph` steps 1 and 2), the card view of `readable-graph` steps 1 and 2 (R201 to R213), which replaced
the dots and the edge labels on the page ([ADR-043](../docs/decisions/ADR-043-port-cards.md)), and step 3 (R214 to
R219): the settings panel, the legend, focus and hover, search and the start zoom, step 4 (R220 to R224): the
topic table under the graph and the mini-map, and step 5 (R225 to R229): a tile layout as the value `tiles` of a new
setting `layout` ([ADR-049](../docs/decisions/ADR-049-tile-layout.md)). Layout stability, test
W14, passes at 3.0% against a 10% limit since the flow-column rule (2.7% on the card view since `groundwork`)
([ADR-042](../docs/decisions/ADR-042-flow-columns.md), [Q1](#q1-layout-stability-w14)); C204, its card twin, at 2.7%.
Open: the owner checks (`clickable-graph` step 3, H201, H202) and the builder's rules of Q7 to Q11.
Specified and built for `inspect` on 2026-11-22, its owner checks open: a click opens a panel, a topic shows its live messages, and the
topics in the canvas window show rates inside a budget (R310 to R330, the builder's rules in Q12,
[ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md) to
[ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)).
Specified for `doctor` on 2026-11-23, not built: `serve` sends a doctor message after each snapshot, and the
page marks the rows a finding names, lists the findings and counts them (R518 to R527, the spec writer's rules in Q14,
[ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md) to
[ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)).
Specified for `timeline` on 2026-11-29 and built on 2026-11-30 (Tasks 154 to 170), its owner checks open: each hub
keeps a history of its snapshots, the page draws their changes on a timeline and scrubs back to a past graph, and
`serve` marks a node whose local process has ended (R807 to R822, the spec writer's and the builder's rules in Q15,
[ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md) to
[ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)).
Specified for `early-rows` on 2026-11-30: `GET /api/scan` streams the scan's partial results, `serve` remembers the
last finished scan, and the systems list fills as the scan finds things (R1030 to R1036,
[ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md)).
Specified for `release` on 2026-12-01: an action's panel and a node's services show their definitions (R1040 to R1043,
[ADR-129](../docs/decisions/ADR-129-definitions-of-services-and-actions.md)).
Specified for `release` on 2026-12-01: the topic table opens by default with its own filter and a dragged height, a
theme button, and a mark click that shows the mark's own snapshot (R1045 to R1049, ADR-131 to ADR-133).
Specified for `release` on 2026-12-01: the owner's look from the look lab, a `font` setting and two shipped fonts
(R1051 to R1056, ADR-134 and ADR-135).
Specified for `release` on 2026-12-01: the topic table after Wireshark: a second header click swaps the direction,
keyboard rows, a ground for `silent` and the doctor's severity, field filters kept in the URL, and a filter from a
cell (R1057 to R1063, ADR-136 and ADR-137).
Specified for `release` on 2026-12-01: two demo rows under the systems list open bundled mock robots, turtlesim and an
AMR, the status bar marks them `not a live system`, and the built-in set holds turtlesim's types (R1077 to R1079,
ADR-138, ADR-139).
Specified for `release` on 2026-12-01: the inspect panel's two steps of type, the lines between its blocks and a
message's two tones (R1091, ADR-134).
Specified for `release` on 2026-12-01: the theme list in the bar, in place of the button that steps (R1093, ADR-132).
Specified for `release` on 2026-12-01: a new layout holds the card a person reads at its place on the screen (R1094,
ADR-142).
Specified for `release` on 2026-12-01: a double click on a table row moves the canvas to the topic's cards (R1095).
[../tasks/plan.md](../tasks/plan.md) lists the steps of each slice.

## Objective

**Problem.** The owner's words: "best ros graph viewer, god eye view", "see all nodes, topics, types, rates
dynamically", "clean data model, modules, principal engineering level". Today a developer who wants to see a running
ROS 2 system opens rqt_graph. It shows one flat picture, needs a sourced ROS install, and does not group or collapse.
The owner looked at the spike screenshots and said the graph was too hard to read for a first usable version.
So V1 must already be readable, not only connected ([ADR-018](../docs/decisions/ADR-018-readability-in-first-browser-slices.md)).

**What V1 does.** One command starts a backend that watches one DDS domain. A browser page shows that domain as a
live graph. The graph groups nodes by namespace, opens collapsed when it is large, and updates without a reload when a
node starts or stops. Until `inspect` the page only reads: it sends nothing to the backend
([ADR-001](../docs/decisions/ADR-001-observe-only.md)). `inspect` adds the inspect panel, live messages and rates. For
them the page names topics to the server ([ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)), and
`serve` subscribes to those topics, best effort and with no node
([ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)).

**Done when** (result lines of the `skeleton` and `clickable-graph` slices that this module carries; S and F ids
outside this file are in [SPEC-observer.md](SPEC-observer.md), [SPEC-snapshot.md](SPEC-snapshot.md) and
[SPEC-cli.md](SPEC-cli.md)). Each line ends with the step that closes it:

1. A browser shows the nodes and topics of a real DDS domain, grouped by namespace. Tests: S2, S7, B1, H1.
   `clickable-graph` step 3.
2. A node that starts later appears without a page reload, and a node that stops disappears. Tests: S3, S4, S7, B2.
   `clickable-graph` step 2.
3. A 300-node graph opens collapsed, lays out inside the time thresholds, and keeps at least 90% of its nodes in
   place when one node is added. Tests: W14, B3, C3, C4. `clickable-graph` step 1.
4. The backend and the web code are tested against the same fixture files. Tests: W1 (with F9, F11, F22 elsewhere).
   `clickable-graph` step 2.
5. Selecting one element fades everything that is not linked to it. Tests: W19, B5. `clickable-graph` step 1.
6. A click on a node or a topic opens a panel. A topic shows its live messages. The topics in the canvas window show
   rates inside the budget. Tests: B301 to B306, S304, H301, H302. `inspect` step `owner-checks`.

**Where each of the owner's browser wishes lands** (the full wish list map is in [../tasks/plan.md](../tasks/plan.md#wish-list-map)):

| Wish | V1 | Later |
|---|---|---|
| "best ros graph viewer, god eye view" | `skeleton`: live graph grouped by namespace, with bundles. `clickable-graph`: collapsed start over 30 nodes, focus fade (R24 to R42) | none |
| "see all nodes, topics, types, rates dynamically" | `skeleton`: nodes and topics update live (R34). `clickable-graph`: types show for a selected topic or action (R41) | Rates: `inspect` ([ADR-034](../docs/decisions/ADR-034-rates.md)) |
| "observability/awareness across all modality of dds, zenoh, cyclone, fast dds" | `skeleton`: Fast DDS and Cyclone nodes on one DDS domain, on one page | Zenoh graphs: built in `zenoh` (R1121 to R1124, R1130), measured on rmw_zenoh_cpp 0.2.13 on Jazzy only ([ADR-143](../docs/decisions/ADR-143-zenoh-leaves-the-parked-list.md)) |
| "we can see/know which domain and modality has things going on and choose that" | `find-and-look`: `roslurk scan` in the CLI ([SPEC-scan.md](SPEC-scan.md)). The page shows one address, picked with `serve --on` | The systems list: `networks` (R417 to R420) |
| "click inspect nodes, it will show files, process, any other information" | `clickable-graph`: a click selects and fades; the status bar names the element (R38, R41). `skeleton`: the snapshot already holds process name, PID and host per participant | Inspect panel: `inspect`. PID, executable and files for local nodes: `release` |
| "click on edges and panel appear with live data" | `clickable-graph`: a click on an edge selects it; the status bar shows its types (R41) | Live messages in a panel: `inspect` |
| "find what libraries, technologies out there best for visualization" | `spikes`: ELK.js and React Flow, picked after spike 2 ([ADR-015](../docs/decisions/ADR-015-elk-and-react-flow.md)) | none |

## Tech Stack

| Part | Choice | Version |
|---|---|---|
| Server language | Python | 3.12 (3.12.16 ran on 2026-11-21) |
| HTTP, WebSocket, static files, test client | `aiohttp` ([ADR-014](../docs/decisions/ADR-014-aiohttp.md)) | `>=3.9` in `pixi.toml` and `pyproject.toml`; 3.14.5 installed |
| Node runtime | `nodejs` from conda-forge through pixi | `22.*`; 22.23.5 installed |
| Language | TypeScript | `^5.6`; 5.9.3 installed |
| Bundler | Vite | `^8.3.8`; 8.3.8 installed |
| Unit tests | Vitest | `^5.1.1`; 5.1.1 installed |
| UI | React, React DOM, `@types/react`, `@types/react-dom` | `^19.3.1` (types `^19.3.0`); 19.3.1 installed |
| Drawing | `@xyflow/react` (React Flow) | `^12.12.1`; 12.12.1 installed |
| Layout | `elkjs` | `0.12.1`, pinned exact |
| Browser tests | `@playwright/test` with the installed Chrome ([ADR-024](../docs/decisions/ADR-024-playwright-installed-chrome.md)) | `^1.65.1`; Google Chrome 158.0.8127.36 at `/usr/bin/google-chrome` |
| Node types | `@types/node` (fixture reads with `node:fs`) | `^22.0.0` |
| Message decoding (`inspect`) | `@foxglove/rosmsg`, `@foxglove/rosmsg2-serialization`, `@foxglove/rosmsg-msgs-common`, all MIT ([ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md), [ADR-054](../docs/decisions/ADR-054-definitions-install-bundle-paths.md)) | `5.0.5`, `3.1.2`, `3.3.0`, pinned exact, the versions the spike ran; not installed yet |

Scripts in `web/package.json`: `"test": "vitest run"`, `"build": "tsc --noEmit && vite build"`, `"dev": "vite"`.
The package author is `mn297 <mn297@users.noreply.github.com>`.

Facts the stack rests on (spike 2 details are in [../docs/research/spikes.md](../docs/research/spikes.md)):

| Fact | Tag |
|---|---|
| ELK per-group layout with model order: 265 ms for 300 nodes, 3.3% of nodes moved more than 180 px on a one-node add | measured, spike 2, synthetic graph, elkjs 0.12.1 in a Web Worker, headless Chrome 158 |
| ELK one-pass layout: 2637 ms, 100% of nodes moved; with model order it crashed inside elkjs | measured, spike 2 |
| React Flow 12.12.1 held 60 frames per second with 690 elements and 1775 edges | measured, spike 2, headless Chrome |
| `import workerUrl from 'elkjs/lib/elk-worker.min.js?url'` with `new ELK({ workerUrl })` works under Vite 8 | measured, spike 2; the built page uses it |
| `elkjs/lib/elk.bundled.js` runs in Node without a Worker | assumed in the plan; measured at `skeleton` step 5: W13 and W14 run under Vitest |
| `esbuild: { jsx: 'automatic' }` built JSX under Vite 8.3.8 | measured, spike 2. Not used: in the `skeleton` step 4 build Vite 8.3.8 warned "esbuild options will be ignored" and `tsc` rejected the key (TS2769). The build uses the `oxc` option (Project Structure) |

## Commands

Run from the repository root. Every command goes through pixi.

```bash
pixi install && pixi run web-install        # Python env, Node 22, web/node_modules
pixi run pytest tests/test_server.py -q     # server tests F15 to F21 (also part of `pixi run test`)
pixi run test                               # every fast Python test
pixi run web-test                           # web unit tests; prints W14, C203 and C204
(cd web && pixi run npx tsc --noEmit)       # type check; prints nothing when clean
pixi run web-build                          # writes web/dist/index.html (runs tsc first)
pixi run e2e                                # builds, starts the fake servers, runs the B tests, prints C3, C4, C201, C202
pixi run -e bench test-slow -k end_to_end   # S7 on bench domain 71
```

Demo on port 8767, because the owner's `foxglove_bridge` holds 8765:

```bash
pixi run web-build
pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767   # open http://127.0.0.1:8767
pixi run roslurk serve --on 71 --port 8767                                           # a real domain (bench on 71)
```

Real output of the `skeleton` step 3 demo, run twice in a row on 2026-11-19:

```text
$ pixi run roslurk serve --source fake:tests/fixtures/scenario_small.json --port 8767 &
roslurk: fake source, http://127.0.0.1:8767
$ sleep 1; curl -s .../api/snapshot | ...   ->  1 5
$ sleep 3.5; curl -s .../api/snapshot | ... ->  2 6
$ curl -s http://127.0.0.1:8767/            ->  Web UI not built. Run: pixi run web-build
Ctrl-C: exit 0
```

The first run after `pixi install` missed the 1 s curl, because pixi checked the environment once. Later runs start in
about 0.45 s.

`npm run dev` (from `web/`, as `pixi run npm run dev`) serves the page with hot reload and proxies `/ws` and `/api` to
`http://127.0.0.1:8767`, the default port of `serve` (R425 of [SPEC-cli.md](SPEC-cli.md)). Until `groundwork` it
proxied to 8765, where the owner's `foxglove_bridge` listens. If Playwright cannot find Chrome, run `npx playwright install chromium` in `web/` and remove `channel`
from `playwright.config.ts`.

## Project Structure

Built files:

| File | Holds | R |
|---|---|---|
| `src/roslurk/server.py` | `make_app(observer, web_dir) -> aiohttp.web.Application`, `run(observer, host, port, web_dir)`, the throttle hub, the file handler. From `groundwork`: `_Hub` holds the observer, its `SnapshotFeed` and the sockets (the keys of `pages`) and sends each snapshot; its `_TapDesk` holds the `_Page` records and runs admission, `rates`, `definitions` and samples; `_Hubs`, the registry, holds the `_Ledger` of the caps across hubs | R16 to R20 |
| `src/roslurk/cli.py` (owned by [SPEC-cli.md](SPEC-cli.md)) | The `serve` command: `--on ADDR`, `--source dds\|fake:PATH`, `--host`, `--port` | R21, R43 |
| `tests/test_server.py` | F15 to F21, plus `test_seq_holds_for_equal_content`; it runs every server at short intervals (`INTERVALS`: throttle 0.05 s, rates 0.05 s, samples 0.02 s) unless a test passes its own. `ManualObserver`, in `tests/helpers.py`, reports raw graphs on demand | R16 to R21 |
| `web/package.json`, `web/package-lock.json` | Dependencies and scripts (Tech Stack) | - |
| `web/tsconfig.json` | `strict`, `noUnusedLocals`, `noUnusedParameters`, `moduleResolution: "bundler"`, `jsx: "react-jsx"`, `noEmit`, `types: ["vite/client", "node"]`; includes `src`, `e2e`, `playwright.config.ts`, `vite.config.ts`. The `vite/client` types let `tsc` accept the `?url` import | - |
| `web/vite.config.ts` | JSX transform, dev proxy to port 8767, Vitest scope and logs (built-as notes below) | - |
| `web/playwright.config.ts` | `channel: 'chrome'`, viewport 1600 by 1000, one worker, 60 s timeout; one fake server from the repository root per row of `SERVERS` (`e2e/servers.ts`), each stopped with SIGINT | R34, R35 |
| `web/index.html`, `web/src/main.tsx` | Page shell; loads React Flow's CSS, then `styles.css` | R34 |
| `web/src/App.tsx` | Holds the latest snapshot, the `Settings` read from the URL and written back with `history.replaceState` after a change, one `OrderRegistry`, one `ColourRegistry`, the `toggled` set, the selected card, row, line, box or table row, the search text and whether the settings panel is open; builds the view with `foldedSet` and `buildCards` (from `groundwork`, `buildCards` alone, with the `toggled` set) again only when a field of `VIEW_FIELDS` changes, the search set and the legend entries; creates the light store and sets its input; draws `CardCanvas`, and `TopicTable` under it while `table` is on; wraps the page in one `ReactFlowProvider` and one `Lights` provider (from `groundwork` one `Stores` provider; the socket, the snapshot and the stores in `GraphSession` of `session.ts`); the page title and three empty states (Design, Status bar) | R34, R37, R40, R41, R207, R212, R214 to R224 |
| `web/src/wire.ts` | The snapshot types and `isSnapshot(value)`; from `groundwork` every message type and guard, and the facts copied from Python (R603) | R22, R603 |
| `web/src/topicShape.ts` | `topicShape(publishers, subscribers)`, alone in its file with its doc comment. Deleted in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) | R27 |
| `web/src/view.ts` | Deleted in `groundwork` step `prune` with `buildView`, `allGroupIds` and the view types ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)). It held: View types, `OrderRegistry` (in `order.ts` from `groundwork`), `buildView`, `allGroupIds`, `sourceLabel` and `visibleCounts` (in `names.ts` from `groundwork`, with `hasHiddenSegment`, `isInfraTopic` and `prefixes`) | R23 to R29, part of R41 |
| `web/src/settings.ts`, `cards.ts`, `cardLayout.ts` | The settings, their URL form, `CHOICES` and `GROUPS`, the settings panel's groups; the card view model with `topics`, `tableRows` (in `topicRows.ts` from `groundwork`), `linkId` (in `ids.ts` from `groundwork`), `VIEW_FIELDS`, `litSet` and `searchSet` (in `lights.ts` from `groundwork`), `matchTopics` (deleted in `groundwork` step `prune`) and `legendEntries` (in `legend.ts` from `groundwork`); from `groundwork` the view also holds `cardOfEndpoint` and `drawnAs`; the card layout (`layoutCards`, `cardLayoutKey`, `layoutBounds`; `rowCentres`, `nameLines` and `frameHeaderWidth` are in `cardGeometry.ts` from `groundwork`) | R201 to R211, R214 to R216, R218, R220 to R222, R224 |
| `web/src/uiState.ts` | Deleted in `groundwork` step `foundation`: `startZoom` is in `viewport.ts`, `lightState` and `lightClass` in `lights.ts`, `cardSelectionText` in `selection.ts`. It held: `startZoom`, `lightState` (it also lights the link ids of lit topics), `lightClass`, `cardSelectionText` (it also names a link id) for the card page; `expandedSet`, `focusSet`, `selectionText`, `spreadLabels` of the dot view, unused by the page, deleted in `groundwork` step `prune` | R215, R218, R219, R222; R37, R38, R41, R42 |
| `web/src/lights.ts` | From `groundwork`, the light rules `litSet`, `searchSet`, `lightState` and `lightClass`; `LightStore`, the store of lit and faded classes that each card, box, line, table row and mini-map rectangle reads through `useSyncExternalStore`, and its context `Lights` (from `groundwork` the page's `Stores` context of `useSession.ts`) | R215, R222, R223 |
| `web/src/TopicTable.tsx` | The topic table (`data-testid="topic-table"`): grid rows with ARIA table roles and `content-visibility: auto`, one per `tableRows` entry with `data-link`; the columns their settings switch on; a header click that sets `tableSort`; a click and a hover on a row; the scroll to the first lit row when the selection changes. From R1057 to R1063: a second header click that sets `tableDir`, the keys of the rows' grid, the grounds `data-silent` and `data-doctor`, the filter field's ground and note, and the cell menu | R221, R222, R1057 to R1063 |
| `web/src/SettingsPanel.tsx`, `Legend.tsx` | The settings panel (`data-testid="settings"`), every field by the groups of `GROUPS` (`settings.ts`) with the research labels, the groups `Topic table` and `Mini-map` last, a choice that draws nothing yet (`pills`, `pairs`) disabled; the legend panel (`data-testid="legend"`), one entry per mark the view draws. Both sit in one column right of the canvas (Q9) | R214, R217 |
| `web/src/tileLayout.ts`, `channelRouter.ts` | The tile layout: `layoutTiles` cuts the view into tiles, lays out each frame tile alone with ELK, packs the tiles with ELK `rectpacking` and joins ELK's routes inside tiles with the router's paths between them; `routeChannels`, the channel router, pure | R226 to R228 |
| `web/src/layout.ts` (`flowColumns.ts` from `groundwork`) | `layoutView` (ELK for containers of nodes with 150 edges of their own or fewer, flow columns for the others), on its own input type `FlowInput` from `groundwork`; `layoutKey` (deleted in `groundwork` step `prune`), `ELK_OPTIONS`, type `Box` | R30 to R32 |
| `web/src/StatusBar.tsx` | The row above the canvas, `data-testid="status-bar"`: source, state, counts, selection, the search field (`search`), the `settings` and `legend` switches (`open-settings`, `toggle-legend`), the `fit` button. The `show infrastructure` checkbox moved into the settings panel | R41, R216, R219 |
| `web/src/connection.ts` | `connect(url, onSnapshot, onState, WebSocketImpl = WebSocket)`, `RECONNECT_MS`, `ConnectionState`, `SocketLike` | R33 |
| `web/src/CardCanvas.tsx` | React Flow canvas of the card view: frame, frame header, card, box and quiet list node types; one line type with rounded corners, a 10 px wide invisible hit path, a closed arrowhead per colour and its name on a `--bg` plate; the toggles; the layout scheduler with its count of layouts (from `groundwork` in `layoutScheduler.ts`; the node types in `canvasNodes.tsx`, the line in `LineEdge.tsx`, `MiniNode` in `MiniNode.tsx`); the start zoom; clicks on cards, rows, lines and boxes; hover; each element reads its `roslurk-lit`, `faded` and `roslurk-selected` classes from the page's light store; React Flow's `MiniMap` with one rectangle per frame, card, box and quiet list (`MiniNode`); its counts in `window.__roslurk`, through `patchHook` of `testHook.ts`. `GraphCanvas.tsx`, the dot canvas, was removed in `readable-graph` step 2 | R34, R37, R212, R213, R215, R218, R223, R224 |
| `web/src/styles.css` | The theme tokens with the palette `--k0` to `--k9` and `--hl`, light and dark; status bar, side column, panel, legend, frame, card, row, mark, box, quiet list, line, arrowhead, topic table, mini-map, lit and faded styles, coloured by the tokens only | R42, R212, R214, R215, R221 to R223 |
| `web/src/testFixtures.ts` | Every helper that two web test files share: the fixture loaders (`loadSnapshot`, `loadScan`, `sampleBytes`), `clone`, `cardSnapshot`, the snapshot edits (`withLateNode`, `withOneMoreNode`, `firstNodes`), `START`, `sampleFrame`, `settingsWith`, `build(patch, snapshot, options)`, and W211's layout checks `absolute` and `checkLayout` | - |
| `web/src/wire.test.ts`, `topicShape.test.ts`, `view.test.ts`, `layout.test.ts`, `connection.test.ts` | W1 to W17 and W21, plus extras (Success Criteria). From `groundwork`, W13 to W15 are in `flowColumns.test.ts` and W21 in `names.test.ts`; `view.test.ts` goes in step `prune`, and only W1, W13, W14, W16, W17 and W21 stay (CONSTRAINTS.md, Exceptions) | R22 to R33, part of R41 |
| `web/e2e/live.spec.ts`, `interaction.spec.ts`, `cards.spec.ts` | B1, B2, C3, B9; B3 to B8, C4; B201 to B212, C201, C202, C205 to C208 | R34 to R42, R207, R212 to R224 |
| `web/src/facts.ts`, `InspectPanel.tsx` | `nodeFacts`, `topicFacts`, `panelFacts`; the inspect panel (`data-testid="inspect"`, `data-panel` the kind of facts), `PANEL_PX`. From `groundwork` the message block is in `MessageBlock.tsx`, the type tree in `TypeBlock.tsx`, `Block` in `PanelBlock.tsx`, and the pick and the decode in `definitionStore.ts` | R317 to R319 |
| `web/src/facts.test.ts`, `web/e2e/inspect.spec.ts` | W301, W302, W313; B301 | R317 to R319, R330 |
| `web/e2e/servers.ts` | `SERVERS`, the one table of the five fake servers (port, scenario, options, environment), and their URLs `SMALL`, `BIG`, `INSPECT`, `SYSTEMS` and `DOCTOR`; a spec file that imports another spec file runs its tests again | - |
| `web/e2e/helpers.ts` | The helpers the specs share: `hook`; `cardDrawn` (a card drawn) and `cardOrBoxDrawn` (a card or a box drawn); `view`, `card`, `row`, `select`; `shot`, the path of a screenshot: in `docs/shots/` with `SHOTS=1`, else in `web/test-results/shots/` | - |

Files to create or edit in `clickable-graph` steps 1 to 3:

| File | Action | What changes | R |
|---|---|---|---|
| `web/src/uiState.ts` | create | `defaultExpanded`, `expandedSet`, `focusSet`, `showEdgeLabel`, `selectionText`, `spreadLabels` | R36 to R39, R41, R42 |
| `web/src/uiState.test.ts` | create | W18, W19, W20, W22, W23 | R36, R38, R39, R41, R42 |
| `web/src/GraphCanvas.tsx` | edit | Group header with a toggle; fade; edge labels; bundle width; selection | R37, R38, R39 |
| `web/src/StatusBar.tsx` | create | Connection state, source, counts, selected name, infrastructure toggle, fit button | R40, R41 |
| `web/src/App.tsx` | edit | Hold the UI state; wire the status bar | R36, R40 |
| `web/src/styles.css` | edit | Theme tokens and element styles | R42 |
| `web/e2e/interaction.spec.ts` | create | B3 to B8, C4. A `select` helper clicks until the element shows as selected: the small scenario moves boxes every 3 s, and one B7 run on 2026-11-21 missed a moving box | R36 to R42 |
| `docs/shots/clickable-graph/` | create | Four PNG screenshots from B8, written with `SHOTS=1 pixi run e2e` | R42 |
| `tests/slow/test_end_to_end.py` | create | S7; starts with `pytestmark = pytest.mark.slow`, as every file in `tests/slow/` does | R43 |
| `web/src/topicShape.ts`, `web/src/topicShape.test.ts` | edit | Only the owner edits the rule, in H4; W9 follows it | R27 |

Files to create or edit in `readable-graph` steps 1 to 3:

| File | Action | What changes | R |
|---|---|---|---|
| `web/src/settings.ts`, `settings.test.ts` | create | `Settings`, `DEFAULTS`, `parseSettings`, `settingsQuery`; W201 | R201 |
| `web/src/cards.ts`, `cards.test.ts` | create | The card view types, `ColourRegistry`, `allFrameIds`, `foldedSet`, `buildCards`, `litSet`, `legendEntries`, `matchTopics`, and the helpers `clipText`, `rowId` (in `ids.ts` from `groundwork`), `isDashed`; W202 to W210, W212 to W214. Step 3 adds `searchSet`; W216 | R202 to R210, R214 to R216 |
| `web/src/view.ts` | edit | Export `hasHiddenSegment`, `isInfraTopic` and `prefixes`, so `cards.ts` uses R23's rule and R24's namespaces | R202, R206 |
| `web/src/testFixtures.ts` | edit | `cardSnapshot()`, the literal snapshot of the card tests (Testing Strategy) | - |
| `web/src/cardLayout.ts`, `cardLayout.test.ts` | create | `layoutCards`, `cardLayoutKey`, `rowCentres` (in `cardGeometry.ts` from `groundwork`); W211, C203, C204, and the Node time of the default 300-card view. Step 3 adds `layoutBounds` for the start zoom | R211, R218 |
| `web/src/layout.ts`, `layout.test.ts` | edit | A container of nodes with more than 150 edges of its own gets flow columns ([ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)); a W13 extra checks it. W14's one-node add moves to `testFixtures.ts` | R30 |
| `web/src/uiState.ts`, `uiState.test.ts` | edit | `startZoom`, `cardSelectionText`, `lightState`, `lightClass`; W215, W217, W218 | R215, R218, R219 |
| `web/src/CardCanvas.tsx` | create | React Flow node types for frame, frame header, card, box and quiet list; the line type; the toggles; `window.__roslurk`. Step 3 adds the start zoom, clicks on rows and lines, hover, and a light store that gives each element its lit and faded classes (Q9) | R212, R213, R215, R218 |
| `web/src/SettingsPanel.tsx`, `Legend.tsx` | create | The settings panel and the legend panel, in one column right of the canvas (Q9). `settings.ts` exports `CHOICES` for the panel | R214, R217 |
| `web/src/App.tsx`, `StatusBar.tsx`, `styles.css` | edit | Hold `Settings` and write the URL; the search field; the palette tokens `--k0` to `--k9` and `--hl` | R216 to R219 |
| `web/e2e/cards.spec.ts` | create | B201 to B207, C201, C202, C205 (C203 and C204 run under Vitest, Q8) | R212 to R218 |
| `web/e2e/live.spec.ts`, `interaction.spec.ts` | edit in step 2 | B1 to B9, C3 and C4 read the card page (Q8); B5 is skipped until B205. In step 3, B5 runs again on `?focus=fade` and B6 opens the settings panel (Q9) | R34 to R42 |
| `docs/shots/readable-graph/` | create | Four PNG screenshots from B207, written with `SHOTS=1 pixi run e2e` | R212 |
| `web/src/GraphCanvas.tsx`; `showEdgeLabel` and `defaultExpanded` in `uiState.ts`; `topicShape.test.ts`; W5 to W8, W20 and the first half of W18 | remove in step 2, after the page switched | The dot drawing. Each removed test first gets an entry under Exceptions in [../CONSTRAINTS.md](../CONSTRAINTS.md). `view.ts`, `topicShape.ts` and `layout.ts` stay (Q8), until `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) | R26, R27, R36, R39 |

Files to create or edit in `readable-graph` step 4:

| File | Action | What changes | R |
|---|---|---|---|
| `web/src/settings.ts`, `settings.test.ts` | edit | The eight fields of the table and the mini-map; W201 lists 33 fields; W219 | R201 |
| `web/src/cards.ts`, `cards.test.ts` | edit | `TopicEntry` and `CardView.topics`; `tableRows`; `litSet` of a link id; `VIEW_FIELDS`; W220, W221, part of W222, W224 | R220 to R222, R224 |
| `web/src/uiState.ts`, `uiState.test.ts` | edit | `lightState` lights the link ids of lit topics; `cardSelectionText` names a link; W222 | R222 |
| `web/src/cardLayout.test.ts` | edit | W223 | R224 |
| `web/src/lights.ts` | create | `LightStore` and its context, moved out of `CardCanvas.tsx`, so the canvas, the table and the mini-map read one store | R215, R222, R223 |
| `web/src/TopicTable.tsx` | create | The topic table, `data-testid="topic-table"` | R221, R222 |
| `web/src/CardCanvas.tsx` | edit | The mini-map; the light store comes from the page; `layouts` in `window.__roslurk` | R223, R224 |
| `web/src/App.tsx`, `SettingsPanel.tsx`, `styles.css` | edit | The page owns the light store and draws the table under the canvas; the panel's groups `Topic table` and `Mini-map`; table and mini-map styles | R217, R221 to R223 |
| `web/e2e/cards.spec.ts` | edit | B203 counts 33 fields; B208 to B212, C206 to C208 | R221 to R224 |
| `docs/shots/readable-graph/` | edit | Four more PNG screenshots from B212, written with `SHOTS=1 pixi run e2e` | R221, R223 |

Files to create or edit in `readable-graph` step 5:

| File | Action | What changes | R |
|---|---|---|---|
| `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx` | edit | The field `layout`; W201 lists 34 fields; W225; the panel lists `layout` in the group `View` | R201, R225 |
| `web/src/cardLayout.ts`, `cardLayout.test.ts` | edit | `cardLayoutKey(view, density, layout)`; the spacing, the frame padding and the middle-port name are exported for the tile layout, and `fitPlace` moves there from the canvas; W225's key half, W226, W227, W229, C209 and C210, which reuse W211's checks | R211, R225 to R228 |
| `web/src/tileLayout.ts` | create | `layoutTiles` | R226 to R228 |
| `web/src/channelRouter.ts`, `channelRouter.test.ts` | create | `routeChannels`; W228 | R227 |
| `web/src/CardCanvas.tsx`, `App.tsx` | edit | The canvas lays out with `layoutTiles` when `layout` is `tiles`; it imports `fitPlace` from `cardLayout.ts` | R225, R229 |
| `web/src/cards.test.ts` | edit | W224 lists `layout` among the fields outside `VIEW_FIELDS` | R224 |
| `web/e2e/cards.spec.ts` | edit | B203 counts 34 fields; B213, B214, C211 | R225, R229 |
| `docs/shots/readable-graph/` | edit | Two more PNG screenshots from B214, written with `SHOTS=1 pixi run e2e` | R229 |

Files to create or edit in `inspect` (steps in [../tasks/plan.md](../tasks/plan.md), Phase 6):

| File | Action | What changes | R |
|---|---|---|---|
| `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx` | edit | The twelve fields of R329; the panel group `Inspect`; W311; W201 lists 44, then 46 fields | R329 |
| `web/src/facts.ts`, `facts.test.ts` | create | `nodeFacts`, `topicFacts`, `panelFacts`, the process block, the id each entry selects; W301, W302, W313, W314 | R317 to R319, R331 |
| `web/src/lights.ts` | edit | `hoverLights(id)`: whether the hovered element lights an id | R331 |
| `web/src/cards.ts` | edit | Export `cardTitle`, `processName` and `processLine`, so the panel names a card as the card does | R317 |
| `web/src/InspectPanel.tsx` | create | The panel, `data-testid="inspect"`, its blocks and buttons; each entry's click, hover and lit class | R317 to R319, R325, R331 |
| `web/src/messages.ts`, `messages.test.ts` | create | The message types, `inspectText`, `watchText`, `isRates`, `isDefinitions`, `parseSampleFrame`; W304. From `groundwork` they are in `wire.ts` and W304 in `wire.test.ts`; both files are gone | R320 |
| `web/src/connection.ts`, `connection.test.ts` | edit | `binaryType`, `more`, `send`; W303. W16 and W17 stay as written | R320 |
| `web/src/watch.ts`, `watch.test.ts` | create | `visibleTopics`; W305 | R321 |
| `web/src/decode.ts`, `decode.test.ts` | create | `definitionsFromTexts`, `definitionsFromBundle`, `decodeSample`, `typeHash`, `pickDefinition`; W306 to W308 | R322 to R324 |
| `web/src/messageView.ts`, `messageView.test.ts` | create | `messageLines`; W309 | R325 |
| `web/src/rates.ts`, `rates.test.ts` | create | `rateText`, `RATE_SLOT`, `RateStore`; W310 | R326 |
| `web/src/cards.ts`, `cards.test.ts`, `cardLayout.test.ts` | edit | `showRate` in `VIEW_FIELDS`; the rate slot in R210's row width; the `Hz` legend entry; W312; W224 names the eleven fields outside `VIEW_FIELDS` | R326, R330 |
| `web/src/App.tsx`, `CardCanvas.tsx`, `TopicTable.tsx`, `StatusBar.tsx`, `styles.css` | edit | The panel in the side column; the page messages; the window list after a pan or zoom; the rate slots; the table's rate column; the subscribed notice; `subscribed` and `samples` in `window.__roslurk` | R317, R320, R321, R326 to R328 |
| `web/package.json`, `web/package-lock.json` | edit | The three `@foxglove` packages, pinned exact | R322 |
| `web/playwright.config.ts`, `web/e2e/servers.ts`, `web/e2e/inspect.spec.ts` | edit, create | A third fake server, port 8797, `scenario_inspect.json` (step `panel`), then `--rate-msgs 100` (step `wire`); B301 to B307, C304, C305 | R317 to R330 |
| `src/roslurk/server.py`, `tests/test_server.py` | edit | Requests per socket, the rounds of `admit`, `set_taps`, the `rates`, `sample` and `definitions` sends; F308, F310 to F312. F19 stays | R19, R310, R312 to R314 |
| `src/roslurk/budget.py`, `tests/test_budget.py` | create | `Caps`, `admit`; F309 | R311 |
| `src/roslurk/definitions.py`, `tests/test_definitions.py` | create | `find_definitions`; F313 | R315 |
| `src/roslurk/cli.py`, `tests/test_cli.py` | edit | `serve --rate-msgs`, `--rate-bytes`, `--msgs`, `--no-subscribe`; F314 | R316 |
| `tests/slow/test_end_to_end.py` | edit | S304, C301, C303 | R310 to R315 |
| `tests/slow/type_hashes.py`, `tests/slow/test_type_hashes.py`, `tests/fixtures/type_hashes.json` | create | The writer of the hash table (task `type-hashes` of the bench environment) and S305 | R323 |
| `src/roslurk/definitions.py`, `tests/test_definitions.py` | edit | The built-in database as the last source, `builtin_types`, the install-folder expansion in `share_folders`; F317 to F322 (added 2026-11-23, [ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)) | R335 to R337 |
| `pixi.toml`, `tools/build_msgdb.py`, `src/roslurk/jazzy_msgs.json.gz` | edit, create | The `msgdb` environment and task, the writer of the database and the database | R336 |
| `tests/slow/test_msgdb.py` | create | S308, S309 | R335 to R337 |
| `docs/shots/inspect/` | create | Four PNG screenshots from B307, written with `SHOTS=1 pixi run e2e` | R317, R325, R326 |

Files for `networks` (specified and built 2026-11-22). The page's files are listed in Design, Systems list.

| File | Change | Holds | R |
|---|---|---|---|
| `src/roslurk/server.py`, `tests/test_server.py` | edit | The hub registry, the seven opening steps, linger, caps across hubs, the four new routes, `refused`; F410 to F417. F15 to F21 stay | R410 to R416 |
| `src/roslurk/messages.py`, `tests/test_messages.py` | edit | `Start`, `Interface`, `Refused`, `start_json`, `refused_json` (named `start_text` and `refused_text` before `groundwork`); F409 ([SPEC-snapshot.md](SPEC-snapshot.md)) | R408, R409 |
| `src/roslurk/cli.py`, `tests/test_cli.py` | edit | The `serve` modes, `--scan-seconds`, `--scan-file`, the port, the label; `scan_command`, `env_text`; F418, F419 ([SPEC-cli.md](SPEC-cli.md)) | R424 to R426 |
| `tests/slow/test_end_to_end.py` | edit | S403, C401, C402 | R411, R412, R415 |

Files for `groundwork` ([../tasks/plan.md](../tasks/plan.md), Phase 9; one row per task as it lands). These moves
change no behaviour unless the row says so.

| File | Change | Holds | Task |
|---|---|---|---|
| `src/roslurk/server.py` | edit | `make_app` takes `throttle`, `rates_every` and `samples_every`, keyword only, with the module constants as defaults; `_Hub` reads them in place of the constants | 109 |
| `tests/conftest.py` | create | The fixtures `fixtures_dir`, `small`, `big`, `no_network` and `empty_snapshot` | 109 |
| `tests/helpers.py` | create | `ManualObserver`, `TapObserver`, `watch`, `inspect`, `next_text`, `run_main`, the fixture paths and the scan test data; no test module imports another | 109 |
| `tests/slow/helpers.py` | create | The slow suite's `serve` helpers (`free_port`, `connect`, `first_snapshot_with`, `start_serve`, `stop_serve`), `Recorder`, `ros2`, `attach`, `cpu_seconds` and the doctor pairs | 109 |
| `web/tsconfig.json` | edit | `noUnusedLocals` and `noUnusedParameters` | 115 |
| `web/package.json`, `web/package-lock.json` | edit | `@foxglove/message-definition` 0.5.0 as a dev dependency: `decode.ts` and `typeTree.ts` import its types, and it came only through `@foxglove/rosmsg` | 115 |
| `web/vite.config.ts` | edit | The dev proxy goes to port 8767 | 115 |
| `web/src/testHook.ts` | create | `RoslurkHook`, `DoctorHook`, `patchHook`, `loadedAt` and the `window.__roslurk` declaration, moved out of `CardCanvas.tsx`; the canvas writes its counts with `patchHook`, so `loadedAt` is no longer a prop | 116 |
| `web/src/text.ts` | create | `compare`, `plural`, `lastSegment`, once; the copies in `cards.ts`, `doctor.ts`, `facts.ts`, `view.ts`, `StatusBar.tsx`, `DoctorPanel.tsx`, `InspectPanel.tsx` and the inline compares go | 116 |
| `web/src/emitter.ts` | create | `Emitter`: `subscribe` and `notify`, the base of `LightStore`, `RateStore`, `SampleStore` and `DoctorStore` | 116 |
| `web/src/decode.ts`, `typeTree.ts` | edit | `decode.ts` exports `long` and `TIME_TYPES`; `typeTree.ts` imports them; `cards.ts` exports `PALETTE_SIZE` for the canvas | 116 |
| `web/src/settings.ts` | edit | `GROUPS`, the settings panel's groups, next to `CHOICES`; it was a plain list in `SettingsPanel.tsx` | 117 |
| `web/src/SettingsPanel.tsx` | edit | Imports `GROUPS` from `settings.ts` | 117 |
| `web/src/settings.test.ts` | edit | W601: every field of `CHOICES` is in exactly one group (R217). W201 compares the keys of `DEFAULTS` with the keys of `CHOICES`, not with 52 | 117 |
| `web/src/testFixtures.ts` | edit | One `settingsWith`, one `build(patch, snapshot, options)` (the page's fold unless `options.folded`; new registries unless `options.order` and `options.colours`), `START`, and W211's `absolute` and `checkLayout`; four test files defined their own | 117 |
| `web/src/tileLayout.test.ts` | create | W226, W227, W229, C209 and C210, from `cardLayout.test.ts`, with `tilesOf` and `cuts` | 117 |
| `web/src/cardLayout.test.ts` | edit | Keeps W211, W215, W223, W225, C203, C204 and W312, on the shared `build` and layout checks | 117 |
| `web/src/cards.test.ts` | edit | The shared `settingsWith` and `build`; W508 goes to `doctor.test.ts` | 117 |
| `web/src/doctor.test.ts` | edit | W508; the shared `settingsWith` | 117 |
| `web/src/facts.test.ts` | edit | The shared `settingsWith` and `build`; the second W314 goes to `lights.test.ts` | 117 |
| `web/src/lights.test.ts` | create | The second W314, the test of `LightStore` | 117 |
| `web/src/wire.test.ts` | create | W1, the test of `isSnapshot`, from `view.test.ts` | 117 |
| `web/src/view.test.ts` | edit | W1 goes to `wire.test.ts` | 117 |
| `web/src/connection.test.ts` | edit | W404, with its `refused` example, from `systems.test.ts`; it uses this file's fake socket | 117 |
| `web/src/systems.test.ts` | edit | W404 and its fake socket go; `START` comes from `testFixtures.ts` | 117 |
| `web/e2e/cards.spec.ts` | edit | B203 compares the panel's fields with the keys of `CHOICES`, not with 52 | 117 |
| `web/e2e/helpers.ts` | create | `hook`; the two meanings of the old `drawn`, by two names: `cardDrawn` (a card drawn; live, inspect and doctor waited so) and `cardOrBoxDrawn` (a card or a box; interaction, cards and systems); `view`, `card`, `row`, `select`; `shot`, the screenshot path: `docs/shots/` with `SHOTS=1`, else `web/test-results/shots/` | 118 |
| `web/e2e/servers.ts` | edit | `SERVERS`, the one table of the five fake servers (port, scenario, options, environment); the five URLs read it | 118 |
| `web/playwright.config.ts` | edit | Starts one server per row of `SERVERS`, with the same command lines; the ports are no longer typed twice | 118 |
| `web/e2e/live.spec.ts` | edit | The shared helpers; `cardDrawn` | 118 |
| `web/e2e/interaction.spec.ts` | edit | The shared helpers; `cardOrBoxDrawn`; B8 saves through `shot` | 118 |
| `web/e2e/cards.spec.ts` | edit | The shared helpers (`cardRow` is `row`, `clickUntilSelected` is `select`); `cardOrBoxDrawn`; B207, B212 and B214 save through `shot` | 118 |
| `web/e2e/inspect.spec.ts` | edit | The shared helpers; `cardDrawn`; B307 saves through `shot` | 118 |
| `web/e2e/doctor.spec.ts` | edit | The shared helpers; `cardDrawn`; B501 saves through `shot` | 118 |
| `web/e2e/systems.spec.ts` | edit | The shared helpers; `cardOrBoxDrawn`; B406 saves through `shot`; its systems-table row is `systemRow`, since `row` names a card's row | 118 |
| `web/src/url.ts` | create | The page's query: `readPage` (`on`, `systems`, the settings, the doctor's lists), `writePage` (a patch of `on`, `systems`, the settings or one ignore subject, in that order), `withAddress`, `withPanel`, `withSettings`, `withIgnore`, `DOCTOR_PARAMS`, one `queryText`, `pushQuery` and `replaceQuery`. A settings change keeps the same closed list of keys as before: `on`, `systems`, `check`, `skip`, `ignore` | 120 |
| `web/src/systems.ts`, `doctor.ts`, `settings.ts` | edit | `withAddress`, `withPanel` and `withSettings` leave `systems.ts`, `withIgnore` leaves `doctor.ts` and `DOCTOR_PARAMS` leaves `settings.ts`. `parseSettings`, `settingsQuery` and `doctorFilters` stay beside the tables they read; `readPage` calls them | 120 |
| `web/src/App.tsx`, `SystemsList.tsx` | edit | Read the query with `readPage` and write it with `writePage`, `pushQuery` and `replaceQuery`; neither composes a URL by hand | 120 |
| `web/src/url.test.ts` | create | The tests of the writers: W405 from `systems.test.ts`, the second W507 from `settings.test.ts`, W506 from `doctor.test.ts` | 120 |
| `web/src/ids.ts` | create | One constructor per id kind (`nodeCardId`, `processCardId`, `processFrameId`, `namespaceFrameId`, `quietListId`, `rowId`, `lineId`, `pairLineId`, `linkId`) and `parseId`, which returns a tagged union: `link`, `row`, `line`, `node-card`, `process-card`, `process-frame`, `namespace-frame`, `quiet` or `unknown`. It reads a link id first and a row id second, as the readers did. No id text changes | 121 |
| `web/src/cards.ts` | edit | `Row.kind`, `'topic'` or `'action'`; a "more" row takes `'topic'`. `buildCards`, `litSet` and `legendEntries` build and read ids through `ids.ts`; `linkId` and `rowId` leave the file | 121 |
| `web/src/facts.ts`, `uiState.ts`, `doctor.ts`, `lights.ts`, `DoctorPanel.tsx`, `CardCanvas.tsx`, `doctor.test.ts` | edit | Build ids with the constructors and read them with `parseId`; no `split('|')` or `startsWith('link:')` is left outside `ids.ts`. The three "topic or action" guesses stay (W4 step 2 replaces them); `view.ts`, the dot view, keeps its own ids until it is deleted | 121 |
| `web/src/cardGeometry.ts` | create | The card page's px: `CHAR_PX`, `ROW_PX`, `CARD_HEADER`, `FRAME_HEADER_PX` and the named paddings that were bare numbers (34, 20, 30, 110, 24, 12, 8, 6, and R210's `12` and `4` as twice `ROWS_TOP`); `cardSize`, `boxSize`, `quietSize`, `rowWidth`, `RATE_SLOT_PX`, `rowCentres`, `frameHeaderWidth`, `nameLines`, `nameSize`. Each size is the same sum as before, in the same order | 122 |
| `web/src/elkGlue.ts` | create | What both ELK layouts share: `LAYERED_OPTIONS`, `spacingOptions`, `FRAME_PADDING`, `frameOptions`, `middlePort`, `sidePort`; and the readers `rectOf`, `routeOf` (sections to points, repeats dropped, the name's place) and `nameLabel` | 122 |
| `web/src/cardLayout.ts` | edit | `pageRects(view, layout)`: the page rectangle of every frame, card, box and quiet list. `flowColumns`, `watch.ts`, `tileLayout.ts` and the tests' `absolute` read page positions through it, in place of four walks | 122 |
| `web/src/tileLayout.ts` | edit | `layoutFor(view, settings, elk)`: `layoutTiles` for `tiles`, else `layoutCards`; the canvas calls it. It lives here since `tileLayout.ts` already imports `cardLayout.ts` | 122 |
| `web/src/cards.ts`, `watch.ts`, `CardCanvas.tsx`, `testFixtures.ts`, `cardLayout.test.ts`, `tileLayout.test.ts`, `watch.test.ts` | edit | `buildCards` sizes through `cardSize`, `boxSize` and `quietSize`; the px constants, `rowWidth` and `RATE_SLOT_PX` leave `cards.ts`; the imports follow the moves. A fingerprint of card sizes, rectangles, routes, bounds, layout keys and watch lists over eight views and both layouts is byte-identical before and after | 122 |
| `web/src/wire.ts` | edit | Every message type and guard: the snapshot's, then `rates`, `definitions`, `sample` with `inspectText` and `watchText`, `doctor` with `SEVERITIES`, then `start`, `scan` and `refused`; one `isObject`. One block of the five facts copied from Python (R603): `CHECKS`, `INFRA_TOPICS`, `QUIET_SECONDS`, `WATCH_MAX`, `DOMAIN_COUNT`, each line ending in `// copies <module>.<constant>` | 119 |
| `web/src/requests.ts`, `samples.ts` | create | `PageRequests` with `WATCH_DELAY_MS`, and `SampleStore`, moved whole out of `messages.ts` | 119 |
| `web/src/messages.ts`, `messages.test.ts` | delete | Their types and guards are in `wire.ts`, their classes in `requests.ts` and `samples.ts`; W304 is in `wire.test.ts` | 119 |
| `web/src/doctor.ts`, `systems.ts`, `view.ts`, `rates.ts`, `watch.ts`, `connection.ts`, `App.tsx`, `SystemsList.tsx`, `InspectPanel.tsx`, `DoctorPanel.tsx`, `Legend.tsx`, `testHook.ts`, `testFixtures.ts`, `connection.test.ts`, `doctor.test.ts`, `rates.test.ts`, `wire.test.ts` | edit | The message types, guards and copied facts leave `doctor.ts`, `systems.ts` and `view.ts`; the imports follow. `silentFindings`' detail, the `silent` title of `rates.ts` and the scan sentence read `QUIET_SECONDS` and `DOMAIN_COUNT`; their texts are as before | 119 |
| `tests/test_wire_parity.py` | create | F603 (R603): reads the five copies of `wire.ts` with a regex and compares each with the Python constant its comment names | 119 |
| `web/src/names.ts` | create | `hasHiddenSegment`, `isInfraTopic`, `prefixes`, `sourceLabel`, `visibleCounts`, moved out of `view.ts` | 124 |
| `web/src/order.ts` | create | `OrderRegistry`, moved whole out of `view.ts` | 124 |
| `web/src/flowColumns.ts` | create (from `layout.ts`) | `layoutView(input, elk)` on its own input `FlowInput` (`FlowNode`: `id`, `parent`, `width`, `height`, `container`; `FlowEdge`: `id`, `source`, `target`); the dot lanes of `placeInColumns` go, since no card view has a dot; `layoutKey` takes `FlowInput`; `ELK_OPTIONS`, `Box` | 124 |
| `web/src/layout.ts`, `layout.test.ts` | delete | Renamed to `flowColumns.ts` and `flowColumns.test.ts` | 124 |
| `web/src/cardLayout.ts` | edit | `flowInput(view)`: each frame a container; each card, box and quiet list a box; each line an edge. The flow-column path calls `layoutView(flowInput(view))` and builds no dot view. A fingerprint of card views, their readers and eleven layouts is byte-identical before and after | 124 |
| `web/src/flowColumns.test.ts` | create (from `layout.test.ts`) | W13, the W13 extra, W14 and W15, with their names: W13 and W15 read card views of `snapshot_small.json` with `frameBy=namespace`, W14 those of `snapshot_300.json` before and after the add; the W13 extra builds a `FlowInput` chain | 124 |
| `web/src/names.test.ts` | create | W21, from `view.test.ts` | 124 |
| `web/src/view.ts`, `view.test.ts` | edit | The dot view imports the name rules and `OrderRegistry`; W21 leaves `view.test.ts` | 124 |
| `web/src/cards.ts`, `doctor.ts`, `facts.ts`, `App.tsx`, `testFixtures.ts`, `cardLayout.test.ts`, `cards.test.ts`, `doctor.test.ts`, `tileLayout.test.ts`, `uiState.test.ts`, `watch.test.ts` | edit | Import the name rules from `names.ts` and `OrderRegistry` from `order.ts` | 124 |
| `web/src/view.ts`, `view.test.ts`, `topicShape.ts` | delete | The dot view: `buildView`, `allGroupIds`, the view types, `topicShape`; W2 to W4 and W10 to W12 (ten tests). Each deleted test has a row under Exceptions in [../CONSTRAINTS.md](../CONSTRAINTS.md) | 124 |
| `web/src/flowColumns.ts`, `flowColumns.test.ts` | edit | `layoutKey` and W15 go; W13 and W14 stay | 124 |
| `web/src/cards.ts`, `cards.test.ts` | edit | `matchTopics` and W214 go; the search reads `searchSet` (W216) | 124 |
| `web/src/uiState.ts`, `uiState.test.ts` | edit | `expandedSet`, `focusSet`, `selectionText`, `spreadLabels` and `LabelBox` go, with W18, W19 (two tests), W22 and W23; `startZoom`, `lightState`, `lightClass` and `cardSelectionText` stay | 124 |
| `web/src/cards.ts` | edit | `buildCards(snapshot, settings, toggled, order, colours)` folds inside, by `foldedSet` on the frames of its one scan. `CardView` holds `cardOfEndpoint` and `drawnAs`. `tableRows`, `litSet`, `searchSet` and `legendEntries` leave the file; it keeps the types, `ColourRegistry`, `allFrameIds`, `foldedSet`, `buildCards` and the text helpers | 132 |
| `web/src/lights.ts` | edit | `litSet`, `searchSet` (from `cards.ts`), `Light`, `lightState` and `lightClass` (from `uiState.ts`), beside `LightStore` | 132 |
| `web/src/legend.ts` | create | `LegendMark`, `LegendEntry`, `legendEntries`, moved whole out of `cards.ts` | 132 |
| `web/src/topicRows.ts` | create | `tableRows`, moved whole out of `cards.ts` | 132 |
| `web/src/selection.ts` | create | `cardSelectionText`, moved whole out of `uiState.ts` | 132 |
| `web/src/viewport.ts` | create | `Viewport`, `startZoom` and its px constants, moved whole out of `uiState.ts` | 132 |
| `web/src/uiState.ts`, `uiState.test.ts` | delete | Every function went to `lights.ts`, `selection.ts` or `viewport.ts`, every test with it | 132 |
| `web/src/doctor.ts` | edit | `markedIds` finds an endpoint's card in `view.cardOfEndpoint`, not by the card id grammar | 132 |
| `web/src/facts.ts` | edit | `standIn` reads `view.drawnAs`: a topic end through `view.cardOfEndpoint`, an action end through `nodeCardId`; the frame candidates by the id grammar go | 132 |
| `web/src/App.tsx` | edit | Calls `buildCards` with the `toggled` set; reads `legendEntries`, `searchSet` and `cardSelectionText` from their new files | 132 |
| `web/src/CardCanvas.tsx`, `Legend.tsx`, `TopicTable.tsx` | edit | Import `startZoom`, `LegendEntry` and `tableRows` from `viewport.ts`, `legend.ts` and `topicRows.ts` | 132 |
| `web/src/lights.test.ts` | edit | W212, W216 and the `litSet` W222 from `cards.test.ts`; W218 and the `lightState` W222 from `uiState.test.ts` | 132 |
| `web/src/legend.test.ts`, `topicRows.test.ts`, `selection.test.ts`, `viewport.test.ts` | create | W213, W221, W217 and both W215, with their names | 132 |
| `web/src/cards.test.ts` | edit | W212, W213, W216, W221 and the `litSet` W222 leave; `condensed`, `topicIds` and `STATS` come from `testFixtures.ts` | 132 |
| `web/src/testFixtures.ts` | edit | `build` turns a test's `folded` into the toggles `buildCards` takes, by `foldedSet`, its own inverse; `condensed`, `cards`, `topicIds` and `STATS`, which two test files now share | 132 |
| `web/src/cardLayout.test.ts`, `watch.test.ts` | edit | W211's condensed view and W305's view pass the toggles (`{pg:P3}` and none) in place of a folded set; the assertions are as before | 132 |
| `web/src/doctor.ts` | edit (behaviour, R604) | `DoctorFilters` holds the URL's `check`, `skip` and `ignore` as they are; `checksOn(message.checks, filters)`; `subjectKind` and `findingTarget`; `shownFindings` takes the snapshot, last and optional; `markedIds` and the infrastructure rule read `subjectKind`; `DoctorView.kinds`. `PAGE_CHECKS` and `DEFAULT_ON` go: the page keeps only `dead-end` as off by default | 133 |
| `web/src/DoctorPanel.tsx` | edit (behaviour, R604) | An entry's click target is `findingTarget(finding, view.kinds[i])`; with no kind the click selects nothing | 133 |
| `web/src/url.ts` | edit (behaviour, R605) | `withSettings` rewrites the keys of `CHOICES` and keeps every other key in its order; a kept `expand` gets `view` before the other settings. `DOCTOR_PARAMS`, the closed list it read, goes | 133 |
| `web/src/doctor.test.ts`, `url.test.ts` | edit | W502's first test reads R604 (its title and assertions change, its id stays); W602 to W604; W605. Each new test failed before the code | 133 |
| `web/src/layoutScheduler.ts` | create | `LayoutScheduler(lay, { size, now })`: `submit(job)`, `onDrawn`, `onFailed`, `failure()`, `layouts`, `lastMs`; the canvas's rules moved whole (one layout at a time, the newest waiting view laid out next, a failed key not laid out again), with the last `LAYOUT_CACHE_SIZE` (4) layouts kept by `cardLayoutKey` in place of one. `LayoutJob`, `Drawn`, `LayoutFailure`. No React, no elkjs | 134 |
| `web/src/layoutScheduler.test.ts` | create | W606 to W608 on a fake layout function and fake timers; each failed on the import before the module | 134 |
| `web/src/canvasNodes.tsx` | create | The node types moved whole out of `CardCanvas.tsx` (`FrameToggle`, `FrameNode`, `FrameHeaderNode`, `RateSlot`, `RowView`, `CardNode`, `BoxNode`, `QuietNode`, `nodeTypes`), with `FlowNode`, `Look`, `CanvasActions`, the `Actions` and `LookContext` contexts, `withClass` and `tint` | 134 |
| `web/src/LineEdge.tsx` | create | `LineEdge`, `cornerPath`, `ArrowHeads`, `edgeTypes` and `FlowEdge`, moved whole out of `CardCanvas.tsx` | 134 |
| `web/src/MiniNode.tsx` | create | `MiniNode`, `miniKind`, `miniColour` and `MINIMAP_PX`, moved whole out of `CardCanvas.tsx` | 134 |
| `web/src/CardCanvas.tsx` | edit | React Flow and the wiring only: `toFlow`, the drawing, the start zoom and the window report; it submits each view to its `LayoutScheduler` and writes the scheduler's `layouts` and `lastMs` into `window.__roslurk`. A failed layout logs one console line, as before; the page shows nothing new | 134 |
| `web/src/definitionStore.ts` | create | `DefinitionStore(bundle)`: the `definitions` messages by type (`add`, `texts`), `keyOf(type, hash)`, `pick(type, hash)` with one promise per type, hash, source and announced flag, `choice(type, hash)`, `prepare(sample)` and `decoded(sample)`; `Choice`, moved out of `InspectPanel.tsx` with the pick of `useDefinition`. A sample is decoded once per definition, when prepared or when its pick settles, never in a render. No React | 135 |
| `web/src/definitionStore.test.ts` | create | W609, W610; they failed on the import before the module | 135 |
| `web/src/samples.ts` | edit (behaviour, R325) | `SampleStore(decoder)` keeps the asked topic only: `keep(topic)` drops the other topics' samples, and their late frames are ignored; `subscribe(topic, listener)` and `subscribeDecoded(topic, listener)` wake one topic's listeners, and a decoding listener's sample is prepared before any listener wakes. The definitions leave for `definitionStore.ts`; it no longer extends `Emitter` | 135 |
| `web/src/samples.test.ts` | create | W611, W612; they failed on the missing `subscribe(topic, ...)` and `keep` | 135 |
| `web/src/MessageBlock.tsx` | create | `MessageBlock`, moved out of `InspectPanel.tsx`; it reads its topic through `subscribeDecoded`, its pick through `choice` and its message through `decoded`, and prepares a sample shown at mount, held, or after new texts | 135 |
| `web/src/TypeBlock.tsx` | create | `TypeBlock`, `TypeLines` and `TypeText`, moved out of `InspectPanel.tsx`; it starts the pick its type and hash need and reads the same `choice` as the message block | 135 |
| `web/src/PanelBlock.tsx` | create | `Block`, the panel's named block, and `LiveContext` with `Live` (rates, samples, definitions, settings), which the panel and both moved blocks read | 135 |
| `web/src/InspectPanel.tsx` | edit | The fact blocks, `RateLine`, `Entry`, `Body` and `InspectPanel`; `useDefinition`, `MessageBlock`, `TypeBlock` and `Block` leave | 135 |
| `web/src/App.tsx` | edit | Creates the `DefinitionStore` and the `SampleStore` on it; `definitions` messages go to the definition store; the effect that asks for a topic also calls `samples.keep` | 135 |
| `web/src/session.ts` | create | `GraphSession(url, { socket, hook })`: owns `RateStore`, `DefinitionStore`, `SampleStore`, `DoctorStore` and `PageRequests`; `start` calls `connect`, `stop` ends it; `view()` gives `{ state, snapshot, refused }` as one value; `doctorMessage()`; `ask(topic)` (`samples.keep` and `requests.ask`); `setWindow(window, view, layout)` and `setWatch(watching, density)` build the window list with `visibleTopics`; it writes the test hook's `subscribed`, `samples` and `doctor` through `hook`. Moved out of `GraphPage`; no React, no DOM | 136 |
| `web/src/session.test.ts` | create | W613 to W615 on `SendingSocket`; they failed on the import before the module | 136 |
| `web/src/useSession.ts` | create | `useGraphSession(on)`: one session per graph page, started in an effect and stopped on unmount; `Stores`, the one context of the page's stores (rates, samples, definitions, doctor, lights), and `useStores()` | 136 |
| `web/src/App.tsx` | edit | `GraphPage` keeps settings, selection, fold, search and the drawing; it reads the session's view, sets the doctor store's input and the light store in its two layout effects, asks for a topic and sets the watch flags in effects after the session's, and wraps the page in one `Stores` provider | 136 |
| `web/src/doctor.ts`, `rates.ts`, `lights.ts` | edit | `DoctorStore(rates)` subscribes to the rate store and reads each `rates` message itself; `setRates` is private. The `Doctor`, `Rates` and `Lights` contexts go, so the three files import no React | 136 |
| `web/src/canvasNodes.tsx`, `CardCanvas.tsx`, `LineEdge.tsx`, `MiniNode.tsx`, `TopicTable.tsx`, `StatusBar.tsx`, `Legend.tsx`, `DoctorPanel.tsx`, `InspectPanel.tsx`, `MessageBlock.tsx`, `TypeBlock.tsx`, `PanelBlock.tsx` | edit | Read their stores through `useStores()`. `InspectPanel` takes `settings` in place of `live`, and `MessageBlock` takes it as a prop; `LiveContext` goes, so `PanelBlock.tsx` holds `Block` only | 136 |
| `web/src/testFixtures.ts`, `connection.test.ts` | edit | `FakeSocket` and `SendingSocket` move to `testFixtures.ts`, since `session.test.ts` uses them too; the connection tests are as before | 136 |
| `web/src/wire.ts`, `connection.ts` | edit (`timeline`) | `READS`, the versions the page reads per type, and `reads`; the `history`, `changes` and `stale` messages, their guards and their handlers | 155, 159 |
| `web/src/timelineStore.ts` | create (`timeline`) | `TimelineStore`: the history's entries (`setHistory`, `addChanges`, `opened`), the `stale` message, the past view and its notice, and the card flags (`next`, `stale`) the cards read | 159, 162, 164 |
| `web/src/timeline.ts` | create (`timeline`) | The pure rules: `folded` (the copy of `changes.folded`), `shownChanges`, `changeWords`, `marks`, `entryAt`, `entryBefore`, `step`, `nextCards`, `pastSelection`, `staleCards`, `clockText`, `pastText`, `lostText`, `STALE_TEXT` | 160 to 166 |
| `web/src/timeline.test.ts` | create (`timeline`) | W813 to W823 | 159 to 166 |
| `web/src/TimelineStrip.tsx` | create (`timeline`) | `TimelineStrip`: the axis, one button per mark with its words as a hover, the cursor of a past view, the step buttons and `live` | 161 |
| `web/src/useTimeline.ts` | create (`timeline`) | `useTimeline(session, settings, view)`: the marks, the click, step and live handlers, Esc and the arrow keys, `at` in the URL, the card flags | 164, 166 |
| `web/src/session.ts`, `requests.ts`, `rates.ts` | edit (`timeline`) | `showPast(seq)` reads the kept snapshot and its findings; `showLive()`; a past view holds the requests (`PageRequests.hold`), clears the rates (`RateStore.clear`) and drops rates and samples; a lost entry returns to live with one notice | 162, 163 |
| `web/src/App.tsx`, `StatusBar.tsx`, `canvasNodes.tsx`, `useSession.ts`, `url.ts`, `settings.ts`, `SettingsPanel.tsx`, `styles.css` | edit (`timeline`) | The page draws the past snapshot by its usual rules; the status bar's `not live:` line and notice; a card's `data-past-next` and `data-stale`; `at` in the URL; the group `Timeline` | 160 to 166 |
| `web/e2e/timeline.spec.ts`, `tests/fixtures/scenario_timeline.json`, `scenario_stale.json` | create (`timeline`) | B801 to B804 on the sixth and seventh fake servers (ports 8793 and 8791) | 164, 166 |
| `web/e2e/security.spec.ts` | create (`release`) | B951 and B952 on the small, big and inspect servers | 195, 199 |
| `web/e2e/serve.py` | create (`release`) | Runs `cli.entry` with an invented interface list, for the systems server of the browser tests (Q13) | 188 |
| `src/roslurk/server.py` | edit (`release`) | The request middleware and its 403 texts, the response headers, the socket limits, `_Outbox`, `make_app(host, port, heartbeat)`, the warning of `run` | 195 to 200 |
| `web/src/decode.ts`, `web/src/doctor.ts`, `web/vite.config.ts`, `web/package.json` | edit (`release`) | The sequence count check; the wildcard matcher; the dev proxy's `Host` and `Origin`; `@foxglove/cdr` named | 195, 202, 203 |

Built-as notes that bind:

- `vite.config.ts` uses `oxc: { jsx: { runtime: 'automatic' } }`, not `esbuild: { jsx: 'automatic' }`. Vite 8.3.8
  transforms with oxc. No React plugin is needed. Cost if wrong: JSX fails at build time, where the build checks it.
- `vite.config.ts` sets `test.include: ['src/**/*.test.ts']`, which keeps Vitest away from the Playwright files in
  `e2e/`.
- `vite.config.ts` sets `test.silent: false`. Vitest 5 hides the logs of passing tests, and W14 must print its
  percentage. Cost: the logs of every test show in the output.
- `web/src/testFixtures.ts` is a helper file outside the original file list. A test file cannot import another test
  file without running its tests. The file ships in no build.
- `.gitignore` holds `web/test-results/` and `web/playwright-report/`, and ignores `node_modules/` and `dist/` at any
  depth.

## Design

### Server (R16 to R21)

| Route | Response |
|---|---|
| `GET /api/snapshot` | 200, the latest snapshot as JSON |
| `GET /ws` | WebSocket. The server sends the latest snapshot at once, then each new snapshot |
| `GET /` and other paths | Files from the web folder. If `index.html` is missing there: 200, plain text `Web UI not built. Run: pixi run web-build`. The server checks for the file on each request |

```mermaid
sequenceDiagram
  participant Obs as Observer thread
  participant Srv as Server loop
  participant Web as Browser
  Web->>Srv: open the WebSocket at /ws
  Srv-->>Web: latest snapshot, seq 3
  Obs->>Srv: on_change with a raw graph
  Note over Srv: wait up to 250 ms, then assemble the newest raw graph
  Srv-->>Web: snapshot, seq 4
  Web->>Srv: any message
  Note over Srv: discard it and keep the connection
```

The snapshot and its JSON form are defined in [SPEC-snapshot.md](SPEC-snapshot.md). The server sends one kind of
message: a full snapshot as one JSON text frame ([ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md)).
From `inspect` it also takes `inspect` and `watch` from a page and sends `rates`, `definitions` and `sample` (Server
for `inspect`, below).

Rules:

- `make_app` starts the observer in the app's startup hook and stops it in the cleanup hook. The observer thread hands
  each raw graph to the event loop with `loop.call_soon_threadsafe`.
- The server keeps the newest raw graph and one timer. If no timer runs when a raw graph arrives, the server starts a
  250 ms timer. When the timer fires, the hub pushes the newest raw graph into its `SnapshotFeed` (`feed.py`, R606
  in [SPEC-snapshot.md](SPEC-snapshot.md)), which assembles it. If `to_wire` of the result, with `seq` set aside,
  differs from the last content, the feed raises `seq` by 1 and the server sends to every open socket.
- Before the first send, the last sent text is the empty snapshot. So an empty raw graph never raises `seq`.
- Built as: one catch-all handler (`/{tail:.*}`) serves `/` and every other path. It serves `index.html` for `/`
  itself, and answers 404 for a missing file or for any path that resolves outside the web folder (an encoded `..`
  gets 404). No static route is used, because a static route does not serve `index.html` for `/`.
- The default web folder is `Path(__file__).parents[2] / "web" / "dist"`.
- `run` prints one line, `roslurk: <transport> source, http://<host>:<port>`, then serves until Ctrl-C. Ctrl-C stops the
  observer and the server, and the command exits with code 0.
- From `release`, every request first passes the checks of Server for `release`: what reaches it (R951 to R958,
  below), and every response carries its headers.
- Built as: on shutdown the server closes each open socket with code `GOING_AWAY` and the message `server shutdown`.
  A send to a socket that closed between the snapshot and the send is dropped; the socket's handler cleans up.
- `serve` (in `cli.py`, [SPEC-cli.md](SPEC-cli.md)) builds the observer: `--source dds`, the default, builds a
  `DdsObserver` for the `--on` address with `sources.open_observer`
  ([ADR-026](../docs/decisions/ADR-026-address-option.md)); with no `--on` it
  follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI` ([ADR-027](../docs/decisions/ADR-027-no-saved-context.md)).
  `--source fake:PATH` builds a `FakeObserver` with source `("fake", None)` and ignores `--on`. When the address pins
  interfaces, `serve` first prints an `export CYCLONEDDS_URI='...'` line on standard output; no test covers that line.
- `cli.py` imports `roslurk.server` only inside `serve`, so the other commands do not load `aiohttp`.
- The default bind is `127.0.0.1:8765` (R21). `foxglove_bridge` also defaults to 8765 and runs on the owner's
  machine, so `serve` then fails with "address already in use". Pass `--port`; demos use 8767. From `networks` the
  default is 8767 (R425, [ADR-063](../docs/decisions/ADR-063-default-port-8767.md), proposed).
- Tests use `aiohttp.test_utils.TestServer` and `TestClient` inside `asyncio.run`. No pytest plugin is needed.

### Server for `inspect` (R310 to R316)

Specified and built 2026-11-22. The decisions are [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)
(subscribe to the named topics), [ADR-055](../docs/decisions/ADR-055-rate-budget.md) (the budget) and
[ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md) (the page names topics). The message shapes are in
[SPEC-snapshot.md](SPEC-snapshot.md) (Inspect messages). The taps are in [SPEC-observer.md](SPEC-observer.md) (Topic
taps).

```mermaid
sequenceDiagram
  participant Web as Browser
  participant Srv as Server loop
  participant Obs as Observer (taps thread)
  Web->>Srv: watch ["/joint_states", "/chatter"]
  Web->>Srv: inspect "/chatter"
  Srv-->>Web: definitions std_msgs/msg/String
  Note over Srv: admit: selected first, then the window, inside the caps
  Srv->>Obs: set_taps({"/chatter": ..., "/joint_states": ...})
  loop every 100 ms
    Srv->>Obs: tap_report()
    Srv-->>Web: sample /chatter (binary), when a new one arrived
  end
  loop every 1 s
    Srv-->>Web: rates
  end
```

Rules:

- Each open socket keeps two requests: its selected topic (from `inspect`) and its window list (from `watch`). A new
  message replaces the old request of its kind. A closed socket's requests are gone. The requests are kept as sent;
  the admission filters them against the latest snapshot (R310).
- `budget.py` holds `admit(...)`, a pure function of the requests in socket order, the latest snapshot's topics, the
  last `TapReport`, the held state of earlier rounds, the caps and the time. It returns the wanted set and one state
  per asked topic (R311). It runs once per second, at each request change and at each new snapshot:
  1. The candidates are each socket's selected topic, sockets in connection order, then each socket's window topics
     in its order. A name counts once, at its first place.
  2. A name the snapshot does not hold as a topic, or a topic with no publisher, gets `no_writer` and no tap.
  3. A selected topic gets a tap outside the two rate caps. It counts toward the reader cap.
  4. A window topic of a large type gets `large` and no tap. So does a window topic whose tap measured a
     `mean_size` over 64 KiB; its tap closes. Large types: `sensor_msgs/msg/Image`, `sensor_msgs/msg/CompressedImage`,
     `sensor_msgs/msg/PointCloud2`, `sensor_msgs/msg/PointCloud` and `nav_msgs/msg/OccupancyGrid`.
  5. Each other window topic, in order, takes its measured `hz` and `bytes_per_s` from what the caps have left. A tap
     with no `hz` yet counts as 0. A topic that does not fit gets `over_budget` and no tap; the next one may still
     fit.
  6. A topic that got `large` or `over_budget` keeps it while any socket asks for it, so its tap does not open and
     close every second. When no socket asks for it, the mark is gone.
  7. At most 200 taps in all (`over_budget` past that), and at most 50 new taps per round (`waiting` past that).
  8. A tap that no socket asks for stays open 5 s after its last ask, then closes. It counts toward the reader cap
     meanwhile.
  9. With `--no-subscribe`, or with an observer that has no `set_taps`, nothing is tapped and every candidate gets
     `off`.
- The state of a tapped topic: `counting` while its `hz` is a number; else `unmatched` when it has been open 5 s or
  more and `matched` is 0; else `silent` when it has been open 5 s or more; else `waiting`.
- The server calls `observer.set_taps(wanted)` only when the wanted set differs from the last call (R312). The wanted
  set maps a topic to a `TapSpec` ([SPEC-observer.md](SPEC-observer.md), R608): its first type in the snapshot, and
  `selected` true for a socket's selected topic, false for a window topic and for a tap that lingers. A change of
  `selected` alone is a change of the wanted set, and the observer keeps that tap's reader.
- Every 1 s the server sends `rates` to every open socket, with an entry for each topic that socket asks for. It also
  sends `rates` to a socket at once after that socket's request changes (R313).
- Every `samples_every` s (default `SAMPLE_SECONDS` = 0.1 s) the server reads `tap_report()`. For each socket whose selected topic has a newest
  sample with a higher `received` count than the last one sent to it, it sends one `sample` frame (R314). So a socket
  gets at most 10 samples per second. `type_hash` is the hash most matched writers announce.
- After an `inspect` of a topic, the server sends `definitions` for the topic's first type, once per socket and type
  (R315). When the tap report holds the `.msg` texts of the type the topic's writer announces (R339 in
  [SPEC-observer.md](SPEC-observer.md)), those win over every folder: `source` is `the type the writer announces` and
  `announced` is true (R340, [ADR-069](../docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)). They are
  the layout of the bytes, while a folder's file may be an older version of the type: on the Unitree B2 both files on
  disk differed from the live `SportModeState`. The texts come from the tap, so they arrive up to 1 s after the first
  `definitions`; the server then sends `definitions` again, once more per socket. Else `definitions.py` finds them:
  - Folders, in this order: each `--msgs DIR` as given, then `<entry>/share` for each entry of `AMENT_PREFIX_PATH`.
    A folder is a `share/` folder: a type `pkg/msg/Name` is the file `<folder>/pkg/msg/Name.msg`.
  - A colcon `install/` folder (R337, [ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)). A
    `--msgs DIR` that holds no `<pkg>/msg/` folder stands for `DIR/share` when that folder exists (a merged install, or
    any install prefix), then for each `DIR/<pkg>/share` by package name (an isolated install). A `DIR` with none of
    them stays as given.
  - The built-in database (R335) comes after every folder: `src/roslurk/ros_msgs.json.gz` (`jazzy_msgs.json.gz`
    before `distros`), read once per process at the first type no folder holds. A type a folder holds always comes
    from the folder.
  - From `distros` on the database holds four distributions (R1006,
    [ADR-113](../docs/decisions/ADR-113-one-message-database-for-four-distributions.md)). Its JSON has `schema` 2;
    `distros`, `["humble", "jazzy", "kilted", "lyrical"]`; `packages`, each package name to its `version`,
    `licences` and `urls` per distribution; and `types`, each `pkg/msg/Name` to a list with one entry per distinct
    `.msg` text. An entry has the whole `text` and `in`: each distribution with that text, mapped to the RIHS01 hash
    it gives the type, or null for Humble, which has no hashes. 440 types, 485 texts, 103 253 bytes; from
    R1041 also 256 parts of 128 services and 114 parts of 38 actions, 950 texts and 145 163 bytes in all. From R1079
    also turtlesim's types (`turtlesim` for Humble and Jazzy, `turtlesim_msgs` for Kilted and Lyrical): 840 types,
    980 texts and 147 155 bytes.
  - `builtin_choice(ros_type, hashes)` names the distributions whose text fits the RIHS01 hashes that the topic's
    writers announce, oldest first: those that give the type one of the hashes; with a hash that none gives, the
    newest distribution that holds the type; with no hash, the oldest that holds it. Humble's writers announce no
    hash, and Humble holds 390 of the 440 types, so no hash picks Humble's text for those.
  - `find_definitions(ros_type, msgs, environ, hashes=())` takes the topic's own type from the first distribution of
    that choice, and every nested type the database gives from the same distribution. The `source` text is
    `roslurk's built-in set (DISTROS)`, the chosen distributions capitalised and joined by `, `: `(Humble)`,
    `(Jazzy, Kilted, Lyrical)`, `(Kilted, Lyrical)`.
  - The server passes the `type_hashes` of the topic's tap, and keeps the found definitions by ROS type and hashes.
    A `definitions` message that differs from the last one sent for the type is sent again, so a page that got
    Humble's text before the tap read the writers' hash gets the fitting text within a second.
  - Measured (2026-11-30): of Humble's 390 types, 19 have another layout in Jazzy, `sensor_msgs/msg/Range` among
    them. With the Jazzy-only database the page decoded those with Jazzy's layout, unchecked. Kilted has 3 hashes
    that differ from Jazzy's and Lyrical 8 more; Rolling's 423 hashes are all Lyrical's (S1011); 187 of the 189
    types of the Iron image have a hash the database holds.
  - The database file (R336) is generated, never edited by hand. From `distros` on, `pixi run msgdb` runs
    `tools/build_msgdb.py part DISTRO` in the environments `msgdb-humble`, `msgdb`, `msgdb-kilted` and
    `msgdb-lyrical`, then `merge`. Before, `pixi run -e msgdb msgdb` ran
    `tools/build_msgdb.py` in the `msgdb` environment of `pixi.toml`, which pins 39 RoboStack Jazzy message packages.
    It reads every `share/<pkg>/msg/<Name>.msg` there whole, comments included (a `#` can sit inside a string
    constant), and the hash that `<Name>.json` lists for the type. It stops when a `.json` names a nested type the
    install lacks. It writes gzipped compact JSON with sorted keys and gzip time 0, so the same packages give the same
    bytes: `{"distro": "jazzy", "packages": {conda name: version}, "types": {"pkg/msg/Name": {"hash", "text"}}}`.
    Built 2026-11-23: 418 types in 40 packages, 300 091 bytes of JSON, 87 989 bytes gzipped. The wheel carries it,
    since hatch packs every file under `src/roslurk`.
  - The type comes from the first folder that holds it; that folder is `source`.
  - Each nested type comes from the first folder that holds it. A nested type is a field type that is not a
    primitive (`bool`, `byte`, `char`, `float32`, `float64`, `int8`, `uint8`, `int16`, `uint16`, `int32`, `uint32`,
    `int64`, `uint64`, `string`, `wstring`), with its array and bound marks cut; `pkg/Name` is `pkg/msg/Name`, and a
    bare `Name` is in the same package. Comments and constant lines (`TYPE NAME=VALUE`) add no type.
  - At most 100 types, and a file over 64 KiB is left out.
  - A type in no folder gives `source` null and empty `texts`.
  - The result is kept per type for the life of the server.
  - The type always comes from the snapshot, never from a page message, so a page cannot name a file.
- `serve` options (R316): `--rate-msgs N` (default 5000), `--rate-bytes N` (default 4000000), `--msgs DIR`
  (repeatable), `--no-subscribe`. `--rate-msgs 0` or `--rate-bytes 0` taps no window topic; a selected topic is still
  tapped.
- `budget.py` and `definitions.py` import the standard library and `roslurk.messages`, `roslurk.model` and
  `roslurk.observer` only. `server.py` stays the only importer of `aiohttp`.

### Server for `networks` (R410 to R416)

Specified and built 2026-11-22. The decisions are [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md) (the URL
names the address), [ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md) (`serve` with no `--on`
opens the systems list) and [ADR-063](../docs/decisions/ADR-063-default-port-8767.md) (port 8767, proposed). The
`start` and `refused` shapes are in [SPEC-snapshot.md](SPEC-snapshot.md) (Networks messages); the scan message is in
[SPEC-scan.md](SPEC-scan.md).

| Term | Meaning |
|---|---|
| hub | One observer, its address (None for a fake source's start hub), its snapshot and `seq`, its open sockets with their requests, and its taps. One per address key, which it derives from its address |
| address key | The full form of an address, `format_address(parse_address(text))`, so `77:lo` and `dds:77:lo` share one hub. A fake source's start hub has the key `fake` |
| start hub | The hub of `serve --on`'s address, or of the fake source. It starts with the app and stops at its cleanup |
| opener | The function `serve` passes in. It builds an observer for an address that a page names |
| scanner | The function `serve` passes in. It returns the text of one scan message |

New routes. The routes of Server keep working as they are.

| Route | Response |
|---|---|
| `GET /api/start` | 200, the `start` message |
| `GET /api/scan` | 200, the text of one scan message. 503, plain text `scan is off for this serve`, when there is no scanner. 502, plain text: the scan's error, when the scan failed. From `early-rows`: with `Accept: application/x-ndjson`, a stream of scan messages (R1030) |
| `GET /api/env?on=ADDR` | 200, plain text: exactly what `roslurk env ADDR` prints on standard output. 400, plain text: the message of `parse_address`, or of the `ValueError` that `env` raises on an interface the host lacks |
| `GET /api/snapshot?on=ADDR` | 200, the latest snapshot of the open hub of ADDR's key. 404 when no such hub is open. With no `on`: the start hub's snapshot, as before; 404 when there is no start hub |
| `GET /ws?on=ADDR` | The WebSocket of the hub of ADDR's key. With no `on`: the start hub |

```mermaid
sequenceDiagram
  participant Web as Browser
  participant Srv as Server loop
  participant Scan as Child process: roslurk scan --json
  participant Hub as Hub of dds:77:lo
  Web->>Srv: GET /api/start
  Srv-->>Web: start, address null
  Web->>Srv: GET /api/scan
  Srv->>Scan: start, with --drop-pid of serve
  Scan-->>Srv: scan message, after --seconds
  Srv-->>Web: scan message
  Note over Web: a click on dds:77:lo loads /?on=dds:77:lo
  Web->>Srv: open /ws?on=dds:77:lo
  Srv->>Hub: opener(dds:77:lo), observer.start
  Hub-->>Web: snapshots, rates, samples, as before
  Web->>Srv: close
  Note over Srv,Hub: 10 s with no socket, then observer.stop
```

Rules:

- `make_app(observer, web_dir, *, start=None, opener=None, scanner=None, env=None, linger=HUB_LINGER_SECONDS,
  busy_wait=BUSY_WAIT_SECONDS, throttle=THROTTLE_SECONDS, rates_every=RATES_SECONDS, samples_every=SAMPLE_SECONDS,
  ...)` keeps its other keywords. `busy_wait` came with R433. `throttle`, `rates_every` and `samples_every` are the
  hub's three intervals in s (0.25, 1.0 and 0.1): the tests pass short ones, and `serve` keeps the defaults. `observer` is the start hub's observer, or None when `serve` opens on the systems list.
  `start` is a `messages.Start`. With `start` None, `/api/start` answers `address` `"fake"` for a fake source and
  `dds:D` for a DDS source on domain D, `shell` `"dds:0"`, no interface, `scan` false and `scan_seconds` 10. So every
  older call `make_app(observer)` keeps working.
- The start key is the key of the hub that `make_app` starts with, `dds:0` for `serve --on 0`. It stays the same
  after that hub gives way (R432).
- A socket opens on a hub by these steps, in order (R411):
  1. No `on`: the start key. With no start key: `refused`, reason `no_address`.
  2. `on` equals the start key, `fake` included: the start key.
  3. Else `parse_address(on)`. A `ValueError`: `refused`, reason `bad_address`.
  4. The key names an open hub: that hub.
  5. No opener: `refused`, reason `one_address`.
  6. An open hub with another key holds the same domain: `sources.exclusive_key` of its address equals that of the
     new address, as Cyclone holds one config per domain in a process. Changed 2026-11-23
     ([ADR-067](../docs/decisions/ADR-067-idle-hub-gives-way.md)):
     - It has no socket: it gives way (R432). The server cancels its linger timer, removes it from the registry and
       calls `observer.stop()` at once, then goes on with step 7.
     - It has a socket: the new socket waits until that hub's last socket closes, for at most `BUSY_WAIT_SECONDS`
       = 1.0 s, then runs the steps again from step 4 (R433). If a hub with a socket still holds the domain:
       `refused`, reason `busy` (R412).
  7. Else a new hub with `opener(address)`, started at once. An opener that raises `ValueError`, as on an
     interface the host lacks: `refused`, reason `bad_address`, with the error's message. A new hub on the start
     key is the start hub again: it runs with no socket and does not linger (R432).
- Each hub applies the rules of Server and of Server for `inspect` on its own: the throttle, `seq` from 1, the
  requests, the rounds of `admit`, `rates`, `sample` and `definitions`. A hub sends only to its own sockets.
- A hub other than the start hub stops `linger` s after its last socket closes, with `HUB_LINGER_SECONDS` = 10.0: it
  calls `observer.stop()` and leaves the registry (R413). A socket that names it in that time cancels the stop. A
  hub that waits to stop has no socket, so step 6 stops it at once when a socket names another address on its
  domain (R432). The start hub never lingers; it stops only by giving way, or at the app's cleanup. The app's
  cleanup stops every hub.
- `GET /api/snapshot` with no `on` answers the start hub's text while the start hub is open, and 404 after it gave
  way.
- The caps hold for the whole `serve` (R414). Each round of a hub runs `admit` with caps equal to the `serve` caps
  minus, for each other open hub, the `used.msgs`, `used.bytes` and tap count of its last round, each floored at 0.
  In `rates`, `subscribed` counts the taps of every hub, `used` sums the use of every hub, and `budget` stays the
  `serve` caps. Built as: one `_Ledger`, held by the registry, keeps the use and tap count of each open hub's last
  round, in the order the hubs opened. A hub's `_TapDesk` writes its own after each round and reads what the others
  leave; a hub gives its entry back when it stops. No hub reads another hub's fields.
- The scanner of the `dds` source runs one child process (R415): `scan_command(seconds, os.getpid())`, which is
  `[sys.executable, "-m", "roslurk.cli", "scan", "--json", "--seconds", f"{seconds:g}", "--drop-pid", str(pid)]`,
  with `serve`'s environment, through `asyncio.create_subprocess_exec`. `--drop-pid` keeps `serve`'s own observers
  out of the rows ([SPEC-scan.md](SPEC-scan.md), R405).
  - Exit 0 or 1, with one scan message on standard output: 200 and that text.
  - Any other exit, a standard output that is not one JSON object with `type` `scan`, or no end within
    `seconds + 30` s (the server then kills the child): 502 and the last 20 lines of the child's standard error.
  - While a scan runs, each other `GET /api/scan` waits for it and gets the same answer. The next request after it
    ends starts a new scan. Nothing is kept between scans. Changed by `early-rows`: the server keeps the last
    finished scan in memory (R1031), the child runs with `--stream` and the scanner takes `report` (R1032).
  - With `serve --scan-file PATH`, the scanner returns that file's text at each request and starts no child.
- The `text` of each `refused` reason (R416), after which the server closes the socket with the reason's code:

| Reason | `text` | Code |
|---|---|---|
| `busy` | `domain D is open as HELD in another page` | 4409 |
| `bad_address` | the message of `parse_address`, for example `bad address 'abc': domain must be a number from 0 to 232` | 4400 |
| `no_address` | `this serve opens on the systems list; name an address with ?on=` | 4404 |
| `one_address` | `this serve shows KEY only`, with the start hub's key | 4403 |

- `run(observer, host, port, web_dir, label, **options)` prints `roslurk: LABEL, http://HOST:PORT`. `serve` gives the
  label ([SPEC-cli.md](SPEC-cli.md), R425).
- `server.py` may import `roslurk.address`, and `roslurk.sources` for `exclusive_key`, beside its old imports. It
  imports no `scan` and no `cli`: the observers
  come from the opener, the env text from `env`, the scan from the scanner.

### Server for `doctor` (R518)

Specified 2026-11-23. The decision is [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md): the checks
live once, in `doctor.py`, and `serve` sends their result to the page. The doctor message and every check are in
[SPEC-doctor.md](SPEC-doctor.md).

- Each hub keeps the doctor text of its latest snapshot: `doctor_json(diagnose(snapshot, CHECKS, show_hidden=True),
  snapshot)`. It computes the text once per snapshot whose `seq` it raised, and once for its start snapshot.
- Right after a hub sends a snapshot to its sockets, it sends its doctor text to the same sockets, as one text frame.
- A new socket gets the hub's doctor text right after its first snapshot.
- The server sends every check's findings, `dead-end` and the infrastructure names included. The page picks what it
  shows (R520), so a change of the page's settings needs no message.
- `server.py` imports `roslurk.doctor` and `roslurk.text` for this. Neither loads `cyclonedds` or a ROS package.
- An older page drops the frame: `connection.ts` passes a text frame that no guard knows to no one.

### Server for `release`: the page of an installed roslurk (R902)

Specified 2026-11-30. The decision is
[ADR-101](../docs/decisions/ADR-101-a-build-hook-puts-the-page-in-the-wheel.md), proposed: a wheel carries the built
page as the folder `roslurk/web`, beside `server.py`. How the wheel gets it is R903 in [SPEC-cli.md](SPEC-cli.md).

- `default_web_dir(package) -> Path` picks the web folder of R20 for a `serve` that names none. `package` is the
  folder that holds `server.py`.
  - When `package/web/index.html` is a file, it returns `package/web`. This is an installed wheel.
  - Otherwise it returns `web/dist` two folders above `package`. This is a checkout with an editable install, where
    `pixi run web-build` writes the page.
- `DEFAULT_WEB_DIR` is `default_web_dir` of the server's own folder, read once at import.
- R20 holds as it is: the files route serves that folder, checks for `index.html` on each request, and answers the
  build hint when it is missing. An installed wheel never answers the hint, because a wheel without a page does not
  build (R903).
- Vite writes to `web/dist` as before. No file of `web/` changes.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R902 | **Packaged page** (`release`). Where the folder `web` beside `server.py` holds `index.html`, `serve` SHALL serve the page from that folder. Otherwise `serve` SHALL serve it from `web/dist` of the checkout, as before | F902; the install check of R908 ([SPEC-cli.md](SPEC-cli.md)) | built, passing (2026-11-30) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F902 | a temp folder `site-packages/roslurk/web`, first empty, then with `index.html` | `default_web_dir(site-packages/roslurk)`; then `make_app` on the result and `GET /` | first `web/dist` two folders above `roslurk`, the checkout's place; then `site-packages/roslurk/web`, and `GET /` gives that `index.html`. In the checkout, `DEFAULT_WEB_DIR` is its `web/dist` | R902 |

### The program of a local process: hub and panel (R931 to R933, `release`)

Specified 2026-11-30. The rulings are
[ADR-103](../docs/decisions/ADR-103-local-programs-travel-in-the-snapshot.md) to
[ADR-105](../docs/decisions/ADR-105-program-checked-by-process-name.md), proposed. The `local` section is R921 of
[SPEC-snapshot.md](SPEC-snapshot.md); what roslurk reads and keeps is R924 to R927 of
[SPEC-observer.md](SPEC-observer.md).

**Hub (R931).** A hub takes its processes once: those `make_app(processes=...)` names, else
`host.processes_of(observer)`. It gives them to its `SnapshotFeed`, so each snapshot it numbers, and the start
snapshot, carry the `local` section; and to its `StaleLook`, so the stale look and the programs share one own-host
rule. A replay hub sends the recording's snapshots as they are and reads no `/proc`. `serve` never keeps more than
the program words: it has no `--cmdline`.

**Panel (R932).** `processBlock` in `facts.ts` adds two fields to a process whose program the snapshot keeps:
`exe`, the program's `exe` when it is not null, and `command`, `commandText(argv)` when `argv` is not empty and
differs from `[exe]`. Each field is absent otherwise, so a process with no program compares equal to its facts before
`release` (W301). `commandText` joins
the words as Python's `shlex.join` does: a word of `[A-Za-z0-9_@%+=:,./-]` only stays, an empty word is `''`, and
any other word is put in single quotes with each `'` written `'"'"'`. The panel shows `executable EXE` and
`command WORDS` under the host line, while each is present (`data-testid` `exe` and `command`). A participant with no kept program, on another host
or with none read, shows neither, and no reason: `roslurk show` gives the reason. The panel is the only part of the
page that shows a program; the cards do not change, so the layout does not either.

**Both versions (R933).** `READS.snapshot` of `wire.ts` is `[1, 2]`, and `isSnapshot` takes both. The type
`Snapshot` has `schema: 1 | 2` and `local?: Local | null`: a schema 1 snapshot has no `local`.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R931 | **Programs in the hub** (`release`). Each hub SHALL give its `SnapshotFeed` and its `StaleLook` the same processes, so that every snapshot it numbers carries the `local` section of those processes | F931 | built, passing (F931) 2026-11-30 |
| R932 | **Program in the panel** (`release`). While `panelProcess` is on, the process block SHALL show the `executable` and, when it differs from it, the `command` of a participant whose program the snapshot keeps, and nothing more for any other participant | W932, B932 | built; W932 passing 2026-11-30. B932 written, not run; its three clicks were checked by hand in headless Chrome on the fake server, port 18793 |
| R933 | **Both versions** (`release`). The page SHALL read snapshot schema 1 and 2, and refuse any other | W933, W1, F801 | built, passing (W933, W1, F801) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F931 | `make_app` over a `ManualObserver`, `processes` = `Processes("fake-host", alive, read)` with a `read` table that holds the talker's PID; the first frame of `scenario_small.json` | `GET /api/snapshot` before and after the frame; one stale look | first `local` is `{"host":"fake-host","programs":[]}`; then one program, the talker's; the stale look read the same `Processes` | R931 |
| W932 | `cardSnapshot()` with a `local` section on `robot` that keeps `P1` (C++: `argv` equal to `[exe]`) and `P2` (Python: `exe` `/usr/bin/python3.12`, `argv` the interpreter and a script with a space in its path); then `panelProcess` off; then `commandText` of `['a', '', "it's", 'x y']` | `nodeFacts` of `/ctrl/manager` and of `/viz`; the process card `P3` | P1: `exe` set, no `command`; P2: `exe` and `command` `/usr/bin/python3 '/opt/my nodes/viz'`; P3: neither field; with the setting off no process block; `a '' 'it'"'"'s' 'x y'` | R932 |
| W933 | a snapshot of schema 1 with no `local`; of schema 2 with `local` null; of schema 2 with a section; of schema 3 | `isSnapshot` | true, true, true, false | R933 |
| B932 | the inspect server on port 8797, whose scenario's `programs` keep the talker and the listener and drop `/robot/viz` | click `node:/demo/talker`, then `node:/demo/listener`, then `node:/robot/viz` | `executable /opt/ros/jazzy/lib/demo_nodes_cpp/talker` and no `command`; `command /usr/bin/python3 /opt/ros/jazzy/lib/demo_nodes_py/listener` and no `--ros-args`; neither word for `/robot/viz`. Written, not run: the browser tests belonged to another builder that day | R932 |

### Server for `timeline` (R807 to R812)

Specified 2026-11-29 on the owner's answers ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md),
[ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md),
[ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)); built 2026-11-30 (Tasks 158, 165, 167 and 169). The history,
the `history` message and the recording lines are in [SPEC-snapshot.md](SPEC-snapshot.md) (R801 to R806). The change
record is `trace`'s (R711 to R714 there).

**History in the hub (R807).** Each hub holds one `feed.History`. When a flush raises `seq`, the hub adds the
snapshot, its wire text and the wall-clock time of the flush. `serve --history N` sets the count for every hub
(default 1000; 0 keeps none); the byte cap is 128 MB. The history ends when its hub stops
([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md)): the start hub of
`serve --on ADDR` runs for the whole run unless it gives its domain away
([ADR-067](../docs/decisions/ADR-067-idle-hub-gives-way.md)), and a hub that a page names runs while a page shows it
and 10 s more.

**History on the socket (R808).**

- A new socket gets the `history` message right after its first snapshot frame and doctor frame.
- After each later snapshot frame and its doctor frame, every socket of the hub gets one `changes` message: the
  entry's changes with nothing hidden, its `seq` and its time. The page picks what it shows, as it does for the
  doctor message.
- With `--history 0` the hub sends neither.
- An older page drops both frames, as it drops any text frame it does not know.

**A past snapshot and its findings (R809).** `GET /api/snapshot?on=ADDR&seq=N` answers the wire text of the kept
entry `N` of that address's hub, and 404 when the history does not hold it. With no `seq` it answers the newest
snapshot, as today (`src/roslurk/server.py:610-614`). `GET /api/doctor?on=ADDR&seq=N` answers the doctor message of
the same snapshot, computed on request: every check, infrastructure names included, as the hub's own doctor frame.

**Stale participants (R810, [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)).** Once per second,
with the rates round, each hub looks at every participant of its newest snapshot whose `host` is this host's name
and whose `pid` is known:

- `host.pid_alive(pid)` says whether `/proc/PID` exists. On a host with no `/proc` it always says true.
- A participant whose PID was alive at one look is *trusted*.
- A trusted participant whose PID is not alive is *stale*. The hub notes the time it first saw that, with the ids
  of the nodes the participant claims and its process label.
- A participant that leaves the snapshot leaves both sets. Its note stays while the history holds an entry older
  than it.

When the stale set changes, and to a new socket when a note or a stale participant exists, the hub sends one `stale`
message, written by `messages.stale_json`: `type` `stale`, `schema` 1, `source`, `participants` (the ids that are
stale now, sorted) and `notes` (objects with `time`, `participant`, `nodes` and `label`, oldest first). No other
command checks a PID.

Built as (2026-11-30): `stale.py` holds `Processes` (a host name and an `alive(pid)` check), `Note` and `StaleLook`,
whose `look(snapshot, now, oldest)` gives whether the set or the notes changed. `host.pid_alive` and
`host.local_processes` read this host. Each hub looks every `rates_every` s in a loop of its own and checks the
processes that `make_app(processes=...)` names, else its observer's `processes`, else this host's. `FakeObserver`
carries `fake-host` and the scenario's `ended` section: `{"PID": seconds after start}`. A new socket gets `stale` after
its `history` message.

**Record (R811, [ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md)).**
`serve --on ADDR --record FILE` writes a recording of the start hub: the `recording` line when the hub starts, then
one `frame` line per snapshot the hub numbers, flushed at once.

- `--record` with no `--on`, with a fake source or with `--from` ends with exit 2 and one line.
- A `FILE` that exists ends with exit 2: `FILE exists; name a new file`. roslurk never overwrites a recording.
- When the start hub gives its domain away, the recording stops and one line on standard error says so.

**Replay (R812).** `serve --from FILE` opens no observer and no scan. Its start hub reads the file with
`feed.read_recording`, fills its history with each frame at the frame's time, and holds the last frame as its
snapshot. The page opens on that last frame as a past view with no live graph (R822). The hub's input is then "a
source of snapshots", not only raw graphs: item P2 of
[../docs/research/groundwork/audit-python.md](../docs/research/groundwork/audit-python.md). This step alone needs
that change.

Built as (2026-11-30): `make_app(record=FILE)` gives the start hub a `_Recorder`, which creates the file when the hub
starts and writes one `frame` line per flush that raises `seq`, at the history's time, flushed at once.
`make_app(replay=(line, frames))` gives the start hub a `_Replay` in place of an observer, at the recording's address
(`fake` when it names none), and `_Hub.replay` fills the history with every frame. A replay's pages get the file's
`recording` line after the `history` message; the page then shows no `live` and its status bar says
`replay: ADDRESS recorded from TIME DATE`. `cli.read_replay` reads the file before `serve` listens.

Which parts of the audit's P2 and P16 this slice needs:

| Item | Needed? | Why |
|---|---|---|
| P2, the hub takes snapshots | Only for R812 | The history itself reads the snapshots the hub already builds |
| P16, a hub's start and stop off the event loop | No | It smooths an address switch. The history does not change that path |
| P16, the flush on the event loop | Measure first | One flush is 29.2 ms on the 300-node scenario; the history adds a pack and a diff, 3.7 ms in spike 7. C802 records the sum inside `serve`. Over 50 ms, the pack and the diff move to a thread, or R726's index trims the doctor message |

### Server for `release`: what reaches it (R951 to R961)

Specified 2026-11-30 on the findings of the security review before the first public release. The decisions are
[ADR-106](../docs/decisions/ADR-106-serve-answers-only-its-own-origin.md) (who may ask),
[ADR-108](../docs/decisions/ADR-108-a-slow-page-gets-the-newest-frames.md) (a slow page), both proposed. `serve` has no
login: whoever reaches the port reads the graph and can name topics. These checks keep out the pages of other sites
in the same browser, and bound what one page or one request can make `serve` hold.

**Who may ask (R951, R952).** One aiohttp middleware runs before every route.

- `make_app(..., host=None, port=None)` takes the bind host and port; `run` passes both. The allowed `Host` values
  are `127.0.0.1:PORT`, `localhost:PORT`, `[::1]:PORT` and `HOST:PORT` for the `--host` value HOST (an IPv6 literal
  in brackets). PORT is the `port` argument; with none, or 0, it is the local port of the request's connection. The
  host part compares without case. A `Host` with no port stands for port 80.
- With a wildcard `--host`, `0.0.0.0` or `::`, a `Host` whose host part is an IP address literal (IPv4, or IPv6 in
  brackets) passes too, with PORT.
- Any other `Host`, or none: 403, plain text `roslurk: refused: the Host header names no address this serve listens
  on`, followed from R974 by the sentence that names the two ways in.
- `GET /ws`: an `Origin` header that is not `http://` plus the request's `Host`, compared without case: 403, plain
  text `roslurk: refused: a WebSocket from another origin`, before the handshake. A request with no `Origin` passes:
  every browser sends one on a WebSocket handshake.
- `GET /api/*`: a `Sec-Fetch-Site` header other than `same-origin` or `none`: 403, plain text `roslurk: refused: a
  request from another site's page`. A request with no such header passes.
- The page's files take the `Host` check only.
- The dev mode, `npm run dev`: `web/vite.config.ts` proxies `/api` and `/ws` to `http://127.0.0.1:8767` with
  `changeOrigin`, so the backend reads its own `Host`. On a WebSocket it sets `Origin` to the backend's origin only
  when the browser's `Origin` is the dev server's own (`http://` plus the dev server's `Host`); any other `Origin`
  passes unchanged, and the backend refuses it.

**Warning on a network bind (R953).** After the ready line, `run` prints on standard error, when `--host` is not
`localhost` and not a loopback address (`127.0.0.0/8`, `::1`):
`roslurk: serve listens on HOST with no login; anyone who can reach port PORT can read the graph and subscribe to its
topics`. A host name other than `localhost` counts as not loopback.

**Socket limits (R954).** Each `/ws` socket is a `web.WebSocketResponse(max_msg_size=PAGE_TEXT_MAX,
heartbeat=HEARTBEAT_SECONDS)`: frames from a page of at most 256 KiB (`messages.PAGE_TEXT_MAX`, the cap that
`read_page_message` applies), and a ping every 30 s. A larger frame closes the socket with code 1009 (message too
big). A peer that does not answer a ping within 15 s is dropped. `make_app(heartbeat=...)` lets a test pass a short
interval.

**A slow page (R955, [ADR-108](../docs/decisions/ADR-108-a-slow-page-gets-the-newest-frames.md)).** Each socket has
one outbox, and one task sends its frames, in order, one at a time.

- A frame of a kept kind replaces the waiting frame of its kind, in that frame's place: `snapshot`, `doctor`,
  `rates`, `stale`, and `definitions` per ROS type.
- `history`, `changes` and `recording` frames are never replaced and never dropped.
- When a `changes` frame would make more than `CHANGES_BACKLOG` = 100 wait, the server empties the outbox, takes no
  more frames into it, and closes the socket with code 1013 and the message `slow reader`. The page reconnects 2 s
  later and gets snapshot, doctor and `history`.
- A new socket puts its first frames into the outbox in the order of R808 and R810: snapshot, doctor, `history`,
  `stale`, `recording`.
- Samples keep R314: one sample send in flight per page, later samples skipped.
- When the socket closes, its outbox is emptied and its task ends.

**Static paths (R956).** A path that `Path.resolve` or `is_file` cannot read, such as one with a NUL character
(`/%00`), gets 404, as a missing file does. Before, the `ValueError` gave 500.

**Response headers (R957).** Every response, a refusal and a file included, carries:

| Header | Value | On |
|---|---|---|
| `X-Content-Type-Options` | `nosniff` | every response |
| `Content-Security-Policy` | `CSP` below | every response |
| `Cache-Control` | `no-cache` | `index.html` (served for `/` and `/index.html`) and every `/api/*` answer |

`CSP` is `default-src 'self'; base-uri 'none'; object-src 'none'; form-action 'none'; frame-ancestors 'none'`.
`'self'` covers the page's module scripts, its stylesheet, the ELK worker file and the WebSocket to the same host and
port. React sets inline styles through the style object, which a policy does not restrict, so `style-src` needs no
`'unsafe-inline'`. B952 checks in Chrome that the page raises no policy violation. The hashed files under `/assets/`
get no `Cache-Control`: their names change with their content.

**Refusal texts (R958).** `parse_address` echoes at most the first 200 characters of the text it names
(`address.ECHO_MAX`, the cap of `refused`'s `address` field); an unknown transport, a prefix of the text, is echoed
within the same 200. A domain of more than three digits, leading zeros aside, is refused before `int` reads it:
Python refuses an integer string of more than 4300 digits with a message of its own. `refused_json` cuts `text` to 400 characters
(`messages.REFUSED_TEXT_MAX`), and `GET /api/env` cuts its 400 text the same way, since an opener's or `env`'s error
names the interface entries the page sent.

**Definitions (R959).** `definitions._read` treats a `ValueError`, such as a NUL in a type name that a writer
announced, as a file it cannot read: it tries the next folder, then the built-in set. Before, the `ValueError` ended
the socket's handler.

**Decode (R960).** Before the decoder takes a sequence count from a message's bytes, `decode.ts` checks it against
the bytes left after the reader's position: each element takes at least one byte. A larger count fails the decode with
the text `sequence of N elements in M bytes`, before any array is allocated. The panel shows that text as it shows
any decode error. Built as: `decode.ts` wraps `CdrReader.prototype.sequenceLength` of `@foxglove/cdr` once, at import;
`MessageReader` of `@foxglove/rosmsg2-serialization` reads every sequence count through it. `package.json` names
`@foxglove/cdr` 3.5.1, the version the lock file already held.

**Ignore patterns (R961).** `doctor.ts` matches a name against a pattern of the URL's `ignore` without a RegExp. It
reads the pattern once into tokens: one character, `?`, a bracket set (the rules of before: `!` negates, `a-z` is a
range, a reversed range matches nothing, a `[` with no closing `]` is a plain character) and `*`. It matches by the
two-pointer wildcard algorithm, which returns to the last `*` only: at most name length times pattern length steps.
The name rule of `nameMatches` stays: a pattern with a leading `/` matches the whole name or its subtree, any other
pattern matches anywhere.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R951 | **Host check** (`release`). If a request's `Host` is not one of the allowed values of Design, then the server SHALL answer 403 and SHALL NOT run the route | F951 | built, passing (F951) 2026-11-30 |
| R952 | **Own origin** (`release`). If a `/ws` request carries an `Origin` other than `http://` plus its `Host`, or an `/api/*` request a `Sec-Fetch-Site` other than `same-origin` or `none`, then the server SHALL answer 403 | F952, B951 | built, passing (F952, B951) 2026-11-30 |
| R953 | **Network bind warning** (`release`). When `--host` is not `localhost` and not a loopback address, `serve` SHALL print one ASCII `roslurk: ` line on standard error that says anyone who can reach the port can read the graph and subscribe | F953 | built, passing (F953) 2026-11-30 |
| R954 | **Socket limits** (`release`). Each `/ws` socket SHALL take frames of at most 256 KiB and SHALL send a ping every 30 s | F954 | built, passing (F954) 2026-11-30 |
| R955 | **Slow page** (`release`). A socket SHALL hold at most one waiting frame of each kept kind, the newest; if more than 100 `changes` frames would wait, then the server SHALL close the socket and SHALL NOT drop a `changes` frame of an open socket | F955 | built, passing (F955) 2026-11-30 |
| R956 | **Unreadable path** (`release`). If the files route cannot read a path, then it SHALL answer 404 | F956 | built, passing (F956) 2026-11-30 |
| R957 | **Headers** (`release`). Every response SHALL carry `X-Content-Type-Options: nosniff` and the CSP of Design; `index.html` and every `/api/*` answer SHALL carry `Cache-Control: no-cache` | F957, B952 | built, passing (F957, B952) 2026-11-30 |
| R958 | **Refusal texts** (`release`). An address error SHALL echo at most 200 characters of the address, and a `refused` text and a 400 text of `/api/env` SHALL hold at most 400 characters | F958 | built, passing (F958) 2026-11-30 |
| R959 | **Unreadable type name** (`release`). If a type name gives `ValueError` on a file path, then `find_definitions` SHALL treat it as a file it cannot read | F959 | built, passing (F959) 2026-11-30 |
| R960 | **Sequence counts** (`release`). If a sequence count in a sample is larger than the bytes left, then the page SHALL fail the decode before it allocates the sequence | W951 | built, passing (W951) 2026-11-30 |
| R961 | **Ignore matcher** (`release`). The page SHALL match an `ignore` pattern without backtracking past the last `*`, by the same rules as before | W952 | built, passing (W952) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F951 | `make_app` with no `host`, then with `host="0.0.0.0", port=P`, then `host="10.1.2.3"`; a raw request per `Host` | `GET /api/start` with `Host` `127.0.0.1:P`, `LOCALHOST:P`, `[::1]:P`, `evil.test:P`, `127.0.0.1:1`, none; with the wildcard also `192.168.1.5:P` and `robot.local:P`; with `10.1.2.3` also `10.1.2.3:P` and `192.168.1.5:P` | 200 for the loopback names on P; 403 and the text for `evil.test`, another port and none; the IP literal passes only with the wildcard; `10.1.2.3:P` passes with that host | R951 |
| F952 | the app of F16 | open `/ws` with `Origin` `http://127.0.0.1:P`, with `http://evil.test`, with none; `GET /api/snapshot` with `Sec-Fetch-Site` `same-origin`, `none`, `cross-site`, `same-site`, none | a snapshot; 403; a snapshot; 200, 200, 403, 403, 200 | R952 |
| F953 | `server.run` with `web.run_app` replaced by a stub | `run` with host `127.0.0.1`, `localhost`, `::1`, `0.0.0.0`, `192.168.1.5` | no warning for the first three; one ASCII `roslurk: ` line on standard error naming the host and the port for the last two | R953 |
| F954 | `make_app(heartbeat=0.05)` | open `/ws` with `autoping=False`; read; then send a 300 KiB text frame | a PING frame within 0.5 s; then the socket closes with code 1009 | R954 |
| F955 | an outbox over a socket stub whose sends wait until the test lets them go | put snapshot 1, doctor 1, `changes` 1, snapshot 2, rates 1, rates 2, `history`, doctor 2; let go. Then put 101 `changes` frames with the stub held | sent in order: snapshot 1 (already in flight), snapshot 2, doctor 2, `changes` 1, rates 2, `history`; then the stub's `close` with 1013 and no further send. And through the app: a page that reads nothing while 101 snapshots change gets a close with 1013, and its next socket gets `history` | R955 |
| F956 | the app of F20 with `index.html` | `GET /%00`, `GET /a%00b.js` | 404 each | R956 |
| F957 | the app of F20 with `index.html` and `assets/x.js` | `GET /`, `/index.html`, `/assets/x.js`, `/api/start`, `/api/snapshot`, and a refused `Host` | `nosniff` and the CSP on all; `no-cache` on `/`, `/index.html` and both `/api` answers; none on the asset | R957 |
| F958 | `parse_address` of a 5000-character bad text; `refused_json` of a `Refused` with a 5000-character text; `/api/env?on=` a 5000-character address with unknown interfaces | read the messages | the error names at most the first 200 characters; the `refused` text holds 400 characters; the 400 text holds at most 400 | R958 |
| F959 | a `share/` folder | `find_definitions("pkg/msg/A\x00B", ...)`; then a type the folder holds | source null and empty texts, no exception; the second type still found | R959 |
| W951 | a definition `uint8[] data`, `float64[] values` and `string[] names`; samples whose count is 2^32 - 1, then the bytes left plus 1, then exactly the bytes left | `decodeSample` | `ok: false` with `sequence of 4294967295 elements in` for the first two, in under 50 ms; the last decodes or fails on its element bytes | R960 |
| W952 | a 200-character name of `a`s; the patterns `*a*a*a*a*a*a*a*a*a*a*a*b`, `/` plus 30 `*a`, and the matcher tests of before | `nameMatches` | false, each in under 50 ms; every earlier case gives its earlier answer | R961 |
| B951 | the big server (port 8798); a page of another origin that the test serves itself from a Node HTTP server on `127.0.0.1` and a free port, with no policy of `serve`'s (the policy of R957 alone would block the script below; a page that Playwright fulfils gets no local address, and Chrome then blocks its requests to `127.0.0.1`) | the page's script opens `ws://127.0.0.1:8798/ws` and fetches `http://127.0.0.1:8798/api/snapshot` in `no-cors` mode | the socket closes and never opens; the fetch's response, as Playwright reads it, has status 403. Without R952 the socket opens and the response is 200 | R952 |
| B952 | the small and the inspect servers | listen for `securitypolicyviolation` events and console errors; open `/`, draw, open a topic's panel until a message shows, open settings, the minimap and the topic table | no violation and no console error that names the Content Security Policy | R957 |

### Release audit: server and page (R974 to R976, R982, R983, `release`)

Specified 2026-11-30, on the findings of an independent audit of the merged release branch. The command-line findings
are R971 to R973, R977 to R981 and R984 to R986 in [SPEC-cli.md](SPEC-cli.md). The ruling on definitions is
[ADR-117](../docs/decisions/ADR-117-the-announced-hash-picks-among-every-source.md), proposed.

**The refused `Host` says what to do (R974).** With `--host 0.0.0.0`, a browser that opens `http://robot.local:8767`
sends `Host: robot.local:8767`, which R951 refuses: a host name is what DNS rebinding sends. The check stays. The 403
text says what to do:

```text
roslurk: refused: the Host header names no address this serve listens on. Open the page by the machine's IP address, or start serve with --host set to the name in the address bar
```

**A bounded `seq` (R975).** `GET /api/snapshot?seq=N` and `GET /api/doctor?seq=N` read `N` only when it is at most 20
decimal digits, as `split_host` bounds a port: Python refuses to read an integer of more than 4300 digits, and a
longer `seq` answered 500. A longer or non-decimal `seq` answers 404, as a `seq` the history does not hold.

**A recording roslurk cannot read says why (R976).** `feed.recording_lines(path)` reads a recording's lines, and
unpacks the file first when it starts with the gzip bytes `1f 8b`, so `serve --from run1.ndjson.gz` reads what `gzip`
wrote. `feed.read_recording` and `cli.read_replay` read through it. Each fault names its line:

| Line | Fault | Text after `PATH: ` |
|---|---|---|
| 1 | not a `recording` line | `line 1 is not the recording line of roslurk serve --record` |
| 1 | a `recording` line of a schema this roslurk does not read | `line 1 is a recording of schema N; this roslurk reads schema 1; a newer roslurk wrote it` |
| 1 | an `address` that is not null and not an address `parse_address` takes | `line 1 names a bad address: ERROR`, the error cut to 200 characters |
| N | a `frame` line of a schema this roslurk does not read | `line N is a frame of schema M; this roslurk reads schema 1` |
| N | any other line that is not a whole frame, but the last | `line N is not a whole frame` |

`cmd_serve` prints `roslurk: cannot read a recording from PATH: TEXT` and exits 2, before `serve` listens.

**The replay's axis (R982).** The strip's axis runs from the oldest entry's time to `timeline.axisEnd(now, newest,
marks, viewed, replay)`. On a page of a live system that is the latest of now, the last mark's time and the viewed
entry's time, as before. On a page of `serve --from FILE` it is the latest of the newest entry's time, the last
mark's and the viewed entry's, with no now: a recording made last week otherwise drew every mark on the axis's first
pixel. The page passes the strip `newest` and `replay` (a `recording` message came); it still redraws once a second.

The live axis of an hour-long history still draws marks that lie within about 25 s of each other on one 7 px place;
the topmost takes the click, and the arrow keys reach every entry. A rule for that is open (Task 244).

**A one-line status bar (R991).** The status bar is one flex row, 32 px high. The state and the counts wrapped into
two and three lines in a window under about 1200 px wide, and at any width once a topic was selected, since the
selection text took room from them; the lines above and below the first were cut off. Now no part of the bar wraps.
The selection text has no width of its own: it takes the room the other parts leave, and ends in an ellipsis. In a
window too narrow for the other parts, the counts are cut short with an ellipsis. Under about 920 px the counts are
gone and the tools on the right leave the window; a layout for such a window is Task 263.
Changed 2026-12-01 with the theme button of R1048, which made the bar full at 1100 px: the bar's 16 px gap before the
selection is a margin inside it (`margin-left: -16px` on the selection, `16px` on its first child). Before, a
selection in a full bar took that gap from the counts, and B991 failed by 16 px.

**Definitions by the announced hash (R983, [ADR-117](../docs/decisions/ADR-117-the-announced-hash-picks-among-every-source.md)).**
`find_definitions(ros_type, msgs, environ, hashes)`:

- With no hash, it returns one candidate as before: each type from the first folder that holds it, the `--msgs`
  folders first, then the `share/` folders of `AMENT_PREFIX_PATH`, then the built-in set.
- With a hash, it builds one candidate per source that holds `ros_type`, in this order: each `--msgs` folder; the
  built-in set, when `builtin_match(ros_type, hashes)` names a distribution that gives the type one of the hashes;
  each `share/` folder of `AMENT_PREFIX_PATH`. A folder's candidate takes each type from that folder first, then by
  the order with no hash. The built-in candidate takes the type from the matching distribution, and each nested type
  from a `--msgs` folder that holds it, else from the same distribution; it never reads `AMENT_PREFIX_PATH`. When no
  source holds the type, the one candidate is the built-in set's `builtin_choice`, as before.
- It keeps the first 4 candidates whose texts differ: a later candidate with the texts of an earlier one could not
  match where that one did not. The first is `source` and `texts` of `Definitions`; the rest are `others`, each a
  `Texts(source, texts)`.

`definitions_json` writes `others` as a list of `{"source", "texts"}` objects and the message is schema 2. The page
reads 1 and 2 (`wire.READS`). `DefinitionStore.choose` tries the server's candidates in order, then the page's bundle,
with `pickDefinition`, which takes the first whose type hash equals the announced one; the panel names the source of
the candidate it took. With no announced hash the page takes the first candidate, unchecked, as before.

| Sources that hold the type, in `serve`'s order | Writer's hash | Candidates sent | The page decodes with |
|---|---|---|---|
| `AMENT_PREFIX_PATH` (Humble's text), built-in (Jazzy's text has the hash) | Jazzy's | built-in (Jazzy), Humble's folder | built-in (Jazzy) |
| the same | none | Humble's folder | Humble's folder, unchecked |
| `--msgs` (an old text), built-in (Jazzy's has the hash) | Jazzy's | `--msgs`, built-in (Jazzy) | built-in (Jazzy) |
| `--msgs` (a text with the hash), built-in | Jazzy's | `--msgs`, built-in (Jazzy) | `--msgs` |
| `--msgs` (an old text), `AMENT_PREFIX_PATH` (a text with the hash), not in the built-in set | its own | `--msgs`, the folder | the folder |

#### Requirements and tests of the release audit (server and page)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R974 | **The refused `Host` says what to do.** The 403 for a `Host` that R951 refuses SHALL say to open the page by IP address or to pass the name as `--host` | F974 | built, passing (F974) 2026-11-30 |
| R975 | **A bounded `seq`.** A `seq` of more than 20 characters SHALL answer 404 on `/api/snapshot` and `/api/doctor` | F975 | built, passing (F975) 2026-11-30 |
| R976 | **A recording roslurk cannot read says why.** `read_recording` SHALL read a gzip file, SHALL name the schema of a `recording` or `frame` line it does not read, and SHALL refuse a bad address in line 1, each with the text of Design | F976 | built, passing (F976) 2026-11-30 |
| R982 | **The replay's axis.** On a page of `serve --from FILE` the strip's axis SHALL end at the newest entry's time, not at now | W982, B982 | built, passing (W982, B982) 2026-11-30; B982 failed with the live rule |
| R983 | **Definitions by the announced hash.** With an announced hash, the server SHALL send the candidates of Design in order, and the page SHALL decode with the first whose hash matches; with no hash, both SHALL keep the order of R335 and R1006 | F983, W983 | built, passing (F983, W983) 2026-11-30 |
| R991 | **A one-line status bar.** No part of the status bar SHALL wrap into a second line. The selection text SHALL take only the room the other parts leave. When the window is too narrow for the other parts, the counts SHALL end in an ellipsis; at 960 px the `fit` button SHALL still end inside the window | B991 | built, passing (B991) 2026-11-30. B991 failed with the old rule: one part of the bar was 34 px high in a window 1100 px wide. Under about 920 px the tools leave the window (Task 263). From R1053 (13 px UI text) in the default font `mono`, a bar under 1068 px draws the search field 60 px wide, so B991 still passes at 960 px (Task 275) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F974 | `make_app(host="0.0.0.0", port=P)` | `GET /api/start` with `Host: robot.local:P` | 403; the text names `IP address` and `--host`; `Host: 10.0.0.5:P` answers 200 | R974 |
| F975 | a hub with history entries 1 and 2 | `GET /api/snapshot?seq=` and `/api/doctor?seq=` with 5000 nines | 404 both, not 500 | R975 |
| F976 | recordings: one written by `serve --record`, packed with `gzip`; one whose line 1 has schema 9; one whose line 1 names `dds:999`; one with a frame of schema 9 | `read_recording` each; `main(["serve", "--from", F])` for the bad address | the gzip file gives the frames of the plain one; the texts of Design; 2 and one line | R976 |
| W982 | entries at T, T+60 and T+180; a now one week later | `axisEnd` for a replay and for a live page; `place` of each mark | replay: T+180, the marks at 33 % and 100 %; live: now | R982 |
| B982 | `serve --from tests/fixtures/recording_old.ndjson` on port 8792: four frames of `scenario_small.json` 60 s apart in May 2026 | open the page; read each mark's left; click the first mark (from R1049 the second, whose own frame lacks the late node) | three marks at three places; after the click the status bar reads `not live:` and no card names `/demo/late_node` | R982 |
| F983 | Humble's text of `control_msgs/msg/SingleDOFState` in an `AMENT_PREFIX_PATH` folder and in a `--msgs` folder; Jazzy's hash of it; a made-up hash | `find_definitions` with each source and hash | the candidates of the table of Design, in order; with no hash the folder's text alone | R983 |
| W983 | a `definitions` message whose first candidate is `int32 data` and whose `others` holds `string data`, both `std_msgs/msg/String`; the announced Jazzy hash of `String` | `DefinitionStore.pick` | the second candidate, `fromServer` true, its source; with no hash, the first | R983 |
| B991 | the server on port 8797, a window 1100 px wide; then 960 px wide | read the box of each part of the status bar; click the `/chatter` row of the talker; read them again | each part is at most 24 px high and `fit` ends inside the window, before and after the click; the counts are as wide after the click as before; at 960 px the counts' text is wider than their box, and `fit` still ends inside the window | R991 |

### Definitions of services and actions (R1040 to R1043, `release`)

Specified 2026-12-01, on the owner's report that `/move_action` shows no definition. The ruling is
[ADR-129](../docs/decisions/ADR-129-definitions-of-services-and-actions.md), proposed.

**Parts.** `definitions.PARTS` lists the parts of each kind with the type whose hash the endpoints announce, and
`part_types(ros_type)` names them; it is empty for a message type:

| Type | Part, as shown | Part's type | Type whose hash the endpoints announce |
|---|---|---|---|
| `pkg/srv/X` | `request` | `pkg/srv/X_Request` | the same |
| `pkg/srv/X` | `response` | `pkg/srv/X_Response` | the same |
| `pkg/action/X` | `goal` | `pkg/action/X_Goal` | `pkg/action/X_SendGoal_Request` |
| `pkg/action/X` | `result` | `pkg/action/X_Result` | `pkg/action/X_GetResult_Response` |
| `pkg/action/X` | `feedback` | `pkg/action/X_Feedback` | `pkg/action/X_FeedbackMessage` |

**Lookup (R1040).** In a folder, a part is a section of `<folder>/pkg/srv/X.srv` or `<folder>/pkg/action/X.action`,
split at each line that is exactly `---`, as rosidl splits it. A file with another number of sections is passed over.
A bare nested name is `pkg/msg/Name`. The order of the sources and the rules on hashes are those of R335, R983 and
R1006.

**Database (R1041).** `tools/build_msgdb.py` also reads every `srv/*.srv` and `action/*.action` of the packages. A
part's entry holds its section's text and the hash of the fourth column above, which the `.json` of its file lists;
null for Humble. It stops on a file with another number of sections. `std_srvs` joins the packages.

**Asking (R1042).** `RawEndpoint.type_hash` is the RIHS01 hash the endpoint announces, or None.
`assemble.announced_hashes(raw)` maps each endpoint's ROS type to the hashes announced for it, sorted. On
`define {ros_type}` the server sends one `definitions` message per part, with the candidates of R983 for the hashes
of the part's announced type. It sends nothing when no service and no action of its snapshot has that type. A
`define` opens no tap and does not make the page one that gets `rates`.

**Panel (R1043).** While `panelType` is on, an action's panel ends with one block per part of its first type, named
`goal`, `result` and `feedback`: the part's type, where its definition came from, and its tree, with each nested type
a fold closed at the start. A part with no field says `no field`. In a node's panel each entry of `serves` and `calls` is a closed fold; open, it holds the blocks
`request` and `response` of each of the service's types. The page sends `define` when a block first draws, and again
after each reopen of the socket. With `panelType` off, both look as before.

#### Requirements and tests of services and actions

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1040 | **Lookup of a part.** `find_definitions` SHALL find a part's text and its nested types in the folders' `.srv` and `.action` files and in the built-in database, by the rules of Design | F1040 | built, passing (F1040) 2026-12-01 |
| R1041 | **Parts in the database.** The database SHALL hold the parts of every `.srv` and `.action` file of its packages, `std_srvs` among them, with the hash Design names | F1041, F320, S308, S1011, S1040 | built, passing (F1041, F320, S308, S1011, S1040) 2026-12-01 |
| R1042 | **Asking.** On a `define` of a type of its snapshot the server SHALL send one `definitions` message per part, picked by the hashes the endpoints announce, and SHALL send nothing for any other type | F1042, F1043, F1044, S1040 | built, passing (F1042, F1043, F1044, S1040) 2026-12-01 |
| R1043 | **Panel.** The page SHALL draw an action's and a service's parts as Design says, and SHALL send `define` again after a reopen | W1040, W1041, B1040 | built, passing (W1040, W1041, B1040) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1040 | a temp `share/` folder with a `.srv`, an `.action` with a nested message, and a `.srv` with no `---` | `part_types`; `find_definitions` of each part; of `pkg/srv/X` itself | each part's own section, the nested message, `source` the folder; nothing for the file with no `---` nor for `pkg/srv/X` | R1040 |
| F1041 | the database | the parts of `moveit_msgs/action/MoveGroup`, `moveit_msgs/srv/GetPositionIK`, `std_srvs/srv/Trigger`; `nav2_msgs/action/NavigateToPose_Result` by the announced hash | each held with its nested types; Humble's and Jazzy's text of the result differ, and Jazzy's announced hash picks Jazzy's | R1041 |
| F1042 | a raw graph with endpoints of one service and one action, with and without hashes | `announced_hashes`; `assemble` | the hashes by ROS type, sorted; the snapshot equals that of the same graph with no hash | R1042 |
| F1043 | page texts | `read_page_message` of a `define`, and of ones with no `ros_type`, an empty, a long and a non-string one | `Define`; None for the others | R1042 |
| F1044 | a hub whose graph holds an action and a service, its feedback endpoint announcing Jazzy's hash | `define` of the action, of the service and of a type not in the graph | three and two `definitions`, the feedback from Jazzy's text; none for the third; no `rates` | R1042 |
| W1040 | the types of an action, a service and a message; the texts of `std_srvs/srv/Trigger_Request` | `partTypes`; `definitionsFromTexts` and `typeTree` | the parts by name; none for the message; a tree with no field | R1043 |
| W1041 | `PageRequests` | `define` twice, then `resend` | each `define` sent at once, and each type once more on the resend, before `inspect` | R1043 |
| B1040 | `scenario_services.json` on port 8789: a node that serves `/get_ik` (`moveit_msgs/srv/GetPositionIK`) and the action `/move_action` | click the action's row; click the node's card and open the fold; the same with `panelType=false` | `goal`, `result`, `feedback` in one window, with `request moveit_msgs/msg/MotionPlanRequest` folded; `request` and `response` only after the click; no fold and no part | R1043 |
| S1040 | bench domain 71: the Fibonacci action server on Cyclone DDS, the talker on Fast DDS | `serve --on 71`; `define` of `rcl_interfaces/srv/DescribeParameters`; then an observer reads the endpoints | `definitions` of the request and the response, `source` `roslurk's built-in set (Jazzy, Kilted, Lyrical)`; each service and action endpoint of both vendors has a RIHS01 `type_hash` | R1041, R1042 |

### Topic table, theme and mark click (R1045 to R1049, `release`)

Specified 2026-12-01 on the owner's asks: the topic table opens by default, filters its own rows and takes a dragged
height; a button in the status bar switches the colours; a click on a timeline mark shows that mark's own snapshot.
The rulings are [ADR-131](../docs/decisions/ADR-131-topic-table-opens-with-its-own-filter.md),
[ADR-132](../docs/decisions/ADR-132-theme-setting.md) and
[ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md), all proposed.

**Table on (R1045).** The setting `table` (R201) lists `true` first, so a URL with no `table` shows the topic table.
`table=false` hides it, and the page writes `table=false` when the user switches it off. The promo scenes open with
`table=false`, so a GIF recorded again keeps its framing.

**Table filter (R1046).** A bar over the table's column headers holds a text field (`data-testid="table-filter"`,
`aria-label="filter the topic table"`) and a count (`data-testid="table-count"`).

- `filterRows(rows, text)` in `topicRows.ts` keeps each entry whose name or one of whose types holds `text`, ignoring
  case, in the order it gets them. An empty text keeps every entry.
- The table shows `filterRows(tableRows(view, tableSort), text)`.
- The count reads `N of M topics`: N rows shown, M the entries of `view.topics`; `N of 1 topic` when M is 1.
- Escape in the field empties it.
- The graph page keeps the text beside the search text: it holds while the table closes and opens, and a new address
  starts it empty. The URL does not hold it. (From R1062 the URL key `tableFilter` holds it, and an address switch
  keeps it. From R1060 the text is a list of terms; a bare word matches as here.)
- The filter only hides rows. It lights nothing, and the search (R216) still lights and hides nothing. Neither reads
  the other's text.

**Table height (R1047).** A drag handle sits on the table's top edge: 6 px high, `role="separator"`,
`aria-orientation="horizontal"`, `data-testid="resize-bottom"`, built as the handles of R428. It shows while the table
shows. Its 1 px line is the table's top border.

| Panel | Start height | Bounds |
|---|---|---|
| bottom, the topic table | 240 px | 120 to 900 px |

- A drag moves the table's top edge with the pointer, inside the bounds: up makes the table taller.
- On a focused handle, ArrowUp and ArrowDown move the edge 16 px.
- A double click returns the table to 240 px.
- A height set by a drag or a key holds while the page lives, across address switches and while the table closes and
  opens. The URL does not hold it.
- 240 px is the 35% of R221's first rule in the browser tests' 1280 × 720 window.

**Theme (R1048).** A setting `theme` (R201) with the values `system`, `light`, `dark`, `sepia` and `sequoia`;
`system` is the default. It follows `density` in field order and sits in the panel group `View`. It is outside
`VIEW_FIELDS`. The owner picked the four themes and their palettes on 2026-12-01; they replace the light and dark
values of R42's token table for the tokens below.

- The graph page sets the attribute `data-theme` of `<html>` to the value.
- In `styles.css` each colour token of R42 holds `light-dark(LIGHT, DARK)`: the `light` value, then the `dark` one.
  `:root` sets `color-scheme: light dark`, so under `system` the browser's preferred scheme picks the value, as R42
  says. `light` and `sepia` set `color-scheme: light`; `dark` and `sequoia` set `dark`. `sepia` and `sequoia` also set
  their own value for each token of the table below. Native controls and scroll bars follow `color-scheme`.
- The status bar's tools start with the theme list (R1093, which supersedes the stepping button of R1048 on the
  owner's word of 2026-12-01: five clicks to walk the themes was too many). It draws as a button with the text `◐`,
  whose `title` names the current value: `theme: system`. A `<select>` with `data-testid="theme"` and the accessible
  name `theme` lies over the button unseen, with one option per value in the order above. So one click opens the
  five themes, one pick sets `theme` and writes the URL as a settings change does (R217), and the bar is as wide as
  with the button.

| Token | `light` | `sepia` | `dark` | `sequoia` |
|---|---|---|---|---|
| `--bg` | `#f5f5f4` | `#e8dcc6` | `#0d1011` | `#191411` |
| `--box` | `#ffffff` | `#f1e8d6` | `#171b1d` | `#231c18` |
| `--box-border` | `#d0d0cd` | `#c2b294` | `#2c3235` | `#43362d` |
| `--group` | `rgba(0,0,0,0.035)` | `rgba(110,80,30,0.08)` | `rgba(255,255,255,0.04)` | `rgba(255,190,140,0.06)` |
| `--text` | `#1a1a19` | `#2f2518` | `#d6dcdf` | `#ecdfd2` |
| `--text-muted` | `#63635f` | `#665741` | `#7f8b90` | `#a69484` |
| `--edge` | `#a3a3a0` | `#9a8b70` | `#4d575c` | `#6e5c4e` |
| `--accent` | `#2f6fed` | `#8a4b1c` | `#5aa9ff` | `#e8935a` |
| `--process` | `#f6f1e0` | `#ead9b0` | `#2e2a1c` | `#3a2f1c` |
| `--hl` | `#ffe58f` | `#f0d27a` | `#4f4200` | `#5a4310` |

`--k0` to `--k9`, the three `--state-*` and the three `--doctor-*` tokens keep R42's values: the light ones under
`light` and `sepia`, the dark ones under `dark` and `sequoia`.

Text contrast (WCAG), every pair at least 4.5:1:

| Theme | `--text` on `--bg`, on `--box` | `--text-muted` on `--bg`, on `--box` |
|---|---|---|
| `light` | 15.97, 17.42 | 5.53, 6.03 |
| `sepia` | 11.07, 12.34 | 5.15, 5.74 |
| `dark` | 13.79, 12.52 | 5.46, 4.95 |
| `sequoia` | 13.96, 12.83 | 6.26, 5.75 |

The `dataviz` skill's validator (`validate_palette.js`, `--mode light` or `dark`, `--surface` the theme's `--bg`)
passes the ten process colours on each ground. The worst adjacent colour-blind distance does not read the ground: 9.1
for the light ten, 8.4 for the dark ten (8 is its target). Contrast under 3:1 against the ground: on `light`
`#eb6834` 2.93, `#1baf7a` 2.58, `#eda100` 1.98, `#e87ba4` 2.47; on `sepia` the same four at 2.36, 2.08, 1.60, 1.99,
and `#e34948` 2.91, `#0f8fa0` 2.84; on `dark` and `sequoia` none. Every card and frame names its process in text, so
colour is never the only cue.

**Mark click (R1049).** A click on a change mark opens the past view of the entry whose `seq` is the mark's: the graph
right after that change, so the cursor sits on the clicked mark. This holds for the newest entry too: its mark opens a
past view of it, not the live view. A click on a stale note's mark opens, as before, the newest entry at or before the
note's time. `markEntry(entries, mark)` in `timeline.ts` names the entry, or null when the history no longer holds it.
The steps of R815 do not change: the back button and the left arrow reach the graph before a change.

#### Requirements and tests of the table, the theme and the mark click

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1045 | **Table on.** A URL with no `table` SHALL show the topic table; `table=false` SHALL hide it | W201, B1045 | built, passing (W201, B1045) 2026-12-01 |
| R1046 | **Table filter.** While its field holds text, the table SHALL show only the rows `filterRows` keeps, with the count of Design; Escape in the field SHALL empty it; the filter SHALL light nothing and SHALL NOT change what the search lights | W1046, B1046 | built, passing (W1046, B1046) 2026-12-01. "The URL does not hold it" is superseded by R1062; the text's terms by R1060 |
| R1047 | **Table height.** The table's top edge SHALL have a drag handle that sets the table's height inside the bounds of Design, moves it 16 px per arrow key, and returns it to its start height on a double click | W1047, B1047 | built, passing (W1047, B1047) 2026-12-01 |
| R1048 | **Theme.** The page SHALL draw with the tokens of the setting `theme`: under `system` those of R42; under `light`, `dark`, `sepia` and `sequoia` that theme's, whatever the browser prefers; and SHALL set `color-scheme` to the scheme it draws. The status bar SHALL hold a button the keyboard reaches, named by the current theme, that sets `theme` to the next value | W1048, B1048, B8, H1048 | built, passing (W1048, B1048, B8) 2026-12-01; H1048 open. The button's half is superseded by R1093: the bar holds a list of the themes, not a button that steps |
| R1049 | **Mark click.** When the user clicks a change mark, the page SHALL draw the snapshot of that mark's own entry; a stale note's mark SHALL open the newest entry at or before its time. Supersedes the mark-click half of R815 | W1049, B1049 | built, passing (W1049, B1049) 2026-12-01 |
| R1093 | **Theme list.** The status bar SHALL hold a list of the five values of `theme` that the keyboard reaches, with the accessible name `theme`, drawn as the `◐` button and no wider than it. One pick SHALL set `theme` to the picked value. Supersedes the stepping button of R1048 | B1093 | built, passing (B1093) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| B1045 | the server on port 8799 | open `/`; then `?table=false` | the table and its rows; then no table | R1045 |
| W1046 | the default view's topic list, in `name` and in `type` order | `filterRows` with `''`, `STAT`, `stat`, `string`, `msg/twist` and `nothing` | the same list; `stat1` to `stat4`, `/joint_states` and `/lowstate` by name, and by type in type order; `activity` and the four stats, whose type is `std_msgs/msg/String`; `/cmd`; none | R1046 |
| B1046 | the server on port 8799 | type `CHAT` in the table's field; then `msg/String`; then press Escape | the `/chatter` row alone and `1 of N topics`; the rows with a `String` type; then every row, `N of N topics` and an empty field. The search field stays empty, and no card row is lit | R1046 |
| W1047 | the bounds of Panels | `dragWidth("bottom", 240, dy)` for 100, -100 and past each bound; `keyWidth("bottom", ...)` with `ArrowUp`, `ArrowDown` and `ArrowLeft` | 140, 340 and each bound; 256 and 224; null | R1047 |
| B1047 | the server on port 8799, 1280 × 720 | read the table's height; drag `resize-bottom` 100 px up; press ArrowDown on it; double-click it; switch the table off and on after a drag | 240; 340; 324; 240; the dragged height again | R1047 |
| W1048 | `parseSettings` and `settingsQuery` | `theme` with each value, with `paper`, and the defaults | `system` by default; each value taken and written as `theme=VALUE` after `density`; `paper` ignored; `theme` in the group `View`; `W201` and `W224` list it | R1048 |
| B1048 | the server on port 8799, the browser preferring each scheme | open `?theme=dark` while light is preferred, `?theme=light` while dark is, `?theme=sepia` while dark is, `?theme=sequoia` while light is | `data-theme` and the body's `--bg` of the forced theme, `color-scheme` `dark`, `light`, `light`, `dark`. The stepping half is retired with the button (R1093, CONSTRAINTS.md Exceptions) | R1048 |
| B1093 | the server on port 8799, light preferred | read the theme list; pick `sequoia`, `light`, `sepia`, `dark`, then `system` | tab index 0, the name `theme`, the five options in order, the value `system`; the list as large as its `◐` button, under 32 px wide; after each pick the button's title, the URL's `theme` and the body's `--bg` of that theme; after `system` no `theme` in the URL | R1093 |
| H1048 | `pixi run roslurk serve --source fake:tests/fixtures/scenario_inspect.json --port 8767`; open http://127.0.0.1:8767 | pick each of the five themes from the theme list, with the table on | the owner writes "themes accepted" or a list of what is wrong | R1048 |
| W1049 | the marks of W814 | `markEntry` of each mark; of the first mark with its entry gone from the history | each change mark's own entry; the note's newest entry at or before its time; null | R1049 |
| B1049 | B801's page | click the mark; press the left arrow | not live, the cursor shown, no `/demo/doomed` card (the graph right after it left); then its card | R1049 |

### The page's look and its font (R1051 to R1056, `release`)

Specified 2026-12-01 on the owner's picks in the look lab, one tick at a time on the real page
([docs/research/polish.md](../docs/research/polish.md), section 1). The picks are one fixed look, not settings; only
the font is a setting. The rulings are
[ADR-134](../docs/decisions/ADR-134-one-fixed-look-from-the-look-lab.md) and
[ADR-135](../docs/decisions/ADR-135-font-setting-and-two-shipped-fonts.md), both proposed. The lab was a
development overlay and is not kept in the tree; the page's own rules in `styles.css` carry no `lab-` class.

**Font variables (R1051).** `styles.css` names a font by one of three variables, never by a stack, except in its
`@font-face` rules. `:root` sets them.

| Variable | The text it sets | Value |
|---|---|---|
| `--font-mono` | cards, boxes, quiet lists, frame headers, line names, every name and address, code, the message body | `ui-monospace, 'DejaVu Sans Mono', monospace`, always |
| `--font-ui` | `body`: the status bar, the panels, the systems list; the table's column headers | by `font`, below |
| `--font-table` | the body rows of the topic table | by `font`, below |

The rules that named `ui-monospace, monospace` now name `--font-mono` too. Where `ui-monospace` matches no font, both
stacks fall to DejaVu Sans Mono or to the machine's `monospace`; on the builder's machine `fc-match monospace` names
DejaVu Sans Mono, so the two stacks draw the same face there.

**Font setting (R1051).** A setting `font` (R201) with the values `mono`, `inter`, `plex` and `system`; `mono` is the
default. It follows `theme` in field order and sits in the panel group `View`. It is outside `VIEW_FIELDS`: a card
always uses `--font-mono`, so `CHAR_PX` (6.82 px, `cardGeometry.ts`) and the layout key do not change. The graph page
sets the attribute `data-font` of `<html>` to the value, as it sets `data-theme` (R1048).

| `font` | `--font-ui` | `--font-table` |
|---|---|---|
| `mono` | `var(--font-mono)` | `'Inter', system-ui, sans-serif` |
| `inter` | `'Inter', system-ui, sans-serif` | `'Inter', system-ui, sans-serif` |
| `plex` | `'IBM Plex Sans', system-ui, sans-serif` | `'IBM Plex Sans', system-ui, sans-serif` |
| `system` | `system-ui, sans-serif` | `system-ui, sans-serif` |

The default is the owner's pick: every text in the machine's mono font, and only the table's rows in Inter.

**Shipped fonts (R1052).** `web/src/fonts/` holds six files: the latin subset of Inter and of IBM Plex Sans at
weights 400, 600 and 700, from the npm packages `@fontsource/inter` and `@fontsource/ibm-plex-sans` 5.3.0, with each
family's licence text. The packages are not dependencies of the page; the files are copied. Both fonts are under the
SIL Open Font License 1.1.

- `styles.css` declares each file with `@font-face` (`font-display: swap`). `vite build` copies the six to
  `web/dist/assets/` with a hash in the name, and the wheel carries them under `roslurk/web/assets/`. A browser
  fetches a face only when some text on the page uses it.
- `serve` answers a `.woff2` with `Content-Type: font/woff2`. aiohttp guesses a file's type from Python's built-in
  table only, which in Python 3.12 has no `.woff2`: without the line in `server.py` the font would go out as
  `application/octet-stream`, even on a machine whose `/etc/mime.types` names it.
- `THIRD_PARTY_NOTICES.md` lists both packages in the page's table, with the OFL-1.1 text once (R906 of
  [SPEC-cli.md](SPEC-cli.md)). `pyproject.toml`'s `license` names `OFL-1.1` (R905). `tools/check_dist.py` reports a
  wheel or an sdist that lacks one of the six files (R904).
- No mono font ships: the machine's own mono font draws the cards, as before.

**The fixed look (R1053 to R1055).** The owner's picks, the same under every theme and every `font`.

| Part | Rule |
|---|---|
| UI text (R1053) | `body` 13 px; `.roslurk-inspect`, `.roslurk-systems` and `.roslurk-type-tree` 13 px. Each was 12 px. Card text stays 11 px, and so do the table's body rows |
| Small capital headings (R1053) | `.roslurk-group legend`, the table's column headers, `.roslurk-fact-key`, `.roslurk-systems-table th`: `text-transform: uppercase`, 10 px, weight 600, `letter-spacing: 0.06em` |
| Digits of one width (R1053) | `font-variant-numeric: tabular-nums` on `body`, so every digit the page draws has one width |
| Title strips (R1054) | `.roslurk-card-head` and `.roslurk-box-head` take the ground `color-mix(in srgb, var(--tint, var(--edge)) 16%, transparent)`: the title sits on a strip of its card's colour |
| Dense rows (R1055) | a body row of the topic table is 17 px high (20 px before). A row out of view counts as 17 px (`contain-intrinsic-size`). The header row stays 22 px, and so does the rows' `scroll-padding-top`: it keeps a row scrolled into view clear of that header |
| Zebra (R1055) | every second body row has the ground `var(--group)` |
| Row ground by state (R1055) | each body row carries `data-state`, its entry's state: `linked`, `bus` or `loose`. A `loose` row's ground is `color-mix(in srgb, var(--state-lost) 10%, transparent)`, a `bus` row's `color-mix(in srgb, var(--text-muted) 10%, transparent)` |
| Header bar (R1055) | the table's header row has the ground `color-mix(in srgb, var(--text) 9%, var(--box))`, its text `var(--text)` |

A row's ground, from the strongest: a lit row's `--hl` (R222), then its state ground, then the zebra shade. A hover
lays `--group` over whatever ground the row has, as a background image, so it shows on every row, a lit one too.

**Panel heads (R1056).** The wider text must not break a head. The head of each side panel (settings, legend,
inspect, doctor) and the head of the systems list keep each part in one piece and take a second line when the parts
do not fit on one: `flex-wrap: wrap` with a minimum height of 24 px (32 px for the systems list) in place of a fixed
height. This holds at each panel's minimum width (Panels: 200 px for the side column, 240 px for the systems list),
in the fonts `mono` and `inter`.

The status bar keeps R991 by letting the search field give way. Measured 2026-12-01 on the inspect scenario, B991's
page: in `mono` at 13 px the parts other than the counts take 944 px (`roslurk` 55, the address 60, `Systems` 77,
`live` 45, `doctor: clean` 102, `subscribed to 5 topics` 172, the tools 433); with the bar's 12 px left padding and
seven 16 px gaps that is 1068 px, more than B991's 960 px window. Cutting the counts, which R991 names, cannot win
the 108 px. So a bar narrower than 1068 px draws the search field 60 px wide, not 180 px (a container query on the
bar). In a bar still too narrow, the counts are cut first, then the doctor's text and the subscribed text; the
300-node fixture needs that at 960 px. R991 and B991 are not changed.

#### Requirements and tests of the look and the font

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1051 | **Font.** The page SHALL draw its UI text in `--font-ui`, the table's body rows in `--font-table` and every card and name in `--font-mono`, and SHALL set the first two by the setting `font` as Design says; no value of `font` SHALL change the card layout | W1051, B1051 | built, passing (W1051, B1051) 2026-12-01 |
| R1052 | **Shipped fonts.** The built page SHALL hold Inter and IBM Plex Sans (latin, 400, 600, 700), `serve` SHALL answer each with `font/woff2`, and the wheel and the notices SHALL carry them with their licence | B1052, F904, F905, F906 | built, passing (B1052, F904, F905, F906) 2026-12-01 |
| R1053 | **Type.** UI text SHALL be 13 px, card text 11 px; the four headings of Design SHALL be small capitals; every digit SHALL take one width | B1053 | built, passing (B1053) 2026-12-01; B991 passes with the search field narrowed (Design, Panel heads) |
| R1054 | **Title strips.** The title line of a card and of a box SHALL sit on a strip of the card's colour | B1053 | built, passing (B1053) 2026-12-01 |
| R1055 | **Table look.** A body row SHALL be 17 px high; every second row SHALL be shaded; a `loose` and a `bus` row SHALL take their state ground over the shade, a lit row its light over both; a hover SHALL show on every row; the header SHALL be a filled bar | B1055 | built, passing (B1055) 2026-12-01 |
| R1056 | **Panel heads.** At its minimum width, in the fonts `mono` and `inter`, no part of a side panel's head or the systems list's head SHALL overlap another part or leave the head | B1056 | built, passing (B1056) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| W1051 | `parseSettings` and `settingsQuery` | `font` with each value, with `courier`, and the defaults | `mono` by default; each value taken and written as `font=VALUE` after `theme`; `courier` ignored; `font` in the group `View`; W201 and W224 list it | R1051 |
| B1051 | the server on port 8799 | open `/`; then `?font=inter`, `?font=system` and `?font=plex` | by default `--font-ui` is `--font-mono`, a body row's font family starts with `Inter`, a face `Inter` is `loaded` and `document.fonts.check('11px Inter')` is true; a card's font family is `--font-mono`'s and its laid-out width the same under every value; `inter`: both variables start with `'Inter'`; `system`: both are `system-ui, sans-serif`; `plex`: both start with `'IBM Plex Sans'` | R1051 |
| B1052 | the server on port 8799 | read the `@font-face` rules of the page's stylesheet; fetch each `src` URL | six rules: Inter, then IBM Plex Sans, each at 400, 600 and 700; each URL answers 200 with `content-type: font/woff2` and a body that starts with the WOFF2 signature `wOF2` | R1052 |
| B1053 | the server on port 8796 with `?systems=1`, the settings panel open, the talker's card selected | read the computed style of `body`, the inspect panel, the systems list, a card, a settings group's legend, a column header, a fact key, a systems header, the talker's title line | 13 px and `tabular-nums`; 13 px; 13 px; 11 px; each heading uppercase, 10 px, weight 600, letter spacing 0.6 px; a ground that is not transparent and is the title strip's colour | R1053, R1054 |
| B1055 | the server on port 8794 (doctor scenario): two `loose` rows, then two `linked`; from R1059 opened with `doctorMarks`, `showRate` and `tableRate` off, so no row takes R1059's ground | read the body rows of the table; rest the pointer on the first and the fourth row; click the third | each row 17 px high; the two `loose` rows on the state ground, the second although it is a shaded row; the third transparent, the fourth `--group`; the header on the bar's ground; a hover gives each row a background image; the clicked row lit, on `--hl`, with the hover image | R1055 |
| B1056 | the servers on port 8794 (doctor scenario) and 8796 (`?systems=1`), 1280 × 720 | with `font=mono`, then `font=inter`: open the settings and select a card on 8794, and press ArrowRight on the side column's handle down to 200 px; press ArrowLeft on the systems list's handle on 8796 down to 240 px; read the box of each part of each head | for the inspect, doctor, settings and legend heads and the systems list's head: no two parts overlap, each part lies inside its head, and the head inside its panel. With the old fixed heights (24 px, 32 px) the doctor's counts and the `Scan again` button leave their heads in both fonts | R1056 |
| H1053 | `pixi run roslurk serve --source fake:tests/fixtures/scenario_inspect.json --port 8767`; open http://127.0.0.1:8767 | look at the page in each theme with `font` `mono`, then `inter` | the owner writes "look accepted" or a list of what is wrong | R1053 to R1056 |

### The topic table after Wireshark (R1057 to R1063, `release`)

Specified 2026-12-01 from section 5 of [docs/research/polish.md](../docs/research/polish.md), which the owner
approved: the sort direction swaps, the keys walk the rows, a row's ground tells its state, the filter takes fields,
and a cell's menu writes a filter term. Each step works alone. The rulings are
[ADR-136](../docs/decisions/ADR-136-table-direction-keys-and-row-grounds.md) and
[ADR-137](../docs/decisions/ADR-137-table-filter-language-in-the-url.md), both proposed.

**Sort direction (R1057).** A setting `tableDir` (R201) with the values `natural` and `reverse`; `natural` is the
default. It follows `tableSort` in field order and sits in the panel group `Topic table`. It is outside `VIEW_FIELDS`.

- `tableRows(view, sort, dir)` gives the order of R221 under `natural`, and that list reversed, ties included, under
  `reverse`.
- A click on the header of the current order sets `tableDir` to the other value. A click on another sortable header
  sets `tableSort` to its order and `tableDir` to `natural`. Both write the URL (R217).
- The header of the current order carries `aria-sort`: R221's direction under `natural`, the other one under
  `reverse`. Its title ends in `↑` for `ascending` and `↓` for `descending`, as before.
- This supersedes Q10's rule "A second click on the same header changes nothing".

**Keyboard rows (R1058).** The box of the rows has the role `grid` and the name `Topic table`; its cells have the
role `gridcell`. It takes the focus by Tab (`tabindex="0"`) and by a click on a row. Its `aria-activedescendant` names
the selected row; each body row has an `id` and `aria-selected`. With the box focused:

| Key | Selects |
|---|---|
| ArrowDown | the row after the selected one; the first row when no shown row is selected; the last row stays |
| ArrowUp | the row before; the last row when no shown row is selected; the first row stays |
| Home, End | the first, the last shown row |

- `stepRow(rows, selected, key)` in `topicRows.ts` names the row; null for another key or no rows.
- A selection by key is the selection of a click (R222): the graph lights it, the inspect panel opens, the status bar
  names it, and the row scrolls into view. The four keys do not scroll the box by themselves.
- ArrowLeft and ArrowRight pass on to the timeline (R815).

**Row ground by state (R1059).** Each body row also carries `data-silent` while its rate entry reads `silent` (its
rate cell shows `0 Hz`). While `doctorMarks` is on, it carries `data-doctor` with `error` or `warning`: the worst
severity of the shown findings that name its topic.

- `topicSeverities(findings, kinds)` in `doctor.ts` maps each topic name to the severities of the shown findings that
  name it, most severe first, each once. A finding names its subject when the subject is a topic, and the related
  topics of a `near-name` and a `dead-end`, as `markedIds` marks rows. The doctor view holds the map as `topics`.
- No check of today gives a topic a `warning`: `duplicate`, the one warning, names a node. A warning ground shows only
  for a check the page does not know whose subject is a topic.

| Row | Ground | Also |
|---|---|---|
| `silent` | `color-mix(in srgb, var(--doctor-info) 14%, transparent)` | none |
| `warning` | `color-mix(in srgb, var(--doctor-warning) 16%, transparent)` | a 3 px bar of the severity's colour on the left edge, as the doctor's mark on a card row |
| `error` | `color-mix(in srgb, var(--doctor-error) 16%, transparent)` | the same bar |

- A row's ground, from the strongest: a lit row's `--hl`, then `error`, `warning`, `silent`, `loose`, `bus`, then the
  zebra shade. A selected row's accent bar covers the doctor's bar.
- On a `silent`, `warning` or `error` row every text, the tags included, takes `--text`. Computed from the tokens, at
  rest: with `--text-muted` the type, writers and readers would fall under 4.5:1 on all three grounds in `dark`
  (3.74, 3.59, 4.17) and on `silent` and `warning` in `sequoia` (4.35, 4.12), and the accent tags on all three in
  `light` (4.07, 4.01, 3.54).

The lowest text contrast (WCAG) on each new ground, at rest and under the hover's shade, and of the filter field's
text on its ground (R1061), measured by B1059 in Chrome:

| Theme | `silent` | `warning` | `error` | the field, green and red |
|---|---|---|---|---|
| `light` | 15.55, 14.33 | 15.37, 14.18 | 13.49, 12.47 | 13.90, 12.79 |
| `sepia` | 11.20, 10.01 | 11.12, 9.95 | 9.67, 8.72 | 9.80, 9.04 |
| `dark` | 9.43, 8.39 | 9.09, 8.09 | 10.61, 9.55 | 11.25, 11.95 |
| `sequoia` | 9.65, 8.58 | 9.19, 8.14 | 10.71, 9.46 | 11.34, 11.82 |

Measured, not changed: on the rows of R1055 the muted text of `dark` reads 4.46 on the zebra shade, 4.36 on `bus`,
4.45 on `loose` and 2.84 on a lit row, and the accent tags of `light` 4.21 on the zebra shade and 3.88 on `loose`
(computed from the tokens, at rest).

**Field filters (R1060).** The table filter's text is a list of terms parted by spaces. A row shows when it matches
every term; there is no `or` and no bracket. `parseFilter(text)` in `topicRows.ts` gives the terms and the first bad
term with its reason. `filterRows(rows, text, facts)` keeps the rows that match each good term, in their order.

- A term is `WORD`, `FIELD:VALUE`, `FIELD<NUMBER` or `FIELD>NUMBER`; a `-` before it negates it. A field is a word of
  letters before `:`, `<` or `>`.
- Field names and text compares ignore case. A value in double quotes may hold spaces:
  `writers:"demo/talker, demo/listener"`.
- An empty text keeps every row, as R1046 says.

| Term | A row matches when |
|---|---|
| `scan` | its name or its types hold `scan` (R1046) |
| `topic:scan` | its name holds `scan` |
| `type:Image` | its types, joined by `, `, hold `Image` |
| `writers:talker`, `readers:talker` | its writers cell, its readers cell, holds `talker` |
| `node:amcl` | its writers cell or its readers cell holds `amcl` |
| `writers:0`, `readers>2`, `writers<3` | it has no writer, more than 2 readers, fewer than 3 writers. A `writers` or `readers` value that reads as a number counts |
| `state:loose` | its state is `loose`. The values: `linked`, `bus`, `loose` |
| `qos:BE` | it has the tag `BE`. The values: `ACT`, `BE`, `TL` |
| `rate<1`, `rate>10`, `rate:0` | its rate is under 1 Hz, over 10 Hz, 0 Hz. A `silent` row's rate is 0; a row with no rate (not counted, waiting, over the budget) matches no `rate` term |
| `doctor:error` | a shown finding of that severity names its topic (R1059's rule). The values: `error`, `warning`, `info` |
| `-type:Log` | `type:Log` does not match |

A bad term filters nothing; the good terms still filter. The reasons:

| Bad term | Reason |
|---|---|
| `foo:1` | `unknown field` |
| `rate<fast`, `readers>x`, `rate:` with a word | `not a number` |
| `-` | `nothing to negate` |
| `type:`, `type:""` | `no value` |
| `state:lost` | `state takes linked, bus or loose` (and the lists of `qos` and `doctor`) |
| `type>3` | `type takes : only` |
| `type:"Image` | `no closing quote` |

The rate and the severities come from the page's stores, not from the topic entry. While a term reads them, the table
filters again when a `rates` message or a new doctor view comes.

**The field's ground (R1061).** While the field holds a text whose terms all parse, it has `data-parse="ok"` and the
ground `color-mix(in srgb, var(--state-live) 14%, var(--bg))`. While a term is bad, it has `data-parse="bad"`,
`aria-invalid="true"` and the ground `color-mix(in srgb, var(--state-lost) 14%, var(--bg))`, and a note after the
count names the first bad term and its reason: `rate<x: not a number` (`data-testid="table-filter-error"`, named by
the field's `aria-describedby`). An empty field has neither.

**Filter in the URL (R1062).** The query key `tableFilter` holds the filter text. It is outside `CHOICES`, as the
doctor's `check`, `skip` and `ignore` are.

- `readPage` reads it as `filter`, `''` when absent. `writePage` with `filter` sets it, and deletes the key for `''`.
- Each change of the field rewrites the URL in place (`replaceState`), with no history entry.
- A page opens with the text of its URL. An address switch keeps it, as it keeps the settings.
- This supersedes two sentences of R1046's Design: "a new address starts it empty" and "The URL does not hold it".

**Filter from a cell (R1063).** A right click on a body cell that has a term opens a menu (`role="menu"`,
`data-testid="cell-menu"`) at the pointer with two items (`role="menuitem"`): `filter by this value` and `hide this
value`. Each writes the cell's term, or the term with `-` before it, at the end of the filter text, after a space
when the text is not empty, and closes the menu. A right click selects nothing. `cellTerm(column, entry, tag)` in
`topicRows.ts` names the term:

| Cell | Term |
|---|---|
| `state` | `state:loose` |
| `topic` | `topic:/scan` |
| `type` | `type:sensor_msgs/msg/LaserScan` |
| `writers`, `readers` | `writers:demo/talker`; with no writer `writers:0` |
| `qos` | `qos:BE`: the tag under the pointer, else the first tag |
| a QoS cell with no tag, a rate cell, a value that holds `"` | none: the browser's own menu opens |

- A value that holds a space goes in double quotes.
- With the rows' box focused, Shift+F10 and the context-menu key open the menu for the selected row's `topic` cell,
  under that row.
- The menu takes the focus on its first item. ArrowDown and ArrowUp move between the items; Enter and Space pick.
  Escape, Tab, a pick and a click outside the menu close it. After a pick, Escape or Tab, the focus goes back to the
  rows' box. Escape in the menu does not reach the timeline.
- The menu draws with the address picker's pop-up look; a menu that would leave the window opens above the pointer.

#### Requirements and tests of the table after Wireshark

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1057 | **Sort direction.** When the user clicks the header of the current order, the page SHALL reverse the rows and set `tableDir` to the other value; when the user clicks another sortable header, the page SHALL sort by it in its natural direction; the header SHALL show the direction in `aria-sort`. Supersedes Q10's "no reverse order" | W1057, B1057 | built, passing (W1057, B1057) 2026-12-01 |
| R1058 | **Keyboard rows.** The rows' box SHALL take the focus by Tab. With it focused, ArrowUp, ArrowDown, Home and End SHALL select the row of Design as a click does and scroll it into view, and ArrowLeft and ArrowRight SHALL still step the timeline | W1058, B1058 | built, passing (W1058, B1058) 2026-12-01 |
| R1059 | **Row ground by state.** A `silent` row, and a row whose topic a shown `error` or `warning` finding names, SHALL take the ground of Design over `loose`, `bus` and the shade; a lit row SHALL keep its light; every text on these grounds SHALL keep a contrast of at least 4.5:1 in each theme | W1059, B1059 | built, passing (W1059, B1059) 2026-12-01; B1055 opens with the marks and rates off |
| R1060 | **Field filters.** The table SHALL show only the rows that match every good term of the filter text, by Design's table; a bare word SHALL match as R1046 says; a bad term SHALL filter nothing | W1060, B1061 | built, passing (W1060, B1061) 2026-12-01 |
| R1061 | **Filter field ground.** The filter field SHALL be green while its text parses and red while a term is bad, with the first bad term and its reason next to it | B1061 | built, passing (B1061) 2026-12-01 |
| R1062 | **Filter in the URL.** The page SHALL keep the filter text in the URL key `tableFilter`, SHALL open with it, and SHALL keep it across an address switch. Supersedes "The URL does not hold it" of R1046 | W1062, B1062 | built, passing (W1062, B1062) 2026-12-01 |
| R1063 | **Filter from a cell.** A right click on a cell with a term, and Shift+F10 or the context-menu key on the rows' box, SHALL open a menu whose `filter by this value` and `hide this value` append the term of Design to the filter text; Escape and a click outside SHALL close it | W1063, B1063 | built, passing (W1063, B1063) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| W1057 | `parseSettings`, `settingsQuery`; the default view | `tableDir` with each value, with `up`, and the default; `tableRows` with `name` and `writers`, each `natural` and `reverse` | `natural` by default; `reverse` taken and written as `tableDir=reverse` after `tableSort`; `up` ignored; `tableDir` in the group `Topic table`; the `reverse` lists are the `natural` lists backwards | R1057 |
| B1057 | the server on port 8799 | click the `topic` header; click it again; click `writers`; click it again | the rows `/detections`, `/chatter`, `/camera/image_raw`, `aria-sort="descending"` and `tableDir=reverse` in the URL; the name order, `ascending`, no `tableDir`; `descending` and `tableSort=writers` with no `tableDir`; `ascending` and `tableDir=reverse` | R1057 |
| W1058 | the default view's rows | `stepRow` with each key from no selection, the first, the last and a middle row; another key; no rows | the rows of Design's table; null; null | R1058 |
| B1058 | the server on port 8799; then 8798 (300 nodes) | Tab from the filter field; press ArrowDown, ArrowDown, End, Home, ArrowUp; press ArrowLeft; on 8798 press End | the box focused; `/camera/image_raw`, `/chatter`, `/detections`, `/camera/image_raw`, `/camera/image_raw` selected in turn, each named in the status bar and in the inspect panel, the box's `aria-activedescendant` the row's `id`; then the timeline's past view; the last row inside the box | R1058 |
| W1059 | shown findings with their kinds | `topicSeverities` | an error subject, a `near-name` subject and its related topic, an unknown check's warning on a topic, two findings on one topic most severe first; a `duplicate` names no topic | R1059 |
| B1059 | the server on port 8794 (doctor scenario) | read each body row; in each theme, by the theme list, set `data-doctor="warning"` on the loose `/joint_states` row, measure every text on each new ground, then type `scan` and `scan foo:1` and measure the field's text; click `/scan` | `/scan` with `data-doctor="error"`, the error ground and the bar; `/odom` with `data-silent` and the silent ground once it reads `0 Hz`; the `near-name` rows (info) with no `data-doctor`; each ground the `color-mix` of Design; every text at least 4.5:1 on each ground, at rest and under the hover's shade, and on the field's green and red; the clicked `/scan` on `--hl` | R1059, R1061 |
| W1060 | the default view's rows, rate and doctor facts | `parseFilter` and `filterRows` with each term of Design's table, negations, quotes, and each bad term | the rows of each term; the reasons of Design's table, with the good terms still applied | R1060 |
| B1061 | the server on port 8799 | type `type:String writers:1`; then add ` rate<x`; then press Escape | `/chatter` alone, `data-parse="ok"` and the green ground; still `/chatter` alone, `data-parse="bad"`, `aria-invalid`, the red ground and `rate<x: not a number`; then every row and no `data-parse` | R1060, R1061 |
| W1062 | `readPage` and `writePage` | a query with `tableFilter`; `filter` patches with a text and with `''`; an address patch | the text, `''` when absent; the key written, then gone; the key kept | R1062 |
| B1062 | the server on port 8799 | open `?tableFilter=type%3AImage`; type ` -topic:raw`; press Escape | the field `type:Image` and the `/camera/image_raw` row alone; the URL's `tableFilter` the whole text and no new history entry; no `tableFilter` | R1062 |
| W1063 | the default view's rows | `cellTerm` for each column, a cell with no writer, a QoS cell with two tags and a pointer on the second, a value with a space, a value with a quote | Design's terms; `writers:0`; `qos:` the pointed tag; the value in quotes; null | R1063 |
| B1063 | the server on port 8799 | right-click the `/chatter` type cell, press Escape; again, click outside; again, pick `filter by this value`; right-click the `/chatter` topic cell, pick `hide this value`; empty the field, focus the box, ArrowDown, Shift+F10, ArrowDown, Enter | the menu with two items, then gone; gone; the field `type:std_msgs/msg/String` and `/chatter` alone; `type:std_msgs/msg/String -topic:/chatter` and no row; the menu under the first row, its first item focused, then the second, then the field `-topic:/camera/image_raw` and the focus on the box | R1063 |
| H1057 | `pixi run roslurk serve --source fake:tests/fixtures/scenario_doctor.json --port 8767`; open http://127.0.0.1:8767 | in each theme: sort twice by a column, walk the rows with the keys, read the grounds, type a good and a bad filter, filter from a cell | the owner writes "table accepted" or a list of what is wrong | R1057 to R1063 |

### The demos in the page (R1077 to R1079, `release`)

Specified 2026-12-01 on the owner's rulings ([docs/research/polish.md](../docs/research/polish.md), section 4): the
demo shows in the page of a plain `roslurk serve`, with no flag, and nobody may take it for a live system. The owner
added turtlesim the same day, as the first demo a person meets. The address words `demo` (turtlesim) and `demo-amr`,
their observers and the bundled mock robots are R1072 to R1076 of [SPEC-cli.md](SPEC-cli.md). The rulings are
[ADR-138](../docs/decisions/ADR-138-a-demo-address-plays-a-bundled-mock-robot.md) and
[ADR-139](../docs/decisions/ADR-139-turtlesim-types-in-the-built-in-set.md), proposed. No setting is added: the URL's
`on=demo` names a demo, as it names any address.

**The rows (R1077).** Under the scanned rows, the systems table holds two more rows, each `data-testid="demo-row"`
with `data-demo` its word, in this order:

```
demo        mock turtlesim, not a live system
demo-amr    mock AMR, not a live system
```

- Each first cell is a link to `/?on=WORD&systems=1`, every other key of the URL kept. A plain click opens that demo
  in place, as a row click does (R427, R430).
- One cell spans the other four columns, muted, with the words above.
- The rows have no `data-address`: they are not rows of the scan. The scan never fills, changes or removes them, and
  they show when the scan is off too. They are not among `systemRows`, so the header picker does not list them and
  `nextAddress` never names one: a fresh page with an empty view still moves only to the busiest scanned system
  (R1044), never to a demo.

**The mark (R1078).** While the page's address is a demo word, the picker's button reads that word, and the state
reads `not a live system` in place of `live`, with the dot of `connecting` (the class `roslurk-state-connecting`). The
other states, and a past view's text, read as before. The mark is 17 characters where `live` was 4: at 13 px in the
mono font about 100 px more, which the counts, the doctor's and the subscribed text give up first (R991), so the bar
keeps one line at 960 px. The picker's button never breaks its text, so `demo-amr` stays on one line at its hyphen.

**Turtlesim's types (R1079).** The built-in set (R1006, R1041) also holds turtlesim's messages, services and action,
so a turtlesim topic's panel decodes its message and shows its type, and the action's panel its parts. They are read
the way the set is built: `pixi.toml` adds `ros-humble-turtlesim` 1.4.3 and `ros-jazzy-turtlesim` 1.8.4, whose
packages hold the types, and `ros-kilted-turtlesim-msgs` 1.9.4 and `ros-lyrical-turtlesim-msgs` 1.10.9, where they
moved; `pixi run msgdb` and `pixi run notices` write the set and the notices again. Of the set's 840 types, 30 are
new, and no other entry changed; the notices name both packages, under BSD. The Jazzy hashes of `turtlesim/msg/Pose`
and `turtlesim/msg/Color` are the ones the real Jazzy turtlesim announces.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1077 | **The demo rows.** The systems table SHALL end with a row that opens `demo` and reads `mock turtlesim, not a live system`, then one that opens `demo-amr` and reads `mock AMR, not a live system`; the scan SHALL NOT fill, change or remove them, and a fresh page SHALL NOT move to one by itself | B1077, B1044 | built, passing (B1077, B1044) 2026-12-01 |
| R1078 | **The demos' mark.** While the page shows the live view of a demo, the status bar SHALL read `not a live system` in place of `live`, with the dot of `connecting`, and SHALL keep R991 at 960 px | B1078 | built, passing (B1078) 2026-12-01 |
| R1079 | **Turtlesim's types.** The built-in set SHALL hold the messages, services and action of `turtlesim` (Humble, Jazzy) and `turtlesim_msgs` (Kilted, Lyrical), with the hashes their installs give, and the notices SHALL name both packages | F1079, F320, F906 | built, passing (F1079, F320, F906) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| B1077 | the server on port 8796 (`systems`) | open `?systems=1`; click the link of each demo row | the four scanned rows, then the two demo rows with their words, turtlesim first; after each click its word as `on` and `systems=1` in the URL, both rows still shown, the picker's button the word, the card of `/turtlesim`, then of `/sick_scan`, drawn | R1077 |
| B1078 | the server on port 8796, a window 1100 px wide, then 960 px wide | open `?on=demo`; click the `/turtle1/pose` row; open `?on=demo-amr`; wait for the doctor's counts; click the `/scan` row; read the bar | `not a live system` on both, its dot the colour of `--state-connecting`; turtlesim: `doctor: clean`, a pose with `linear_velocity: 2` whose `x` changes; the AMR: `doctor: 1 error, 1 info`, a rate on a row, a message in the panel; each part of the bar at most 24 px high and `fit` inside the window at both widths | R1078 |
| F1079 | the database; the bundled `turtlesim.json` | its taps' hashes; `builtin_choice` of `turtlesim/msg/Pose` with its hash; look up four more types | the hashes `ros2 topic info -v` printed for the real Jazzy turtlesim and teleop; `jazzy`; each held | R1079 |
| H1078 | `roslurk serve` with no flag; open http://127.0.0.1:8767 | click `demo` under the scanned rows and click `/turtle1/pose`; click `demo-amr` and watch 90 s: click a topic, read the doctor, click each timeline mark | the owner writes "demos accepted" or a list of what is wrong | R1077, R1078, R1074 |

### The inspect panel's type (R1091, `release`)

Specified 2026-12-01 on the owner's word that the panel was hard to read. The look of R1053 set the panel's text to
13 px and left its names (each a `code`) at 11 px. So a detail in the muted colour stood larger than the name it tells
of, and a message showed its field names and its values in one colour. The rule is part of
[ADR-134](../docs/decisions/ADR-134-one-fixed-look-from-the-look-lab.md), proposed.

- **Two steps.** A name is 12 px in `--text`. A detail (a `.roslurk-muted` text, a warning line, a type name, the check
  word) is 11 px in `--text-muted`. The head's name is 13 px at weight 600. In the type tree every text is 11 px: a
  field's name in `--text`, its type muted.
- **Blocks.** A 1 px line in `--box-border` stands over each block. The message and the definition are trees, and a
  node's `serves` and `calls` blocks open to trees: such a block (`roslurk-fact-wide`) puts its name over its value
  and gives it the panel's full width, from the start, so it keeps its shape when a service opens (the owner's word
  of 2026-12-01: the block jumped from two columns to one). Every other block keeps its name in the left column of
  76 px.
- **A message.** In a decoded message each line's field name is muted and its value keeps `--text`. `lineParts` of
  `messageView.ts` parts a line at its first `: `; the text of the lines is as before. Bytes in hex keep one colour.
- **The type tree.** A line too long for the panel goes on 14 px inside its own text, not under the fold's mark.
- **A lit entry.** A detail on a lit entry takes `--text`: on `--hl` the muted colour reads 2.84:1 in `dark`.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1091 | **The inspect panel's type.** In the inspect panel a name SHALL be 12 px and a detail 11 px in the muted colour, so no detail is larger than its name. A line SHALL part each block from the one above. The message, the definition and a node's `serves` and `calls` blocks SHALL take the panel's full width under their name, whether a service is open or not. A decoded message SHALL show each field name muted and each value in the text colour, with its text unchanged. A detail on a lit entry SHALL take the text colour | W1091, B1091, B1040, H1091 | built, passing (W1091, B1091) 2026-12-01; H1091 open. Looked at in `dark` and `light`; not in `sepia` and `sequoia` |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| W1091 | six lines of a tree view, one with `: ` in its value; six lines of a JSON view | `lineParts` of each | a tree line gives its name up to the colon and its value; one with no value is all name; a JSON line with no name is all value; the two parts join to the line | R1091 |
| B1091 | the server on port 8797 (`inspect`) | click the `/joint_states` row | a name is 12 px; a detail, the check word and a type name are 11 px; each block has a 1 px line over it; the message's and the definition's blocks are `block`, the first block `grid`; the message's text starts `header:`, `stamp:`, `sec:` on three lines; its names have the colour of a fact key and its values the panel's colour; a detail on a lit entry has the panel's colour | R1091 |
| H1091 | `roslurk serve`; open the demo `demo` | click the `/turtle1/pose` row; read the panel in the theme you use | the owner: the type, the writers, the message and the definition read apart at a glance, or a list of what does not | R1091 |

### A new layout holds the read card (R1094, `release`)

Specified 2026-12-01 on the owner's word: when the graph changes, the whole picture jumps and the eye loses its place.
Measured on a mock system of 14 cards: three new lines moved all 18 drawn elements, one of them by 641 px, under a
view that stayed where it was. Each change of the layout's key runs ELK anew; the model order (ADR-016) keeps the order
of the cards but not their places. This row does not make a layout move less. It keeps one card still
([ADR-142](../docs/decisions/ADR-142-a-new-layout-holds-the-read-card.md), proposed).

When the canvas draws a layout other than the one it shows, `heldViewport` of `viewport.ts` picks the card to hold:
the frame or box whose toggle was just clicked; else the selected card or box when the window shows it in the old
layout; else the card or box of both layouts whose centre was nearest the window's centre. The view moves by that card's move times the zoom, with the zoom kept, so the
card stays at its place on the screen. With no card in both layouts the view stays. The first picture (R215) and the
`fit` button are as before.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1094 | **The read card stays.** When the canvas draws a new layout over a shown one, the view SHALL move so that one element keeps its place on the screen: the frame or box whose toggle was just clicked, else the selected card when the window showed it, else the card of both layouts nearest the window's centre. The zoom SHALL stay | W1094, B1094, H1094 | built, passing (W1094, B1094) 2026-12-01; B4 passes with the clicked toggle held; H1094 open. Tried by hand on the demo `demo-amr`: a switch to `compact` moved the selected card 27 px in the layout and 0 px on the screen |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| W1094 | a view at zoom 2 on a window of 1000 × 600 px; four cards before and four after, two in both and in the window | `heldViewport` with the selected card, with none, with a card outside the window, a topic, a card of one layout only; with a clicked element outside the window and one that left; with no card in both | the view moves by the selected card's move times 2; with none, by the move of the card nearest the centre that is in both; the same for each selection that cannot hold; the clicked element holds before the selection, the one that left does not; null | R1094 |
| B1094 | the server on port 8799 | select the card lowest in the picture; switch the density to `compact` | one more layout; the card's place in the layout changed; its box on the screen moved under 1 px | R1094 |
| H1094 | `roslurk serve`; open a system that changes, such as a mock system | select a card and wait for a change; then with nothing selected | the owner: the card you read stays put; say whether the other cards' moves still break your focus | R1094 |

### A double click on a table row shows where the topic is (R1095, `release`)

Specified 2026-12-01 on the owner's word: one click on a row selects, as before, and leaves the canvas; a double
click moves the canvas to the general area of the topic, not so close that the context is lost. Enter on the selected
row does the same, so the keyboard reaches it.

The canvas moves to the cards and boxes at the topic's ends that it draws (`ends` of the row's entry), over 200 ms.
They keep 30% of the window around them, and the zoom is 1 at most, so one card is never blown up. A topic with no
end on the canvas moves nothing.

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1095 | **Row double click.** When the user double-clicks a row of the topic table, or presses Enter with a row selected, the canvas SHALL move so that it shows every drawn card and box at that topic's ends, at a zoom of 1 at most. One click SHALL select the row and leave the canvas | B1095 | built, passing (B1095) 2026-12-01 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| B1095 | the server on port 8798 (300 nodes) | click the last row; double-click it; open the page again, click the row, press Enter on the rows | after the click the row is selected, the viewport is the same and a lit card is outside the canvas; after the double click, and after Enter, every lit card and box is inside the canvas and the zoom is 1 at most | R1095 |

### Wire types (R22)

`wire.ts` holds the snapshot types of [SPEC-snapshot.md](SPEC-snapshot.md) in TypeScript, with the same snake_case
field names. `isSnapshot(value)` checks the envelope only: `type` is `snapshot`, `schema` is 1 (from `release`, 1 or
2: R933), `seq` is an integer,
`source` is an object, and the five lists are arrays. It does not check each element. Cost if wrong: a malformed
element from a buggy server can still throw while drawing. The server is local and is tested against the same
fixtures ([ADR-025](../docs/decisions/ADR-025-shared-fixtures.md)).

### View model (R23 to R29)

Retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)): `view.ts` with
the view types, `buildView` and `allGroupIds`, and `topicShape.ts`, are deleted with their tests, and R23 to R25, R28
and R29 retire with them. This section stays as the record of the dot view. Its live parts moved: `OrderRegistry` to
`order.ts`; the infrastructure rule, `prefixes`, `sourceLabel` and `visibleCounts` to `names.ts`.

```ts
type ViewNode = {
  id: string            // "ns:/a/b", "node:/a/b/talker", "proc:<participant id>", "topic:/chatter"
  kind: "group" | "node" | "process" | "dot"
  parent: string | null // id of the enclosing expanded group, or null at the root
  label: string
  collapsed: boolean    // true only for a collapsed group, which is drawn as one box
  count: number         // a group's visible nodes at any depth, as R25 counts; 0 for the other kinds (Q3)
  width: number         // px; 0 for an expanded group, the layout sets it
  height: number
}
type ViewEdge = {
  id: string            // "edge:bundle:<source>><target>", "edge:topic:<name>:<source>><target>" or "edge:action:<name>:<source>><target>"
  kind: "topic" | "action" | "bundle"   // an edge that touches a dot has kind "topic"
  source: string
  target: string
  names: string[]       // topic and action names this edge stands for, sorted
  label: string         // the name for "topic" and "action"; the count as text for "bundle"
}
type View = { nodes: ViewNode[]; edges: ViewEdge[] }   // a parent comes before its children
type ViewOptions = { expanded: ReadonlySet<string>; showInfrastructure: boolean }   // expanded holds "ns:" ids
```

- `buildView(snapshot, options, order)` is a pure function apart from `order`. `order` is an `OrderRegistry`:
  `rank(id)` returns the same integer for an id for the life of the page, and gives a new id the next integer.
  Siblings and edges are sorted by rank.
- `allGroupIds(snapshot, showInfrastructure)` returns the `ns:` id of every group that `buildView` can make, sorted.
  Passing all of them as `expanded` means "all expanded".
- `layoutView(view, elk)` returns a `Map` from view node id to `{ x, y, width, height }` in px, relative to the
  parent. From `groundwork` it lives in `flowColumns.ts` and takes its own input, `FlowInput`: nodes
  `{ id, parent, width, height, container }`, a parent before its children, and edges `{ id, source, target }`.
  `flowInput(view)` in `cardLayout.ts` makes it from a card view: each frame a container; each card, box and quiet
  list a box; each line an edge.
- Why the registry: ELK's model order keeps the picture stable only if the input order is stable. Spike 2 measured
  stability with the new node at the end of the list. The registry gives exactly that order.

**Infrastructure** ([ADR-021](../docs/decisions/ADR-021-default-view.md)): a topic named `/rosout`,
`/parameter_events`, `/clock`, `/tf` or `/tf_static`; any topic, node or action with a name segment that starts with
`_`. Endpoints of a hidden node are ignored. The CLI uses this rule plus seven parameter services
([ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md)); the page draws no services, so the web rule has no
service part. Services are in the snapshot only and are not drawn.

**Ids, sizes and labels:**

| Element | Id | Label | Size in px |
|---|---|---|---|
| node | `node:` + Node id | the node name | width `clamp(7 * label length + 28, 120, 320)`, height 32 |
| process | `proc:` + Participant id | `process_name`, else `host`, else the first 8 characters of the id; also those 8 characters when the participant is not in `participants` | as a node |
| expanded group | `ns:` + namespace path | the last namespace segment | 0 by 0 |
| collapsed group | `ns:` + namespace path | the last segment, a space, and in brackets the count of visible nodes inside at any depth, for example `perception (60)` | as a node |
| dot | `topic:` + Topic name | the topic name | 10 by 10 |

A node in namespace `/` has parent null. A process box has parent null. A group exists for each namespace that holds a
visible node at any depth; a group inside a collapsed group is not made.

**Topics** ([ADR-020](../docs/decisions/ADR-020-topic-drawing.md),
[ADR-019](../docs/decisions/ADR-019-bundle-collapsed-ends.md)). The visible end of an endpoint is its `rep`: the node
box or process box, or the outermost collapsed group that contains the node. For one topic, `P` is the set of reps of
its publishers and `S` the set of reps of its subscribers.

| Case, checked in this order | Drawn |
|---|---|
| `P ∪ S` is empty | nothing |
| `P ∪ S` holds one collapsed group and nothing else | nothing |
| any member of `P ∪ S` is a collapsed group | for each `p` in `P` and `s` in `S` with `p ≠ s`: the topic name joins the bundle edge from `p` to `s` |
| `topicShape(\|P\|, \|S\|)` is `edge` and the two reps differ | one `topic` edge from the publisher rep to the subscriber rep |
| `topicShape` is `edge` and the two reps are the same box | a dot with one edge from the box and one edge to the box |
| `topicShape` is `dot` or `stub` | a dot; one edge from each member of `P` to the dot; one edge from the dot to each member of `S`. In V1 a stub is drawn as a dot with edges on one side only |

- A dot's parent is the deepest expanded group that contains every rep of the topic, or null.
- An action draws one `action` edge from each client rep to each server rep when no rep is a collapsed group.
  Otherwise its name joins the bundle edges, as a topic name does. A pair whose two reps are the same box draws
  nothing.
- A bundle edge's `label` is the count of its `names`.
- Cost of the bundle rule ([ADR-019](../docs/decisions/ADR-019-bundle-collapsed-ends.md)): a mixed view shows a counted
  line between two nodes when a third end of the topic is collapsed.

**Topic shape.** `topicShape(publishers, subscribers)` returns `stub` when either count is 0, `edge` when both are 1,
and `dot` otherwise. `topicShape.ts` holds only that function and its doc comment. The rule is a placeholder: the owner
intends to write it in H4 ([ADR-020](../docs/decisions/ADR-020-topic-drawing.md)).

**Order.** `OrderRegistry.rank` (`order.ts` from `groundwork`) gives ids new ranks in the order of the calls. Inside one `buildView` call, the
function ranks new ids kind by kind: groups, nodes, processes, dots, then edges; and in sorted order of id inside each
kind. The first snapshot so gives a deterministic order, and a later element ranks after every element of its kind
that existed before. A node id is the full node name ([ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)),
so a restarted node keeps its rank and its place.

**Source and counts.** `names.ts` (from `groundwork`) holds both functions and the infrastructure rule
(`hasHiddenSegment`, `isInfraTopic`). `sourceLabel(source)` returns `dds:<domain>` for a DDS source and the transport name
otherwise (`fake`): the CLI's form of an address, without its interfaces. `visibleCounts(snapshot, showInfrastructure)`
returns `{ nodes, topics }` by the infrastructure rule above. The status bar uses both (R41).

### Layout (R30 to R32)

`layoutView` splits the containers, the root and every expanded group, in two kinds ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)):

- **A container of nodes**, with no group child and with 150 edges of its own or fewer, goes to ELK's layered
  algorithm with `ELK_OPTIONS` (below). All such containers go in one ELK call, under a wrapper node with
  `elk.algorithm: fixed`. An edge goes to the container that holds both its ends
  ([ADR-016](../docs/decisions/ADR-016-per-group-layout.md)); that container is the edge's own.
- **A container of nodes with more than 150 edges of its own** is placed as a container of groups is, without ELK
  ([ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)). One ELK run over the 300 cards of the
  card view's default took 30 s in Node. No container of the dot view of the fixtures has that many edges.
- **A container of groups**, with at least one group child, collapsed or expanded, is placed in TypeScript, without
  ELK. Its children are blocks. Each edge is lifted to the two children that hold its ends. A block's flow rank is 0 if
  nothing feeds it, else one more than the highest rank that feeds it; blocks in one loop share a rank. The n blocks of
  one rank form a band in view order, dealt into `max(1, round(sqrt(n / 2)))` columns, block i to column `i mod
  count`. Columns are top-aligned stacks 14 px apart, left to right 48 px apart. Until `groundwork` step `prune`, the
  children of the dot view that were dots stood in lanes between the columns; no card view has a dot, so
  `flowColumns.ts` has no lanes.
- Padding is `top=32, left=12, bottom=12, right=12` px in every container; the top holds the group header.
- So a block changes column only when a path between blocks appears or goes, or when the block count of its rank
  crosses a step of the column formula. A block that grows pushes only the blocks right of its column and below it.

`ELK_OPTIONS`, set on every container of nodes (measured in spike 2 as the fast and stable set):

| Option | Value |
|---|---|
| `elk.algorithm` | `layered` |
| `elk.direction` | `RIGHT` |
| `elk.hierarchyHandling` | `SEPARATE_CHILDREN` |
| `elk.layered.considerModelOrder.strategy` | `NODES_AND_EDGES` |
| `elk.padding` | `[top=32,left=12,bottom=12,right=12]` |
| `elk.spacing.nodeNode` | `14` |
| `elk.layered.spacing.nodeNodeBetweenLayers` | `48` |

History of the edge rule ([Q1](#q1-layout-stability-w14)): proxy edges between the children of the shared container
([ADR-017](../docs/decisions/ADR-017-proxy-edges.md)) moved 52.0% in W14; each edge in the deepest container, with
ELK placing every container, moved 12.0%. Both missed the 10% bound. ELK ignored the edges between deeper boxes, so its
component packer placed the groups by size, and one grown group reordered its neighbours. The flow-column rule moved
3.0%.

- The builder MUST NOT use `INCLUDE_CHILDREN` or ELK's interactive strategies in `layoutView`. Spike 2 measured both
  as slow and unstable at 300 nodes. `layoutCards` uses `INCLUDE_CHILDREN` for a view of at most 150 lines (R211).
- The browser creates ELK with `new ELK({ workerUrl })`, where `workerUrl` comes from
  `import workerUrl from 'elkjs/lib/elk-worker.min.js?url'` and `ELK` from `elkjs/lib/elk-api`. The tests create ELK
  from `elkjs/lib/elk.bundled.js`, which runs in Node.
- `layoutKey(view)` is the JSON text of the node ids, parents, widths and heights, and the edge ids, in view order.
  A group's `count`, the labels and `seq` do not enter it. It is deleted in `groundwork` step `prune` with W15: the
  page's key is `cardLayoutKey` (R211).
- W14 setup: the test adds, to a copy of `snapshot_300.json`, one node `/perception/unit0/node_new` in an existing
  namespace, one new topic `/topic_new` from it to a node there, and makes it a subscriber of two existing topics
  whose publisher is in that namespace. It uses one `OrderRegistry` for both builds, and compares absolute positions
  of `node` boxes. A box moved when its top-left corner moved more than 180 px. From `groundwork` step `prune`, the
  two builds are card views with `frameBy=namespace` (every namespace an open frame, one `OrderRegistry` and one
  `ColourRegistry`), laid out by `layoutView(flowInput(view))`, and the boxes compared are the node cards.

### Live drawing (R33 to R35)

Expected picture of the small scenario, not measured:

```text
+- demo ------------------------------+     +- camera -----+     +- perception ----------------+
| [talker] --(o)--> [listener]        |     | [driver] ----+---> | [detector] --> [tracker]    |
|            \----> [late_node]       |     +--------------+     +-----------------------------+
+-------------------------------------+
late_node appears after 3 s and leaves after 6 s. The page does not reload.
```

Connection:

- The page connects to `/ws` on its own origin, with `ws:` or `wss:` to match the page.
- `connect` reports `live` on each open and `disconnected` on each close, then opens a new WebSocket after
  `RECONNECT_MS` = 2000 ms. Built as: it never reports `connecting`; the page starts in `connecting`, and
  `disconnected` holds until the new socket opens.
- A frame that is not JSON, or not a snapshot by `isSnapshot`, is ignored and the connection stays open.
- `connect` returns a stop function. Stopping closes the socket and does not reconnect.

Canvas:

- The page keeps one layout in flight. If a newer view arrives while a layout runs, the page drops the old result and
  lays out the newest view. A layout runs only when `layoutKey` changed; otherwise the page redraws with the last
  boxes.
- Built as: a layout that throws is logged as `roslurk: layout failed` and is not retried for the same layout key.
- React Flow gets one node per view node with `parentId`, `position`, `width`, `height`, and a custom type per kind:
  a box type (node, process, collapsed group), a group type (expanded group) and a dot type. Dragging and connecting
  are off. `minZoom` is 0.02. Handles sit left (target) and right (source) and are invisible.
- Edges use React Flow's bezier path function inside one custom edge component. The component renders its own
  `<path>` with the attributes of the page hooks; it does not rely on `BaseEdge` to pass them on.
  The component also draws the edge label at the path's midpoint as SVG text with a `--bg` halo, and one SVG `title`
  for the whole edge, so hovering the hit path or the line shows the names.
- The page fits the view once, after the first layout of a snapshot that has a node, and then keeps the viewport.
  Built as: the page fits the view before it sets `window.__roslurk`, so the one-time fit never races a test.

Page hooks for tests:

- Every drawn view node (node, process, dot, and group, expanded or collapsed) and every drawn edge carries
  `data-view-id` (the view id) and `data-kind` (its `kind`). A group also carries `data-collapsed`, `true` or
  `false`. A faded element has the CSS class `faded` on the same element that carries `data-view-id`.
- An expanded group is two React Flow nodes: the group node, which draws only the background, and a header node
  (id `<group id>#header`, a child of the group at its top, 24 px high) that holds the toggle, the label, the count
  and the page hooks. React Flow lifts an edge between two children to their z-index, above their group's own node, so
  an edge that crossed a header inside the group node caught the clicks meant for its toggle (seen in B4).
- After each snapshot is drawn, the page sets `window.__roslurk = { seq, layoutMs, boxes, groups, dots, edges, loadedAt }`.
  `seq` is the snapshot's `seq`. `layoutMs` is the duration of the last layout that ran, rounded to ms. `boxes` counts
  nodes, processes and collapsed groups. `groups` counts expanded groups. `dots` and `edges` are counts. `loadedAt` is
  set once at page load and never changes.
- The page reads the URL parameter `expand`. From `clickable-graph` step 1 on, `expand=all` and `expand=none`
  override the start rule ([ADR-023](../docs/decisions/ADR-023-expand-url-parameter.md)). `skeleton` step 5 expands
  everything and ignores the parameter.
- Before the first snapshot, and while the snapshot has no visible node and no visible topic, the page shows an empty
  state in place of the canvas (Status bar), so `window.__roslurk` is not set for it. No B test reads the hook before a box is drawn.

### Interaction and look (R36 to R42)

Expected picture, not measured, source `fake:tests/fixtures/scenario_300.json`:

```text
 roslurk  fake  * live  300 nodes · 1000 topics · 300 processes        [ ] show infrastructure  [fit]
+----------------------------------------------------------------------------------------+
|  [> perception (60)] ===12===> [> navigation (48)] ====7===> [> base (48)]             |
|          \\                            ||                                              |
|           ====5====> [> manipulation (48)]     [> simulation (48)]   [> diagnostics (48)] |
+----------------------------------------------------------------------------------------+
Click the arrow on "navigation": the group opens and shows its 4 inner groups.
Click a box: every element not linked to it fades. Click the background: all return.
```

**UI state.** `App.tsx` holds four values: the start choice `defaultExpanded` (unset until the first snapshot with a
node), a set `toggled` of group ids the user clicked, the selected element id or none, and `showInfrastructure`
(starts false). `uiState.ts` holds the pure rules and imports no React, no React Flow and no elkjs. From `groundwork`
step `prune`, `expandedSet`, `focusSet`, `selectionText` and `spreadLabels` are deleted with the dot view
([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the card page's rules are `startZoom`, `lightState`,
`lightClass` and `cardSelectionText`. From step `foundation` they live in `viewport.ts`, `lights.ts` and
`selection.ts`, and `uiState.ts` is gone. Proposed signatures:

```ts
defaultExpanded(nodeCount: number, expand: string | null): boolean
expandedSet(groupIds: readonly string[], defaultExpanded: boolean, toggled: ReadonlySet<string>): Set<string>
focusSet(view: View, selected: string): Set<string>            // view node ids and edge ids
showEdgeLabel(edgeId: string, edgeCount: number, focus: ReadonlySet<string> | null): boolean
selectionText(view: View, snapshot: Snapshot, selected: string): { label: string; detail: string }
spreadLabels(labels: readonly LabelBox[]): Map<string, number>   // LabelBox = { id, x, y, width, height }, px
```

**Start state (R36).** When the first snapshot with a node arrives, the page chooses "expanded" if the snapshot has
30 nodes or fewer and "collapsed" otherwise. The count is `snapshot.nodes.length`, infrastructure nodes included (Q3). `expand=all` gives "expanded" and `expand=none` gives "collapsed",
whatever the count. Any other value is ignored. The choice is made once per page load
([ADR-018](../docs/decisions/ADR-018-readability-in-first-browser-slices.md)).

**Toggle (R37).** `expandedSet(groupIds, defaultExpanded, toggled)` returns the ids to pass to `buildView`: a group is
expanded when `defaultExpanded` differs from its membership in `toggled`. `groupIds` comes from
`allGroupIds(snapshot, showInfrastructure)`. So every group, also one that appears later, follows the start choice
until the user toggles it. A click on a group's toggle adds its id to `toggled` or removes it, and the page lays out
again. The viewport stays. `toggled` is never pruned: a toggled group that leaves the snapshot and comes back keeps
its state (Q3).

**Focus (R38).** While an element is selected, the page gives the class `faded` to every box, dot and edge outside the
focus set:

- Selected box or dot: the element; every edge that touches it; the element at the other end of each such edge; and,
  for each dot reached this way, every edge of that dot and the elements at their other ends.
- Selected edge: the edge; its two ends; and, if an end is a dot, every edge of that dot and the elements at their
  other ends.
- An expanded group never fades.
- A click on a box, a dot or an edge selects it. A click on the background clears the selection. A click on a group
  toggle toggles and does not select.
- A click on an expanded group's body, outside its children and its toggle, counts as a click on the background (Q3).
- When a newer view no longer holds the selected element, the page clears the selection (Q3).

**Edge labels (R39).** The page draws an edge's `label` if the edge is in the focus set, or if nothing is selected and
the view has 40 edges or fewer. This covers bundle counts too.

**Infrastructure toggle (R40).** The checkbox `show infrastructure` rebuilds the view with that value. Group ids then
come from `allGroupIds(snapshot, true)`.

**Status bar (R41).** One row above the canvas, `StatusBar.tsx`, a `<header>` with class `roslurk-bar` and
`data-testid="status-bar"`, holds in this order ([Q2](#q2-the-header-bar-against-r41)):

1. the name `roslurk`;
2. the source by `sourceLabel`: `dds:71` or `fake`;
3. a state mark, a dot in `--state-live`, `--state-connecting` or `--state-lost`, and the text `connecting`, `live`
   or `disconnected, retrying every 2 s`;
4. the counts `N nodes · M topics · K processes`: nodes and topics by `visibleCounts(snapshot, showInfrastructure)`,
   processes as the snapshot's participants, the singular for 1;
5. the selection, `data-testid="selection"`: the label and the detail that `selectionText(view, snapshot, selected)`
   returns (below), or nothing while nothing is selected;
6. the checkbox `show infrastructure` with `data-testid="toggle-infrastructure"`;
7. a `fit` button, `data-testid="fit"`, that fits the view.

`selectionText` gives:

| Selected | Label | Detail |
|---|---|---|
| node, process or group box | its view label | none |
| dot | the topic name | the topic's types, joined by `, ` |
| topic edge | the topic name | the topic's types, joined by `, ` |
| action edge | the action name | the action's types, joined by `, ` |
| bundle | `<source label> to <target label>` | `N links`, N = the count of its names; `1 link` for one |

Builder ruling: a bundle's view label is its count, which would repeat the detail, so the bar names its two ends.
Cost: look only.

The page title is `roslurk - <source>`, or `roslurk` before the first snapshot. In place of the canvas the page shows
one of three empty states:

| When | Text |
|---|---|
| no snapshot yet, connecting | `Waiting for the first snapshot...` |
| no snapshot yet, disconnected | `Cannot reach the roslurk server.` |
| the snapshot has no visible node and no visible topic | `Nothing seen on <source> yet. Start the system, or run roslurk scan to find the address of one.` |

[ADR-029](../docs/decisions/ADR-029-ascii-output.md) (all program text is ASCII) binds what roslurk prints in a
terminal. It does not bind the page, so the counts keep the `·` separator.

The group toggle has `data-testid="group-toggle"`.

**Elements (R42):**

| Element | Look |
|---|---|
| node box | radius 6 px, 1 px border, 12 px system font, label centred |
| process box | as a node box, with the `--process` background |
| expanded group | `--group` background, 1 px border, a 24 px header with the toggle `v`, the label, and the node count |
| collapsed group | a box with the toggle `>`, the label with its count, and a 2 px left border in `--accent` |
| dot | 10 px circle in `--edge` |
| topic edge | 1.2 px, `--edge`, closed arrowhead |
| action edge | as a topic edge, dashed |
| bundle edge | width `min(1 + log2(count), 6)` px, label is the count, closed arrowhead |
| selected element | 2 px `--accent` border or stroke |
| faded element | opacity 0.12 |

Each edge carries an SVG `title` with its `names`, one per line, for hover.

Built as, after the B8 screenshots:

- Every edge ends in a closed arrowhead, an SVG marker 8 px wide in `--edge`, or `--accent` while selected. A bundle has
  a direction too, so it gets one as well.
- An edge label is a small tag (10 px text, `--bg` fill, `--box-border` outline, at most 140 px wide, cut with an
  ellipsis), drawn in the edge's own SVG as a `foreignObject`: over its own line and under every box, so a box name
  always stays readable. A tag drawn above the boxes (React Flow's `ViewportPortal`) covered the names of collapsed
  groups on the 300-node page. Cost: a tag wider than the 48 px gap loses its ends under the two boxes, and a line
  drawn later can cross a tag.
- `spreadLabels` (W23) moves each shown label that overlaps an earlier one, in view order, up or down in 16 px steps
  (one tag height), at most 64 px. Bundles in opposite directions between one pair share a midpoint, and so do many
  bundles between two columns of groups. The label point is the bezier midpoint between the right middle of the
  source box and the left middle of the target box; the tag width is estimated as `min(140, 12 + 5.6 * characters)`.

**Theme tokens (R42).** Light values on `:root`; dark values when the browser prefers a dark scheme
(`@media (prefers-color-scheme: dark)`). The page background is `--bg`. From R1048 this is the theme `system`, the
default: each token holds both values as `light-dark(LIGHT, DARK)`, and `color-scheme` picks one. The owner replaced
the first nine values of the table below, and `--hl`, on 2026-12-01 (R1048); until then they were `#f7f8fa`,
`#ffffff`, `#c5cbd3`, `rgba(70,110,190,0.06)`, `#1c2128`, `#9aa3ae`, `#2f6fed`, `#fff7e0`, `#57606a` light and
`#14161a`, `#1f2329`, `#3a414b`, `rgba(120,160,240,0.08)`, `#e6e9ee`, `#5b6470`, `#6ea0ff`, `#3a3320`, `#9aa3ae` dark.

| Token | Light | Dark |
|---|---|---|
| `--bg` | `#f5f5f4` | `#0d1011` |
| `--box` | `#ffffff` | `#171b1d` |
| `--box-border` | `#d0d0cd` | `#2c3235` |
| `--group` | `rgba(0,0,0,0.035)` | `rgba(255,255,255,0.04)` |
| `--text` | `#1a1a19` | `#d6dcdf` |
| `--edge` | `#a3a3a0` | `#4d575c` |
| `--accent` | `#2f6fed` | `#5aa9ff` |
| `--process` | `#f6f1e0` | `#2e2a1c` |
| `--text-muted` | `#63635f` | `#7f8b90` |
| `--state-live` | `#2da44e` | `#3fb950` |
| `--state-connecting` | `#d4a72c` | `#d29922` |
| `--state-lost` | `#cf222e` | `#f85149` |

The last four tokens came with the header ([Q2](#q2-the-header-bar-against-r41)): muted text, and the dot of each
connection state.

React Flow 12 ships its own CSS. In its default light mode the pane is transparent (`rgba(0, 0, 0, 0)`) in both
schemes, so the page shows `--bg`; B8 checks both colours.

**Edge path style (a builder call, not an ADR).** The choice between bezier and `smoothstep` edges can
only be judged on a screenshot. The builder makes it after looking at the B8 screenshots and records it. Cost if wrong:
look only. Chosen on 2026-11-21 after the B8 screenshots: bezier (`getBezierPath`). The page has no edge routing
around boxes. A `smoothstep` edge runs in straight segments through any box in its way, and an edge from right to left
then doubles back over its own ends; a bezier curve keeps a backward edge visible as one loop.

**Screenshots.** With `SHOTS=1 pixi run e2e`, B8 writes four PNG files into `docs/shots/clickable-graph/`: both servers, light and dark. Names:
`small-light.png`, `small-dark.png`, `300-light.png`, `300-dark.png`. Before the `clickable-graph` step 1 gate the
builder looks at the four screenshots and fixes overlapping or unreadable labels.

### Cards, frames and settings (R201 to R224, `readable-graph`)

Status: step 1 built 2026-11-21: `settings.ts` and `cards.ts` hold R201 to R210 and the pure parts of R214 to R216,
and pass W201 to W210 and W212 to W214. Steps 2 and 3 put them on the page the same day. The rules the builder added where this text
was silent are [Q7](#q7-gaps-in-the-readable-graph-step-1-text). The idea, the measured numbers and the owner's choices are in
[../docs/research/readable-graph.md](../docs/research/readable-graph.md). The decisions are
[ADR-043](../docs/decisions/ADR-043-port-cards.md) (port cards),
[ADR-044](../docs/decisions/ADR-044-settings-frames-and-views.md) (settings, frames, views),
[ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md) (layout, [Q4](#q4-the-layout-of-a-small-card-view)) and
[ADR-046](../docs/decisions/ADR-046-open-with-the-url-settings.md) (the first picture, [Q5](#q5-the-start-rule-against-the-full-view)).

Step 2 switches the page to the card view. R26, R27, R36 and R39 are superseded with it, and so are their tests W5
to W9, W20 and the first half of W18. R38's fade becomes one value of `focus` (R215, step 3); B5 waits for it. R34,
R35, R37 and R40 to R42 stay in force on the card page; how each older browser test reads that page is in
[Q8](#q8-gaps-in-the-readable-graph-step-2-text). A view larger than 150 lines keeps the flow columns, and inside it a
container with more than 150 lines of its own gets flow columns too
([ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)).

Step 3 puts R214 to R219 on the page. The rules the builder added where its text is silent, the settled collisions
with B5, B6, B7 and B2, and the token `--hl` are in [Q9](#q9-gaps-in-the-readable-graph-step-3-text).

Step 4 adds the topic table under the graph and the mini-map (R220 to R224). Each look choice of the two is a setting
of R201 (ADR-044). Both follow the lighting of R215 and R216, and neither runs the layout. The builder's rules for
the gaps in the step 4 text are [Q10](#q10-gaps-in-the-readable-graph-step-4-text). Styles B and C (`linked` =
`pills`, `pairs`) wait until after step 5, the tile layout: each draws and lays out the graph a second way. They are
parked ([ADR-051](../docs/decisions/ADR-051-park-styles-b-and-c.md)).

Step 5 adds the tile layout (R225 to R229) as the value `tiles` of a new setting `layout`; `flow`, the rule of R211,
stays the default ([ADR-049](../docs/decisions/ADR-049-tile-layout.md)). A tile is laid out alone; the tiles are
packed to the window's ratio; a router of our own draws the lines between them. The spike behind it is
`spikes/tiles/RESULT.md` on the branch `spike/tiles`, summed up in the research page ("Tile spike"). The builder's rules for the gaps are
[Q11](#q11-gaps-in-the-readable-graph-step-5-text).

Expected picture, not measured, the live system `dds:77` with the default settings:

```text
 roslurk  dds:77  * live  24 nodes · 44 topics · 9 processes   [search topics]  [settings]  [legend]  [fit]
+- ros2_control_node · pid 1126652 · 5 ROS nodes ---+      +- robot_state_publisher --------- 1 in · 1 out -+
| +- joint_state_broadcaster ---- 0 in · 3 out -+   |      |  robot_state_publisher · pid 1126644           |
| |              /joint_states  JointState [BE] >---+----->|> /joint_states  JointState [BE]                |
| |  /dynamic_joint_states  DynamicJointState   o   |      |        /robot_description  String [TL]       >-+--> ...
| |        ~/transition_event  TransitionEvent  o   |      +------------------------------------------------+
| +---------------------------------------------+   |
+---------------------------------------------------+
> a linked row, with a line.  o a loose row: one end only, no line.  The frame is one OS process.
```

**Words.** A *card* is the box of one ROS node, or of one process that has endpoints with no node. A *row* is one
topic or action end on a card. A *link* is one visible topic or action with its writers and readers. A *frame* is a
box around cards. A *box* is a folded frame. A *line* joins two rows, or two boxes. The *writer* of a topic is a
publisher; of an action, a client. The *reader* is a subscriber; of an action, a server.

**Settings (R201).** `settings.ts` holds the type, the defaults and the URL form. It imports no React, no React Flow
and no elkjs. The first value of each row is the default.

| Field | Values | What it sets |
|---|---|---|
| `view` | `full`, `condensed` | one card per ROS node, or one box per OS process |
| `frameBy` | `process`, `namespace`, `none` | what a frame stands for |
| `colourBy` | `process`, `namespace`, `package`, `none` | what a colour stands for |
| `linked` | `rows`, `pills`, `pairs` | how a linked topic is drawn: styles A, B, C of ADR-043 |
| `lineName` | `each`, `once`, `fit`, `none` | the topic name on a line: every line with room reserved; once per topic with room reserved; where a straight run has room; never |
| `lineShape` | `ortho`, `curved` | right angles, or curves |
| `layout` | `flow`, `tiles` | how frames and cards are placed: by data flow (R211), or as tiles packed to the window with lines routed between them (R226) |
| `loose` | `all`, `cap3`, `count`, `hide` | how many loose rows a card lists |
| `quiet` | `card`, `merge`, `hide` | what a card with no row becomes |
| `clip` | `34`, `48`, `0` | the length a topic name is cut at; 0 never cuts |
| `density` | `normal`, `compact` | row height and gaps |
| `theme` | `system`, `light`, `dark`, `sepia`, `sequoia` | the colours: the browser's scheme, or one theme forced (R1048) |
| `font` | `mono`, `inter`, `plex`, `system` | the font of the UI text and of the table's rows; the cards keep the mono font (R1051) |
| `focus` | `highlight`, `fade` | what a selection does to the rest |
| `actions` | `true`, `false` | draw actions |
| `infra` | `false`, `true` | draw infrastructure topics, nodes and actions (R23's rule) |
| `legend` | `true`, `false` | the legend is open |
| `showProcess` | `true`, `false` | process name and PID |
| `showCounts` | `true`, `false` | `N in · M out` on a card |
| `showType` | `true`, `false` | the message type on a row |
| `showQos` | `true`, `false` | the tags `ACT`, `BE`, `TL` |
| `showRate` | `true`, `false` | a rate on each row of a counted topic (`inspect`, R326) |
| `relNames` | `true`, `false` | `~/x` for a topic under the card's own name |
| `shortIds` | `false`, `true` | shorten a long number at the end of a node name |
| `listNodes` | `true`, `false` | a box lists its ROS nodes |
| `hover` | `true`, `false` | resting the pointer on a row or line lights its topic |
| `search` | `true`, `false` | the search field |
| `table` | `true`, `false` | the topic table under the graph; `false` first until R1045 |
| `tableState` | `true`, `false` | the table's state column: the row mark and `linked`, `bus` or `loose` |
| `tableType` | `true`, `false` | the table's type column: every type, in full |
| `tableWriters` | `true`, `false` | the table's writers column: publishers and action clients |
| `tableReaders` | `true`, `false` | the table's readers column: subscribers and action servers |
| `tableQos` | `true`, `false` | the table's QoS column: the tags `ACT`, `BE`, `TL` |
| `tableRate` | `true`, `false` | the table's rate column (`inspect`, R327) |
| `tableSort` | `name`, `type`, `state`, `writers`, `readers` | the order of the table's rows |
| `tableDir` | `natural`, `reverse` | the order of `tableSort`, or that order reversed (R1057) |
| `minimap` | `true`, `false` | the mini-map |
| `minimapCorner` | `bottom-right`, `bottom-left`, `top-right`, `top-left` | the corner of the canvas the mini-map sits in |
| `minimapSize` | `medium`, `small`, `large` | the mini-map's size: 200 × 150, 140 × 105 or 300 × 225 px |
| `panel` | `true`, `false` | a click opens the inspect panel (`inspect`, R317) |
| `panelWidth` | `medium`, `narrow`, `wide` | the panel's width: 380, 300 or 520 px |
| `panelProcess` | `true`, `false` | the panel's process block |
| `panelQos` | `true`, `false` | the panel's QoS of each writer and reader |
| `panelServices` | `true`, `false` | the panel's services and actions of a node |
| `panelRate` | `true`, `false` | the panel's rate line of a topic |
| `panelMessage` | `true`, `false` | the panel's live message of a topic |
| `panelType` | `true`, `false` | the panel's type tree of a topic, down to primitives (R333), and of an action's and a service's parts (R1043) |
| `msgView` | `tree`, `json` | a message as indented fields, or as JSON text |
| `arrayCap` | `20`, `100`, `0` | the items shown per array; 0 shows all |
| `panelLit` | `true`, `false` | a panel entry lights while the element under the pointer lights it (R331) |

- `parseSettings(query)` returns the defaults for an empty query. It takes a field when the query holds its name with
  one of its values, and ignores every other key and value. `expand=all` gives `view=full` and `expand=none` gives
  `view=condensed` when the query has no `view` ([ADR-023](../docs/decisions/ADR-023-expand-url-parameter.md)).
- `settingsQuery(settings)` returns the fields that differ from the default as `name=value` joined by `&`, in the
  order of the table. `parseSettings(settingsQuery(s))` equals `s`.
- Three ticks of the prototype are behaviour, not settings: a click folds one frame (R207), the choices live in the
  URL (R217), and the details panel is the setting `panel` of `inspect` (R329).

**Links (R202).** `cards.ts` holds the card view model. It imports no React, no React Flow and no elkjs.

- A topic or action is visible by R23's infrastructure rule with `infra`. No action is visible while `actions` is false.
- An endpoint's card is `node:` + its node id. An endpoint with no node belongs to the card `proc:` + its participant
  id (R28's label rule). An endpoint of a hidden node is ignored.
- A link's writers and readers are sets of card ids. Its pairs are every (writer, reader) with two different cards.
- A link is `bus` when it has a pair and it is an infrastructure topic or has more than 12 pairs
  ([Q6](#q6-the-bus-threshold)). It is `linked` when it has a pair and is not a bus. Else it is `loose`.

**Cards and rows (R203, R204).**

```ts
type Row = {
  topic: string                 // full topic or action name; '' on a "more" row
  kind: 'topic' | 'action'      // 'topic' on a "more" row
  side: 'in' | 'out'
  state: 'linked' | 'bus' | 'loose' | 'more'
  label: string                 // the shown name
  type: string                  // the short type, or ''
  tags: ('ACT' | 'BE' | 'TL')[]
  colour: number | null         // palette index of the row's line; null is neutral
  port: string | null           // "<card id>|<side>|<topic>" when a line ends on this row
}
type Card = {
  id: string                    // "node:/a/b/talker" or "proc:<participant id>"
  kind: 'card'
  frame: string | null          // id of the frame around it
  title: string
  sub: string | null            // the process line, or null
  counts: string                // "3 in · 5 out", or ''
  colour: number | null
  rows: Row[]
  width: number                 // px
  height: number
}
```

- A card gets one `in` row for each link it reads and one `out` row for each link it writes. `in` rows come first.
  Inside a side the order is `linked`, `bus`, `loose`, then the topic name.
- `label` is the topic name. With `relNames`, a topic that starts with the card's node id and `/` shows as `~` plus
  the rest. A label longer than `clip` keeps its first `ceil(clip / 2) - 1` characters, then `…`, then its last
  `floor(clip / 2)` characters.
- `type` is the last segment of the link's first type, cut the same way at 22 characters; `''` without `showType`.
- `tags`, in this order: `ACT` for an action; `BE` when any endpoint of the link is best effort; `TL` when any is
  transient local. Empty without `showQos`.
- `counts` counts every row of each side before R205 trims any; `''` without `showCounts`.
- `title` is the node name when `frameBy` is `namespace`, else the full node name without its first `/`. A process
  card's title is R28's label. With `shortIds`, a title that ends in `_` and 6 or more digits, or `_` and 10 or more
  hex characters, keeps `_…` and its last 4 characters.
- `sub` is `<process name> · pid <pid>` when `showProcess` is on and the card is not inside a process frame. A
  missing process name falls back as R1130 says; a missing PID drops the ` · pid` part.

**Loose rows and quiet cards (R205).**

| `loose` | A side with n loose rows shows |
|---|---|
| `all` | all n |
| `cap3` | all n when n is 4 or fewer; else the first 3, then one `more` row `+<n - 3> more loose <side>` |
| `count` | one `more` row `<n> loose <side>` when n is 1 or more |
| `hide` | none |

A *quiet* card has no row before trimming. With `quiet` = `card` it stays, as a header only. With `merge`, the quiet
cards of one frame, or of the root, become one list `quiet:<frame id>` or `quiet:root` with their titles. With `hide`
they are left out.

**Frames (R206).**

- `frameBy` = `process`: one frame `pg:<participant id>` for each participant with two or more nodes left after
  `quiet` = `hide` took its share. A node in a merged quiet list counts. The frame's label is the process line of
  R204; its tail is `<n> ROS nodes`.
- `frameBy` = `namespace`: the groups of R24, with ids `ns:<path>`, nested.
- `frameBy` = `none`: no frame.
- A node with several participants (a duplicate name, [ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md))
  belongs to the first.

**Folded frames and the condensed view (R207).** `App.tsx` keeps the `toggled` set of R37.
`foldedSet(frameIds, view, toggled)` returns the frames to fold: a frame is folded when (`view` is `condensed`)
differs from its membership in `toggled`. With `frameBy` = `process`, the condensed view makes every participant a
frame, also one with a single card. `frameBy` = `none` counts as `process` there. A folded namespace frame hides the
frames inside it, as R25 does.

A folded frame is one box:

```ts
type Box = {
  id: string; kind: 'box'       // the frame id
  title: string                 // the frame label
  lines: string[]               // with listNodes: the titles of its cards, at most 12, then "+<n> more"; else ["<n> ROS nodes"]
  foot: string[]                // "<a> loose out · <b> loose in" unless loose is hide; "<c> topics inside" when c >= 1 ("1 topic inside")
  colour: number | null; width: number; height: number
}
```

**Lines (R208).** The *rep* of a card is the card, or the outermost folded frame around it.

| Case, for each pair of a `linked` link | Drawn, with `linked` = `rows` |
|---|---|
| both reps are cards | one line `line:<kind>:<name>:<writer>><reader>` from the writer's port to the reader's port, `kind` `topic` or `action` |
| the reps differ and one is a box | the link joins the pair line `line:pair:<rep of writer>><rep of reader>`; the row on an open card stays `linked` with `port` null |
| the reps are the same box | nothing; the link counts once as "inside" in the box's foot |

A port line names one link. A pair line lists every link it carries, sorted, each as a row text of R204 with no card.
`lineName` sets which port lines carry their name; a pair line always lists its names. The styles `pills` and `pairs`
are not specified yet; they come in a later step.

**Colour (R209).** A `ColourRegistry` gives each key a palette index from 0 to 9 for the life of the page. On the
first snapshot the keys rank by their number of cards, largest first, then by key. A later key takes the next free
index. A key past the tenth gets null, the neutral colour.

| `colourBy` | Key | Card and box | Line and its two rows | Frame |
|---|---|---|---|---|
| `process` | participant id | its process | the writer's process | its process, when `frameBy` is `process` |
| `namespace` | namespace | its namespace | the writer's namespace | its namespace, when `frameBy` is `namespace` |
| `package` | the first segment of the link's first type | null | the link's package | null |
| `none` | none | null | null | null |

A pair line takes the colour of its writer rep's card or box. An `in` row with several writers takes the first by
order.

**Order and sizes (R210).** `buildCards(snapshot, settings, folded, order, colours)` returns
`{ frames, cards, boxes, quiet, lines }`, each sorted by `OrderRegistry` rank, a frame before what it holds. From
`groundwork` step `foundation` the third argument is `toggled`: `buildCards` calls `foldedSet` on the frames of its
own scan of the snapshot, so the page calls one function. The view also holds `cardOfEndpoint` (endpoint id to the
card it sits on, for each endpoint of a visible topic on a shown node or none) and `drawnAs` (card id to the card, the
box of its outermost folded frame, or null for a card in a quiet list). `markedIds` and the inspect panel's targets
read them; `cardLayoutKey` does not. New ids
rank kind by kind in that order, sorted by id inside a kind, as R29 does. Sizes in px, text 11 px monospace at
6.82 px per character:

| Element | Width | Height |
|---|---|---|
| row | name, plus 10 and the type when shown, plus 12 and the tag text per tag | 16; 14 with `density` = `compact` |
| card | the widest of: title times 1.08 plus counts plus 34; `sub` plus 20; the widest row plus 30; 110 | header 21, or 36 with `sub`; then 12, the rows, 5 between the `in` and `out` blocks, and 4 |
| box | the widest text plus 24 | 24, the lines, 8 and the foot when it has one, 6 |
| frame | set by the layout | set by the layout |

**Layout (R211).** The rule is [ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md), accepted by the owner on
2026-11-21 ([Q4](#q4-the-layout-of-a-small-card-view)), amended by
[ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md). `layoutCards(view, elk, density)` in
`cardLayout.ts` returns a rectangle per frame, card, box and quiet list, and for each line its points and the place
of its name ([Q8](#q8-gaps-in-the-readable-graph-step-2-text) gives the shapes). It imports elkjs types only and gets
the ELK instance as an argument, as `layoutView` does. This is the rule of `layout` = `flow`; `layout` = `tiles` uses
`layoutTiles` (R226).

- A view with 150 lines or fewer goes to ELK in one layered pass: each frame a compound node with padding
  `top=30, left=12, bottom=12, right=12`, each port fixed at its row (`elk.portConstraints: FIXED_POS`, `WEST` for
  `in`, `EAST` for `out`), `elk.hierarchyHandling: INCLUDE_CHILDREN`, `elk.edgeRouting: ORTHOGONAL`,
  `elk.layered.considerModelOrder.strategy: NODES_AND_EDGES`, `elk.layered.nodePlacement.strategy: BRANDES_KOEPF`,
  `elk.separateConnectedComponents: true`. A line whose name has reserved room carries an ELK label with
  `elk.edgeLabels.inline: true`.
- A larger view keeps the rule of R30 ([ADR-042](../docs/decisions/ADR-042-flow-columns.md),
  [ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)): `layoutCards` hands `layoutView` the
  input of `flowInput(view)`, where a frame is a container and a card, a box or a quiet list is a box. A line then has
  two points, its two ports, and no name.
- Spacing, `normal` and `compact`, on the one-pass path: between layers 56 and 36; between nodes 16 and 10; edge to
  edge 9 and 7; edge to node 14 and 10. The flow-column path keeps `ELK_OPTIONS` and R30's padding.
- `cardLayoutKey(view, density)` is the JSON text of what the layout reads: the density, the ids, frames and sizes of
  frames (with the width of each frame's header), cards, boxes and quiet lists, each card's ports in row order, and each line's id, ends, ports and name
  size. The page lays out again only when it changed (R34).

**Drawing and page hooks (R212, R213).**

- React Flow draws one node per frame, card, box and quiet list, and one edge per line. Each carries `data-view-id`
  and `data-kind` (`frame`, `card`, `box`, `quiet`, `line`); each row carries `data-row` with its topic and
  `data-state`.
- A line follows the points of the layout with corners of radius 5 px. With `lineShape` = `curved`, or with two
  points only, it is one bezier curve between its ends. It ends in a closed arrowhead. An action line is dashed.
- A row shows a filled triangle when `linked`, a hollow circle when `loose`, a filled square when `bus`. `out` rows
  are right-aligned, so a name stands next to the point where its line leaves.
- Colours come from ten palette tokens `--k0` to `--k9`, light and dark, and the tokens of R42.
- `window.__roslurk` gains `cards`, `frames` and `lines`; `boxes` then counts folded frames. Built as
  `{ seq, layoutMs, cards, frames, boxes, quiet, lines, loadedAt }`; `groups`, `dots` and `edges` leave with the
  dot view (Q8).
- `CardCanvas.tsx` draws the view. It keeps the canvas rules of R34 (one layout in flight, a layout only when
  `cardLayoutKey` changed, the viewport kept). From `groundwork` the first two live in `layoutScheduler.ts`, which
  keeps the last four layouts by key, so a key that comes back is drawn with no run. From step 3, R218's start zoom replaces R34's one fit after the first
  layout of a snapshot with a card or a box.
- Screenshots (B207), looked at on 2026-11-21. `docs/shots/readable-graph/small-light.png` and `small-dark.png`: the
  small fixture's cards, each with its process line, its counts and one row per topic with its type, joined by named,
  coloured lines with arrowheads. The dark one caught `late_node`, so `/chatter` fans out to two readers with rounded
  corners. `300-light.png` and `300-dark.png`: all 300 cards fitted to the window in flow columns, too small to read
  until R218's start zoom (step 3). Fixed before the gate: a line ran through its own name, an open process frame cut
  its label and PID, and React Flow's attribution sat on a light plate in the dark scheme.
- Screenshots of step 3, looked at on 2026-11-21. Each shot has the status bar's `search topics` field, `settings`,
  `legend` (pressed) and `fit`, and the legend column at the right. `small-light.png` and `small-dark.png`: the whole
  graph at scale 1.25 (the cap), centred left of the legend; the legend lists the six processes with their colours,
  the triangle and the solid line. `300-light.png` and `300-dark.png`: the top left of the graph at 10 px text, every
  name, PID, count and type readable; the legend lists the ten palette colours, the triangle, the circle, the square
  and the solid line. React Flow's attribution covers the corner of one card label at the bottom right; that predates
  step 3. A shot of `?focus=fade` with the talker's `/chatter` row selected, kept outside the repository: the two
  cards with a 2 px `--accent` border, both `/chatter` rows on `--hl`, the line 3 px wide, every other card, row and
  line at 0.12, and the bar reading `/chatter std_msgs/msg/String`.
- Screenshots of step 4, looked at on 2026-11-22. The four of B207 now hold the mini-map at the bottom right,
  200 × 150 px: on the small page it covers no card; on the 300-card page it covers the bottom right corner of the
  canvas, where the owner can move or shrink it. The four of B212: `small-table-light.png`, the table under the
  cards with its six columns, sorted by topic (`topic ↑`), the `/chatter` row on `--hl` with `demo/late_node,
  demo/listener` as readers, and both `/chatter` lines and rows lit. `300-table-dark.png`, the 300 cards over a table
  sorted by readers (`readers ↓`): the bus topics first, each readers cell cut with `…`, and the `topic_12` matches
  lit in the cards and in the table. `small-minimap-dark.png` and `300-minimap-light.png`, the mini-map 300 × 225 px:
  every card a rectangle in its process colour (grey past the tenth process), the window outlined in `--accent`,
  and the search matches on `--hl` inside an `--accent` outline. React Flow's attribution sits under the mini-map's
  corner.

**Legend (R214).** `legendEntries(view, settings)` in `cards.ts` (`legend.ts` from `groundwork`) returns one entry for every mark the current view
draws, and none for a mark it does not draw. The page shows them in a panel, `data-testid="legend"`, while `legend`
is on:

| Mark | Entry |
|---|---|
| each colour in use | a swatch and its key: the process line, the namespace or the package |
| filled triangle | a linked topic: it has a line |
| hollow circle | a loose topic: no reader, or no writer |
| filled square | a bus topic, such as `/rosout`: on many nodes, drawn with no line |
| `BE` | best effort: a message may be dropped |
| `TL` | transient local: a late reader gets the last messages |
| `ACT` | an action |
| solid line | a topic, from writer to reader |
| dashed line | an action, from client to server |
| `~/` | a topic under the node's own name |
| frame | one OS process with its PID; or one namespace |
| dashed list | nodes with nothing to show |

**Focus and hover (R215).** A click on a card, a row, a line or a box selects it. `litSet(view, selected)` (in
`lights.ts` from `groundwork`, with `searchSet`, `lightState` and `lightClass`) returns what is lit:

- a row or a line: every row and line of the same topic or topics, and their cards and boxes;
- a card or a box: itself, its lines, the rows at their far ends, and those cards and boxes.

A lit element gets the class `roslurk-lit`: a line 3 px wide, a row on a `--hl` ground, a card with a 2 px border in
`--accent`. With `focus` = `highlight` no other element changes. With `focus` = `fade` every other card, box, row and
line also gets `faded` (R38). A click on the background clears the selection. With `hover` on, resting the pointer on
a row or a line lights its set in the same way until the pointer leaves; a selection stays under it.

**Search (R216).** With `search` on, the status bar holds a field `data-testid="search"`. While it holds text,
`searchSet(view, text)` gives every row and line whose topic name contains that text, ignoring case, with the cards
and boxes they sit on or join (Q9), and the page lights them as a selection would. `matchTopics`, which gave the rows
and lines alone, is deleted in `groundwork` step `prune` with W214.

**Settings panel and URL (R217).** The settings panel, `data-testid="settings"`, lists every field of R201 by group, with the labels of
[../docs/research/readable-graph.md](../docs/research/readable-graph.md). A change rebuilds the view and writes
`settingsQuery` to the URL with `history.replaceState`; the page never reloads.

**Zoom (R218).** After the first layout of a snapshot that has a card, the page shows the whole graph if 11 px text
then stays at 10 px or more on screen. Else it shows the top left of the graph with 10 px text. `startZoom(graph,
window)` in `uiState.ts` (`viewport.ts` from `groundwork`) returns that scale and offset; the scale is never above 1.25. After that the viewport stays
where the owner puts it (R34). The `fit` button shows the whole graph at any text size.

**Status bar (R219).** R41's row stays. Its counts read `visibleCounts(snapshot, settings.infra)`. The
`show infrastructure` checkbox moves into the settings panel as `infra`. The selection text names a row or a port
line by its topic and types, a pair line by its two ends and `N links`, a card or box by its title.

**Topic list (R220).** `buildCards` also returns `topics`: one entry per visible topic and action (R202) with at
least one writer or reader card. The table reads it.

```ts
type TopicEntry = {
  id: string                    // "link:topic:/chatter" or "link:action:/move"
  kind: 'topic' | 'action'
  name: string                  // the full name, never cut
  types: string[]               // every type of the topic or action, in full
  state: 'linked' | 'bus' | 'loose'
  tags: ('ACT' | 'BE' | 'TL')[] // every tag the link earns (R204), whatever `showQos` says
  writers: string[]             // the titles of the writer cards, by OrderRegistry rank
  readers: string[]             // the titles of the reader cards, by rank
  ends: string[]                // the reps (R208) of its writers and readers: open cards and boxes, by rank, once each
}
```

- `infra`, `actions` and hidden nodes act on the list as they act on the rows (R202). The fold, `loose`, `quiet`,
  `clip`, `relNames`, `showType` and `showQos` do not change which entries it holds, nor their names, types or tags.
  The fold changes `ends` only.
- The list is sorted by name, then `action` before `topic`.

**Topic table (R221).** `tableRows(view, sort)` in `cards.ts` (`topicRows.ts` from `groundwork`) returns `view.topics` in the order of `tableSort`:

| `tableSort` | Order |
|---|---|
| `name` | by name, as `topics` |
| `type` | by the types joined by `, `, then by name |
| `state` | `linked`, then `bus`, then `loose`, then by name |
| `writers` | the most writers first, then by name |
| `readers` | the most readers first, then by name |

While `table` is on, the page shows the table, `data-testid="topic-table"`, under the canvas. It took 35% of the
height under the status bar, at least 120 px; from R1047 it starts 240 px high and a drag on its top edge sets its
height. The canvas keeps the rest. The table scrolls on its own, under a
header row that stays in place. Each body row carries `data-link` with its entry id and the ARIA role `row`, and from
R1055 `data-state` with its state. The columns, in this order, each
shown only while its setting is on:

| Column (`data-column`) | Setting | A cell holds | A header click sets `tableSort` to |
|---|---|---|---|
| `state` | `tableState` | the row mark of R212 and the word `linked`, `bus` or `loose` | `state` |
| `topic` | always | the full name | `name` |
| `type` | `tableType` | the types, joined by `, ` | `type` |
| `writers` | `tableWriters` | the writer titles, joined by `, `; `-` when none | `writers` |
| `readers` | `tableReaders` | the reader titles, joined by `, `; `-` when none | `readers` |
| `qos` | `tableQos` | the tags, as on a row | no sort |

A header click writes the URL as a panel change does (R217). The header of the current order carries `aria-sort`:
`ascending` for `name`, `type` and `state`, `descending` for `writers` and `readers`. A cell too long for its column
ends in `…` and holds its full text in `title`.

**Table lighting (R222).** A *link id* is the `id` of a topic entry.

- A click on a table row selects its link id. With `hover` on, resting the pointer on a table row lights its set
  until the pointer leaves, as on a row of a card.
- `litSet(view, linkId)` holds the link id, every row and line of the topic with their cards and boxes (as a click
  on one of its rows lights), and its `ends`. So a topic folded inside a box, or trimmed by `loose`, still lights the
  card or the box it lives on.
- `lightState` also lights the link id of every topic that has a lit row, a lit line or a lit link id. So a click,
  a hover or a search on the canvas lights the table rows of the topics it lights. As in `searchSet`, a topic and an
  action with one name light together.
- A table row takes its classes from `lightClass(light, linkId)`: `roslurk-selected`, `roslurk-lit`, or `faded` under
  `focus` = `fade`. A lit row sits on `--hl`.
- `cardSelectionText` names a link id by the full name and its types joined by `, `, and returns null when
  `view.topics` does not hold it.
- When the selection changes and the table holds a lit row, the table scrolls the first lit row, in table order, into
  view. A hover or a search never scrolls the table.

**Mini-map (R223).** While `minimap` is on, the canvas shows React Flow's `MiniMap` (12.12.1, class
`roslurk-minimap`, React Flow's `data-testid="rf__minimap"`) in the corner `minimapCorner`, at the size
`minimapSize` gives.

- It draws one rectangle per frame, card, box and quiet list, at its place in the layout, and nothing for a frame
  header or a line. Each rectangle carries `data-mini` with its view id and `data-mini-kind` with its kind, never
  `data-kind`, so a locator of R213 finds the canvas element only.
- A card or a box fills with its colour token, or `--box-border` when it has none. A frame is an outline in its token
  over 8% of it; a quiet list a dashed outline.
- A card or a box takes the class `lightClass` gives its id: lit and selected ones fill with `--hl` inside a 2 px
  `--accent` outline that keeps its width at any scale, and faded ones drop to 0.12. Frames and quiet lists take no
  class, as on the canvas.
- A drag inside the mini-map pans the canvas and the wheel zooms it (`pannable`, `zoomable`). A click centres the
  canvas on the clicked point and keeps the zoom.

**No layout from the table and the mini-map (R224).** Opening or closing the table or the mini-map, a change of any
of their eight settings, and a click or a hover on a table row keep `cardLayoutKey`, so the page lays out no more
often. `window.__roslurk` gains `layouts`, the count of layouts the page ran since it loaded:
`{ seq, layoutMs, layouts, cards, frames, boxes, quiet, lines, loadedAt }`.

`VIEW_FIELDS` in `cards.ts` lists the fields that `buildCards`, `allFrameIds` and `legendEntries` read. The page
builds the card view again only when one of them changes, so a change of `linked`, `lineShape`, `layout`, `focus`,
`hover`, `search`, `legend` or any table or mini-map field keeps the view and does not redraw the cards.

**Layout setting (R225).** `layout` is `flow` (the default: R211) or `tiles` (R226 to R228)
([ADR-049](../docs/decisions/ADR-049-tile-layout.md)). It is not in `VIEW_FIELDS`, so a change keeps the card view.
`cardLayoutKey(view, density, layout)` holds it, with `flow` when the argument is left out, so a change runs the
layout once. The canvas calls `layoutFor`, which runs `layoutTiles` when `layout` is `tiles`, else `layoutCards`.
The settings panel lists `layout` in the group `View`: "Layout: Follow the data flow; Tiles: fill the window, lines
routed between them".

**Tiles (R226).** `layoutTiles(view, elk, density)` in `tileLayout.ts` returns the shape of `layoutCards` (Q8):
`rects` relative to each element's frame, `routes` in page coordinates. It imports elkjs types only and gets the
ELK instance as an argument.

- A *tile* is an open frame that holds no open frame, or a card, box or quiet list that sits in no such frame. An
  open frame that holds open frames is a *container*: it packs its children and is no tile.
- A line is *inside* a tile when both its ends lie in the tile; else it runs *between* tiles.
- ELK lays out each frame tile alone, all of them in one call under a wrapper with `elk.algorithm: fixed`. A frame
  tile gets the options of R211's one pass with the spacing of `density`, padding `top=30, left=12, bottom=12,
  right=12`, at least its header's width (`frameHeaderWidth`), `elk.portConstraints: FIXED_SIDE`, and its own lines
  with their names as in R211.
- Each row that has a line between tiles gets one port on its frame tile's own edge, east for an `out` row and west
  for an `in` row, and one *leg*: an ELK edge from the row's port to the frame's port, or back. A row whose topic
  leaves for several tiles has one port and one leg. An end with no row (a box, a pair line) uses the middle of its
  element's edge, as in Q8.
- A card, box or quiet list tile needs no ELK run: its ends are its rows, or the middle of its edge.
- ELK `rectpacking` packs the tiles in one call: the root to the ratio 1568 : 968 (`elk.aspectRatio`), 64 px between
  tiles and 64 px of padding ([ADR-050](../docs/decisions/ADR-050-names-between-tiles-cover-nothing.md)). A container packs its own children first, with the frame padding and at least its
  header's width. Tiles and containers keep view order: each takes the place of its first element in the list of
  cards, then boxes, then quiet lists (Q11). The packing never changes a tile's size.
- `rects`: a frame tile or a container at its packed place in its parent; an element inside a frame tile where ELK
  placed it; an element that is its own tile at its packed place.
- `routes`: a line inside a tile is ELK's route, shifted to page coordinates. A line between tiles is the writer's
  leg, then the router's path from tile port to tile port (R227), then the reader's leg. An end that is its own
  tile has no leg.

**Router (R227).** `routeChannels(obstacles, requests)` in `channelRouter.ts` returns `paths`, one path per request
in page px, and `failed`, the ids it could not route. It is pure: no React, no React Flow, no elkjs. `obstacles` are the tiles' page rectangles. A request has an id,
a start on an east edge and an end on a west edge.

- 4 px of clearance stay free round each tile, and a margin of 24 px round all tiles and ends lets a path run round
  the outside.
- The free space is cut into *cells*: each band between two successive tile edges (top or bottom, with clearance)
  splits into the free stretches between the tiles that cross it, and a stretch equal to one in the band above
  continues that cell. Two cells meet when they share at least 2 px of border.
- A* picks the cells, requests in id order. The cost of a step is the distance a point travels when it keeps its x
  through each border it can, plus 30 px per jog sideways, plus 6 px per path already through that border.
- The path leaves its start east to the middle of the first channel, runs up or down in the middle of the stretch
  it shares with as many borders as it can, jogs sideways at the middle height of a cell, and enters its end from
  the west. Every segment is level or upright.
- Runs at one x, or one y, rounded to 1 px, whose spans overlap take separate tracks centred on the channel: upright
  runs 4 px apart, level runs 18 px apart so a 14 px name fits between two; closer when the narrowest of their
  channels cannot hold them.
- A request whose start or end has no free cell beside it gets a straight line, and its id goes in `failed`.

**Names between tiles (R228).** On a line between tiles, `lineName` = `each` or `once` puts the name on a level run
of the route, at the first place where it covers no other line, no other name, no card, box or quiet list and no
frame header, the top 30 px of a frame ([ADR-050](../docs/decisions/ADR-050-names-between-tiles-cover-nothing.md)).
Places are tried from the middle of the longest run outward in steps of 8 px, 6 px clear of the run's ends, then on
shorter runs; lines go in id order, and each name placed blocks the next. A line with no such place has no name on
the line; its rows still show it. The layout returns the place as the route's `label`. No room is kept for a name
between tiles. `fit` and `none` act as in R212. Inside a tile `lineName` acts as in R211's one pass.

**The page (R229).** With `layout=tiles` the page draws the view with the same node and line types as `flow`: a
route of more than two points with rounded corners, a route of two points as one curve (R212). The start zoom, the
lighting, the table and the mini-map work unchanged. `window.__roslurk` keeps its fields.

Screenshots (B214), looked at on 2026-11-22, again after ADR-050. `docs/shots/readable-graph/small-tiles-light.png`:
the five cards of the small fixture packed in three rows; each line turns at right angles in the gaps; `/detections`
carries its name on a level run under the detector, clear of every other line. `300-tiles-dark.png` (`frameBy=namespace`): the start zoom at 10 px from the top left,
inside the tile `unit0`, where ELK keeps room for a name on every inner line, so the cards stand far apart; the lines
between tiles leave the frames and run in the gaps and round the outside; their names stand apart from each other and
from other lines; the mini-map shows the packed tiles.

### Inspect panel, messages and rates (R317 to R330, `inspect`)

Specified and built 2026-11-22. The decisions are [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md)
to [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md). Every look choice of the panel and of the rates is
a setting of R201, kept in the URL ([ADR-044](../docs/decisions/ADR-044-settings-frames-and-views.md)), so the owner
can tick one feature at a time on the live system. The builder's rules for the gaps are
[Q12](#q12-gaps-in-the-inspect-text).

Expected picture, not measured, the inspect fixture with `/chatter` selected:

```text
 roslurk  fake  * live  8 nodes · 6 topics · 8 processes  subscribed to 4 topics  [search topics]  [settings]  [fit]
+- demo/talker ------------- 0 in · 1 out -+          +- inspect ------------------------------------ [x] -+
|  talker · pid 1002                       |          | topic /chatter                                     |
|  /chatter  String  10 Hz  >--------------+--->      | std_msgs/msg/String · linked                       |
+------------------------------------------+          | writers  demo/talker  talker · pid 1002            |
                                                      |          reliable · volatile                       |
                                                      | readers  demo/listener  listener · pid 1001        |
                                                      | rate     10 Hz · 240 B/s · 1 writer matched        |
                                                      | message  received 37 · RIHS01 checked   [pause]    |
                                                      |   data: "Hello World: 7"                           |
                                                      +----------------------------------------------------+
```

**Settings (R329).** Twelve fields join R201's table: `showRate` after `showQos`, `tableRate` after `tableQos`, and
ten after `minimapSize`, in the settings panel's last group, `Inspect`. The first value is the default.

| Field | Values | What it sets |
|---|---|---|
| `showRate` | `true`, `false` | a rate on each row of a counted topic (R326) |
| `tableRate` | `true`, `false` | the table's rate column (R327) |
| `panel` | `true`, `false` | a click opens the inspect panel (R317) |
| `panelWidth` | `medium`, `narrow`, `wide` | the panel's width: 380, 300 or 520 px |
| `panelProcess` | `true`, `false` | the process block: process name, PID, host, vendor, participant ids; from `release`, the program of a local process (R932) |
| `panelQos` | `true`, `false` | reliability and durability of each writer and reader |
| `panelServices` | `true`, `false` | a node's services and actions |
| `panelRate` | `true`, `false` | a topic's rate, bytes per second and matched writers |
| `panelMessage` | `true`, `false` | a topic's live message |
| `panelType` | `true`, `false` | a topic's type as a tree of its fields, down to primitives (R333, after `panelMessage`); from R1043 also an action's and a service's parts |
| `msgView` | `tree`, `json` | a message as indented fields, or as JSON text |
| `arrayCap` | `20`, `100`, `0` | the items shown per array; 0 shows all |
| `panelLit` | `true`, `false` | a panel entry lights while the element under the pointer lights it (R331) |

`showRate` changes a row's width, so it is in `VIEW_FIELDS`. The other eleven are not: a change keeps the card view and
the layout (R330). `panelType` (R333) is not either.

**The panel (R317).** While `panel` is on and an element is selected, the side column shows the inspect panel,
`data-testid="inspect"`, above the settings panel and the legend, at the width `panelWidth` gives. Its close button,
`data-testid="close-inspect"`, clears the selection. A click on the background clears it too (R215), so the panel
follows the selection and keeps no state of its own. What it shows:

| Selected | The panel shows |
|---|---|
| a card `node:<id>` | the node panel (R318) |
| a card `proc:<participant id>` | the process block, and the topics of its endpoints that have no node |
| a box `pg:<participant id>` | the process block, and the titles of its nodes |
| a box `ns:<path>` | the namespace, and the titles of its nodes |
| a row, a port line or a link id of a topic | the topic panel (R319) |
| a row, a port line or a link id of an action | the action: name, types, servers and clients |
| a pair line | its links, each a button that selects that link id |

The process block, while `panelProcess` is on: per participant, the process name, `pid`, host, vendor and the
participant id. From `release`, a participant with a kept program also shows `executable` and `command` (R932). With two or more participants it also says `duplicate name: N participants`
([ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)).

`panelFacts(view, snapshot, selected, settings)` in `facts.ts` (pure) reads the selected id and returns the facts of
the row of the table above that it names, or null for an id the view does not hold. W313 checks the rows that W301 and
W302 do not. The panel names a card as the card does: `cards.ts` exports `cardTitle`, `processName` and `processLine`.

**Node panel (R318).** `nodeFacts(snapshot, nodeId, settings)` in `facts.ts` (pure) returns what the panel lists:
the full node id and its namespace; the process block; `publishes` and `subscribes`, one entry per topic with its
type, its QoS (`reliable` or `best effort`, `volatile` or `transient local`, while `panelQos` is on) and its link id;
and, while `panelServices` is on, the services it serves and calls and the actions it serves and calls. Topics and
actions follow `infra` and `actions` as the cards do (R202). A topic entry is a button that selects its link id; its
rate shows as on a row (R326).

**Topic panel (R319).** `topicFacts(snapshot, name, settings, view)` in `facts.ts` returns: the full name, every type
in full, the link state (R202) of the view's topic entry, so the panel and the cards agree; `writers` and `readers`, one entry per endpoint with its card title, its process line
and, while `panelQos` is on, its QoS. While `panelRate` is on, a rate line follows: `<rate> · <bytes>/s · N writers
matched`, or the state words of R326. While `panelMessage` is on, the message block follows (R325).

**Page messages (R320).** `wire.ts` holds the message types of [SPEC-snapshot.md](SPEC-snapshot.md),
`inspectText(topic)`, `watchText(topics)`, `isRates`, `isDefinitions` and `parseSampleFrame(buffer)`.

- `connect(url, onSnapshot, onState, WebSocketImpl, more)` keeps its first four parameters, so W16 and W17 stand as
  written. `more` holds `onRates`, `onDefinitions`, `onSample` and `onOpen`. The socket's `binaryType` is
  `arraybuffer`; a binary frame goes to `parseSampleFrame`, a text frame to the snapshot, rates or definitions guard.
  The returned stop function carries `send(text)`, which drops the text while the socket is not open.
- The page sends `inspect` at once when its *asked topic* changes. The asked topic is the topic of a selected row,
  port line or link id while `panel` is on and `panelMessage` or `panelRate` is on; else null. An action has none.
- The page sends `watch` 500 ms after the last change of the canvas window or of the view, when the list differs from
  the last one sent. The list is `visibleTopics` (R321) while `showRate`, or `table` and `tableRate`, is on; else
  empty.
- On each open (`onOpen`) the page sends both again, so a reconnect restores its requests.

**Topics in the window (R321).** `visibleTopics(view, layout, window, snapshot)` in `watch.ts` (pure) returns the
topics that have a row on an open card whose centre lies inside the canvas window, in flow coordinates. A `more` row
and an action row do not count, nor does a topic with no publisher in the snapshot. The list is sorted by the
distance from the window's centre to the topic's nearest row, then by name, and cut at `WATCH_MAX` = 1000.

**Decode (R322).** `decode.ts` imports `@foxglove/rosmsg` and `@foxglove/rosmsg2-serialization`
([ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md)).

- `definitionsFromTexts(rosType, texts)` joins the texts into the form `parse` reads: the type's own text first, then
  each nested type as `MSG: pkg/Name` and its text, joined by a line of 80 `=`, and parses it with `{ ros2: true }`,
  as the spike's `decode.ts` did.
- `definitionsFromBundle(rosType)` takes the type and its nested types from the Jazzy set of
  `@foxglove/rosmsg-msgs-common`. The page imports that package with a dynamic `import()`, so it loads only at the
  first decode that needs it.
- `decodeSample(definitions, bytes)` returns the message from one `MessageReader` per type and definition, kept for
  the life of the page, or the error text.

**Type hash (R323).** `typeHash(definitions)` returns the RIHS01 hash of a parsed type and its nested types, computed
by REP 2011: the type description as REP 2011's JSON, hashed with SHA-256 (`crypto.subtle`). It is a promise. The
fixture `tests/fixtures/type_hashes.json` holds the 203 hashes of the bench install (ROS 2 Jazzy, RoboStack), each
type to its hash, written by `pixi run -e bench type-hashes` from the install's `share/*/msg/*.json`.

**Which definition (R324).** `pickDefinition(announced, candidates)` takes the candidates in order: the server's
`texts` when not empty, then the bundle. It returns the first candidate whose `typeHash` equals the announced hash,
with the word `checked`. With no announced hash it returns the first candidate, with the word `unchecked`. Else it
returns none, with the announced hash, and the panel says `no definition for <type> with hash <hash>; add its share/
folder with serve --msgs DIR`.

**Message view (R325).** The message block, `data-testid="message"`, shows the newest sample of the selected topic:

- A head line: `received N`, then `RIHS01 checked`, `unchecked: the writers announce no hash`, or the no-definition
  text; and a button `data-testid="pause"`. While paused, the shown message holds and the count goes on; the button
  reads `resume`.
- With `msgView` = `tree`: `messageLines(value, settings)` in `messageView.ts` (pure) gives one line per field,
  `name: value`, 2 spaces deeper per level. A string shows in JSON quotes. A 64-bit integer shows in decimal. An array
  shows `name [n]`, then its items `[i]: value`, at most `arrayCap` of them, then `+<n - cap> more`. A `uint8` or
  `int8` array longer than 16 shows `name: <n> bytes`, then its first 16 bytes in hex and `…`.
- With `msgView` = `json`: the same capped value as `JSON.stringify(value, null, 2)`.
- With no definition, or a failed decode: the size and the first 256 bytes in hex, 16 per line.

From `groundwork`, `definitionStore.ts` runs one pick per type, hash, texts source and announced flag, which the message
block and the type block share, so a topic's definition is hash-checked once. It decodes each sample once per
definition, when the sample arrives or when its pick settles, outside the render. `SampleStore` keeps the newest sample
of the asked topic only: when the page asks for another topic or for none (R320), the old topic's sample goes and its
late frames are ignored, so a topic selected again shows `waiting for a message` until its next sample.

**Rates on rows (R326).** While `showRate` is on, each row of a topic, `in` or `out`, keeps a slot of `RATE_SLOT` =
8 characters for its rate, 8 px after its type, before its tags. The slot is there whether a rate is known or not, so
a rate never changes a card's width or runs a layout. A `more` row and an action row get no slot. R210's row width
gains `8 + RATE_SLOT × 6.82` px.

`rateText(entry)` in `rates.ts` (pure) gives the slot's text:

| State | Text | `title` of the slot |
|---|---|---|
| `counting`, `hz` under 10 | `9.9 Hz`: one decimal | `<hz> messages per second received by roslurk; best effort, so it may read low on a lossy network` |
| `counting`, 10 to 999 | `50 Hz`: no decimal | the same |
| `counting`, 1000 to 9999 | `1.2k Hz` | the same |
| `counting`, 10 000 or more | `12k Hz` | the same |
| `silent` | `0 Hz` | `no message in the last 5 s` |
| `waiting` | `…` | `counting` |
| `over_budget` | `budget` | `left out: the rate budget of serve is full` |
| `large` | `large` | `a large type: click the topic to count it` |
| `unmatched` | `no match` | `roslurk's reader matched no writer: the writer may announce a type roslurk cannot read` |
| `no_writer`, `off`, or no entry | nothing | none |

The slot carries `data-rate` with the state. `RateStore` in `rates.ts` keeps the entries of the latest `rates`
message, and each slot reads its topic's entry through `useSyncExternalStore`, as a row reads its lights (R215). So a
`rates` message redraws the slots only.

While `showRate` is on, the legend (R214) adds the entry `Hz`: "messages per second roslurk receives; best effort, so
it may read low on a lossy network", and one entry per state word the view shows.

**Rates in the table (R327).** While `table` and `tableRate` are on, the table (R221) gains the column `rate`
(`data-column="rate"`) after `qos`. A cell holds `rateText` of its topic. A header click does not sort it.

**Subscribed notice (R328).** The status bar shows `data-testid="subscribed"` while the latest `rates` message has
`subscribed` of 1 or more: `subscribed to N topics` (`1 topic`). Its `title`: `roslurk holds N best-effort readers
on this system; budget used: <msgs> of <cap> msg/s, <bytes> of <cap> B/s`. With `subscribing` false it reads
`not subscribing`, with the title `serve --no-subscribe`. With `subscribed` 0 it shows nothing. It is not a setting:
[ADR-034](../docs/decisions/ADR-034-rates.md) asks the page to state when roslurk subscribes. `window.__roslurk` gains
`subscribed` and `samples`, the count of `sample` frames since load.

**No layout from rates and the panel (R330).** A `rates` message, a `sample` frame, opening or closing the panel, and
a change of any of the eleven fields outside `VIEW_FIELDS` keep `cardLayoutKey` and `layouts`. A change of `showRate`
runs the layout once.

**Linked panel (R331).** The panel and the canvas light each other, as the table and the canvas do (R222):

- Each entry that names an element on the canvas is a button whose `data-select` holds that element's id. A topic or
  an action of a node or a process card, and a link of a pair line, select its link id. A writer, a reader, an action
  server or an action client selects its card, or the box that stands for the card while it is folded: its process box,
  else its outermost folded namespace box. A box's node titles, the services and the process block stay plain text:
  no element on the canvas stands for them.
- A click on an entry selects its id, so the panel then shows that element.
- While `hover` is on, the pointer on an entry lights what a click on it would light, as a row does (R215).
- While `panelLit` is on, an entry takes `roslurk-lit` while the element under the pointer, on the canvas, in the table
  or in the panel, lights its id. The selection alone lights no entry: it lights every element the panel lists.

`hoverLights(id)` of the light store (`lights.ts`) tells whether the hovered element lights an id.

**Selected card colour (R332).** Asked by the owner on 2026-11-22, after the four `inspect` steps: "highlight same
color around outline of selected node when selected". A setting of R201, `selectColour` (`true`, `false`; after
`hover`), in the settings panel's group `Finding`. While it is on, the selected card or box draws its 2 px outline in
its own colour, the colour of its left stripe (`--tint`), with a 3 px halo of that colour at 35% around it. A card
or box with no colour keeps `--accent`. The lit neighbours keep the `--accent` outline, so the selection stands apart.
With `selectColour=false` the selected card looks as before. It is a class on the canvas, outside `VIEW_FIELDS`, so a
change runs no layout (R330).

**Type tree (R333).** Asked by the owner on 2026-11-23: "need also topic type description in inspect panel like tree
breakdown of all subtypes down to primitives". A setting of R201, `panelType` (`true`, `false`; after
`panelMessage`), in the settings panel's group `Inspect`. While it is on, a topic's panel ends with the block
`definition`, `data-testid="type-tree"`:

- A head line: the type in full, then where its definition came from and its check: `from <source>` for the server's
  `texts` (the `source` of the `definitions` message, or `the server` when it is null) or `from the bundled Jazzy set`;
  then `RIHS01 checked`, `unchecked: the writers announce no hash`, or `not checked: no message yet`. With no
  definition it says the no-definition text of R324 and draws no tree.
- The tree: one line per field, in the order the `.msg` text declares them: the field name, then its type. A nested
  type is a fold (`<details>`, open at the start) whose summary is that line and whose body holds its own fields, 16 px
  deeper, down to the primitives. A line carries `data-field`, the field path from the root joined by `.`
  (`header.stamp.sec`).
- A type shows in full, `pkg/msg/Name`. An array adds `[]`, `[N]` or `[<=N]`; a bounded string shows `string<=N`. A
  field declared `byte` shows `byte`. The bundle's `time` and `duration` show as `builtin_interfaces/msg/Time` and
  `builtin_interfaces/msg/Duration`, each with `sec int32` and `nanosec uint32`, as ROS 2 declares them. A constant
  shows `NAME type = value`, muted, at its type's level, after the fields. A default value shows ` = value` after
  the type, muted.

`typeTree(definitions)` in `typeTree.ts` (pure) returns the tree; it imports no React. The block reads the same
definition as the message block: the candidates of R324 (the server's texts, then the bundle), checked against the
hash of the newest sample. Before the first sample, it takes the first candidate, with `not checked: no message yet`,
so the tree shows on a topic that no tap reads. The tree needs no tap: it adds no subscription and no message to the
server. While neither `panelMessage` nor `panelRate` is on, the page asks the server for no topic (R320), so the
definition comes from the bundle only. `panelType` is outside `VIEW_FIELDS`: a change runs no layout (R330).

### Systems list (R417 to R423, R427, R428, `networks`)

Specified and built 2026-11-22. The decisions are [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md),
[ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md),
[ADR-061](../docs/decisions/ADR-061-split-a-domain-by-reach-groups.md),
[ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md) and
[ADR-064](../docs/decisions/ADR-064-systems-list-left-panel.md). The rows come from the scan message
([SPEC-scan.md](SPEC-scan.md)); the page's start facts come from the `start` message. The builder's rules for the
gaps are Q13.

Changed by the owner on 2026-11-22, after the first build: "change scanner to be left side panel now; both left
right resizable" (ADR-064). The list was its own page; it is now the page's left panel, beside the graph.

What the page shows at load (R417). The page reads `GET /api/start` once, before it opens any socket. If that request
fails, as on a server older than `networks`, the page opens `/ws` as before, with no left panel.

| URL | `start.address` | Left panel (the systems list) | Main area | Socket |
|---|---|---|---|---|
| has `on=ADDR` | any | shown with `systems=1`, else hidden | the graph of ADDR | `/ws?on=ADDR` |
| no `on` | null | shown | the graph of `start.shell`; the page rewrites its URL to `on=<shell>&systems=1` (R431). Before ADR-066: `Pick a system: click its address in the list, or build one with the form.` and no socket | `/ws?on=<shell>` |
| no `on` | a text | shown with `systems=1`, else hidden | the graph of the start hub, as before | `/ws` |

The systems list is the left panel, `data-testid="systems"`, top to bottom (R418, R419):

1. A title line, `roslurk systems`, and the scan button, `Scan` at first and `Scan again` after. When `start.scan` is
   true, the page starts one scan the first time the list shows or the header's picker opens (R429); the
   button starts another. While a scan runs, the button is disabled and a bar fills over `start.scan_seconds`. The
   page, not the list, holds the last scan, so the list shows it again after `Systems` hides and shows the panel.
2. The scan sentence, from the last scan message: `Listened S s on 233 domains and N interfaces`, then
   `; skipped A, B` when `skipped` is not empty, then `; probed local domains A, B on lo` when `probed` is not empty.
   S prints as `String(seconds)`; N counts `interfaces`. A failed scan (502) shows the answer's text here.
3. The table, `data-testid="systems-table"`, with the columns `Address`, `Processes`, `Hosts`, `Vendors` and
   `Found by`:
   - Row 1 is the shell row: the address `start.shell`, the tag `this shell`, `-` in `Processes`, `Hosts` and
     `Vendors`, and `shell` in `Found by`. When a tranche's address equals `start.shell`, that tranche's row gets
     the tag and there is no extra shell row.
   - Then one row per tranche, in the message's order. The cells follow the scan text of R129: `Processes` is the
     participant count, `Hosts` the count of distinct known hosts, `Vendors` each `VENDOR COUNT` joined by `, ` and
     sorted by vendor, `Found by` the entries joined by `, `.
   - The `Processes` cell is a `<details>` element. Its summary is the count. Its body has one line per participant:
     the process label of [SPEC-cli.md](SPEC-cli.md) (Text conventions), `NAME[PID] on HOST` with its fallbacks.
   - Each address cell is a link to `/?on=ADDR&systems=1`, with every other key of the current URL. A plain click
     switches the main area to that address in place (R427) and keeps the list shown (R430). A click with Ctrl,
     Shift, Alt or Cmd, or with the middle button, goes to the browser, which opens the link as it does any link.
4. One line per unread domain, then one per server, in the words of R406 of [SPEC-scan.md](SPEC-scan.md).
5. The not-checked line: `not checked: ` and the entries joined by `, `.
6. The address form (R420).

With `start.scan` false, step 1 shows `scan is off for this serve` and no button, and the table holds the shell row
only.

The address form, `data-testid="address-form"` (R420):

- `Domain`: a number field, 0 to 232. Its first value is the domain of `start.shell`.
- One checkbox per entry of `start.interfaces`, in its order, labelled with the name. A name that is neither physical
  nor `lo` gets ` (virtual)` after it. At the start, the physical interfaces and `lo` are checked (Q13).
- The address text: `dds:D` with no box checked, else `dds:D:` and the checked names in list order, joined by `,`.
  The page writes this text; it never parses an address ([SPEC-scan.md](SPEC-scan.md), Boundaries).
- The env block, a `<pre>`: the answer of `GET /api/env?on=` the address text, asked 200 ms after the last change.
  A 400 answer shows its text, and the `Open` button is disabled.
- A `Copy` button writes the env block's text with `navigator.clipboard.writeText`. Its label reads `Copied` for
  2 s.
- An `Open` button switches the main area to the address text in place and keeps the list shown, as a row click
  does (R427, R430).

The graph page (R421). The header bar shows the address after the title: the page's `on`, or else `start.address`
(`fake` for a fake source). From R429 it shows it in the picker below; when `/api/start` failed, as plain text. A
button `Systems` beside it, `aria-pressed` while the left panel shows, shows and hides the panel and writes or drops
`systems=1` in the URL.

Changed by the owner on 2026-11-23: "need main panel top bar able to pick which tranche we in; we can pick any while
scan run; and click on tranche choice in systems panel should not hide it; just change the tranche choice in the top
bar of middle view and then match the view".

The picker (R429). The owner added on 2026-11-23: "in top bar mid view can either enter manually or drop down, top
choices are what systems scan see". The header's address is a button, `data-testid="address"`, whose text is the
page's address, followed by a `▾` that CSS draws, so the header's text still names the source (R41, B7). The button
opens and closes a pop-up under it, as a branch picker does:

- A text field, role `combobox`, accessible name `address`, placeholder `type an address, or pick one`. It takes the
  focus when the pop-up opens. The person may type any text in it.
- A list, `data-testid="address-options"`, role `listbox`, with one option per row of the systems table (R418), in
  the table's order, so the scan's systems are the top choices: `ADDR · this shell` for the shell row,
  `ADDR · N processes` (`1 process`) for a tranche row, and `ADDR · this shell, N processes` for a tranche row that
  holds the shell's address. Below them comes the page's address alone, when no row holds it, as a fake source's
  `fake` or an address from the form. The option of the page's address is `aria-selected`.
- While the field holds text, the list holds only the options whose address contains the trimmed text.
- ArrowDown on the button opens the pop-up. In the field, ArrowDown and ArrowUp move the active option, and Enter
  picks it; with none active, Enter opens the typed text, trimmed, when it is not empty and differs from the page's
  address. A click on an option picks it. Escape, or focus that leaves the picker, closes the pop-up.
- A pick or a typed address switches the graph in place, as a row click does (R427), and leaves the left panel shown
  or hidden as it was. The page never parses the text: a text that is no address gets the server's `bad_address`
  notice (R422), and the picker still works.
- The picker is never disabled. While a scan runs, it offers the rows of the last scan, and the word `scanning`,
  `data-testid="picker-scanning"`, shows after the button. When the scan ends, the options follow its rows.
- The first time the pop-up opens, the page starts a scan if none has started and `start.scan` is true, so a page
  opened with the panel hidden can still list the systems.

The panel stays (R430). A row click or `Open` writes `systems=1` with the new `on`, so the left panel stays shown,
also when it showed only because the page had no address (the load table of R417). Only `Systems` hides it.

Open on the shell (R431, [ADR-066](../docs/decisions/ADR-066-open-on-the-shell-address.md)). The owner on
2026-11-23: "when open page fresh it should start mid view at dds:0 to avoid the waiting page". A page with no `on`
on a `serve` whose `start.address` is null opens `start.shell` in the main area at once. Before it opens the socket,
it rewrites its URL with `history.replaceState` to hold `on=<shell>` and `systems=1`, every other key kept, so Back
has no extra entry and a reload shows the same page. The list shows beside the graph and starts its scan, as before.
In a shell with no `ROS_DOMAIN_ID` and no `CYCLONEDDS_URI`, `start.shell` is `dds:0`.

Move to activity (R1044, [ADR-130](../docs/decisions/ADR-130-a-fresh-page-moves-to-a-system-with-activity.md)). The owner
on 2026-12-01: "we should open main view to the view with activity when launch browser in case user see empty and let
down at start". A page that R431 opened seeks until its view shows a node or a topic, a pointer goes down or a key is
pressed. While it seeks and its view has been empty for 2 s, it moves to `nextAddress(rows, tried)`: of the rows with a
process, the one with the most that it has not shown, the first of equals. With none left and no scan running, it
returns to the shell's address. A view is empty when it shows no node and no topic, or is refused. A move rewrites the
URL in place (`on`, `systems=1`). While the page seeks and may still move, the empty view reads
`Nothing seen on SOURCE yet. Looking for a system that is running.`

Refused (R422). On a `refused` message the page draws no graph. It shows a notice, `data-testid="refused"`, with the
message's `text` and a button `Systems list` that shows the left panel. For `busy`, the page keeps the 2 s reconnect
of W16, and the notice adds `; waiting for it to close`. For every other reason the page stops reconnecting. The first
snapshot after a `busy` notice removes it. Changed 2026-11-23 (R434,
[ADR-067](../docs/decisions/ADR-067-idle-hub-gives-way.md)): from the `busy` frame to the next snapshot, `connect`
reports the state `waiting`, not `disconnected` or `live`, and the status bar reads
`waiting for the domain, retrying every 2 s`.

URL (R423). `on` and `systems` are not settings. `parseSettings` ignores them, and the page's URL rewrite after a
settings change keeps them as they were. A row link and `Open` keep every other key of the current URL and set `on`
and `systems=1` (R430). The picker keeps every other key, `systems` included, and sets `on`.

Switch in place (R427). A row click, `Open`, or a pick or typed address in the header picker (R429) pushes the new
URL with `history.pushState`, closes the old socket and starts the graph page afresh on the new address: no
selection, no folds toggled, no search; the settings stay, since the URL holds them. The page keeps the scan and its
rows; the left panel keeps its form. Back and Forward (`popstate`) show the address and the panel of the URL they
return to. The old address's hub stops 10 s later (R413). Changed 2026-11-23
([ADR-067](../docs/decisions/ADR-067-idle-hub-gives-way.md)): a switch to another address on the same domain gets
its graph at once, since the old hub has no socket and gives way (R432). The new socket may reach the server before
the old one closes; the 1 s wait of R433 covers that.

Panels (R428). The left panel and the right side column each have a drag handle on their inner edge: 6 px wide,
`role="separator"`, `aria-orientation="vertical"`, `data-testid="resize-left"` and `data-testid="resize-right"`. The
handle shows only while its panel shows.

| Panel | Start width | Bounds |
|---|---|---|
| left, the systems list | 440 px | 240 to 900 px |
| right, the side column | `panelWidth` while the inspect panel shows, else 260 px, as before | 200 to 900 px |

- A drag moves the panel's inner edge with the pointer, inside the bounds.
- On a focused handle, ArrowLeft and ArrowRight move the edge 16 px.
- A double click returns the panel to its start width.
- A width set by a drag or a key holds while the page lives, across address switches. It is not written to the URL.

New and changed files:

| File | Change | Holds | R |
|---|---|---|---|
| `web/src/systems.ts`, `systems.test.ts` | create | `isStart`, `isScan` and `isRefused`, which `wire.ts` holds from `groundwork`; `systemRows`, `scanSentence`, `unreadLines`, `serverLines`, `formAddress`, `startPicks`; `withAddress`, `withSettings` and `withPanel`, which `url.ts` holds from `groundwork`; from R429 `pickerOptions`; W401 to W405, W407 | R417 to R420, R422, R423, R429 |
| `web/src/AddressPicker.tsx` | create (R429) | The header's combobox: the field, the button, the list, the keys | R429 |
| `web/src/panels.ts`, `panels.test.ts`, `web/src/ResizeHandle.tsx` | create | The panel bounds, `dragWidth` and `keyWidth`; the drag handle; W406 | R428 |
| `web/src/SystemsList.tsx` | create | The list, the scan button and bar, the table, the lines, the address form; from R429 `useScan`, the scan the page holds | R418 to R420, R429 |
| `web/src/App.tsx`, `connection.ts`, `connection.test.ts`, `settings.ts`, `styles.css` | edit | The load rule; the header address and `Systems` link; `onRefused` and the stop after a refusal; `on` and `systems` kept in the URL | R417, R421 to R423 |
| `web/playwright.config.ts`, `web/e2e/servers.ts`, `web/e2e/systems.spec.ts` | edit, create | A fourth fake server, port 8796: `serve --source fake:tests/fixtures/scenario_small.json --scan-file tests/fixtures/scan_networks.json`, run with `ROS_DOMAIN_ID=5` and no `CYCLONEDDS_URI`; B401 to B411 | R417 to R423, R427 to R430 |
| `docs/shots/networks/` | create | Three PNG screenshots from B406, written with `SHOTS=1 pixi run e2e` | R418, R422 |

### Early rows: the scan stream and the list that fills (R1030 to R1036, `early-rows`)

Specified 2026-11-30. The owner: "too long before first see anything ... everytime i open website i need to wait
full scan before seeing anything." The scan now reports its result so far ([SPEC-scan.md](SPEC-scan.md), R1020 to
R1026). This section says how `serve` hands each one to the page, what it remembers, and what the list shows. The
ruling is [ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md), proposed.

```mermaid
sequenceDiagram
  participant Web as Browser
  participant Srv as Server loop
  participant Scan as Child process: roslurk scan --json --stream
  Web->>Srv: GET /api/scan, Accept: application/x-ndjson
  Srv-->>Web: the remembered scan, with age (when there is one)
  Srv->>Scan: start, with --drop-pid of serve
  Scan-->>Srv: line: no row yet, done false
  Srv-->>Web: that line
  Scan-->>Srv: line: the rows of the quick look, done false
  Srv-->>Web: that line
  Note over Scan: listens to the end of --seconds
  Scan-->>Srv: last line: done true
  Srv-->>Web: that line; the answer ends
  Note over Srv: remembers the last line and when it came
```

**The scanner (R1032).** A scanner is `scanner(report) -> text`: it calls `report(text)` with the text of each
partial result and returns the text of the final scan message. This changes the scanner of R415, which took no
argument.

- `child_scanner(command, seconds)` runs the child with a 16 MiB line limit on its standard output and reads it by
  line. A line that is a scan message with `done` false goes to `report`. Any other scan message is the final one;
  the last such line wins. A line that is not a JSON object with `type` `scan` is the old failure,
  `the scan printed no scan message`, and so is an output with no final message.
- The exit codes, the 30 s of grace, the kill and the last 20 lines of standard error stay as R415 says.
- `scan_command(seconds, pid)` is `[sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds",
  f"{seconds:g}", "--drop-pid", str(pid)]`. This changes R415 and F415.
- The scanner of `--scan-file PATH` (R1036) reads the file at each call. With one line it returns the file's text, as
  before. With more lines it reports each line but the last, waits `--scan-file-pause` s after each, and returns the
  last line. `--scan-file-pause S` is hidden from `--help`; its default is 0.

**One run, its newest partial result, and the last scan (R1030, R1031).** The server keeps, for the whole `serve`:

| Kept | Meaning |
|---|---|
| the run | The scan that runs now. A request that finds none, or a finished one, starts a new run and clears the partial result |
| the partial result | The text the run's scanner reported last; none until its first report |
| the remembered scan | The text of the last run that ended well, and the server clock's time when it ended. A failed run leaves it as it was. Memory only: nothing is written to disk |

`GET /api/scan` picks its answer by the request's `Accept` header:

| `Accept` | Answer |
|---|---|
| holds `application/x-ndjson` | the stream below |
| anything else | as before: 200 and one scan message when the run ends, or 502 with the scan's error |

Both join the same run. With no scanner both answer 503, `scan is off for this serve`.

The stream is a 200 with `Content-Type: application/x-ndjson`: one JSON document per line, each line ended by a
newline and written as soon as the server has it.

1. If there is a remembered scan: that scan message with one more key at its end, `age`, the seconds since that
   scan ended on the server's clock, with one decimal and never below 0. A request that joins a running scan gets
   it too: while that scan's result has no row, the page keeps the remembered rows (R1033).
2. The run's partial result, when it has one: so a request that joins a running scan gets the newest one at once.
3. Each later partial result. A stream that is busy writing skips to the newest one.
4. When the run ends well: the final scan message, with `done` true. Then the answer ends at once.
5. When the run fails: one line `{"type":"scan_failed","schema":1,"text":TEXT}`, with the text the 502 answer holds.
   Then the answer ends.

A page that closes its stream does not end the run (F1035). A stream reads the partial results of its own run
only: once a later run has started, a slow stream of the earlier one gets that one's final message and ends.

**What the page reads (R1033).** `useScan` asks `GET /api/scan` with `Accept: application/x-ndjson` and reads the
answer's body by line (`scanStream.ts`). An answer that is not `ok` shows its text as the failure, as before. For
each line:

- A scan message replaces the scan the page holds, by `takeScan(held, message)`. The one exception: a partial result
  with no tranche does not replace a held scan that has an `age`. So the remembered rows stay until the first fresh
  row, or the final result, replaces them.
- A `scan_failed` line shows its text as the failure. The held scan stays.
- A line that is neither is skipped.

The scan runs, with the bar and the disabled button, until the answer ends. The scan has ended well when a scan
message came with `done` true or absent and no `age`, and it has failed when a `scan_failed` line came
(`scanEnded`). A remembered scan is finished too, but its `age` marks it as an older scan. An answer that ends with
neither shows `the scan's answer ended before the scan did`. An answer that is one JSON document with no newline, as an older
server or a test's stand-in gives, reads as its one line. The page reads schema 1 and schema 2 of the scan message;
a message with no `done` is a finished scan.

Every row, the picker's choices and the lines under the table come from the held scan, so each message replaces them
all. The page merges nothing.

**The words (R1034, R1035).**

- The scan sentence of a message with `done` false reads `Listening S s on 233 domains and N interfaces`, with
  `; probing dds:D on A, B` for `quick` and `; probing local domains A, B on lo` for `probed`. With `done` true or
  absent it reads `Listened`, `; probed dds:D on A, B` and `; probed local domains A, B on lo`. A message with
  `quick` null or absent has no quick-look part, so the sentence of a schema 1 message stays as R419 says.
- While the held scan has an `age`, a line `data-testid="scan-age"` stands over the table:
  `Rows from a scan N s ago.`, and `Rows from a scan N s ago. A new scan is running.` while a scan runs. N is the
  message's `age` plus the seconds since the page got it, rounded, and counts up once per second. From 120 s it reads
  `N min`, rounded down. `ageSentence(seconds, running)` writes it.

#### Requirements and tests of `early-rows` (server and page)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1030 | **Stream.** `GET /api/scan` with `Accept: application/x-ndjson` SHALL answer the stream of Design: the run's newest partial result at once when it has one, each later one, then the final message or one `scan_failed` line. It SHALL share the run with every other request, and without that header the route SHALL answer as R415 says. A request that leaves SHALL NOT end the run | F1030, F1031, F1035, S1022 | built, passing (F1030, F1031, F1035, S1022) 2026-11-30 |
| R1031 | **Remembered scan.** The server SHALL keep the last scan that ended well, in memory only. Each stream SHALL open with it, with `age` | F1032, S1022 | built, passing (F1032, S1022) 2026-11-30 |
| R1032 | **Scanner.** A scanner SHALL take `report` and return the final text. `child_scanner` SHALL report each line of the child with `done` false when it comes and return the final message, and `scan_command` SHALL name `--stream` | F1033, F415 | built, passing (F1033, F415) 2026-11-30 |
| R1033 | **Rows replace.** The page SHALL read the stream by line and replace the scan it holds with each scan message, but for a partial result with no tranche while it holds a remembered scan. The scan bar SHALL run until the final message, a failure or the end of the answer | W1020, W1021, B1020 | built, passing (W1020, W1021, B1020) 2026-11-30 |
| R1034 | **Age line.** While the page holds a remembered scan, the list SHALL say `Rows from a scan N s ago.`, with `A new scan is running.` while a scan runs | W1022, B1021 | built, passing (W1022, B1021) 2026-11-30 |
| R1035 | **Sentence of a running scan.** The scan sentence SHALL read `Listening` and `probing` for a partial result, `Listened` and `probed` for a final one, and SHALL name the quick look | W1023, B1020 | built, passing (W1023, B1020) 2026-11-30 |
| R1036 | **A scan file of several lines.** With a `--scan-file` of more than one line, the scanner SHALL report each line but the last, wait `--scan-file-pause` s after each, and return the last | F1034, B1020 | built, passing (F1034, B1020) 2026-11-30 |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1030 | a scanner the test steps: it reports the text the test hands it, or ends with one | a plain `GET /api/scan`; a stream request; the step `report P1`; read a line; `report P2`; read a line; a second stream request; read its first line; the step `end F` | the stream is a 200 with `application/x-ndjson`; its line 1 is P1, read while the scanner waits for its next step and the plain request is still open; line 2 is P2; the second request's first line is P2; both streams then give F and end; the plain request answers F as `application/json`; the scanner ran once | R1030 |
| F1031 | a scanner that reports P1 and then raises `the scan broke`; then no scanner | a stream request; a plain request; then both with no scanner | the lines P1 and `{"type":"scan_failed","schema":1,"text":"the scan broke"}`; 502 for the plain one; 503 for both with no scanner | R1030 |
| F1032 | F1030's scanner; a server clock the test sets | a stream request, ended at clock 100; at 142.5 a second one, then `report P` and `end F2` at 150; at 160 a third, then `fail`; with the clock set back to 149 a fourth, then `report P0`, a fifth request, and `end` | the first stream has F alone; the second starts with F plus `,"age":42.5` before its closing brace, read while its scan has reported nothing, then P, then F2; the third starts with F2 and age 10.0 and ends with a `scan_failed` line; the fourth still starts with F2, with age 0.0; the fifth, which joins after P0, starts with F2 and its age, then P0 at once | R1031 |
| F1033 | a child that prints a `done` false line, waits for a file, then prints a second such line and a final one, where `report` writes that file; a child that prints a line that is no JSON between a partial and a final line; one that prints only a partial line; one whose one line has 100 000 characters | `child_scanner(command, 30)(report)` | the final text is returned and both partial lines were reported, in order: the first report came before the child ended, or the child would never have ended; `ScanFailed` `the scan printed no scan message` twice; the long line is returned whole. The older test of the child scanner still holds: a line with no `done` is a final one | R1032 |
| F1034 | a file of three scan messages, the first two with `done` false; `tests/fixtures/scan_early.ndjson` | the scanner of `serve --scan-file`; `tools/write_fixtures.early_scan()`; `serve --help`; the parser with `--scan-file-pause 2` | two reports in order and the third line returned; the fixture equals the generator's text, with `done` false, false, true; the help names no `--scan-file`; `scan_file_pause` is 2.0. F418 still shows that the one-line fixture gives no report and its whole text | R1036 |
| F1035 | F1030's scanner; a server clock that stands still | a stream request; `report P0`; read the line; close the answer; `report P1`; a second stream request; `end F`; then a third request | the second request starts with P1 and ends with F; the scanner ran once; the third request starts with F and age 0.0, so the scan the first page left ended well and is remembered; the server logs nothing | R1030 |
| S1022 | the bench on domain 71, up 5 s; `serve --port P --scan-seconds 8` with no `--on` and `ROS_DOMAIN_ID=71` | a stream request, each line stamped; then a second stream request, read to its end | a line with a tranche of domain 71 within 3 s of the request, `done` false; the last line 8 s or more after it, `done` true, with no participant of `serve`; no line of the first stream has `age`; the second stream's first line is the first scan's last line plus an `age` under 5 s, and its last line has `done` true | R1030, R1031 |
| W1020 | chunks that cut a line in two, hold two lines and an empty one, and end with no newline; then a streamed answer of three scan messages cut at two places; an answer of one JSON document with no newline; one that ends after a partial result; one with a partial result and a `scan_failed` line | `scanLines`; `readScan` of each answer | each whole line once, in order, the last one too, and no empty line; the three scans in order, ended; the one scan, ended; not ended; the scan and the failure text, ended | R1033 |
| W1021 | the fixture as final F; a partial P0 with no tranche; a partial P1 with one tranche; a remembered R (the fixture with `age` 42) | `takeScan` from null through P0, P1, F; from R to P0, to P1, and to a final with no tranche; from F to P0; `systemRows` of each held scan; `scanEvent` of a scan line, a `scan_failed` line, a broken line, a `start` line and a `scan_failed` line of schema 2; `scanEnded` of each scan and of a failure | each message replaces the held one, but P0 over R keeps R; the rows are the shell row alone, then P1's one row, then F's three; the final with no tranche replaces R, and P0 replaces F; the events are the scan, the failure text, and null three times; F and the failure end the scan, P0, P1 and R do not | R1033 |
| W1022 | ages 0, 41.6, 119, 120, 3700; running true and false | `ageSentence` | `Rows from a scan 0 s ago.`; `... 42 s ago.`; `... 119 s ago.`; `... 2 min ago.`; `... 61 min ago.`; with running, each ends with ` A new scan is running.` | R1034 |
| W1023 | the fixture; the same with `done` false; with `quick` `{domain: 5, interfaces: [eno1, lo]}`, final and partial; a schema 1 message with no `quick` and no `done` | `scanSentence`; `isScan` | `Listened ... ; probed local domains 0, 74 on lo`; `Listening ... ; probing local domains 0, 74 on lo`; `...; probed dds:5 on eno1, lo; probed local domains 0, 74 on lo`; `Listening ...; probing dds:5 on eno1, lo; probing ...`; the schema 1 sentence of W403, and `isScan` true | R1035 |
| B1020 | a fake server on port 8790 with `--scan-file tests/fixtures/scan_early.ndjson --scan-file-pause 2`, on its first scan: a partial result with no row, one with the row `dds:0:eno1`, then the scan of `scan_networks.json`, each with a quick look of `dds:5` on `eth0` and `lo` | open `/?systems=1` | the sentence reads `Listening 10 s on 233 domains and 3 interfaces; probing dds:5 on eth0, lo; probing local domains 0, 74 on lo` while the table holds the shell row alone and no age line shows; then the row `dds:0:eno1` shows while the scan bar shows, the button is disabled and the sentence still reads `Listening`; then four rows, the sentence reads `Listened ...; probed dds:5 on eth0, lo; probed local domains 0, 74 on lo`, the bar is gone and the button is enabled | R1033, R1035, R1036 |
| B1021 | B1020's server | open `/?systems=1`; wait for a finished scan with no age line; press `Scan again` | the four rows stay, the age line reads `Rows from a scan N s ago. A new scan is running.` and the bar shows; when the second partial result comes, the table holds the shell row and `dds:0:eno1`, the age line is gone and the bar still shows; then four rows again and the sentence of a finished scan | R1034 |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C1021 | seconds from the stream request of S1022 to its first line with a row of domain 71 | none recorded; S1022 fails above 3 s | 0.53 s, 0.49 s and 0.38 s in three runs of S1022 (the bench up 5 s before; 6 or 7 lines in 8.3 s) | 2026-11-30 |

### Zenoh in the server and the page (R1121 to R1124, R1130, `zenoh`)

Specified 2026-12-01. The owner wants the `bev_ws` stack, on `rmw_zenoh_cpp` and domain 80, in the page. The observer
reads it ([SPEC-observer.md](SPEC-observer.md), R1104 to R1117), the scan lists it as `zenoh:80`
([SPEC-scan.md](SPEC-scan.md), R1102), and the snapshot has the shape of a DDS one
([SPEC-snapshot.md](SPEC-snapshot.md), R1118, R1119). So the server and the page change little. The ruling is
[ADR-151](../docs/decisions/ADR-151-zenoh-in-the-server-and-the-page.md), proposed.

**Server (R1121).**

- A socket that names `on=zenoh:80` or `on=zenoh:80:robot-pc` opens a hub by the steps of R411. The opener is
  `sources.open_observer`, which gives a `ZenohObserver`.
- Step 6 compares `sources.exclusive_key`, which for a Zenoh address is its full text. So a Zenoh hub never makes
  another hub give way or wait: two Zenoh hubs, or `zenoh:80` beside `dds:80`, run side by side. The `busy`
  refusal stays a DDS case.
- The hub key is the address in full form, and the spellings of one router read as one address (R1100 of
  [SPEC-scan.md](SPEC-scan.md)): `zenoh:80`, `zenoh:80:127.0.0.1` and `zenoh:80:127.0.0.1:07447` open one hub, one
  thread and one session. What bounds the Zenoh hubs is the pages: a hub stops `HUB_LINGER_SECONDS` = 10 s after its
  last socket closes (R411), so the open Zenoh hubs are the routers and domains that open sockets name, plus those
  named in the last 10 s. No count caps them, as none caps the sockets.
- Each Zenoh hub applies the rules of Server and of Server for `inspect`: the throttle, `seq`, the taps through
  `set_taps` and `tap_report`, `rates`, `sample`, `definitions`, the budget, and the doctor findings, where the QoS
  checks are quiet ([SPEC-doctor.md](SPEC-doctor.md), R1120). A hub with no router delivers nothing until one
  answers; its page shows the empty graph with the label `zenoh:80`.
- `serve` with no `--on` in a shell with `RMW_IMPLEMENTATION=rmw_zenoh_cpp` writes `shell` `zenoh:80` in its `start`
  message ([SPEC-cli.md](SPEC-cli.md), R1125). `serve --on zenoh:80` makes it the start key.
- `GET /api/env?on=zenoh:80` answers the text of `env_text` (R426): the Zenoh lines of R1127 in
  [SPEC-cli.md](SPEC-cli.md).
- The page's scan reads the Zenoh rows as any row (R1102 of [SPEC-scan.md](SPEC-scan.md)).

**Label and wire type (R1122).** `wire.ts` types `source.transport` as `'dds' | 'fake' | 'zenoh'`. `sourceLabel`
gives `dds:77` and `zenoh:80`, and the transport word for `fake`. A Zenoh source with a named router also reads
`zenoh:80`: the snapshot holds no router. The header's address shows the page's address when it has one, as for DDS:
`zenoh:80` for `serve --on zenoh:80`, and `zenoh:80:127.0.0.1:17447` after a row or a typed text opened that address.
`sourceLabel` names the source where the page has no address, as in a replay's line.

**The systems list (R1123).**

- A Zenoh row shows its address, `PROCESSES`, `HOSTS`, `VENDORS` (`Zenoh 3`) and `FOUND BY` `router`, as any row
  (`systemRows`). Its link opens `?on=ADDRESS`.
- The shell row matches a Zenoh tranche of the same address and is tagged `this shell`.
- A process with no PID reads as `processLabel` gives it: the zid's first 8 hex digits and the host.
- The address form stays DDS only. It reads the domain from the shell address, `zenoh:80` too, and writes
  `dds:80` or `dds:80:eno1`. The not-checked line shows the scan's entries as they come.

**Typed address (R1124).** The header picker passes a typed text to the URL and the server parses it, as before. A
typed `zenoh:80:robot-pc` opens that address; a typed `zenoh:80:ro_bot` gets the `bad_address` refusal with the
reason of R1100.

**A process with no PID (R1130).** The page names a process by its `process_name`; without one, by its host only
beside a PID, as `robot · pid 1201`; else by the first 8 characters of its participant id. The card's `sub`, a
process frame's label, the legend's process swatches, a process card's title and the panel's process block all read
this name. The panel's second line still names the host and the vendor. The reason: on the owner's stack each of the
seven processes carries the host `HOST` (this host's name) and no PID (the sockets are root's, R1117 in
[SPEC-observer.md](SPEC-observer.md)). With the host as the name, seen on 2026-12-02, the single-node cards' sub line,
the frame of the 32-node container and all seven legend swatches read `HOST`, and the panel read `HOST`, then
`HOST · Zenoh`: no two processes could be told apart. With this rule they read their zid prefixes.

Test servers and fixtures:

- `tests/fixtures/scan_zenoh.json`, written by `tools/write_fixtures`: a final scan message of schema 2 with the rows
  `dds:5:eth0` (one Cyclone process) and `zenoh:80:127.0.0.1:17447` (three Zenoh processes on `fake-host`, one with
  `__Pid` 1201 and two with none, found by `router`), and `not_checked` with
  `Zenoh routers on other hosts or ports`.
- A browser test server `zenoh` on port 8788: `serve --source fake:tests/fixtures/scenario_small.json --scan-file
  tests/fixtures/scan_zenoh.json`, through `web/e2e/serve.py`, with `env -u CYCLONEDDS_URI -u RMW_IMPLEMENTATION
  ROS_DOMAIN_ID=5`. A fake-source `serve` opens every address but a demo with its scenario file, so a Zenoh address
  opens no Zenoh session there: its hub plays `scenario_small.json`. Every Zenoh address a browser test opens still
  names `127.0.0.1:17447`, so no test names port 7447.

#### Requirements and tests of `zenoh` (server and page)

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R1121 | **Zenoh hubs.** The server SHALL open a hub for a `zenoh:` address with `sources.open_observer`, SHALL never refuse it as `busy` or make another hub give way for it unless the other hub has the same address, SHALL open one hub for the spellings of one router, which read as one address (R1100 of [SPEC-scan.md](SPEC-scan.md)), and SHALL run its snapshots, taps, rates, samples and doctor findings as for a DDS hub. Example: `serve --on zenoh:71:127.0.0.1:17447` on the Zenoh bench shows the five bench nodes, and a page on `dds:71` opens beside it | F1121, S1121, H1121, H1113, H1114 | built, passing (F1121, S1121, 2026-12-02; one hub per router, F1121, 2026-12-02); owner checks H1121, H1113, H1114 open |
| R1122 | **Zenoh label.** `sourceLabel` SHALL give `zenoh:D` for a Zenoh source, and `isSnapshot` SHALL accept a snapshot whose `source.transport` is `zenoh` | W1122 | built, passing (W1122, 2026-12-02) |
| R1123 | **Zenoh rows.** The systems list SHALL show a Zenoh tranche as a row with its vendor count and `router` in `FOUND BY`, whose link opens its address, and SHALL tag it `this shell` when its address is the shell's. The address form SHALL write DDS addresses only | W1123, B1123 | built, passing (W1123, B1123, 2026-12-02) |
| R1124 | **Typed Zenoh address.** A Zenoh address typed in the header picker SHALL open that address, and an invalid one SHALL show the server's `bad_address` text | B1124 | built, passing (B1124, 2026-12-02) |
| R1130 | **A process with no PID.** The page SHALL name a process by its `process_name`, else by its host when its PID is known, else by the first 8 characters of its participant id, in the card's `sub`, a process frame's label, the legend's process swatches, a process card's title and the panel's process block. Example: a Zenoh process on `fake-host` with no PID reads `bbbbbbbb`; a Fast DDS process on `robot` with PID 1201 and no name reads `robot · pid 1201` | W1130 | built, passing (W1130, 2026-12-02) |

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F1121 | F411's app, its opener a factory of stand-in observers that records each address; one hub open on `dds:80` with a socket | open `/ws?on=zenoh:80:127.0.0.1:17447`; then `/ws?on=zenoh:80:127.0.0.1:17448`; then `/ws?on=dds:80:lo`; `GET /api/env?on=zenoh:80:robot-pc` | the first two each get a new hub, with no `refused` frame and no give-way of `dds:80`; the third gets `refused` `busy` (DDS as before); the env answer holds `export RMW_IMPLEMENTATION=rmw_zenoh_cpp` and `tcp/robot-pc:7447`. Then four sockets on `zenoh:80:127.0.0.1:17447`, `zenoh:80:127.0.0.1:017447`, `zenoh:80` and `zenoh:80:127.0.0.1:7447`: two hubs open, `zenoh:80:127.0.0.1:17447` and `zenoh:80`, one per router | R1121 |
| S1121 | the DDS bench on domain 71; `serve --on zenoh:71:127.0.0.1:17447 --port P` started before the router; then the Zenoh bench of [SPEC-observer.md](SPEC-observer.md) on domain 71 | a socket with no `on`, before and after the router starts; an `inspect` of `/chatter`; a second socket on `on=dds:71` | `GET /api/start` names `zenoh:71:127.0.0.1:17447`; the first snapshot has no node and `source` `zenoh` 71; a snapshot with the five Zenoh nodes within 15 s of the router's start (1.5 s in two runs, 2026-12-02); a `rates` message with `/chatter` about 1 Hz and a `sample` whose bytes hold `Hello World`; the second socket gets the DDS nodes, and the first keeps its hub | R1121 |
| W1122 | sources `{transport: 'zenoh', domain: 80}`, `{transport: 'dds', domain: 77}`, `{transport: 'fake', domain: null}`; a fixture snapshot with the first source | `sourceLabel`; `isSnapshot` | `zenoh:80`, `dds:77`, `fake`; true | R1122 |
| W1123 | `scan_zenoh.json`; shells `zenoh:80:127.0.0.1:17447`, `zenoh:80` and `dds:5` | `systemRows`; `formAddress(80, [])` | the Zenoh row with `Zenoh 3`, `router` and three labels, one `...[1201] on fake-host` and two `XXXXXXXX on fake-host`; tagged `this shell` for the first shell only; with `zenoh:80` a shell row `zenoh:80` first; `dds:80` | R1123 |
| B1123 | the `zenoh` test server | open `/?systems=1`; wait for the rows; click the Zenoh row's link | the row reads `zenoh:80:127.0.0.1:17447`, `3`, `1`, `Zenoh 3`, `router`; the not-checked line ends `Zenoh routers on other hosts or ports`; after the click the URL holds `on=zenoh:80:127.0.0.1:17447` and the header reads `zenoh:80:127.0.0.1:17447` | R1123 |
| B1124 | the `zenoh` test server | type `zenoh:80:127.0.0.1:17447` in the header picker and press Enter; then `zenoh:80:ro_bot` | the URL holds the first address and the header reads it; then the page shows the refusal text with `router host may hold letters, digits, '.' and '-' only` | R1124 |
| W1130 | participants with host `fake-host` and vendor `Zenoh`: id `b` x 32 with no PID and no name; one with PID 1201 and no name; one named `talker` with PID 1201; a node card on the first | `processName`, `processLine`; `buildCards` with `showProcess`; `nodeFacts` | `bbbbbbbb`, `bbbbbbbb`; `fake-host`, `fake-host · pid 1201`; `talker`, `talker · pid 1201`; the card's `sub` `bbbbbbbb`; the panel's process `bbbbbbbb` with host `fake-host`, vendor `Zenoh` and no PID | R1130 |

### Doctor on the page (R519 to R527, `doctor`)

Specified and built 2026-11-23; the owner check H502 is open. The decisions are [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md)
(the page reads `serve`'s doctor message), [ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md)
(silence by URL parameters) and [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md) (the `silent`
check). The checks, their severities and the message are in [SPEC-doctor.md](SPEC-doctor.md). Each look choice is a
setting kept in the URL, so the owner ticks each one on the live system at H502, not on mock-ups. The builder's rules
for the gaps are [Q14](#q14-gaps-in-the-doctor-text).

Expected picture, not measured: `scenario_doctor.json`, every doctor setting on, 6 s after the page opened.

```text
 roslurk  fake  * live  7 nodes · 4 topics  doctor: 1 error, 2 info  [search topics]  [settings]  [fit]
+- robot/lidar ------------ 0 in · 1 out -+        +- doctor ------------------------- 1 error · 2 info -+
|! /scan  LaserScan  10 Hz  >-------------|        | error  types      /scan         [ignore]           |
+-----------------------------------------+        |   sensor_msgs/msg/LaserScan /robot/lidar -> ...     |
+- robot/old_slam ---------- 1 in · 0 out -+       | info   near-name  /joint_state  [ignore]           |
|! /scan  PointCloud2  >                   |       |   no writer; written: /joint_states (one edit ...) |
+------------------------------------------+       | info   silent     /odom         [ignore]           |
                                                   |   no message for 5 s from /robot/odom               |
                                                   +-----------------------------------------------------+
```

`!` stands for the mark: a bar in the severity's colour at the row's left edge.

**Settings (R526).** Four fields join R201's table, after the `Inspect` group's, in a new last group `Doctor`. The
first value is the default. None is in `VIEW_FIELDS`: a change keeps the card view and the layout (R527).

| Field | Values | What it sets |
|---|---|---|
| `doctorMarks` | `true`, `false` | a mark on each row and card title that a shown finding names (R523) |
| `doctorList` | `true`, `false` | the findings list in the side column (R524) |
| `doctorBar` | `true`, `false` | the counts in the status bar (R525) |
| `doctorMin` | `info`, `warning`, `error` | the lowest severity the page shows |

**URL parameters (R520).** Three parameters outside the settings table carry the CLI's flags. Each is a comma
list. A check name in `check`, `skip` or `ignore` stays in the URL and in the page's lists, known or not
([ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md), R604); until `groundwork` an unknown check name was
dropped. `withSettings` in `url.ts`, which writes the page's URL, keeps them as they are, repeats included, as it
keeps every key outside the settings table (R605).

| Parameter | Like the CLI's | Example |
|---|---|---|
| `check` | `--check` | `check=dead-end` |
| `skip` | `--skip` | `skip=unclaimed,silent` |
| `ignore` | `--ignore` | `ignore=/diagnostics,/joint_states` |

**The store (R519).** `wire.ts` holds `isDoctor(value)`, the guard of the doctor message, and `doctor.ts` holds
`DoctorStore`, which keeps the latest message. `connection.ts` passes a doctor frame to `more.onDoctor`. Each row, card title, the list
and the status bar read the shown findings through `useSyncExternalStore`, as a rate slot reads `RateStore` (R326),
so a doctor message redraws them only.

**What the page shows (R520).** `shownFindings(message, silent, filters, settings, held)` is pure. It keeps a finding
when all of these hold:

1. Its check is on (R604). On, in this order: the message's `checks`, the checks the server ran, then `silent`,
   then the other names of `check`; `dead-end` only when `check` names it, as the CLI's `DEFAULT_CHECKS` leaves it
   out; minus `skip`, since `skip` wins. `checksOn(message.checks, filters)` gives that list.
2. Neither its subject nor a related name matches an `ignore` pattern, by the name rule of `ls`
   ([ADR-030](../docs/decisions/ADR-030-name-patterns.md)). `nameMatches` in `doctor.ts` is that rule in TypeScript.
3. It is an error or a warning, or its subject is not infrastructure (the rule of `names.ts`,
   [ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md)), or the setting `infra` is on. A subject of kind
   `node` (below) is infrastructure by the hidden-name rule, any other subject by the topic rule.
4. Its severity is at or above `doctorMin`.
5. It is not held back (R522).

The order: severity, then check in `CHECKS` order with `silent` after `dead-end`, then subject. From `groundwork`
the check order is that of `checksOn`; the server lists its checks in `CHECKS` order, so a known check keeps its place.

**Subject kind (R604).** `subjectKind(finding, snapshot)` tells what a finding's subject names, and the
infrastructure rule above, the marks (R523) and the list's click (R524) all read it:

| Check | Kind |
|---|---|
| `duplicate` | `node` |
| every other check the page knows (`CHECKS` and `silent`) | `topic` |
| a check the page does not know | `topic` if the snapshot has a topic of that name, else `node` if it has a node of that name, else none |

**Silent (R521).** `silentFindings(snapshot, rates)` gives one info finding per topic whose rate entry reads `silent`
and that has at least one volatile writer: `check` `silent`, `subject` the topic, `writers` the ids of its volatile
writers, `detail` `no message for 5 s from W`, with `W` the node list of those writers. It opens no tap: the page
reads the rates of the topics it already names ([ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md)).
A topic whose writers are all transient_local, transient or persistent gets none: such a writer may have sent its one
message before the tap opened.

**Duplicate hold (R522).** A `duplicate` finding shows only after it has stood in every doctor message for
`DUPLICATE_HOLD_MS` = 25000 ms, counted from the first message that held it. A message without it resets its clock.
`serve` sends a doctor message only with a new snapshot, so the store also checks again when a held finding's 25 s
run out; a lasting duplicate shows then, with no new message.
A hard-restarted node reads as a duplicate in `serve` until the old lease ends: up to about 20 s for Fast DDS (spike
6), so 25 s hides that case.

**Marks (R523).** While `doctorMarks` is on, a row or a card title carries `data-doctor` with the worst severity of the
shown findings that name it, and draws a 3 px bar in that severity's colour inside its left edge:

| Finding | Marked |
|---|---|
| with `writers` or `readers` | each row of those endpoints: an `out` row of a writer's node card, an `in` row of a reader's node card; for an endpoint with no node, the row on its process card (`proc:<participant id>`) |
| `duplicate` | the node's card title |
| `near-name` | also each row of the subject and of each related topic |
| `dead-end` | each row of the topic |
| a check the page does not know (R604) | by its subject's kind: each row of a `topic` subject, or the card title of a `node` subject; with no kind, only its endpoints' rows |

The colours: error `#d62728`, warning `#e69f00`, info `#56b4e9` in the light scheme, each 20% lighter in the dark one.
The bar takes no width: it draws over the row's left padding.

**List (R524).** While `doctorList` is on, the side column shows the panel `data-testid="doctor"`, under the inspect
panel and above the settings panel. Its header reads `doctor` and the counts, `1 error · 0 warnings · 2 info`, or
`no finding`. One entry per shown finding, in R520's order: the severity, the check, the subject, an `ignore` button,
and the detail on a second line. A click on an entry selects its subject as a click on that topic's row or that node's
card does (R215, R317): `findingTarget(finding, kind)` gives the node's card for kind `node`, the topic's link id for
kind `topic`, and nothing for no kind, so such a click selects nothing. The `ignore` button adds the subject to `ignore` in the URL with `history.replaceState`; the
finding then leaves the list and its marks go.

**Status bar (R525).** While `doctorBar` is on, the status bar shows `doctor: 1 error, 2 info`, with only the
severities whose count is not 0, or `doctor: clean`. Before the first doctor message it shows nothing.

**Legend (R526).** While `doctorMarks` is on, the legend adds one entry per severity the view marks: `error: this pair
never delivers`, `warning: certain, data may still flow`, `info: may be normal`.

**Layout (R527).** No doctor setting and no doctor message changes a card's width, a row's height or the layout.

**`scenario_doctor.json`**, hand-written for this slice, feeds a fifth fake server on port 8794. One frame at 0 s,
`loop_seconds` null:

| Node | Publishes | Subscribes |
|---|---|---|
| `/robot/lidar` | `/scan` (`sensor_msgs/msg/LaserScan`) | none |
| `/robot/slam` | none | `/scan` (`sensor_msgs/msg/LaserScan`) |
| `/robot/old_slam` | none | `/scan` (`sensor_msgs/msg/PointCloud2`) |
| `/robot/state_publisher` | `/joint_states` (`sensor_msgs/msg/JointState`) | none |
| `/robot/viz` | none | `/joint_state` (`sensor_msgs/msg/JointState`) |
| `/robot/odom` | `/odom` (`nav_msgs/msg/Odometry`) | none |
| `/robot/planner` | none | `/odom` (`nav_msgs/msg/Odometry`) |

Taps: `/scan` at 10 Hz and `/joint_states` at 50 Hz, each with 64 zero bytes. `/odom` has no tap script, so its tap
reads `silent` after 5 s. The server's findings with the default checks: `types /scan` (error) and `near-name
/joint_state` (info); with `check=dead-end` also `/joint_state` and `/joint_states`. A scenario writes every endpoint
reliable and volatile, so the QoS checks, `duplicate` and `unclaimed` are covered by the web unit tests and by S502,
not by this file.

Files for `doctor` (built 2026-11-23):

| File | Change | Holds | R |
|---|---|---|---|
| `src/roslurk/server.py`, `tests/test_server.py` | edit | The hub's doctor text and its sends; F518 | R518 |
| `tests/fixtures/scenario_doctor.json` | create | The scenario above | R518 to R525 |
| `tests/slow/test_end_to_end.py` | edit | S502 | R518 |
| `web/src/doctor.ts`, `doctor.test.ts` | create | `isDoctor` (in `wire.ts` from `groundwork`), `DoctorStore`, `doctorFilters`, `nameMatches`, `shownFindings`, `silentFindings`, `holdDuplicates`, `markedIds`, `DUPLICATE_HOLD_MS`; `withIgnore`, which `url.ts` holds from `groundwork`; W501 to W506 | R519 to R524 |
| `web/src/connection.ts`, `connection.test.ts` | edit | `more.onDoctor`; W501 | R519 |
| `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx`, `systems.ts` | edit | The four fields and the group `Doctor`; `check`, `skip`, `ignore` kept in the URL; W507; W201 names 52 fields | R520, R526 |
| `web/src/DoctorPanel.tsx` | create | The list, `data-testid="doctor"` | R524 |
| `web/src/App.tsx`, `CardCanvas.tsx`, `StatusBar.tsx`, `Legend.tsx`, `styles.css` | edit | The store, the marks, the panel in the side column, the counts, the legend entries; `doctor` in `window.__roslurk` | R519, R523 to R526 |
| `web/src/cards.test.ts` | edit | W508 | R527 |
| `web/playwright.config.ts`, `web/e2e/servers.ts`, `web/e2e/doctor.spec.ts` | edit, create | The fifth fake server, port 8794; B501 to B504 | R519 to R527 |
| `docs/shots/doctor/` | create | Two PNG screenshots from B501, written with `SHOTS=1 pixi run e2e` | R523, R524 |

### Timeline on the page (R813 to R822, `timeline`)

Specified 2026-11-29 on the owner's answers ([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md),
[ADR-090](../docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md),
[ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)); built 2026-11-30 (Tasks 159 to 166 and 169). Each look
choice is a setting kept in the URL, so the owner ticks each one on live data at H801, not on mock-ups. The builder's
rules for the gaps are [Q15](#q15-gaps-in-the-timeline-text).

| Term | Meaning |
|---|---|
| Entry | One kept snapshot of the hub's history, with its `seq`, its time and its changes against the one before |
| Mark | One entry, or one stale note, drawn on the timeline at its time |
| Live view | The page draws the newest snapshot, as it always did |
| Past view | The page draws the snapshot of one entry |
| Note | The time a participant on roslurk's host was first seen stale |

**History store (R813).** `GraphSession` (`session.ts`) holds, in its `TimelineStore` (`timelineStore.ts`), the entries of the `history` message, appends each
`changes` message, and drops the oldest entries beyond the message's `limit`. A new `history` message, after a
reconnect, replaces what it held. `timeline.ts` holds the pure rules: which entries get a mark, and which entry a time
names.

**Timeline strip (R814).** While the setting `timeline` is on, the page draws a strip with a time axis from the
oldest entry to now.

- An entry gets a mark when it holds at least one change the page shows: one that the page's infrastructure rule
  does not hide, and that is not folded ([SPEC-snapshot.md](SPEC-snapshot.md), R713). The first entry gets no mark.
- A note gets a mark of its own kind.
- A mark's hover names its changes, one line per shown change, in words the page writes from the change's fields
  ([ADR-094](../docs/decisions/ADR-094-the-page-copies-the-fold-rule.md)). `timeline.ts` holds a copy of
  `changes.folded`; the fixture `tests/fixtures/changes_fold.json` keeps the two equal (F823, W823).
- The strip changes no card's size and no layout.

**Scrub (R815, [ADR-090](../docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md)).**

- A click on a mark opens the past view of the entry *before* it: the graph just before that change. The slice's
  checkpoint reads "the scrubber shows the graph from before the kill". Superseded 2026-12-01 by R1049
  ([ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md)): a click opens the mark's own
  entry.
- The left and right arrow keys, and two buttons, step one entry back and forward. A step forward from the newest
  entry returns to the live view.
- For a past view the page reads `GET /api/snapshot?on=ADDR&seq=N` and `GET /api/doctor?on=ADDR&seq=N`, and draws that
  snapshot and those findings by its usual rules. The layout runs as for any snapshot change.

**Frozen live parts (R816).** In a past view the page shows no rate and no live message. Its status bar shows one
line, `not live:` and the entry's clock time and date. It sends `watch` with no topic and `inspect` with no topic,
so `serve` closes its taps. The `silent` check does not run.

**Back to live (R817).** Esc, or a click on `live` in the strip, returns to the live view, and the page names its
topics again. While the page is in a past view, a new `changes` message adds its mark and the view stays.

**URL (R818).** A past view writes `at=TIME` to the URL, the entry's time. On load, `at` opens the past view of the
newest entry whose time is not after it. With no such entry the page opens the live view and drops `at`. The key is
outside the settings table, and a settings change keeps it (R605).

**Selection (R819).** A selected node, topic, line or box stays selected in a past view when that snapshot holds it.
When it does not, the panel says `not in the graph at TIME` and the selection comes back with the live view.

**Stale look (R820, [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)).** In the live view, while
`staleMarks` is on, a node whose every participant is in the `stale` message's `participants` carries `data-stale`,
and its card says `process ended, still announced`. A node with one live participant does not. The words sit over the
card's process line, so the card keeps its size (R821); `staleCards` in `timeline.ts` names the cards, beside the card
view, since `buildCards` reads `VIEW_FIELDS` only.

**Settings (R821).** Five fields join R201's table in a new last group `Timeline`. The first value is the default.
None is in `VIEW_FIELDS`.

| Field | Values | What it sets |
|---|---|---|
| `timeline` | `true`, `false` | the strip (R814) |
| `timelineSide` | `bottom`, `top` | where the strip sits |
| `pastTint` | `true`, `false` | a tint over the canvas in a past view |
| `pastNext` | `true`, `false` | in a past view, light the cards and rows that the next change removes or alters |
| `staleMarks` | `true`, `false` | the stale look (R820) |

**Lost history (R822).** When a `GET` for a past snapshot answers 404, or the socket closes, the page returns to the
live view and says once, in the status bar, `the history no longer holds TIME`. A page of `serve --from FILE` has no
live view: it opens on the last frame, its strip has no `live`, and its status bar names the file.

**What waited on `trace`.** `timeline` got its tasks after `trace` was built (Tasks 154 to 171 of
[../tasks/todo.md](../tasks/todo.md) and [../tasks/archive/timeline.md](../tasks/archive/timeline.md)). How each point turned out, and what the builder ruled on 2026-11-30:

| Point | How `trace` turned out | Ruling for `timeline` |
|---|---|---|
| The keys of the `changes` message | As specified: F714 checks the example byte for byte. H702 is open | `timeline` reads `seq`, `time`, `participants` and `changes` as specified; no key changes |
| Where a mark's words come from | `change_lines` takes the listed changes and both snapshots, and folds inside; it gives lines, not a line per change | The page copies `folded` under a parity fixture and writes each change's words itself; the `changes` message stays at schema 1 ([ADR-094](../docs/decisions/ADR-094-the-page-copies-the-fold-rule.md), Proposed) |
| Lines with `?` on a live system | Seen on the bench: 5 of 9 hard restarts of a 20-topic Fast DDS node printed 20 `+ ... ?` lines, and 3 s later 20 `- ... ?` lines. None in one Cyclone DDS run. Open for the owner | No new rule before H702: a link with no node is a change the page shows. Q15 |
| The restart wording | As ADR-083. S702 saw the second process after 0.4 s and one again after 9.8 s (Cyclone DDS). H702 is open | A `changed` node reads `restarted` when one process went and one came, as the CLI's line does |
| The flush budget | One hub flush on `scenario_300.json` takes 22.1 to 23.5 ms; its doctor message 1.7 to 1.9 ms | C802 records the flush with the history on; the flush stays on the event loop while C802 is under 50 ms |
| One loop or two | Two: `feed.Follower` and the hub's timer. No third user appeared | Keep both |

### End to end (R43)

S7 starts `serve` as a child process on a free port with `--on 71`, connects with
`aiohttp.ClientSession().ws_connect`, and reads frames until the condition holds or the time is up. It then starts a
second listener with `--ros-args -r __node:=late_listener` and waits for `/late_listener`. Start the child as S5 does,
with `[sys.executable, "-m", "roslurk.cli", "serve", ...]`, and stop it with SIGINT. The bench
(`tests/slow/bench.py`, [SPEC-observer.md](SPEC-observer.md)) starts a Fast DDS talker and a Cyclone listener; its API
is `Bench(domain)` with `start(package, executable, rmw, extra_args=(), env=None)`, `stop(process, sig)` and
`stop_all()`.

Built as: the child gets the environment without `CYCLONEDDS_URI` and `ROS_LOCALHOST_ONLY`, as S5's child does. The
10 s windows start when the WebSocket opens and when `late_listener` starts. After SIGINT the test also asserts exit
code 0. Measured on 2026-11-21: the bench nodes arrived 0.2 s after the socket opened (`seq` 1), `/late_listener`
0.4 s after its start (`seq` 2). The bench nodes inherit the shell's `CYCLONEDDS_URI` like every slow test
([SPEC-observer.md](SPEC-observer.md), Open Questions), so the slow run uses `env -u CYCLONEDDS_URI` in a shell that sets one.

### Owner checks (`clickable-graph` step 3)

The builder prepares the commands and stops. The builder MUST NOT mark H1 to H4 as passed. Only the owner edits
`topicShape.ts`, in H4. Each check gets one line with the owner's verdict, in the Status cell of the requirements it
checks. If H2 says "look accepted", the next browser work is the next slice's spec; otherwise the look fixes
are the next tasks ([../tasks/plan.md](../tasks/plan.md)).

Commands to hand over, with the expected result (each starts from `pixi install && pixi run web-install && pixi run web-build`):

| Check | Command | Expected |
|---|---|---|
| H1 (defined in [SPEC-cli.md](SPEC-cli.md); checks the README, R45) | `pixi run -e bench python -m tests.slow.bench up --domain 71 &` then `pixi run roslurk serve --on 71 --port 8767` | `/talker` and `/listener` linked by `/chatter` at http://127.0.0.1:8767 |
| H2 | `pixi run roslurk serve --source fake:tests/fixtures/scenario_300.json --port 8767` | Six collapsed groups; groups open; a click fades; dark scheme switches. The owner writes "look accepted" or a list of what is ugly |
| H3 | `pixi run roslurk serve --on 77:lo --port 8767` for the owner's b2 sim ([ADR-013](../docs/decisions/ADR-013-loopback-systems.md)), or the address `roslurk scan` prints for another system | The picture matches `ros2 node list` on that system. `dump` on b2 found 9 participants, 25 nodes and 48 topics on 2026-11-19; the count may differ now. Record `window.__roslurk.layoutMs` from the browser console |
| H4 | edit `web/src/topicShape.ts`, then `pixi run web-test > /tmp/roslurk-h4.txt 2>&1` | The owner's rule for no subscriber, two publishers and a 40-subscriber hub; W9 follows it and passes |

H3 joins the owner's live system as a silent participant, so running it is the owner's call.

### Owner checks (`inspect` step `owner-checks`)

The builder prepares the commands and stops; the builder never marks H301 to H303 as passed. H301 and H302 subscribe
to topics of the owner's live system (best effort, no node, inside the budget), so running them is the owner's call.
Each check starts from `pixi install && pixi run web-install && pixi run web-build`. On the b2 sim the `ros2` lines
need the address's shell variables first: `eval "$(pixi run roslurk env 77:lo)"` ([SPEC-cli.md](SPEC-cli.md)).

| Check | Command | Expected |
|---|---|---|
| H301 | `pixi run roslurk serve --on 77:lo --port 8767`, open http://127.0.0.1:8767, click one node and one topic; then `(ros2 node info <node>; ros2 topic echo --once <topic>) > /tmp/roslurk-h301.txt 2>&1` | The node panel lists the topics, services and actions that `ros2 node info` lists. The message block shows the fields `ros2 topic echo --once` prints, with `RIHS01 checked`. The owner writes "look accepted" or a list of what is wrong, and which panel ticks to keep |
| H302 | the same page open for 2 minutes; then `(for t in <three topics>; do timeout 12 ros2 topic hz $t; done; ros2 topic info -v <one counted topic>; ps -o %cpu,rss -p $(pgrep -f "roslurk serve")) > /tmp/roslurk-h302.txt 2>&1`; close the page; 10 s later `ros2 topic info -v <the same topic> >> /tmp/roslurk-h302.txt 2>&1` | Each rate on a row lies within 5% of `ros2 topic hz`. While the page is open, `ros2 topic info -v` lists one more best-effort subscription, of node `_CREATED_BY_BARE_DDS_APP_`; 10 s after the close it is gone. roslurk's CPU is recorded, with no threshold |
| H303 (optional) | the page on a second host over Wi-Fi, `serve --on <the robot's address>`; click one large topic and read one small topic's row | Record the two rates against `ros2 topic hz` run on the robot. A best-effort reader may read low here; the record says by how much |

### Owner checks (`networks` step `owner-checks`)

The builder prepares the commands and stops; the builder never marks H401 to H403 as passed. Each check starts from
`pixi install && pixi run web-install && pixi run web-build`. While ADR-063 is proposed, the commands name
`--port 8767`.

| Check | Command | Expected |
|---|---|---|
| H401 | with the b2 sim running on 77:lo: `pixi run roslurk serve --port 8767 > /tmp/roslurk-h401.txt 2>&1`; open http://127.0.0.1:8767; after the scan, click `dds:77:lo`; drag both panel edges; press `Systems` twice; in the form set domain 77, check only `lo`, press `Copy`, paste the lines in a shell and run `ros2 node list >> /tmp/roslurk-h401.txt 2>&1` | The page opens with the systems list on the left. The shell row is first. About 10 s later a row `dds:77:lo` shows, found by `probe`, with about 10 processes. Its click draws b2's 25 nodes beside the list. Both edges drag. `Systems` hides and shows the list. `ros2 node list` lists b2's nodes. The owner writes "look accepted" or a list of what is wrong |
| H402 (optional) | b2 on 77:lo, and in another shell `pixi run -e bench env ROS_DOMAIN_ID=77 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ros2 run demo_nodes_cpp talker`; then `pixi run roslurk scan -v > /tmp/roslurk-h402.txt 2>&1` | Two rows on domain 77: `dds:77:lo` with b2's processes, and one whose address does not hold `lo`, with the talker. The owner notes whether b2's nodes and the talker see each other (`ros2 topic list` in each address's shell) |
| H403 (optional) | `pixi run -e bench fastdds discovery -i 0 -l 127.0.0.1 -p 11811` in one shell; `pixi run -e bench env ROS_DOMAIN_ID=74 ROS_DISCOVERY_SERVER=127.0.0.1:11811 ros2 run demo_nodes_cpp talker` in another; then `ROS_DISCOVERY_SERVER=127.0.0.1:11811 pixi run roslurk scan > /tmp/roslurk-h403.txt 2>&1` | An `unread: dds:74` line that names the talker, a `discovery server: fast-discovery-[PID] on udp ...` line that holds 11811, and a `discovery server: 127.0.0.1:11811 in ROS_DISCOVERY_SERVER` line. The page's systems list shows the same lines |

### Owner checks (`doctor` step `owner-checks`)

The builder prepares the commands and stops; the builder never marks H502 as passed. The check starts from
`pixi install && pixi run web-install && pixi run web-build`. H501, the command's check, is in
[SPEC-doctor.md](SPEC-doctor.md).

| Check | Command | Expected |
|---|---|---|
| H502 | two shells on the bench: `pixi run -e bench env ROS_DOMAIN_ID=71 RMW_IMPLEMENTATION=rmw_fastrtps_cpp ros2 topic pub -r 5 --qos-reliability best_effort --qos-durability volatile /doctor_rel std_msgs/msg/String "data: hi"` and `pixi run -e bench env ROS_DOMAIN_ID=71 RMW_IMPLEMENTATION=rmw_cyclonedds_cpp ros2 topic echo --no-daemon --qos-reliability reliable --qos-durability volatile /doctor_rel std_msgs/msg/String`; then `pixi run roslurk serve --port 8767 > /tmp/roslurk-h502.txt 2>&1`; open http://127.0.0.1:8767/?on=dds:71, then http://127.0.0.1:8767/?on=dds:0 (z1) and, while b2 runs, `?on=dds:77:lo`; in the settings panel's group `Doctor`, turn each of the four fields off and on | On domain 71: the two `/doctor_rel` rows carry a red bar, the list shows `error  reliability  /doctor_rel` with `best_effort ... -> reliable ...`, and the status bar reads `doctor: 1 error`. On z1: `doctor: clean`, or a few `silent` info entries on event topics such as `transition_event`. The owner writes, per field, keep or drop, and the default of `doctorMin` |

### Owner checks (`timeline` step `owner-checks`)

Specified 2026-11-29; the slice is built (2026-11-30). The builder prepares the commands and stops; the builder never marks H801 or H802
as passed.

| Check | Command | Expected |
|---|---|---|
| H801 | `pixi run -e bench python -m tests.slow.bench up --domain 71` in one shell, `pixi run roslurk serve --on 71 --port 8767` in a second, the page open; then `kill -9` the bench's `talker` | the timeline shows a mark when the node leaves; a click on it shows the graph right after the talker left (R1049), and the left arrow the graph with the talker; Esc returns to live. The owner then ticks each field of the group `Timeline` on the bench and on a live system, and says keep or drop per field, and the default |
| H802 | the same setup, the bench and `serve` on one host | within 2 s of the `kill -9` the talker's card reads `process ended, still announced` and the strip has a mark; about 20 s later the node leaves. The owner says whether the stale look reads right |

### Owner checks (`zenoh` step `owner-checks`)

Specified 2026-12-01. The owner's stack in `bev_ws` runs on `rmw_zenoh_cpp` 0.2.13, domain 80, router on
`tcp/[::]:7447`, in Docker with `network_mode: host`. The builder prepares the commands and stops; the builder never
marks an H check as passed, and never stops or restarts the stack's container.

| Check | Command | Expected |
|---|---|---|
| H1102 | `pixi run roslurk scan > /tmp/roslurk-h1102.txt 2>&1` with the stack up | a row `zenoh:80` with the stack's processes, vendor `Zenoh N`, found by `router` |
| H1121 | `RMW_IMPLEMENTATION=rmw_zenoh_cpp ROS_DOMAIN_ID=80 pixi run roslurk serve`, the page open | the page opens on `zenoh:80` and draws the stack's graph: `/foxglove_bridge`, `/tf_relay`, `/tf_static_relay` and the rest of what `ros2 node list` shows in the stack |
| H1113 | the same page; select a topic with messages, such as `/tf` | the panel shows live messages and a rate |
| H1114 | the same page, a topic open for 5 min; Foxglove open on the stack | Foxglove and the stack keep working; `ros2 node list` in the stack shows no new node |

H1117 ([SPEC-observer.md](SPEC-observer.md)) checks that each node reads this host and no PID on the stack, and the
optional H1127 ([SPEC-cli.md](SPEC-cli.md)) the `env` lines. The PID of a Zenoh process is checked on the bench
(S1117), not on the stack: the stack's processes run as root.

## Code Style

The shared bar is [../CONSTRAINTS.md](../CONSTRAINTS.md). Module rules:

- In `src/`, only `server.py` imports `aiohttp`. `server.py` exposes `run(observer, host, port, web_dir)` for the CLI.
- `names.ts`, `order.ts`, `viewport.ts`, `selection.ts`, `legend.ts` and `topicRows.ts` import no React, no React
  Flow and no elkjs. They are pure and are tested in Node. The rules of `lights.ts` are pure too; until `groundwork`
  the file also held the store's React context, which `useSession.ts` now holds for every store.
- `flowColumns.ts` and `cardLayout.ts` import elkjs types only and receive the ELK instance as an argument.
- `layoutScheduler.ts`, `definitionStore.ts` and `session.ts` import no React and no elkjs; the scheduler takes the
  function that runs ELK, the definition store reaches the `@foxglove` packages through `decode.ts` only, and the
  session takes the WebSocket class and the test hook's writer, so it touches no DOM.
- `facts.ts`, `watch.ts`, `messageView.ts`, `rates.ts`, `wire.ts`, `requests.ts` and `samples.ts` import no React,
  no React Flow, no elkjs and no `@foxglove` package. Only `decode.ts` imports the `@foxglove` packages.
- A test name starts with its id: `test_f15_...` in Python; `'W14 ...'` and `'B1 ...'` in TypeScript.
- Comments and docstrings state present facts about the code. They do not cite a spec, a step number or a date.
- CSS classes start with `roslurk-`. From `clickable-graph` step 1, colours come from the theme tokens only.
- Wire fields keep their snake_case names in `wire.ts`. View ids use the prefixes `ns:`, `node:`, `proc:`, `topic:`
  and `edge:`.

## Testing Strategy

| Level | Ids | Runs with | Notes |
|---|---|---|---|
| Fast Python | F15 to F21; F308 to F314, F317 to F322 (`inspect`); F410 to F417 (`networks`); F518 (`doctor`); F603 (`groundwork`, `tests/test_wire_parity.py`); F1030 to F1035 (`early-rows`); F1121 (`zenoh`) | `pixi run test` | `ManualObserver` reports raw graphs on demand, and from `inspect` takes `set_taps` and gives a `TapReport` the test sets; `TestServer` and `TestClient` inside `asyncio.run` |
| Web unit | W1 to W23 (W2 to W12, W15, W18 to W20, W22 and W23 retired; W1, W13, W14, W16, W17 and W21 run), W214 retired, W201 to W229, C203, C204, C209, C210; W301 to W314 (`inspect`); W401 to W407 (`networks`); W501 to W508 (`doctor`); W601 to W615 (`groundwork`); W1020 to W1023 (`early-rows`); W1122, W1123, W1130 (`zenoh`) | `pixi run web-test` (Vitest in Node) | elkjs runs in Node, so W13, W14, W211, C203 and C204 need no browser. W306 and W307 read `tests/fixtures/samples/` and `type_hashes.json`; W401 and W403 read `scan_networks.json` |
| Browser | B1 to B9 (B5 on `?focus=fade` from step 3, Q9), C3, C4, B201 to B214, C201, C202, C205 to C208, C211; B301 to B308, C304, C305 (`inspect`); B401 to B411 (`networks`); B501 to B504 (`doctor`); B1020 and B1021 (`early-rows`); B1123, B1124 (`zenoh`, server `zenoh` on port 8788) | `pixi run e2e` (Playwright, installed Chrome) | Fake servers: port 8799 with `scenario_small.json`, port 8798 with `scenario_300.json`, and from `inspect` port 8797 with `scenario_inspect.json` and `--rate-msgs 100`; from `networks` port 8796 with `scenario_small.json`, `--scan-file tests/fixtures/scan_networks.json`, `ROS_DOMAIN_ID=5` and no `CYCLONEDDS_URI`; from `doctor` port 8794 with `scenario_doctor.json`; from `early-rows` port 8790 with `scenario_small.json`, `--scan-file tests/fixtures/scan_early.ndjson --scan-file-pause 2` and the shell of port 8796, each a row of `SERVERS` in `web/e2e/servers.ts`. All serve `web/dist`, so `e2e` runs `web-build` first |
| Slow, real ROS | S7; S304, S305, S308, S309, C301, C303 (`inspect`); S403, C401, C402 (`networks`); S502 (`doctor`); S1121 (`zenoh`, the Zenoh bench) | `pixi run -e bench test-slow` | Bench on domain 71; S305 reads the bench install only; S403 serves on port 8795; S502 on a free port |
| Owner | H2, H3, H4, H201, H202 (H1 in [SPEC-cli.md](SPEC-cli.md)); H301 to H303 (`inspect`); H401 to H403 (`networks`); H502 (`doctor`; H501 in [SPEC-doctor.md](SPEC-doctor.md)); H1102, H1121, H1113, H1114 (`zenoh`) | by hand | Prepared, never run by the builder |

- **Fixtures.** The web tests read `tests/fixtures/snapshot_small.json` and `snapshot_300.json` from
  `../tests/fixtures/` with `node:fs`, through `testFixtures.ts`. One Python generator makes them
  ([ADR-025](../docs/decisions/ADR-025-shared-fixtures.md), [SPEC-snapshot.md](SPEC-snapshot.md)). For W6, W10, W11,
  W12 and W14 the test builds the snapshot as a literal or edits a copy in TypeScript. No new fixture file and no
  second generator. A test got "all expanded" from `allGroupIds` until `groundwork` step `prune`; W13 and W14 now
  read card views with `frameBy=namespace`. `withLateNode(snapshot)` adds `/demo/late_node`
  as one more subscriber of `/chatter`.
- **W14** runs as a normal `test()` and prints its percentage on every run. It ran as `test.fails` until the
  flow-column rule ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)) passed it.
- **Domains and ports.** Tests start nodes on domains 71 to 73 only, never on 0 (the owner's live sim may run there)
  and never on 77 (the owner's b2 sim, bound to `lo`). S7 uses domain 71. Tests stop only the processes they start.
  After a slow run, `pgrep -fc "[e]nvs/bench/lib/(demo_nodes_cpp|action_tutorials_cpp)"` prints 0. Browser tests use
  ports 8798 and 8799; demos use 8767.
- **Screenshots.** B8, B207, B212, B214, B307, B406 and B501 save PNG files. A plain `pixi run e2e` writes them
  under `web/test-results/shots/`, which git ignores. `SHOTS=1 pixi run e2e` writes the same files into
  `docs/shots/`, the copies git tracks: it is the command that refreshes them.
- **Next free ids:** W24, B10. In `readable-graph`: R230, W230, B215, C212, H203. In `inspect`: R342, F325, S311,
  W318, B311, C306, H305. In `networks`: R438, F426, S405, W409, B414, C403, H405. In `doctor`: R528, F519, S503,
  W509, B505, C502, H503 (SPEC-doctor holds R501 to R517, F501 to F517, S501, C501, H501). In `groundwork`: W616; R604 and R605 are here;
  R603 and F603 are here, R601, R602, F601 and F602 in SPEC-cli.
- **`scenario_inspect.json`** ([SPEC-snapshot.md](SPEC-snapshot.md), Scenario taps) feeds the third fake server: the
  three spike samples per topic for `/chatter` (10 Hz), `/joint_states` (50 Hz) and `/goal_pose` (10 Hz), with their
  real hashes; `/camera/image_raw`, a large type; `/lowstate`, 500 Hz with no definition anywhere, so with
  `--rate-msgs 100` it is always `over_budget` on the canvas; `/typed`, a writer the tap does not match.
- **`cardSnapshot()`** is the literal snapshot of the card tests, in `testFixtures.ts`. Participants, with ids `P1`
  to `P3`: `ctrl` (pid 100) hosts `/ctrl/manager` and `/ctrl/broadcaster`; `viz` (pid 200) hosts `/viz` and `/viz_helper_123456789012`;
  `sim` (pid 300) has endpoints with no node. Topics: `/joint_states` (`sensor_msgs/msg/JointState`, best effort)
  from `/ctrl/broadcaster` to `/ctrl/manager` and `/viz`; `/lowstate` (`unitree_go/msg/LowState`) from `sim` to
  `/viz`; `/cmd` (`geometry_msgs/msg/Twist`) read by `/ctrl/manager`, no writer; `/ctrl/manager/activity`
  (transient local) and `/ctrl/manager/stat1` to `stat4`, written by `/ctrl/manager`, no reader;
  `/parameter_events`, written and read by the three nodes that have topics. Action `/move`: client `/viz`, server
  `/ctrl/manager`. `/viz_helper_123456789012` has no endpoint.

Gates, per `clickable-graph` step (allowed failures: none):

- Step 1: `pixi run web-test` passes W1 to W20. `pixi run e2e` passes B1 to B8 and prints C3 (opened with
  `?expand=all`) and C4. The builder has looked at the four screenshots. Record C4 and the edge style chosen.
- Step 2: `pixi run test`, `pixi run web-test`, `pixi run e2e` and `pixi run -e bench test-slow` all pass. No bench
  process is left.
- Step 3: one verdict per H check.
- If a gate fails twice for the same cause, stop and report with the output.

Gates, per `readable-graph` step (allowed failures: none):

- Step 1, the card view model: `pixi run web-test` passes W201 to W210 and W212 to W214 beside every older test;
  the type check prints nothing. Nothing on the page changes.
- Step 2, drawing and layout: W211 passes; `pixi run e2e` passes B201, B202 and B207 and prints
  C201 to C204; the builder has looked at the four screenshots. If C202 is over 2000 ms, the builder stops and
  reports: R36's count then stays for large snapshots ([Q5](#q5-the-start-rule-against-the-full-view)).
- Step 3, settings panel, legend, focus, search and zoom: W215 passes; B203 to B206 pass. With them W216 to W218
  pass, B5 runs again and passes, and C205 is printed (Q9).
- Step 4, the topic table and the mini-map: W219 to W224 pass beside every older test, with W201 listing 33 fields;
  B208 to B212 pass beside every older test, with B203 counting 33 fields; C206 to C208 are printed; the builder has
  looked at the four new screenshots. If C207 shows C3 over 2000 ms or C4 over 300 ms with the table open, the
  builder stops and reports ([../CONSTRAINTS.md](../CONSTRAINTS.md) stays as it is).
- Step 5, the tile layout: W225 to W229 pass beside every older test, with W201 listing 34 fields; B213 and B214
  pass beside every older test, with B203 counting 34 fields; C209 to C211 are printed; the builder has looked at the
  two new screenshots. If C211 is over 2000 ms, the builder stops and reports. W14 and C204 stay under 10%: `flow`
  is still the default.
- Styles B and C are parked ([ADR-051](../docs/decisions/ADR-051-park-styles-b-and-c.md)): `readable-graph` has no
  step 6.

Gates, per `inspect` step (allowed failures: none; the steps are in [../tasks/plan.md](../tasks/plan.md), Phase 6):

- `panel`: W301, W302, W311, W313 and W314 pass beside every older test, with W201 listing 44 fields; B301 and B308
  pass, with B203 counting 44 fields. The page sends nothing new yet.
- `floor`: the owner commits the CONSTRAINTS.md change alone. No code that subscribes comes before it.
- `taps`: F301 to F303 and F307 pass; S301 to S303 pass beside every older slow test and C302 is printed; no bench
  process is left.
- `wire`: F304 to F306 and F308 to F314 pass, F19 unchanged; S304 passes and C301 and C303 are printed.
- `messages`: W303, W304 and W306 to W310 pass; B302, B303 and B306 pass; S305 passes; C304 and C305 are printed. The
  three `@foxglove` packages are pinned exact in `web/package.json`.
- `rates`: W305 and W312 pass; B304, B305 and B307 pass, with W201 listing and B203 counting 46 fields; the builder
  has looked at the four screenshots. W14 and C204 stay under 10%, C3 under 2000 ms and C4 under 300 ms with
  `showRate` on, or the builder stops and reports.
- `owner-checks`: one verdict per H301 and H302; H303 may be skipped.

Risks and their guards:

| Risk | Cost if it bites | Guard |
|---|---|---|
| A real robot keeps every node in the root namespace | Groups do not help; the picture is flat and dense | Focus fade still works. Record what H3 shows. Grouping by process is a later option |
| The 300-node fixture is denser or sparser than a real graph | Thresholds pass on the fixture and fail on a robot | H3 on a real system; record its layout time from `window.__roslurk`. The generator puts 70% of subscribers in the publisher's namespace, not the planned 75%, so layout and bundle numbers likely read a little pessimistic ([SPEC-snapshot.md](SPEC-snapshot.md)) |
| Other DDS traffic on test domains 71 to 73 | S7 sees extra nodes | S7 asserts on named nodes, not on totals |
| `foxglove_bridge` holds port 8765 on the owner's machine | `serve` with the default port fails with "address already in use" | Pass `--port`; demos use 8767; from `networks` the default is 8767 ([ADR-063](../docs/decisions/ADR-063-default-port-8767.md), proposed) |
| elkjs does not run under Vitest | W13 and W14 cannot run in Node | Resolved at `skeleton` step 5: elkjs runs in Node. The fallback was to run them as Playwright tests in `web/e2e/layout.spec.ts` |
| A writer announces its XTypes type, so the tap matches nothing (the spike's typed-writer trap) | A busy topic reads as silent | Closed: the tap reads with the writer's own type (R338, S310, [ADR-069](../docs/decisions/ADR-069-taps-take-the-writers-announced-type.md)). If the fetch fails, the server marks the topic `unmatched` and the row reads `no match` (R311, R326; B304) |
| A best-effort tap misses messages on a real network | A rate reads low; a large message may never arrive whole | The slot's `title` and the legend say the rate is what roslurk receives (R326); H303 records the gap on a second host |
| Every spike number is from one host over loopback | The budget defaults fit the bench, not a robot on Wi-Fi | The caps are `serve` options; C301 records `serve`'s CPU at the cap; H302 records it on the owner's system |
| Opening up to 50 taps a second on a large window | A burst of discovery announcements and of traffic before the caps catch up | At most 50 new taps per round and 200 in all (R311); a tap closes only 5 s after the last ask |
| The page's RIHS01 code has a bug | Every checked decode is refused | W307 checks it against the 203 hashes of the bench install; S305 keeps that table equal to the install |
| The rate slot widens every topic row by about 63 px | Layout time and the moved share change | The `rates` gate reruns W14, C204, C3 and C4 with `showRate` on |

## Boundaries

**Always**

- Run `pixi run web-test` and the type check for every web change, `pixi run e2e` for every page change, and
  `pixi run test` for every server change.
- Keep `names.ts`, `order.ts`, `viewport.ts`, `selection.ts`, `legend.ts`, `topicRows.ts`, `settings.ts` and
  `cards.ts` pure, and pass ELK into `flowColumns.ts` and `cardLayout.ts`.
- Give every drawn element `data-view-id` and `data-kind`.
- Print the W14 percentage on every run.
- Use test domains 71 to 73 and demo port 8767.
- Keep the page's messages to `inspect` and `watch`, and let the server open a tap only through `admit` (R311).

**Ask first**

- Any change to a threshold (10%, 180 px, 300 ms, 2000 ms), to R31, or to W14's added namespace.
- Any change to the layout rule ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)) or to `ELK_OPTIONS`.
- Any change to the R41 text or to B7.
- A new dependency in `web/package.json` or `pixi.toml`. The three `@foxglove` packages of `inspect` are approved
  (ADR-053, ADR-054).
- A change to a cap of `admit` (5000 msg/s, 4 MB/s, 200 readers, 50 new taps per round, 64 KiB, 5 s), or to the list
  of large types.
- A change to the wire schema ([SPEC-snapshot.md](SPEC-snapshot.md), [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md)).
- A file outside this module's lists above: write the reason down first.

**Never**

- Send any message from the web code to the backend other than `inspect` and `watch`
  ([ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md)).
- Take a type, a file or a folder from a page message, or tap a name the snapshot does not hold as a topic.
- Use ELK's interactive strategies, or `INCLUDE_CHILDREN` on a view of more than 150 lines. A card view of at most
  150 lines uses `INCLUDE_CHILDREN` ([ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md)).
- Weaken a test or a threshold to pass a gate, or pick a passing namespace for W14: that would game the test.
- Mark H1 to H4, H201, H202 or H301 to H303 as passed, or edit the rule in `topicShape.ts` for the owner.
- Start a node or participant on domain 0 or 77, or stop a process the tests did not start.
- Copy code from `third_party/ros2graph_explorer/` ([ADR-004](../docs/decisions/ADR-004-fresh-code.md)).

## Success Criteria

| ID | Requirement | Tests | Status |
|---|---|---|---|
| R16 | **Latest snapshot.** The server SHALL answer `GET /api/snapshot` with the latest snapshot. Before any raw graph arrives, that is the empty snapshot with `seq` 0 | F15 | built, passing |
| R17 | **Push.** When a browser opens `/ws`, the server SHALL send the latest snapshot at once. When a new snapshot exists, the server SHALL send it to every open connection | F16, F17 | built, passing |
| R18 | **Throttle.** When raw graphs arrive in a burst, the server SHALL send at most one snapshot per 250 ms, built from the newest raw graph. `seq` SHALL rise by 1 per snapshot whose content differs from the last one | F18 | built, passing |
| R19 | **Inbound.** If a browser sends a message on `/ws` that `read_page_message` does not read as `inspect` or `watch`, then the server SHALL discard it and keep the connection open | F19, F308 | built, passing. The `inspect` and `watch` exception is built ([ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md); F308, 2026-11-22); F19's `hello` is still discarded |
| R20 | **Static files.** The server SHALL serve files from the web folder at `/`, and SHALL answer with the build hint (Design, Server) when `index.html` is missing | F20 | built, passing |
| R21 | **Bind.** The `serve` command SHALL bind host `127.0.0.1` and port `8765` unless options say otherwise | F21 | built, passing. Since `networks` (R425 of [SPEC-cli.md](SPEC-cli.md), 2026-11-22) the default port is 8767, and F21 expects it |
| R22 | **Wire types.** The `isSnapshot` function SHALL accept both fixture snapshots and SHALL reject a value whose `schema` is not 1, from `release` neither 1 nor 2 (R933) | W1, W933 | built, passing |
| R23 | **Infrastructure.** While `showInfrastructure` is false, `buildView` SHALL leave out infrastructure topics, infrastructure nodes and infrastructure actions, as Design defines them | W2 | retired in `groundwork` step `prune` with `buildView` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the cards hide by the same rule, in `names.ts`; W2 is retired (CONSTRAINTS.md, Exceptions) |
| R24 | **Groups.** `buildView` SHALL make one group for each namespace that holds a visible node at any depth, nested by namespace, with the node size and label rules in Design | W3 | retired in `groundwork` step `prune` with `buildView` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the cards' namespace frames are R206; W3 is retired (CONSTRAINTS.md, Exceptions) |
| R25 | **Collapse.** If a group is not in `expanded`, then `buildView` SHALL draw it as one collapsed box, SHALL leave out everything inside it, and SHALL label it with its last namespace segment and the count of visible nodes inside it at any depth | W4 | retired in `groundwork` step `prune` with `buildView` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the cards fold frames by R207; W4 is retired (CONSTRAINTS.md, Exceptions) |
| R26 | **Topics.** `buildView` SHALL draw each visible topic by the topic table in Design | W5, W6, W7, W8 | superseded by R202 to R208 ([ADR-043](../docs/decisions/ADR-043-port-cards.md)) in `readable-graph` step 2: the page draws cards. `buildView` keeps its topic part as the input of W13 to W15; W5 to W8 are retired (CONSTRAINTS.md, Exceptions). In `groundwork` step `prune` W13 and W14 read card views and `buildView` is deleted ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) |
| R27 | **Topic shape.** The `topicShape` function SHALL return `stub` when either count is 0, `edge` when both counts are 1, and `dot` otherwise | W9, H4 | superseded by R202 ([ADR-043](../docs/decisions/ADR-043-port-cards.md)) in `readable-graph` step 2. `topicShape.ts` stays as a helper of `buildView`; W9 is retired and H4 is not needed. `topicShape.ts` is deleted in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) |
| R28 | **Processes and actions.** `buildView` SHALL draw one process box per participant that has an endpoint with a null node on a visible topic, and one action edge from each client to each server | W10, W11 | retired in `groundwork` step `prune` with `buildView` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the cards' process cards are R203 and their action lines R208; W10 and W11 are retired (CONSTRAINTS.md, Exceptions) |
| R29 | **Order.** `buildView` SHALL return a parent before its children, and SHALL sort siblings and edges by `OrderRegistry` rank | W12 | retired in `groundwork` step `prune` with `buildView` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); R210 orders the cards by the same `OrderRegistry`, in `order.ts`; W12 is retired (CONSTRAINTS.md, Exceptions) |
| R30 | **Layout.** The `layoutView` function SHALL return one box for every view node, with each child inside its parent, using the ELK options in Design | W13 | built, passing. From `readable-graph` step 2, a container of nodes with more than 150 edges of its own gets flow columns ([ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)); a W13 extra checks it. From `groundwork` step `prune` the input is `FlowInput`, and W13 reads the card view of `snapshot_small.json` with `frameBy=namespace` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) |
| R31 | **Stability.** When one node with three topic links is added to the fully expanded 300-node view, `layoutView` SHALL move fewer than 10% of the existing node boxes by more than 180 px | W14 | built, passing: 3.0% (9 of 300) against the 10% limit ([Q1](#q1-layout-stability-w14)). From `groundwork` step `prune` W14 reads the card view with `frameBy=namespace` through `flowInput` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)): 2.7% (8 of 300) |
| R32 | **Layout key.** The `layoutKey` function SHALL return equal strings for two views with the same node ids, parents, sizes and edge ids in the same order, and different strings otherwise | W15 | retired in `groundwork` step `prune` with `layoutKey` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)): no page code called it; the page's key is `cardLayoutKey` (R211, W211); W15 is retired (CONSTRAINTS.md, Exceptions) |
| R33 | **Connection.** When the WebSocket closes, the `connect` function SHALL report `disconnected` and SHALL open a new WebSocket after 2 s. It SHALL report `live` on each open and pass each valid snapshot to `onSnapshot` | W16, W17, W613 | built, passing. From `groundwork` `GraphSession` calls `connect` and holds its state (W613, 2026-11-26) |
| R34 | **Live drawing.** When a snapshot arrives, the page SHALL draw its view without a reload, SHALL run a layout only if the layout key changed, and SHALL keep the viewport. The page SHALL fit the view once, after the first layout of a snapshot that has a node | B1, B2, W606, W607, W608 | built, passing (last e2e run 2026-11-19; not rerun with the uncommitted header). From `readable-graph` step 2 the page draws the card view by the same rules (`CardCanvas.tsx`, `cardLayoutKey`); B1 and B2 pass on it. From step 3 the one fit is R218's start zoom. From `groundwork` the rules live in `layoutScheduler.ts`, which keeps the last four layouts by key (W606 to W608, 2026-11-26) From 2026-12-01 "keep the viewport" means the zoom: R1094 moves the view with the card it holds when a layout runs |
| R35 | **Test hook.** After each snapshot is drawn the page SHALL set `window.__roslurk` as Design (page hooks) says, and each drawn element SHALL carry the attributes listed there | B1, B2 | built, passing (as R34). From `readable-graph` step 2 the hooks are R213's |
| R36 | **Start state.** When the first snapshot with a node arrives, the page SHALL choose "expanded" if the snapshot has 30 nodes or fewer and "collapsed" otherwise, unless the URL parameter `expand` is `all` or `none`. Every group, also one that appears later, SHALL follow that choice until the user toggles it | W18, B3, H2 | superseded by ADR-046 in `readable-graph` step 2: the page opens with the settings of the URL. The condition, C202 under 2000 ms, holds (Measurements). `defaultExpanded` and the first half of W18 are retired; B3 opens `?view=condensed&frameBy=namespace` and tests R207. `expandedSet` and the rest of W18 are retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)) |
| R37 | **Toggle.** When the user clicks the toggle of a group, the page SHALL switch that group between collapsed and expanded and lay out again | B4, H2 | built, passing (B4); H2 open. On the card page the toggle folds a frame (R207); B4 opens `?view=condensed&frameBy=namespace` |
| R38 | **Focus.** While an element is selected, the page SHALL give the class `faded` to every box, dot and edge outside the focus set that Design defines. When the user clicks the background, the page SHALL clear the selection | W19, B5, H2 | built, passing (W19); H2 open. On the card page R38's fade is `focus=fade` of R215; B5 runs on `?focus=fade` and passes again (2026-11-21, Q9). `focusSet` and W19 are retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); W218 tests the card page's lights |
| R39 | **Edge labels.** The page SHALL draw an edge's label if the edge is in the focus set, or if nothing is selected and the view has 40 edges or fewer | W20, H2 | superseded by R202 to R208 ([ADR-043](../docs/decisions/ADR-043-port-cards.md)) in `readable-graph` step 2: every row carries its name. `showEdgeLabel` and W20 are retired |
| R40 | **Infrastructure toggle.** When the user switches "show infrastructure", the page SHALL rebuild the view with that value | B6, H2 | built, passing (B6); H2 open. From `readable-graph` step 3 the switch is the settings panel's `infra` checkbox (R219, Q9) |
| R41 | **Status bar.** The page SHALL show the source as the CLI names it, the connection state, the counts of visible nodes and topics and of processes, and the label and types of the selected element | B7, B9, W21, W22, H2 | built, passing (B7, B9, W21, W22); H2 open ([Q2](#q2-the-header-bar-against-r41)). `selectionText` and W22 are retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); W217 tests `cardSelectionText` |
| R42 | **Theme.** The page SHALL use the tokens in Design, with the dark values when the browser prefers a dark scheme | B8, W23, H2 | built, passing (B8, W23); H2 open. `spreadLabels` and W23 are retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)): the card page draws no label tags |
| R43 | **End to end.** When `roslurk serve --on N` runs against the bench, the server SHALL send a snapshot with the bench nodes within 10 s, and SHALL send a snapshot with a node that starts later within 10 s of its start. (Changed from `--domain N`: [ADR-026](../docs/decisions/ADR-026-address-option.md).) | S7, H3 | built, passing (S7, 2026-11-21); H3 open |
| R201 | **Settings.** `parseSettings` SHALL return the defaults of Design for an empty query, SHALL take each field whose name and value Design lists, and SHALL ignore every other key and value. `settingsQuery` SHALL write only the fields that differ from the default, and `parseSettings(settingsQuery(s))` SHALL equal `s` | W201, W219, W225 | built, passing (W201, 2026-11-21; 33 fields with W219, 2026-11-22); 34 fields with W225, 2026-11-22; 43 fields with W311, 46 with step `rates`, 47 with W315, 2026-11-22) |
| R202 | **Links.** `buildCards` SHALL class each visible topic and action as `linked`, `bus` or `loose` by the rule in Design | W202 | built, passing (W202, 2026-11-21) |
| R203 | **Cards.** `buildCards` SHALL make one card per visible node and one per participant with a visible endpoint that has no node, with one `in` row per link it reads and one `out` row per link it writes, in the order Design gives | W203 | built, passing (W203, 2026-11-21) |
| R204 | **Row text.** A row SHALL carry the label, the type and the tags that Design gives for `relNames`, `clip`, `showType` and `showQos`; a card SHALL carry the title, the process line and the counts that Design gives | W204 | built, passing (W204, 2026-11-21) |
| R205 | **Loose and quiet.** `buildCards` SHALL trim loose rows by `loose` and SHALL keep, merge or hide quiet cards by `quiet`, as Design defines | W205 | built, passing (W205, 2026-11-21) |
| R206 | **Frames.** `buildCards` SHALL frame cards by OS process, by namespace or not at all, by `frameBy`, and SHALL draw a process frame only around two or more nodes | W206 | built, passing (W206, 2026-11-21) |
| R207 | **Fold.** `foldedSet` SHALL fold a frame when (`view` is `condensed`) differs from its membership in `toggled`. `buildCards` SHALL draw a folded frame as one box with the lines and the foot of Design | W207 | built, passing (W207, 2026-11-21) |
| R208 | **Lines.** While `linked` is `rows`, `buildCards` SHALL draw one line from port to port for each pair of a linked link between two open cards, SHALL join a pair with a folded end into the pair line of its two reps, and SHALL draw no line for a loose link or a bus link | W208 | built, passing (W208, 2026-11-21) |
| R209 | **Colour.** `buildCards` SHALL colour cards, boxes, frames, lines and rows by `colourBy` as Design's table says, and a key SHALL keep its palette index for the life of the page | W209 | built, passing (W209, 2026-11-21) |
| R210 | **Order.** `buildCards` SHALL return a frame before what it holds and SHALL sort by `OrderRegistry` rank, so the same snapshot gives the same view | W210 | built, passing (W210, 2026-11-21) |
| R211 | **Card layout.** `layoutCards` SHALL return one rectangle for every frame, card, box and quiet list, each inside its frame, with no two cards of one frame overlapping, and for every port line a path that starts at the writer's row and ends at the reader's row | W211, C201, C203 | built, passing (W211, 2026-11-21); C201 to C204 recorded (Measurements). The one-pass path, the flow-column path, the frame header width and `cardLayoutKey` each have a W211 test |
| R212 | **Card drawing.** When a snapshot arrives, the page SHALL draw its card view without a reload: frames, cards with their rows and marks, boxes, quiet lists, and lines with arrowheads, action lines dashed | B201, B202, B207, H201 | built, passing (B201, B202, B207, 2026-11-21); H201 open |
| R213 | **Card hooks.** Each drawn frame, card, box, quiet list and line SHALL carry `data-view-id` and `data-kind`, each row SHALL carry `data-row` and `data-state`, and `window.__roslurk` SHALL hold the counts of Design | B201 | built, passing (B201, 2026-11-21) |
| R214 | **Legend.** `legendEntries` SHALL return an entry for every mark the current view draws and none for a mark it does not draw. While `legend` is on, the page SHALL show those entries | W213, B204 | built, passing (W213, 2026-11-21; B204, 2026-11-21) |
| R215 | **Focus.** While an element is selected, the page SHALL give `roslurk-lit` to the lit set of Design. While `focus` is `highlight` it SHALL change no other element; while `focus` is `fade` it SHALL give `faded` to the rest. While `hover` is on, the page SHALL light the set of the row or line under the pointer | W212, W218, B205, B5, C205 | built, passing (W212, W218, B205, B5, 2026-11-21); C205 recorded (Measurements) |
| R216 | **Search.** While the search field holds text, the page SHALL light every row and line whose topic name contains that text, ignoring case | W214, W216, B206 | built, passing (W214, W216, B206, 2026-11-21). `matchTopics` and W214 are retired in `groundwork` step `prune` ([ADR-079](../docs/decisions/ADR-079-delete-the-dot-view.md)); the search lights through `searchSet` (W216) |
| R217 | **Settings panel.** When the user changes a setting, the page SHALL rebuild the view with it and SHALL write `settingsQuery` to the URL without a reload. When the page loads, it SHALL read its settings from the URL | B203, W601 | built, passing (B203, 2026-11-21; W601, 2026-11-25). From `groundwork` the write keeps every key outside the settings table (R605) |
| R218 | **Zoom.** After the first layout of a snapshot with a card, the page SHALL show the whole graph if its 11 px text then stays at 10 px or more, and else the top left of the graph with 10 px text | W215 | built, passing (W215, 2026-11-21); B2 passes with it |
| R219 | **Status bar.** The page SHALL keep R41's row with the counts of `visibleCounts(snapshot, settings.infra)`, and SHALL name a selected row, line, card or box as Design says | W217, B205 | built, passing (W217, B205, 2026-11-21); B6 switches `infra` in the settings panel (Q9) |
| R220 | **Topic list.** `buildCards` SHALL return one topic entry per visible topic and action with a writer or reader card, with the fields of Design (Topic list), and the fold and the settings `loose`, `quiet`, `clip`, `relNames`, `showType` and `showQos` SHALL NOT change which entries it holds | W220 | built, passing (W220, 2026-11-22) |
| R221 | **Topic table.** While `table` is on, the page SHALL show one row per topic entry under the canvas, in the order `tableRows` gives for `tableSort`, with the columns whose settings are on. When the user clicks a sortable header, the page SHALL set `tableSort` to its order | W221, B208 | built, passing (W221, B208, 2026-11-22). From R1057 a click on the current order's header reverses it |
| R222 | **Table lighting.** When the user clicks a table row, the page SHALL select its link id and light its topic as a click on one of its rows does, with its ends. A table row SHALL take `roslurk-lit` while its topic is lit anywhere, and `faded` under `fade` while it is not. The status bar SHALL name a selected table row by its name and types | W222, B209 | built, passing (W222, B209, 2026-11-22) |
| R223 | **Mini-map.** While `minimap` is on, the canvas SHALL show a mini-map in the corner and at the size the settings give, with one rectangle per frame, card, box and quiet list, lit and faded as the canvas. When the user clicks the mini-map, the page SHALL centre the canvas on that point and keep the zoom | B210 | built, passing (B210, 2026-11-22) |
| R225 | **Layout setting.** `parseSettings` SHALL take `layout` with `flow` or `tiles`, default `flow`. With `tiles` the page SHALL lay out with `layoutTiles`, else with `layoutCards`. `cardLayoutKey` SHALL differ between the two values and SHALL equal the old key for `flow` | W225, B213 | built, passing (W225, B213, 2026-11-22) |
| R226 | **Tiles.** `layoutTiles` SHALL return one rectangle for every frame, card, box and quiet list, each inside its frame, with no two cards of one frame and no two tiles overlapping, laid out and packed by the rule of Design (Tiles), and for every line a route from the writer's row to the reader's row | W226 | built, passing (W226, 2026-11-22) |
| R227 | **Routing between tiles.** Every line between tiles SHALL run at right angles, and no segment of it SHALL pass through a card or box it does not end on | W227, W228 | built, passing (W227, W228, 2026-11-22) |
| R228 | **Names between tiles.** With `lineName` = `each` or `once`, a line between tiles SHALL carry its name on a level run of its route only where the name covers no other line, no other name, no card, box or quiet list and no frame header, and no name otherwise. Inside a tile, names SHALL follow R211 | W229 | built, passing (W229, 2026-11-22) |
| R229 | **The tile page.** With `layout=tiles` the page SHALL draw every card, box, quiet list and line of the view as laid out, and a switch of `layout` SHALL run the layout once | B213, B214 | built, passing (B213, B214, 2026-11-22) |
| R224 | **No layout from the table and the mini-map.** Opening, closing or changing the table or the mini-map, and a click or a hover on a table row, SHALL keep `cardLayoutKey`, so the page SHALL run no more layouts. A settings change outside `VIEW_FIELDS` SHALL keep the card view | W223, W224, B211 | built, passing (W223, W224, B211, 2026-11-22) |
| R310 | **Requests.** When a page sends a valid `inspect` or `watch`, the server SHALL keep it as that socket's selected topic or window list until the next message of its kind or until the socket closes | F308 | built, passing (F308, S304, 2026-11-22) |
| R311 | **Budget.** `admit` SHALL give each asked topic one state of Design (Server for `inspect`), SHALL tap the selected topics outside the rate caps, and SHALL keep the counted window topics under `--rate-msgs`, `--rate-bytes` and 200 readers, by the nine rules of Design | F309 | built, passing (F309, S304, 2026-11-22) |
| R312 | **Taps follow.** When `admit` gives a wanted set that differs from the last one, the server SHALL pass it to `set_taps`. With `--no-subscribe`, or an observer with no `set_taps`, the server SHALL open no tap | F310 | built, passing (F310, 2026-11-22) |
| R313 | **Rates.** Every 1 s, and at once after a socket's request changes, the server SHALL send that socket a `rates` message with an entry for each topic it asks for | F311 | built, passing (F311, S304, 2026-11-22) |
| R314 | **Samples.** Every 100 ms, the server SHALL send a socket one `sample` frame of its selected topic when the tap holds a newer sample than the last one sent to it, and SHALL send no sample to a socket that did not select that topic | F312 | built, passing (F312, S304, 2026-11-22) |
| R315 | **Definitions.** After an `inspect` of a topic, the server SHALL send that socket one `definitions` message for the topic's type, once per type, with the texts found in the folders of Design, then in the built-in database (R335) | F313, F317 | built, passing (F313, S304, 2026-11-22) |
| R340 | **The writer's own type.** If the tap report holds `.msg` texts for the selected topic's type, then the server SHALL send them as that socket's `definitions`, with `source` `the type the writer announces` and `announced` true, in place of any folder's texts, and SHALL send them again when it sent a folder's texts first | F324 | built, passing (F324, 2026-11-23) |
| R341 | **Exact.** For a definition from texts whose `announced` is true, and no announced hash, the message block SHALL read `exact: the type the writer announces`, the type tree's head SHALL read `from the type the writer announces`, and the page SHALL pick the definition again when a later `definitions` message for the type comes from another source | W317, H304 | built, passing (W317, 2026-11-23); H304 open |
| R316 | **Serve options.** The `serve` command SHALL take `--rate-msgs N` (default 5000), `--rate-bytes N` (default 4000000), `--msgs DIR` (repeatable) and `--no-subscribe`, and SHALL reject a negative cap with exit code 2 | F314 | built, passing (F314, 2026-11-22) |
| R317 | **Panel.** While `panel` is on and an element is selected, the page SHALL show the inspect panel for it, as Design's table says, and the close button SHALL clear the selection | B301, W313 | built, passing (B301, W313, 2026-11-22) |
| R318 | **Node panel.** `nodeFacts` SHALL return the node's process block, its topics with type, QoS and link id, and its services and actions, each part shown only while its setting is on | W301, B301 | built, passing (W301, B301, 2026-11-22) |
| R319 | **Topic panel.** `topicFacts` SHALL return the topic's types, state, writers and readers with their QoS, and the panel SHALL add the rate line and the message block while `panelRate` and `panelMessage` are on | W302, B302 | built, passing (W302, B302, B306, 2026-11-22) |
| R320 | **Page messages.** The page SHALL send `inspect` at once when its asked topic changes, SHALL send `watch` 500 ms after the window or the view settles when the list changed, and SHALL send both again after each open of the socket | W303, W304, W615 | built, passing (W303, W304, 2026-11-22). From `groundwork` the session sends both (W615, 2026-11-26) |
| R321 | **Window topics.** `visibleTopics` SHALL return the topics with a publisher and a row on an open card whose centre lies in the window, nearest the window's centre first | W305 | built, passing (W305, 2026-11-22) |
| R322 | **Decode.** `decodeSample` SHALL decode a sample's bytes with the definitions from the server's texts or from the bundle, to the values the writer sent | W306, B302, B303, W610 | built, passing (W306, B302, B303, 2026-11-22). From `groundwork` each sample is decoded once, outside the render (W610, 2026-11-26) |
| R323 | **Type hash.** `typeHash` SHALL return the RIHS01 hash of REP 2011 for a parsed type and its nested types | W307, S305 | built, passing (W307, S305, 2026-11-22) |
| R324 | **Which definition.** `pickDefinition` SHALL use the first candidate whose hash equals the announced hash, SHALL use the first candidate marked `unchecked` when no hash is announced, and SHALL use none when no candidate matches | W308, B306, W609 | built, passing (W308, B306, 2026-11-22). From `groundwork` one pick per type, hash and texts, shared by both blocks (W609, 2026-11-26) |
| R325 | **Message view.** The message block SHALL show the newest sample of the selected topic as `msgView` and `arrayCap` say, with the count and the check word, SHALL hold it while paused, and SHALL show the bytes in hex when no definition is used | W309, B302, B303, B306, W611, W612 | built, passing (W309, B302, B303, B306, 2026-11-22). From `groundwork` the store keeps the asked topic only and wakes one topic's listeners (W611, W612, 2026-11-26) |
| R326 | **Rates on rows.** While `showRate` is on, each topic row SHALL keep an 8-character slot that shows `rateText` of its topic's latest entry, with the state in `data-rate` | W310, W312, B304 | built, passing (W310, W312, B304, 2026-11-22) |
| R327 | **Rates in the table.** While `table` and `tableRate` are on, the table SHALL show a `rate` column after `qos` | B305 | built, passing (B305, 2026-11-22) |
| R328 | **Subscribed notice.** While the latest `rates` message says roslurk holds one or more taps, the status bar SHALL say `subscribed to N topics`; with `subscribing` false it SHALL say `not subscribing` | B304 | built, passing (B304, 2026-11-22) |
| R329 | **Inspect settings.** `parseSettings` SHALL take the twelve fields of Design (Inspect panel) with their values and defaults, and the settings panel SHALL list ten of them in the group `Inspect` and `showRate` and `tableRate` beside `showQos` and `tableQos` | W311, B203 | built, passing (W311, B203 with 46 fields, 2026-11-22) |
| R330 | **No layout from rates and the panel.** A `rates` message, a `sample` frame, the panel and the eleven fields outside `VIEW_FIELDS` SHALL keep `cardLayoutKey`, so the page SHALL run no more layouts | W312, B304 | built, passing (W312, B304, 2026-11-22) |
| R332 | **Selected card colour.** While `selectColour` is on, the selected card or box SHALL draw its outline in its own colour, with a halo of that colour, and a lit card that is not selected SHALL keep the `--accent` outline; with `selectColour` off the selected card SHALL keep `--accent` | W315, B309 | built, passing (W315, B309, 2026-11-22) |
| R333 | **Type tree.** While `panelType` is on, a topic's panel SHALL end with its type as a tree of its fields, every nested type a fold open at the start, down to the primitives, with where the definition came from and its check, and SHALL draw it before the first message arrives | W316, B310 | built, passing (W316, B310) 2026-11-23 |
| R335 | **Built-in database.** `find_definitions` SHALL search the built-in database of Design (Server for `inspect`) after every folder, SHALL take a type from it only when no folder holds the type, SHALL give `source` `roslurk's built-in Jazzy set` when the topic's own type comes from it, and SHALL read its file at most once per process, and only when a type is in no folder ([ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)) | F317 to F319, S309 | built, passing (F317 to F319, S309) 2026-11-23. Amended by R1006 (`distros`): the `source` names the distributions |
| R336 | **Database file.** The package SHALL carry `src/roslurk/jazzy_msgs.json.gz`, written by `pixi run -e msgdb msgdb` from the pinned RoboStack Jazzy packages, the same bytes on each run; each entry SHALL hold the whole `.msg` text and a `RIHS01_<64 hex>` hash, and every nested type of every entry SHALL be an entry | F320, F321, S308 | built, passing (F320, F321, S308; 418 types, 87 989 bytes) 2026-11-23. Amended by R1006 (`distros`): the file is `ros_msgs.json.gz`, of four distributions |
| R1006 | **Four distributions** (`distros`). The package SHALL carry `src/roslurk/ros_msgs.json.gz`, written by `pixi run msgdb` from the pinned RoboStack packages of Humble, Jazzy, Kilted and Lyrical, the same bytes on each run, with the layout of Design. `find_definitions` SHALL take a built-in text by the hashes the topic's writers announce, as `builtin_choice` in Design says, SHALL take every nested type from the same distribution, and SHALL name the chosen distributions in `source`. The server SHALL pass the hashes of the topic's tap, and SHALL send the definitions again when they change ([ADR-113](../docs/decisions/ADR-113-one-message-database-for-four-distributions.md)) | F1003, F1004, F1005, F320, F321, S308, S1010, S1011 | built, passing (F1003 to F1005, F320, F321; S1010 on all six distributions) 2026-11-30 |
| R337 | **Install folders.** A `--msgs DIR` that holds no `<pkg>/msg/` folder SHALL stand for `DIR/share` when it exists, then for each `DIR/<pkg>/share` by name; a `DIR` with none of them SHALL stay as given | F322, S309 | built, passing (F322, S309) 2026-11-23 |
| R331 | **Linked panel.** Each panel entry that names an element on the canvas SHALL select it on a click and, while `hover` is on, light it under the pointer. While `panelLit` is on, an entry SHALL take `roslurk-lit` while the element under the pointer lights its id, and the selection alone SHALL light no entry | W314, B308 | built, passing (W314, B308, 2026-11-22) |
| R410 | **Routes.** The server SHALL answer `GET /api/start`, `GET /api/scan`, `GET /api/env?on=ADDR`, `GET /api/snapshot?on=ADDR` and `GET /ws?on=ADDR` as the routes table of Server for `networks` says, and every route of Server SHALL keep its answer | F410, F417 | built, passing (F410, F417) 2026-11-22 |
| R411 | **Hubs.** The server SHALL open a socket on a hub by the seven steps of Server for `networks`, SHALL build at most one observer per address key, and SHALL send a hub's snapshots only to its own sockets | F411, S403 | built, passing (F411, S403) 2026-11-22 |
| R412 | **Busy.** If a socket names an address on a domain that an open hub with another key holds, then the server SHALL send `refused` with reason `busy` and the holding key, and SHALL close the socket with code 4409 | F412, S403, B404 | built, passing (F412, S403, B404) 2026-11-22 |
| R413 | **Linger.** A hub other than the start hub SHALL stop its observer `linger` s after its last socket closes, unless a socket names it in that time. The start hub SHALL run until the app's cleanup | F413 | built, passing (F413) 2026-11-22. Changed 2026-11-23: the start hub also stops when it gives way (R432) |
| R414 | **Caps across hubs.** Each round of a hub SHALL admit with the `serve` caps minus the last use and tap count of every other open hub. `rates` SHALL count `subscribed` and `used` over every hub | F414 | built, passing (F414) 2026-11-22 |
| R415 | **Scan.** `GET /api/scan` SHALL return the scan message of one scan run by the scanner. Concurrent requests SHALL share one run. The `dds` scanner SHALL run `scan_command(seconds, pid)` as a child process and SHALL answer 502 on a failed or late child | F415, S403, C401 | built, passing (F415, S403, C401) 2026-11-22. Changed by R1030 to R1032 (`early-rows`): the child runs with `--stream`, the scanner takes `report`, and the server keeps the last finished scan |
| R416 | **Refused.** The server SHALL send `refused` with the reason and `text` of the refused table, then close with its code, for a bad address, a missing address with no start hub, and a second address with no opener | F416, B404 | built, passing (F416, B404) 2026-11-22 |
| R417 | **Load rule.** The page SHALL read `/api/start` once, then show the left panel and the main area by the load table of Systems list, and SHALL open `/ws` as before when `/api/start` fails | W404, B401, B405 | built, passing (W404, B401, B405) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22; H401 open |
| R418 | **Rows.** The systems list SHALL show the shell row first, tagged `this shell`, then one row per tranche with the five cells of Systems list, a `<details>` of process labels, and an address link that keeps every other key of the URL | W401, B401, B402 | built, passing (W401, B401, B402, B406) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22; H401 open |
| R419 | **Scan block and lines.** The list SHALL start a scan the first time it shows (R429: or the header picker opens) and on the button, SHALL disable the button while a scan runs, and SHALL show the scan sentence, the unread lines, the server lines and the not-checked line in the words of Systems list | W403, B401 | built, passing (W403, B401) 2026-11-22; H401 open. Changed by R1033 to R1035 (`early-rows`): the list fills from the stream, and the sentence of a running scan reads `Listening` |
| R420 | **Address form.** The form SHALL offer a domain and one checkbox per interface, the physical ones and `lo` checked at the start, SHALL show the `/api/env` text of the picked address with a `Copy` button, and SHALL switch to that address with `Open` | W402, B403 | built, passing (W402, B403) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22; H401 open |
| R421 | **Header.** The graph page SHALL show its address in the header bar and a `Systems` button that shows and hides the left panel | B402, B405 | built, passing (B402, B405) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22; H401 open. Changed 2026-11-23: the address shows in the picker of R429 |
| R422 | **Refused notice.** On a `refused` message the page SHALL show its `text` and a button that shows the left panel; for `busy` it SHALL keep reconnecting, and for every other reason it SHALL stop | W404, B404 | built, passing (W404, B404, B406) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22 |
| R423 | **URL keys.** The page SHALL keep `on` and `systems` in its URL through a settings change, and a row link, `Open` and the header picker SHALL keep every other key, `systems` included | W405, B402 | built, passing (W405, B402) 2026-11-22; rebuilt for ADR-064 and passing 2026-11-22. Changed 2026-11-23: a row link and `Open` set `systems=1` (R430) |
| R427 | **Switch in place.** When the user clicks a row's address with no modifier key, or presses `Open`, the page SHALL push the new URL, SHALL start the graph of that address beside the left panel without a reload, and SHALL keep the panel's scan; Back and Forward SHALL show the address of their URL | B402, B408 | built, passing (B402, B408) 2026-11-22; H401 open |
| R429 | **Header picker.** The graph page's header SHALL show its address as a button that opens a text field and a list whose top choices are the systems table's rows, SHALL switch the graph in place to a picked option or to a typed text on Enter, SHALL stay usable while a scan runs, and SHALL start the first scan when it opens | W407, B410, B411 | built, passing (W407, B410, B411) 2026-11-23 |
| R430 | **The panel stays.** When the user clicks a row's address or presses `Open`, the page SHALL keep the left panel shown, also on a page that had no address | B409 | built, passing (B409) 2026-11-23 |
| R431 | **Open on the shell.** When a page with no `on` loads on a `serve` whose `start.address` is null, the page SHALL rewrite its URL in place to hold `on=<start.shell>` and `systems=1` and SHALL show the graph of `start.shell` beside the systems list | B409, B412 | built, passing (B409, B412) 2026-11-23 |
| R1044 | **Move to activity.** A fresh page whose view stays empty SHALL move in place to the busiest system of the scan it has not shown, by the rules of Design, and SHALL stay where it is after a click or a key press, or once its view is not empty | W1044, B1044 | built, passing (W1044, B1044) 2026-12-01 |
| R432 | **Give way.** If a socket names an address on a domain that an open hub with another key holds, and that hub has no socket, then the server SHALL stop that hub at once and open the named address. A later socket on the start key SHALL open it again as the start hub | F420, S404, B413 | built, passing (F420, S404, B413) 2026-11-23 ([ADR-067](../docs/decisions/ADR-067-idle-hub-gives-way.md)) |
| R433 | **Busy wait.** If the hub that holds the domain has a socket, then the server SHALL wait up to `BUSY_WAIT_SECONDS` for its last socket to close and SHALL open the named address when it does, before it answers `busy` | F421, B413 | built, passing (F421, B413) 2026-11-23 |
| R434 | **Waiting state.** From a `busy` frame to the next snapshot, `connect` SHALL report the state `waiting`, and the status bar SHALL read `waiting for the domain, retrying every 2 s` | W408 | built, passing (W408) 2026-11-23 |
| R428 | **Resizable panels.** The left panel and the right side column SHALL each have a drag handle that sets the panel's width inside the bounds of Panels, moves it 16 px per arrow key, and returns it to its start width on a double click | W406, B407 | built, passing (W406, B407) 2026-11-22; H401 open |
| R518 | **Doctor message.** After a hub sends a snapshot to its sockets, it SHALL send the doctor text of that snapshot (`doctor_json` of `diagnose` with every check and `show_hidden`) to the same sockets, and a new socket SHALL get it right after its first snapshot | F518, S502 | built, passing (F518, S502, 2026-11-23) |
| R519 | **Store.** The page SHALL keep the latest message that `isDoctor` accepts in `DoctorStore`, and every doctor view SHALL read it from there | W501, B501 | built, passing (W501, B501, 2026-11-23) |
| R520 | **What shows.** `shownFindings` SHALL keep a finding by the five rules of Design (Doctor on the page) and sort them, and the page SHALL read `check`, `skip` and `ignore` from its URL and keep them there | W502, B503 | built, passing (W502, W507, B503, 2026-11-23) |
| R521 | **Silent.** `silentFindings` SHALL give one info finding per topic whose rate entry reads `silent` and that has a volatile writer, and SHALL open no tap | W503, B504, W614 | built, passing (W503, B504, 2026-11-23). From `groundwork` the doctor store reads the rate store itself (W614, 2026-11-26) |
| R522 | **Duplicate hold.** The page SHALL show a `duplicate` finding only after it has stood in every doctor message for 25 s | W504 | built, passing (W504, 2026-11-23) |
| R523 | **Marks.** While `doctorMarks` is on, each row and card title that a shown finding names SHALL carry `data-doctor` with the worst severity and a bar in its colour | W505, B501 | built, passing (W505, B501, 2026-11-23); H502 open |
| R524 | **List.** While `doctorList` is on, the side column SHALL show the findings list; a click on an entry SHALL select its subject, and its `ignore` button SHALL add the subject to `ignore` in the URL | W506, B502 | built, passing (W506, B502, 2026-11-23); H502 open |
| R525 | **Status bar.** While `doctorBar` is on, the status bar SHALL show the counts of the shown findings, or `doctor: clean` | B501, B503 | built, passing (B501, B503, 2026-11-23); H502 open |
| R526 | **Settings and legend.** The settings SHALL hold the four fields of Design in the group `Doctor`, and while `doctorMarks` is on the legend SHALL name each severity the view marks | W507, B503 | built, passing (W507, B503, 2026-11-23); H502 open |
| R527 | **Layout.** No doctor setting and no doctor message SHALL change a card's width, a row's height or the layout | W508; W14 and C204 under 10% | built, passing (W508, 2026-11-23) |
| R603 | **Copied facts** (`groundwork`). The page SHALL hold each fact it copies from Python once, in one block of `wire.ts` whose every line names the Python constant it copies: the check names (`doctor.CHECKS`), the infrastructure topics (`query.INFRA_TOPICS`), the quiet time of a tap (`budget.QUIET_SECONDS`), the most topics one `watch` names (`messages.WATCH_MAX`) and the number of domains a scan reads (`address.MAX_DOMAIN` + 1). Each page text that states one of them SHALL read the copy. One fast test SHALL read both sides and SHALL fail when a copy differs ([ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md)) | F603 | built, passing (F603, 2026-11-26) |
| R604 | **Unknown checks** (`groundwork`). The page SHALL take its check list from the `doctor` message's `checks`, plus its own `silent`, with `dead-end` on only when `check` names it. A finding of a check the page does not know SHALL be listed and counted like any other, and its subject SHALL be marked by the one rule `subjectKind` of Design (Doctor on the page), which the infrastructure rule, the marks and the list's click all read. A check name in `check`, `skip` or `ignore` SHALL stay in the URL, known or not ([ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md)) | W502, W602, W603, W604 | built, passing (W502, W602 to W604, 2026-11-26) |
| R605 | **Kept keys** (`groundwork`). When a setting changes, `writePage` SHALL rewrite the keys of the settings table only and SHALL keep every other key as it is, in its order, repeats included. A kept `expand` SHALL get `view` written beside it, so the URL reads back as the view the page shows ([ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md)) | W605, W507 | built, passing (W605, W507, 2026-11-26) |
| R807 | **History in the hub** (`timeline`). Each hub SHALL add each snapshot it numbers to one `History`, with its wire text and the time of the flush, and `serve --history N` SHALL set the history's count for every hub | F807 | built, passing (F807) 2026-11-30 |
| R808 | **History on the socket** (`timeline`). A new socket SHALL get the `history` message after its first snapshot and doctor frames, and every socket SHALL get one `changes` message after each later snapshot and its doctor frame | F808, S801 | built, passing (F808, S801) 2026-11-30 |
| R809 | **Past snapshot** (`timeline`). `GET /api/snapshot` with `seq=N` SHALL answer the wire text of the kept entry `N` and 404 for any other, and `GET /api/doctor` with `seq=N` SHALL answer the doctor message of that snapshot | F809, S801 | built, passing (F809, S801) 2026-11-30 |
| R810 | **Stale** (`timeline`). Once per second each hub SHALL mark as stale each participant on its own host whose PID it saw alive and no longer sees, and SHALL send the `stale` message when that set changes | F810, S802; H802 | built, passing (F810, S802) 2026-11-30; H802 open |
| R811 | **Record** (`timeline`). `serve --on ADDR --record FILE` SHALL write one `recording` line and then one `frame` line per snapshot of the start hub; if `FILE` exists, then it SHALL return 2 and write nothing | F811 | built, passing (F811) 2026-11-30 |
| R812 | **Replay** (`timeline`). `serve --from FILE` SHALL open no observer and SHALL fill its start hub's history from the file's frames, each at its own time | F812, W822 | built, passing (F812, W822) 2026-11-30 |
| R813 | **History store** (`timeline`). The session SHALL hold the entries of the `history` message, append each `changes` message, and drop the oldest entries beyond the message's `limit` | W813 | built, passing (W813) 2026-11-30 |
| R814 | **Timeline strip** (`timeline`). While `timeline` is on, the page SHALL draw one mark per entry that holds a change it shows and one per stale note, each at its time | W814, F823, W823, B801 | built, passing (W814, F823, W823, B801) 2026-11-30; H801 open |
| R815 | **Scrub** (`timeline`). When the user clicks a mark, the page SHALL draw the snapshot of the entry before it, with that snapshot's findings; the arrow keys SHALL step one entry | W815, B801; H801 | built, passing (W815, B801) 2026-11-30; H801 open. The mark-click half is superseded by R1049 on 2026-12-01 ([ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md)); W815 and B801 keep their other halves, and W1049 and B1049 test the new rule |
| R816 | **Frozen live parts** (`timeline`). While the page shows a past view, it SHALL show no rate and no live message, SHALL show `not live:` with the entry's time, and SHALL name no topic to the server | W816, B802 | built, passing (W816, B802) 2026-11-30 |
| R817 | **Back to live** (`timeline`). When the user presses Esc or clicks `live`, the page SHALL return to the live view; while it shows a past view, a new change SHALL add its mark and SHALL NOT move the view | W817, B802 | built, passing (W817, B802) 2026-11-30 |
| R818 | **URL** (`timeline`). A past view SHALL write `at=TIME` to the URL, and a page loaded with `at` SHALL open the newest entry not after that time, or the live view with `at` dropped when no entry is | W818, B803 | built, passing (W818, B803) 2026-11-30 |
| R819 | **Selection** (`timeline`). In a past view the page SHALL keep a selection that the past snapshot holds, and SHALL say `not in the graph at TIME` for one it does not hold | W819 | built, passing (W819) 2026-11-30 |
| R820 | **Stale look** (`timeline`). While `staleMarks` is on, a node whose every participant is stale SHALL carry `data-stale` and the words `process ended, still announced` | W820, B804; H802 | built, passing (W820, B804) 2026-11-30; H802 open |
| R821 | **Settings** (`timeline`). The settings SHALL hold the five fields of Design in the group `Timeline`, and no timeline setting or message SHALL change a card's size or the layout | W821; W14 and C204 under 10% | built, passing (W821, W14, C204) 2026-11-30 |
| R822 | **Lost history** (`timeline`). If a past snapshot answers 404 or the socket closes, then the page SHALL return to the live view and say so once | W822, B803 | built, passing (W822, B803) 2026-11-30; the replay page of `serve --from` in Task 169 |

Tests:

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| F15 | an app whose observer never reports | `GET /api/snapshot` | 200; `schema` 2 (1 until `release`); `seq` 0; five empty lists | R16 |
| F16 | an app that has received one raw graph | open `/ws` | the first frame is a snapshot with `seq` 1 | R17 |
| F17 | two open connections | the observer reports a new raw graph | both receive the snapshot with `seq` 2 | R17 |
| F18 | one open connection; a throttle of 0.05 s | the observer reports 10 different raw graphs 1 ms apart, inside one throttle | exactly one new frame arrives within 2.4 throttles, built from the tenth, and none in the 2 throttles after | R18 |
| F19 | one open connection | the client sends `hello`, then the observer reports | the connection stays open and receives the snapshot | R19 |
| F20 | a temp web folder, first empty, then with `index.html` | `GET /` | the hint text; then the file. Extra in the same test: `/app.js` is served, `/missing.js` and an encoded `/%2E%2E/secret.txt` get 404 | R20 |
| F21 | no options; then `--host 0.0.0.0 --port 9000` | parse the `serve` arguments | `127.0.0.1` and `8765` (source `dds`); then the given values | R21 |
| W1 | both fixture snapshots; a copy with `schema` 3 (2 until `release`) | `isSnapshot` | true, true, false (also false for a string and for null) | R22 |
| W2 | `snapshot_small.json`, all groups expanded | build with the toggle off, then on | off: no `topic:/rosout`; on: `topic:/rosout` and its edges exist. Extra: a node `/_ros2cli_42` and an action `/x/_hidden` hide while the toggle is off. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R23 |
| W3 | `snapshot_small.json`, all expanded | build | groups `ns:/demo`, `ns:/camera`, `ns:/perception`; `node:/demo/talker` has parent `ns:/demo`, width 120, height 32. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R24 |
| W4 | `snapshot_300.json`, `expanded` empty | build | 6 boxes of kind `group` with `collapsed` true; `ns:/perception` is labelled `perception (60)` and `ns:/navigation` is labelled `navigation (48)`; no `node`; no `dot`. Extra: with only `ns:/navigation` expanded, its four inner groups are collapsed and `unit0` is labelled `unit0 (12)`. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R25 |
| W5 | `snapshot_small.json`, all expanded, toggle off | build | `/camera/image_raw` is one `topic` edge from `node:/camera/driver` to `node:/perception/detector`. Retired in `readable-graph` step 2 with R26 (CONSTRAINTS.md, Exceptions) | R26 |
| W6 | `withLateNode(snapshot_small.json)`: a test helper that adds a node `/demo/late_node` and makes it a subscriber of `/chatter` | build | `/chatter` is a dot in `ns:/demo` with one edge in and two edges out. Retired in `readable-graph` step 2 with R26 (CONSTRAINTS.md, Exceptions) | R26 |
| W7 | `snapshot_small.json` with only `ns:/demo` collapsed | build | no element for `/chatter`; other topics unchanged. Retired in `readable-graph` step 2 with R26 (CONSTRAINTS.md, Exceptions) | R26 |
| W8 | `snapshot_small.json` with `ns:/camera` and `ns:/perception` collapsed | build | one `bundle` edge from `ns:/camera` to `ns:/perception`, `names` = [`/camera/image_raw`], `label` = `1`. Extra: a node pair is bundled when a third end of the topic is collapsed. Retired in `readable-graph` step 2 with R26 (CONSTRAINTS.md, Exceptions) | R26 |
| W9 | counts (1,0), (0,2), (1,1), (2,1), (1,40) | `topicShape` | stub, stub, edge, dot, dot. Retired in `readable-graph` step 2 with R27 | R27 |
| W10 | a snapshot with a publisher whose `node` is null and whose participant has `process_name` `sport_mode` | build | a box `proc:<id>` labelled `sport_mode`, kind `process`, parent null, linked to the topic. Extra: without the participant the label is the first 8 characters of the id. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R28 |
| W11 | a snapshot with action `/fib`, one server and one client in expanded groups | build | one `action` edge from the client box to the server box, `label` = `/fib`. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R28 |
| W12 | `snapshot_small.json`, then `withLateNode` of it, with one registry | build twice | every parent precedes its children; among the children of `ns:/demo`, `node:/demo/late_node` and `topic:/chatter` come after `node:/demo/talker` and `node:/demo/listener`. Extra: the same snapshot builds the same view. Retired in `groundwork` step `prune` with `buildView` (ADR-079) | R29 |
| W13 | the view of `snapshot_small.json`, all expanded; from `groundwork` its card view with `frameBy=namespace`, through `flowInput` | `layoutView` | a box for every view node; each child rectangle lies inside its parent's rectangle | R30 |
| W14 | the 300-node view, all expanded, before and after the one-node add (Design, Layout); from `groundwork` the card views with `frameBy=namespace`, through `flowInput` | `layoutView` twice | under 10% of existing node boxes moved more than 180 px; print the percentage | R31 |
| W15 | a view; the view built again from an equal snapshot with a higher `seq`; the view with one more node; from `groundwork` the inputs `flowInput` makes of those card views | `layoutKey` | equal; equal; different. Retired in `groundwork` step `prune` with `layoutKey` (ADR-079) | R32 |
| W16 | a fake WebSocket class that opens, sends one snapshot text and one invalid text | `connect` | state `live`; `onSnapshot` called once | R33 |
| W17 | the fake WebSocket closes; fake timers advance 2 s | `connect` | state `disconnected`; a second WebSocket is created; stopping does not reconnect | R33 |
| W18 | node counts 6, 30 and 31 with no parameter; 31 with `expand=all`; 6 with `expand=none`; then groups a, b, c with the collapsed choice and `toggled` = {b} | `defaultExpanded`; `expandedSet` | true, true, false; true; false; {b}. From `readable-graph` step 2 only the `expandedSet` half runs; the `defaultExpanded` half is retired with R36. The `expandedSet` half is retired in `groundwork` step `prune` (ADR-079) | R36 |
| W19 | the view of `withLateNode(snapshot_small.json)`, all expanded, select `node:/demo/talker` | `focusSet` | holds the talker, `topic:/chatter`, its three edges, the listener and `late_node`; not `node:/camera/driver`. Retired in `groundwork` step `prune` with `focusSet` (ADR-079) | R38 |
| W20 | a view with 40 edges and one with 41, nothing selected; then an edge in the focus set | `showEdgeLabel` | true; false; true. Retired in `readable-graph` step 2 with R39 | R39 |
| W21 | `snapshot_small.json`; a DDS source on domain 77 | `visibleCounts` off and on; `sourceLabel` | `{ nodes: 5, topics: 3 }`; `{ nodes: 5, topics: 4 }`; `fake`; `dds:77` | R41 |
| W22 | the view of `withLateNode(snapshot_small.json)`, all expanded; then `snapshot_small.json` with `ns:/camera` and `ns:/perception` collapsed | `selectionText` for `node:/demo/talker`, `topic:/chatter`, the edge into that dot, and the bundle | `talker` with no detail; `/chatter` with `std_msgs/msg/String` twice; `camera (1) to perception (2)` with `1 link`. Retired in `groundwork` step `prune` with `selectionText` (ADR-079) | R41 |
| W23 | four 40 by 16 px labels: a at (0, 0), b at (10, 4), c at (0, 0), d at (200, 0) | `spreadLabels` | a and d stay; b moves 16 px; c moves -16 px. Retired in `groundwork` step `prune` with `spreadLabels` (ADR-079) | R42 |
| B1 | the server on port 8799, opened with `?frameBy=namespace` (the card page, Q8) | open the page | within 5 s the card `node:/demo/talker` and the frame `ns:/perception` are visible; `window.__roslurk.cards` is at least 5 | R34, R35 |
| B2 | the same page; note `window.__roslurk.loadedAt` | wait until `node:/demo/late_node` is absent, then until it is present | both happen within 15 s; `loadedAt` is unchanged; `seq` rose; the scale in the `transform` style of `.react-flow__viewport` is the same before and after; the offset may change, as R1094 moves the view with the card it holds (the offset half is retired: CONSTRAINTS.md, Exceptions). The test waits for a drawing with at least one card before it reads the transform | R34 |
| B3 | the server on port 8798, opened with `?view=condensed&frameBy=namespace` (Q5) | open the page | 6 elements with `data-kind="box"` are visible; no `data-kind="card"` | R36, R207 |
| B4 | the same page | click the toggle of `ns:/navigation`, then click it again | the 4 boxes `ns:/navigation/unit0` to `unit3` appear; then they are gone | R37, R207 |
| B5 | the server on port 8799, opened with `?focus=fade` (Q9) | click `node:/camera/driver`; then click the background | `node:/demo/talker` has class `faded` and `node:/perception/detector` does not; then no element has `faded`. Skipped in `readable-graph` step 2; runs again from step 3 on R215's `focus=fade` (Q9) | R38, R215 |
| B6 | the server on port 8799 | open the settings panel (`open-settings`) and switch its `show infrastructure` checkbox on (Q9) | rows `[data-row="/rosout"]` become visible (the card page, Q8) | R40 |
| B7 | the server on port 8799, `node:/demo/talker` selected | read the status bar | it contains `live`, `fake`, `5 nodes` or `6 nodes`, and `talker` | R41 |
| B8 | both servers, light and dark scheme | take four screenshots into `docs/shots/clickable-graph/` with `SHOTS=1 pixi run e2e` (Testing Strategy, Screenshots) | four PNG files exist; the page background equals `--bg` of the scheme | R42 |
| B9 | the server on port 8799 | open the page | the header contains `fake`, `live` and `N nodes · M topics · K processes`; the page title is `roslurk - fake` | R41 |
| C3 | the server on port 8798, opened with `?expand=all`, which reads as `view=full` | open the page, read `window.__roslurk.layoutMs` | record it; threshold 2000 ms; the test asserts 300 cards | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| C4 | the server on port 8798, opened with `?view=condensed&frameBy=namespace` (Q5) | read `window.__roslurk.layoutMs` | record it; threshold 300 ms; the test asserts 6 boxes | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| S7 | bench talker and listener on domain 71; `serve --on 71` | read WebSocket frames; then start `late_listener` | a snapshot with `/talker` and `/listener` within 10 s; a later snapshot with `/late_listener` within 10 s; `seq` rises | R43 |
| H2 | `serve --source fake:tests/fixtures/scenario_300.json` | the owner opens groups, selects elements, switches the scheme | the owner writes "look accepted" or a list of what is ugly | R36 to R42 |
| H3 | the owner's own running system | the owner runs `serve --on <its address>` | the owner compares the picture with `ros2 node list`; the tool joins that domain as a silent participant, so this is the owner's call | R43 |
| H4 | `web/src/topicShape.ts` and `pixi run web-test` | the owner writes the rule for no subscriber, two publishers, and a 40-subscriber hub | W9 is updated to the owner's rule and passes | R27 |

H1 is defined in [SPEC-cli.md](SPEC-cli.md) (it checks R45, the README). It also shows done-when line 1 of this module.

Tests of `readable-graph`. Every W test builds from `cardSnapshot()` (Testing Strategy) with the default settings
unless it says more. `P1`, `P2` and `P3` stand for the participant ids of `ctrl`, `viz` and `sim`.

| ID | Setup | Action | Expected | R |
|---|---|---|---|---|
| W201 | the queries `''`; `view=condensed&loose=cap3&bogus=1&clip=99`; `expand=none`; `view=full&expand=none` | `parseSettings`; `settingsQuery` | the defaults of all 48 fields (25 until step 4, 33 until step 5, 34 until `inspect` step `panel`, 46 from step `rates`, 47 from R332, 48 from R333, 52 from R526, 58 from R1048 with `table` on, 59 from R1051); `view` and `loose` set and `clip` 34; `condensed`; `full`. `settingsQuery(DEFAULTS)` is `''`; a settings object with five changed fields survives the round trip | R201 |
| W202 | the snapshot; then `infra` on; then `actions` off; then one literal topic with 12 pairs and one with 13 | `buildCards` | `/joint_states` is linked with 2 pairs; `/lowstate` is linked from `proc:P3`; `/cmd` and `/ctrl/manager/activity` are loose; `/parameter_events` is absent, then a bus row on three cards with no line; `/move` is absent with `actions` off; 12 pairs give 12 lines, 13 give none | R202 |
| W203 | the snapshot | read the cards `node:/ctrl/manager` and `proc:P3` | `in` rows `/joint_states`, `/move`, `/cmd` with states linked, linked, loose; five `out` rows, all loose; counts `3 in · 5 out`; `proc:P3` is titled `sim` | R203 |
| W204 | the snapshot; then `relNames` off; `showType` off; `showQos` off; a literal topic with a 50-character name | read rows | `~/activity`, then `/ctrl/manager/activity`; type `JointState`, then `''`; tags `[BE]` on `/joint_states`, `[ACT]` on `/move`, `[TL]` on `~/activity`, then `[]`; the long label has 34 characters with `…` as its 17th | R204 |
| W205 | `loose` = `cap3`, `count`, `hide`; `quiet` = `card`, `merge`, `hide`; `shortIds` on | read `node:/ctrl/manager` and the quiet node | `out` rows `~/activity`, `~/stat1`, `~/stat2`, `+2 more loose out`; one row `5 loose out`; no loose row, counts still `3 in · 5 out`. A header-only card; a list `quiet:pg:P2` with one title; no element and no frame `pg:P2`. Title `viz_helper_…9012` | R204, R205 |
| W206 | `frameBy` = `process`, then `showProcess` off, then `namespace`, then `none` | read frames and cards | frames `pg:P1` (`ctrl · pid 100`, tail `2 ROS nodes`) and `pg:P2`, none for `P3`; `node:/ctrl/manager` has `sub` null and `node:/viz` has frame `pg:P2`; label `ctrl`; one frame `ns:/ctrl` with cards titled `broadcaster` and `manager`, and `node:/viz` with `sub` `viz · pid 200`; no frame | R206 |
| W207 | frames a and b with `full` and `toggled` = {b}; with `condensed` and {b}; then the snapshot with `view` = `condensed` | `foldedSet`; `buildCards` | {b}; {a}. Three boxes and no card; the box `pg:P1` has lines `ctrl/broadcaster`, `ctrl/manager` and foot `5 loose out · 1 loose in`, `1 topic inside` | R207 |
| W208 | the snapshot; then `pg:P1` folded; then `view` = `condensed` | read lines | two `topic` lines from the port `node:/ctrl/broadcaster\|out\|/joint_states`, one `action` line from `node:/viz` to `node:/ctrl/manager`, one line from `proc:P3`, none for `/cmd`. Then a pair line `line:pair:pg:P1>node:/viz` with `/joint_states`, one from `node:/viz` to `pg:P1` with `/move`, and the `/joint_states` row of `node:/viz` linked with `port` null. Then three pair lines between boxes | R208 |
| W209 | `colourBy` = `process`, `package`, `none`; a snapshot with 11 processes; a second snapshot with one new process | read colours | `P1` has index 0; both `/joint_states` lines have index 0; with `package` every card is null and the lines carry the index of `sensor_msgs`; all null; the eleventh key is null; the old keys keep their indices and the new one takes the next | R209 |
| W210 | the snapshot twice with one registry; then with one more node | `buildCards` | equal views; every frame precedes its cards; the new card ranks after the old ones. The sizing case pins a card whose title beats its rows with `showRate` off, and from `inspect` step `rates` checks the same card with the rate slot | R210 |
| W211 | the default view of the snapshot | `layoutCards` | a rectangle per frame, card and quiet list; each card inside its frame; no two cards of a frame overlap; each port line starts within 1 px of the writer's row centre and ends within 1 px of the reader's. The frame-header case needs a card narrower than its header, so from `inspect` step `rates` it runs with `showRate` off | R211 |
| W212 | the default view; select the `/joint_states` row of `node:/viz`; then select the card `node:/viz` | `litSet` | the three `/joint_states` rows, its two lines and their three cards, and not `/cmd`; then the card, its three lines, the rows at their far ends and those cards | R215 |
| W213 | the default view; then `infra` on; then `showQos` off; from `inspect` step `rates`, then `showRate` off | `legendEntries` | three colour entries, the triangle, the circle, `BE`, `TL`, `ACT`, `Hz` (from step `rates`), solid, dashed, `~/` and the process frame, and no square; then the square too; then no tag entry; then no `Hz` | R214, R326 |
| W214 | the default view | `matchTopics(view, 'JOINT')` | the three `/joint_states` rows and its two lines. Retired in `groundwork` step `prune` with `matchTopics` (ADR-079) | R216 |
| W215 | a graph of 1000 by 500 px and one of 3000 by 2000 px in a window of 1600 by 900 px | `startZoom` | scale 1.25, centred; scale 10/11, offset at the top left. Extras: a graph whose fit gives 10 px text or more is shown whole at the fit scale; a graph that does not start at (0, 0) keeps its top left corner 16 px from the window's (Q9). `layoutBounds` holds every rectangle and route point of a laid-out view | R218 |
| W216 | the default view; then `pg:P1` folded | `searchSet(view, 'JOINT')`; `searchSet(view, '')` | the three `/joint_states` rows, its two lines and their three cards; nothing. Folded: the pair line `line:pair:pg:P1>node:/viz`, the box `pg:P1`, the `/joint_states` row of `node:/viz` and that card | R216 |
| W217 | the default view; then `pg:P1` folded | `cardSelectionText` for `node:/viz`, the row `node:/viz\|in\|/joint_states`, the `/move` line, the box `pg:P1`, the pair line `line:pair:pg:P1>node:/viz`, an id the view does not hold | `viz` with no detail; `/joint_states` with `sensor_msgs/msg/JointState`; `/move` with `nav2_msgs/action/NavigateToPose`; `ctrl · pid 100` with no detail; `ctrl · pid 100 to viz` with `1 link`; null | R219 |
| W218 | the default view | `lightState` and `lightClass`: the row `node:/viz\|in\|/joint_states` selected with `highlight`, then with `fade`; the card `node:/viz` selected with `fade`; a hover on the `/move` line beside the row selection; with `fade`, nothing selected and an empty search set | the selected row has `roslurk-selected roslurk-lit`, the `/cmd` row nothing; with `fade` the `/cmd` row and `proc:P3` have `faded`; the rows of the selected card `node:/viz` do not fade and the far card `node:/ctrl/manager` is lit; the hover lights the `/move` rows too; nothing lit fades nothing. The canvas never asks `lightClass` about a frame, so frames never fade (Q9) | R215 |
| W219 | the queries `''`; `tableSort=writers&tableQos=false&minimapCorner=top-left&minimapSize=large`; `minimapCorner=middle&tableSort=size`; a settings object with the eight step 4 fields changed | `parseSettings`; `settingsQuery` | the defaults `tableState`, `tableType`, `tableWriters`, `tableReaders`, `tableQos` true, `tableSort` `name`, `minimapCorner` `bottom-right`, `minimapSize` `medium`; the four fields set; the defaults; the round trip holds, in field order | R201 |
| W220 | the default view; then `infra` on; `actions` off; `loose` = `hide` with `clip` 0, `relNames`, `showType` and `showQos` off; `pg:P1` folded | read `view.topics` | ids `/cmd`, `/ctrl/manager/activity`, `stat1` to `stat4`, `/joint_states`, `/lowstate`, `/move` in that order; `/joint_states` linked, `BE`, writers `ctrl/broadcaster`, readers `ctrl/manager`, `viz`, ends the three cards; `/cmd` loose with no writer; `/move` an action with `ACT`. Then `/parameter_events` as a bus; no `/move`; the same list; the same list with the ends of `/joint_states` `pg:P1` and `node:/viz` | R220 |
| W221 | the default view | `tableRows` with each `tableSort` | `name` as `topics`; `type` by type text; `state` the linked three first; `writers` `/cmd` last; `readers` `/joint_states` first and `activity` and the stats last; `view.topics` unchanged | R221 |
| W222 | the default view; then `loose` = `hide`; then `pg:P1` folded | `litSet` of `link:topic:/joint_states` and `link:topic:/cmd`; `lightState` with a row, a card and a search; `lightClass`; `cardSelectionText` of link ids | the topic's three rows, two lines, three cards and the link id; `/cmd` with no row still lights `node:/ctrl/manager`; folded: the box `pg:P1` and the pair line. A row selection lights `link:topic:/joint_states` and not `/cmd`, which fades with `fade`; the card `node:/viz` lights the link ids of `/joint_states`, `/lowstate` and `/move`; a search for `LOW` lights `link:topic:/lowstate`. `/move` with `nav2_msgs/action/NavigateToPose`; null for an unknown link and for `/parameter_events` with `infra` off | R222 |
| W223 | the default view of the card snapshot | `cardLayoutKey` with each of the eight step 4 fields changed, and `table` and `minimap` switched | the key of the defaults every time | R224 |
| W225 | the queries `''`, `layout=tiles` and `layout=grid`; the default view of the card snapshot | `parseSettings`; `settingsQuery`; `cardLayoutKey` with `flow`, `tiles` and no third argument | `flow`; `tiles`, written back as `layout=tiles`; `flow`. The `tiles` key differs from the `flow` key; the `flow` key equals the key with no third argument | R225 |
| W226 | the default view of the card snapshot; its condensed view; `quiet=merge`; the first 60 nodes of `snapshot_300.json` with `frameBy=namespace` (frames in frames); `snapshot_300.json` with the defaults | `layoutTiles` | W211's checks: a rectangle for every frame, card, box and quiet list at its size, each inside its frame, no two cards of a frame overlapping, each route within 1 px of its rows. No two tiles overlap; every frame tile is at least its header's width | R226 |
| W227 | the views of W226 | `layoutTiles` | every segment of every line between tiles is level or upright; no line passes through the inside of a card or box it does not end on | R227 |
| W228 | three literal cases: two tiles with a third between them; a reader left of its writer; two requests through one gap | `routeChannels` | the first path goes round the middle tile; the second leaves east and enters from the west; the two upright runs in the gap stand 4 px apart; every segment level or upright; no path is straight from end to end | R227 |
| W229 | the default view of the card snapshot, its condensed view, the first 60 nodes of `snapshot_300.json` with `frameBy=namespace`, and `snapshot_300.json` with the defaults; then the card snapshot with `lineName` = `fit` and `none` | `layoutTiles` | every name of a line between tiles has its name's size and lies on a level run of its route; no name covers another line, another name, a card, box or quiet list, or a frame header; on the card snapshot at least one line between tiles has a name. With `fit` and `none` no line between tiles has a label | R228 |
| W224 | the default view of the card snapshot | `buildCards` and `legendEntries` with each value of each field outside `VIEW_FIELDS` | the fields outside are `linked`, `lineShape`, `layout`, `focus`, `hover`, `search`, `legend`, the ten table and mini-map fields and, from `inspect` step `panel`, the ten panel fields of R329, `tableRate`, from R332, `selectColour`, from R333 `panelType`, from R1048 `theme`, and from R1051 `font`; the view and the legend equal the defaults' every time | R224 |
| B201 | the server on port 8799 | open the page | `[data-kind="card"][data-view-id="node:/demo/talker"]` is visible with a row `[data-row="/chatter"]`; no `data-kind="dot"`; `window.__roslurk.cards` is at least 5 | R212, R213 |
| B202 | the same server, opened with `?view=condensed` | open; then click the toggle of one box | boxes and no card; then that box is a frame with cards | R207, R212 |
| B203 | the server on port 8799 | open the settings panel, count its fields, and switch `showType` off | the panel shows 48 fields (25 until step 4, 33 until step 5, 34 until `inspect` step `panel`, 46 from step `rates`, 47 from R332, 48 from R333); the URL holds `showType=false`; `loadedAt` is unchanged; no row shows a type | R217 |
| B204 | the server on port 8799 | read the legend; switch `legend` off | it holds the triangle entry and one colour entry per process; then it is gone | R214 |
| B205 | the server on port 8799; then the same with `?focus=fade` | click the `/chatter` row of the talker | the `/chatter` row of the listener has `roslurk-lit` and no element has `faded`; then a card outside the set has `faded`. The status bar names `/chatter` | R215, R219 |
| B206 | the server on port 8799 | type `chat` in the search field | every `/chatter` row has `roslurk-lit` | R216 |
| B207 | both servers, light and dark scheme | take four screenshots into `docs/shots/readable-graph/` with `SHOTS=1 pixi run e2e` (Testing Strategy, Screenshots) | four PNG files exist; the builder looks at them | R212 |
| B208 | the server on port 8799, opened with `?table=false` from R1045 | open the settings panel and switch `table` on; switch `tableType` off; click the `writers` header | the table shows a row `link:topic:/chatter` with `demo/talker` in its writers cell and six headers (seven from `inspect` step `rates`: `tableRate` is on by default, R327); the URL holds `table=true` (from R1045: no `table` key); then no `type` column and `tableType=false`; then `tableSort=writers` and that header has `aria-sort="descending"` | R221 |
| B209 | the server on port 8799, opened with `?table=true`; then with `?table=true&focus=fade` | click the `/chatter` table row; click the `/camera/image_raw` row of the detector card; rest the pointer on the `/detections` table row | the `/chatter` rows of the talker and the listener have `roslurk-lit` and the table row `roslurk-selected`; the bar names `/chatter` with `std_msgs/msg/String`; then the `/camera/image_raw` table row has `roslurk-lit` and the `/chatter` table row has not; the hover lights the `/detections` rows of both cards. With `fade`, an unlit table row has `faded` | R222 |
| B210 | the server on port 8799; then `?minimapCorner=top-left&minimapSize=large`; then `?minimap=false` | read the mini-map; type `chat` in the search field; click the mini-map | one `data-mini-kind="card"` rectangle per card, at the bottom right of the canvas, 200 by 150 px; the talker's and the listener's rectangles have `roslurk-lit`; the click moves the viewport. Then 300 by 225 px at the top left; then no mini-map | R223 |
| B211 | the server on port 8798 (300 cards, static), opened with `?table=false` from R1045 | switch the table on; switch `tableType` off; click the `readers` header; move the mini-map to the top left and make it small; switch it off and on; click a table row; rest the pointer on another; then set `density` to `compact` | `layouts` and `seq` of the hook as before the first action; then `layouts` one higher, which shows the count moves | R224 |
| B212 | both servers, light and dark scheme | take four screenshots into `docs/shots/readable-graph/` with `SHOTS=1 pixi run e2e`: `small-table-light.png` and `300-table-dark.png` with `?table=true` (the second sorted by readers), `small-minimap-dark.png` and `300-minimap-light.png` with `?minimapSize=large`; each with the search `chat` on the small page and `topic_12` on the 300-card page | four PNG files exist; the builder looks at them | R221, R223 |
| B213 | the server on port 8799, opened with `?layout=tiles`; then port 8798 (static) with `?layout=tiles`, and the settings panel's `layout` set to `Follow the data flow` | read the page | `window.__roslurk.cards` is at least 5 and the page draws `lines` lines, at least one with a corner; then 300 cards, the URL holds no `layout`, `layouts` is one higher and `seq` unchanged | R225, R229 |
| B214 | both servers, light and dark scheme | take two screenshots into `docs/shots/readable-graph/` with `SHOTS=1 pixi run e2e`: `small-tiles-light.png` with `?layout=tiles` and `300-tiles-dark.png` with `?layout=tiles&frameBy=namespace` | two PNG files exist; the builder looks at them | R229 |
| C201 | the server on port 8799 | read `window.__roslurk.layoutMs` | record it; threshold 300 ms | R211 |
| C202 | the server on port 8798, full view | read `window.__roslurk.layoutMs` | record it against C3's 2000 ms | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| C203 | a one-pass view; add one node with three links | `layoutCards` twice | record the share of cards that moved more than 180 px; no threshold yet | R211 |
| C204 | W14's setup with cards on the flow-column path | `layoutCards` twice | record the share; R31's bound of 10% holds | R31 |
| C205 | the server on port 8798 (300 cards, full view) | rest the pointer on a linked row | record the ms from the pointer event to the row's `roslurk-lit` class, read in the page; no threshold yet; the layout does not run again (`layoutMs` and `seq` of the hook unchanged by the hover) | R215 |
| C206 | the server on port 8798 (300 cards, 1000 topics), the settings panel open | click the `table` checkbox | record the ms from the click to the commit of the table's rows, and to the first frame after it; proposed budget in [Q10](#q10-gaps-in-the-readable-graph-step-4-text) | R221 |
| C207 | the server on port 8798, opened with `?expand=all&table=true`; then with `?view=condensed&frameBy=namespace&table=true` | read `window.__roslurk.layoutMs` | record each against C3's 2000 ms and C4's 300 ms | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| C208 | the server on port 8798, opened with `?table=true` (the mini-map is on by default) | rest the pointer on a linked row of a card | record the ms to the `roslurk-lit` class of the row, of its table row and of its card's mini-map rectangle; `layouts` and `seq` unchanged | R222, R223 |
| C209 | `snapshot_300.json` with the defaults; with `frameBy=namespace` | `layoutTiles` in Node, each part timed | record the ms of the tiles, the packing, the routing and the whole; against C3's 2000 ms | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| C210 | C204's setup on `layout=tiles`; the same add with the defaults | `layoutTiles` twice | record the share of cards moved more than 180 px; no threshold while `tiles` is not the default (Q11) | R31 |
| C211 | the server on port 8798, opened with `?layout=tiles`; then `?layout=tiles&frameBy=namespace` | read `window.__roslurk.layoutMs` | record each against C3's 2000 ms | [CONSTRAINTS.md](../CONSTRAINTS.md) layout time |
| H201 | the owner's live system | the owner runs `serve --on <its address>` and reads the page with the default settings | the owner writes "look accepted" or a list of what is wrong | R201 to R224 |
| H202 | the owner's live system | the owner runs `serve --on <its address>` and opens the page with `?layout=tiles` | the owner writes "look accepted" or a list of what is wrong, and says whether `tiles` may become the default | R225 to R229 |
| F308 | one open connection; a `ManualObserver` with taps | send `watch ["/b", "/a"]`, then `inspect "/a"`, then `hello`, then a second `watch ["/c"]` | the server keeps `/a` selected and `["/c"]` as the window; `hello` changes nothing and the connection stays open | R310 |
| F309 | literal requests, topics, tap reports and held state | `admit` | the selected topic first and outside the caps; a large type `large`; a 500 Hz topic `over_budget` under a cap of 100 while two 10 Hz topics after it fit; the mark holds next round and goes when no socket asks; a 51st new topic `waiting`; a 201st tap `over_budget`; a name the snapshot lacks `no_writer`; a topic dropped from every request still wanted for 5 s, with `selected` false; with `subscribe` false every state `off` | R311 |
| F310 | the same app; a `ManualObserver` that records `set_taps` calls; then an app with `--no-subscribe`; then an observer with no `set_taps` | the requests of F308, two rounds with no change | one `set_taps` call per change of the wanted set, `inspect "/a"` included, and none for an equal one; with `--no-subscribe` and with the plain observer, no call and `subscribing` false in `rates` | R312 |
| F311 | two connections: one asks for `/a` and `/b`, one for `/c`; the `ManualObserver` reports rates; rounds of 0.25 s | wait 1.2 rounds; the at-once `rates` within half a round | each connection gets `rates` with its own entries only, sorted, in the form of [SPEC-snapshot.md](SPEC-snapshot.md); one `rates` comes at once after each request | R313 |
| F312 | the connections of F311; the first selects `/a`; the report's newest `/a` sample rises from `received` 3 to 7 within 50 ms, then stays | wait 5 sample rounds | the first connection gets one binary `sample` frame with `received` 7 and the sample's bytes; then none; the second gets none | R314 |
| F313 | a temp `share/` folder with `std_msgs/msg/Header.msg`, `builtin_interfaces/msg/Time.msg`, `sensor_msgs/msg/JointState.msg` (with a comment and a constant) and a second folder with another `Time.msg`; `AMENT_PREFIX_PATH` set to the second folder's parent | `find_definitions("sensor_msgs/msg/JointState", ...)`; then `"pkg/msg/Missing"` | `source` the first folder; `texts` holds the three types, `Time` from the first folder; then `source` null and `texts` empty | R315 |
| F314 | no options; then `--rate-msgs 100 --rate-bytes 0 --msgs a --msgs b --no-subscribe`; then `--rate-msgs -1` | parse the `serve` arguments | 5000, 4000000, no folder, subscribing; then the given values in order; then exit code 2 | R316 |
| S304 | bench domain 71: the talker and a Cyclone `ros2 topic pub -r 50 /joint_states`; `serve --on 71 --msgs <bench prefix>/share` as a child, as S7 starts it | a WebSocket client sends `watch ["/joint_states", "/chatter"]` and `inspect "/chatter"`; after 10 s it sends `inspect null` and `watch []` | a `definitions` of `std_msgs/msg/String` whose `source` is the bench `share/` folder; `sample` frames whose bytes contain `Hello World: ` and whose `type_hash` is `RIHS01_df668c...`; `rates` with `/joint_states` counting 50 ± 1 Hz; 10 s after the last messages `ros2 topic info /chatter -v` lists subscription count 1 | R310 to R315 |
| S305 | the bench environment | `pixi run -e bench type-hashes` into a temp file | the file equals `tests/fixtures/type_hashes.json` byte for byte, with 203 types | R323 |
| F317 | no `--msgs` folder and no `AMENT_PREFIX_PATH`; then F313's temp folders | `find_definitions("control_msgs/msg/JointTrajectoryControllerState", ...)` | the folders alone lack it; with the database: `source` `roslurk's built-in Jazzy set`; `texts` hold the type and its nine nested types (`std_msgs/msg/Header`, `builtin_interfaces/msg/Time`, `builtin_interfaces/msg/Duration`, `trajectory_msgs/msg/JointTrajectoryPoint`, `trajectory_msgs/msg/MultiDOFJointTrajectoryPoint`, and `Transform`, `Twist`, `Vector3`, `Quaternion` of `geometry_msgs`), each text equal to the database's | R315, R335 |
| F318 | a temp `share/` folder with its own `std_msgs/msg/Header.msg` and `control_msgs/msg/JointTrajectoryControllerState.msg` | `find_definitions` of that type; then of `sensor_msgs/msg/Imu` | the type and `Header` come from the folder, `source` the folder; `builtin_interfaces/msg/Time` and the other nested types from the database. `Imu`: `source` `roslurk's built-in Jazzy set`, with the folder's `Header` | R335 |
| F319 | the database's cache cleared; F318's folder | `find_definitions` of a type the folder holds with all its nested types; then of two database types | no read of the file after the first call; one read after the other two | R335 |
| F320 | the database file | load it as the package carries it (`importlib.resources`) | `schema` 2 and the four `distros`; over 400 types; each type's entries have distinct texts and name each distribution once; a hash is null for Humble and a `RIHS01_<64 hex>` for the others; every `nested_types` of an entry is held by each of the entry's distributions; `packages` holds 40, 42, 42 and 41 packages (changed with R1006, R1041 and R1079); every text is under 64 KiB; it holds the packages `control_msgs`, `controller_manager_msgs`, `moveit_msgs`, `pal_statistics_msgs`, `trajectory_msgs`, `tf2_msgs`, `visualization_msgs`, `diagnostic_msgs`, `nav2_msgs` | R336 |
| F321 | the database; `tests/fixtures/type_hashes.json` | compare the hash of each type the table holds | all 203 types are entries; each Jazzy hash equals the table's | R336 |
| F1003 | the database | `builtin_choice` and `find_definitions` of `sensor_msgs/msg/Range` with no hash, with Jazzy's hash, with a hash of 64 zeros; `builtin_choice` of `nav2_msgs/msg/Trajectory` and of an unknown type; `find_definitions` of `control_msgs/msg/PidState` with Jazzy's and with Kilted's hash | Humble's text, with no `float32 variance`, from `roslurk's built-in set (Humble)`; Jazzy's text from `(Jazzy, Kilted, Lyrical)`; the newest, `(Lyrical)`; `("kilted",)` and `()`; `(Jazzy)` with `p_error` and `(Kilted, Lyrical)` without | R1006 |
| F1004 | the database | `find_definitions` of `control_msgs/msg/JointTrajectoryControllerState` with no hash and with Jazzy's hash | every text of the first is Humble's, every text of the second Jazzy's, and the two root texts differ | R1006 |
| F1005 | `TapObserver`; topic `/range` of `sensor_msgs/msg/Range` | `inspect /range`; read `definitions`; then set the tap report so the tap announces Jazzy's hash; read `definitions` | first Humble's text from `roslurk's built-in set (Humble)`; then Jazzy's text from `roslurk's built-in set (Jazzy, Kilted, Lyrical)` | R1006 |
| F322 | temp folders: an isolated install (`install/a/share/a/msg/A.msg`, `install/b/share/b/msg/B.msg`, a file `install/setup.bash`); a merged install (`merged/share/c/msg/C.msg`); a plain `share/` folder; an empty folder | `share_folders`; `find_definitions("b/msg/B", [install])` | `[install/a/share, install/b/share]`; `[merged/share]`; the plain folder as given; the empty folder as given; then the `AMENT_PREFIX_PATH` folders; `B` found with `source` `install/b/share` | R337 |
| F324 | `TapObserver`; topic `/a` of `std_msgs/msg/String` | `inspect /a`; read `definitions`; then set the tap report's `definitions` to `{std_msgs/msg/String: ((std_msgs/msg/String, "string data\n"),)}`; read for 4 rounds, then 3 rounds more | first the built-in set's texts with `announced` false; then the writer's texts with `source` `the type the writer announces` and `announced` true; then no third `definitions` | R340 |
| S308 | the four `msgdb` environments | `tools/build_msgdb.py part DISTRO` in each with `pixi run -e ENVIRONMENT`, then `merge` into a temp file | the file equals `src/roslurk/ros_msgs.json.gz` byte for byte (changed with R1006: one environment and `jazzy_msgs.json.gz` before) | R336, R1006 |
| S1011 | the `msgdb-rolling` environment | `part rolling`; compare each type's hash with the hashes the database holds for the type | over 400 types, and none with a hash the database lacks but the two parts of `rosbag2_interfaces/srv/GetSubscribedTopics`, a service only Rolling has (changed with R1041) | R1006 |
| S309 | bench domain 71: the talker; `serve --on 71 --msgs <bench prefix>` with no `AMENT_PREFIX_PATH`; then `serve --on 71` with no `--msgs` and no `AMENT_PREFIX_PATH` | a WebSocket client sends `inspect "/chatter"` to each | first a `definitions` of `std_msgs/msg/String` whose `source` is `<bench prefix>/share`; then one whose `source` is `roslurk's built-in set (Jazzy, Kilted, Lyrical)` (the name changed with R1006), with the same text as the bench's `String.msg` | R335, R337 |
| C301 | bench domain 72: one plain `cyclonedds` process writing 50 topics at 100 Hz that announce the tap's own layout, a type with no field (R334 of SPEC-observer), so they match, each message a `sequence<uint8>` of bytes; `serve --on 72` as a child; a client watching the 50 topics | 10 s after 5 s of warm-up | record the CPU percent of one core of the `serve` process, from `/proc/<pid>/stat`; no threshold. The spike's counting alone took 2.0% at 5000 msg/s | [ADR-055](../docs/decisions/ADR-055-rate-budget.md) |
| C303 | S304's setup | the client sends `inspect "/chatter"` | record the ms to the first `sample` frame; no threshold. The talker publishes once per second, so it likely reads up to about 1000 | R314 |
| W301 | `cardSnapshot()`; then `panelProcess`, `panelQos`, `panelServices` off in turn | `nodeFacts` for `/ctrl/manager` and for `/viz` | `/ctrl/manager`: process `ctrl`, pid 100, `subscribes` `/joint_states` (`best effort`), `/cmd`; `publishes` `/ctrl/manager/activity` (`transient local`) and four more; serves action `/move`. Each setting off removes only its part | R318 |
| W302 | `cardSnapshot()`; `withLateNode(snapshot_small.json)` | `topicFacts` for `/joint_states` and `/chatter` | `/joint_states`: type `sensor_msgs/msg/JointState`, state `linked`, one writer `ctrl/broadcaster`, readers `ctrl/manager` and `viz`, each `best effort`; `/chatter`: two readers | R319 |
| W303 | a fake socket class; fake timers | `connect` with `more`; select a row, pan three times within 300 ms, close and reopen the socket | `inspect` sent at once; one `watch` 500 ms after the last pan; after the reopen both sent again; `send` while closed drops the text; W16 and W17 pass unchanged | R320 |
| W304 | the `rates` and `definitions` examples of [SPEC-snapshot.md](SPEC-snapshot.md); a `sample` frame built from `chatter-0.cdr`; a frame with a bad length | `isRates`, `isDefinitions`, `parseSampleFrame`; `inspectText`, `watchText` | true, true; the header and the bytes; null for the bad frame; the texts equal the examples. From R983: `isDefinitions` takes schema 2 with a list of `others`, and refuses schema 3 and an `others` entry with no string `source` | R320 |
| W305 | the default view of `cardSnapshot()` and its layout; a window over the left half; a window over nothing | `visibleTopics` | only topics with a row in the left half and a publisher, nearest the centre first; no `/cmd` (no publisher), no action; empty for the empty window | R321 |
| W306 | the nine spike samples; the bundle; hand-written texts for `std_msgs/msg/String` and for `JointState` with `Header` and `Time` | `decodeSample` | `{"data":"Hello World: 4"}`, 5 and 6 (the spike's RESULT.md says 6, 7 and 8; the saved files hold 4, 5 and 6); `frame_id` `map`, position `(1.5, -2, 0)`, orientation `w` 1; names `hip`, `knee`, `ankle`, positions 0.1, 0.2, 0.3, velocities 1, 2, 3. Texts and bundle agree | R322 |
| W307 | `tests/fixtures/type_hashes.json`; the bundle; the hand-written texts of W306 | `typeHash` of each bundled type the table holds, and of the texts | each equals the table; record how many bundled types the table holds | R323 |
| W308 | `std_msgs/msg/String` with its hash; candidates in four orders: texts matching, texts with another hash and the bundle matching, none matching, and no announced hash | `pickDefinition` | the texts, `checked`; the bundle, `checked`; none, with the hash; the first candidate, `unchecked` | R324 |
| W309 | the decoded `JointState` of W306; a literal with a 30-item array, a 921 652-byte `Uint8Array`, an `int64` of 2^53 + 1 and nested messages | `messageLines` with `arrayCap` 20, 100, 0; `msgView` `json` | 2 spaces per level; `+10 more` at 20; all at 0; `data: 921652 bytes` and 16 hex bytes; `9007199254740993`; the JSON parses and holds the same caps | R325 |
| W310 | entries: `counting` 9.94, 50.2, 1234, 12345 Hz; `silent`, `waiting`, `over_budget`, `large`, `unmatched`, `no_writer`, `off` | `rateText` | `9.9 Hz`, `50 Hz`, `1.2k Hz`, `12k Hz`, `0 Hz`, `…`, `budget`, `large`, `no match`, nothing, nothing; every text fits `RATE_SLOT`; each `title` as Design says | R326 |
| W311 | the queries `''`; `panel=false&panelWidth=wide&msgView=json&arrayCap=0`; `arrayCap=5&panelWidth=huge`; then `showRate=false&tableRate=false` (step `rates`) | `parseSettings`; `settingsQuery` | the defaults of Design; the given values; the defaults for the bad values; the query round-trips | R329 |
| W312 | the default view of `cardSnapshot()`; a `RateStore` fed two `rates` messages | `cardLayoutKey` before and after; with `showRate` off; W224's walk of the fields outside `VIEW_FIELDS` | the key stays equal through both messages and through each of the eleven fields (twelve with `panelType`, R333); it differs with `showRate` off; a row with `showRate` is `8 + 8 × 6.82` px wider | R326, R330 |
| W313 | `cardSnapshot()` in the default view, then folded by process, then by namespace | `panelFacts` for `proc:P3`, the box `pg:P1`, the box `ns:/ctrl`, the `/move` row of `/viz`, a `/move` line, a pair line, `link:topic:/joint_states`, a `/joint_states` row, and `node:/nobody` | `sim`'s block and its `/lowstate` entry; `ctrl`'s block and the titles `ctrl/broadcaster`, `ctrl/manager`; the namespace `/ctrl` and `broadcaster`, `manager`; the action `/move` with server `ctrl/manager` and client `viz`, from the row and from the line; the pair line's links as link ids; the topic panel of W302 from the link id and from the row; null | R317 |
| W314 | `cardSnapshot()` in the default view, folded by process, and folded by namespace; a `LightStore` on the default view | the select ids of `nodeFacts`, `topicFacts` and `panelFacts`; `hoverLights` after a hover on a `/joint_states` row, after a selection alone, and with `hover` off | `/move` of `/ctrl/manager` selects `link:action:/move`; the `/joint_states` writer selects `node:/ctrl/broadcaster` open, `pg:P1` by process, `ns:/ctrl` by namespace; the `/lowstate` writer `proc:P3`; the action's server `node:/ctrl/manager`; the hover lights `link:topic:/joint_states` and `node:/viz`, not `link:topic:/cmd`; the selection alone and the hover with `hover` off light nothing | R331 |
| W316 | the bundled `sensor_msgs/msg/Imu`; a `.msg` text set with a constant, a default value, a `byte`, a bounded string, a fixed, a bounded and an unbounded array, and an array of a nested type | `typeTree(definitions)` | Imu: the root `sensor_msgs/msg/Imu`; `header std_msgs/msg/Header` with `stamp builtin_interfaces/msg/Time` (`sec int32`, `nanosec uint32`) and `frame_id string`; `orientation geometry_msgs/msg/Quaternion` with `x` to `w` `float64`; `orientation_covariance float64[9]`; the constants of none. The text set: `byte`, `string<=10`, `float64[3]`, `float64[<=3]`, `int32[]`, `geometry_msgs/msg/Point[]` with `x`, `y`, `z`; the constant `FOO uint8 = 1` after the fields; the default ` = 2` | R333 |
| W317 | the `.msg` texts that `msg_texts` writes for F323's `State`, and `tests/fixtures/samples/announced_state-0.cdr`; `checkText` of a definition unchecked with and without `announced`, checked with `announced`, and of none | `definitionsFromTexts`, `decodeSample`; `checkText` | the value of F323, nested `Point[3]` and the bounded sequence included; `exact: the type the writer announces`, `unchecked: the writers announce no hash`, `RIHS01 checked`, `no definition for pkg/msg/X; add its share/ folder with serve --msgs DIR` | R341 |
| B301 | the server on port 8797 | click `node:/demo/talker`; click its `/chatter` entry; close; click the card again and then the background; then open `?panel=false` and click it; then `?panelProcess=false&panelQos=false` | the panel shows `/demo/talker`, `pid 1002` and the `/chatter` entry with `reliable` and `volatile`, and `window.__roslurk.layouts` is unchanged; a click on the entry shows the topic panel of `/chatter`; the close button and a click on the background each close the panel; with `panel=false` the card is selected and no panel shows; then neither `pid` nor `reliable` shows in the panel | R317, R318, R330 |
| B302 | the server on port 8797 | click the `/chatter` row of the talker; wait up to 5 s; press `pause` for 1 s | the panel's message block holds `Hello World: ` and `RIHS01 checked`; while paused the text holds and `received N` rises; `window.__roslurk.samples` is 1 or more | R319, R322, R325 |
| B303 | the server on port 8797; then `?msgView=json` | click a `/joint_states` row | the block holds `hip`, `knee`, `ankle` and `position`; with `json` it holds `"hip"` and `"position"` | R322, R325 |
| B304 | the server on port 8797 (`--rate-msgs 100`); note `window.__roslurk.layouts` | wait up to 10 s; read the rate slots and the status bar; wait 3 s more | the `/chatter` rows read `10 Hz`, `/joint_states` `50 Hz`, `/goal_pose` `10 Hz`, `/lowstate` `budget`, `/camera/image_raw` `large`, `/typed` `no match`; the status bar reads `subscribed to 4 topics`; `layouts` is unchanged | R326, R328, R330 |
| B305 | the server on port 8797, `?table=true`; then `?table=true&tableRate=false` | read the table | a `rate` column whose `/chatter` cell reads `10 Hz`; then no `rate` column | R327 |
| B306 | the server on port 8797 | click a `/lowstate` row; then a `/camera/image_raw` row; then a `/typed` row | `/lowstate`: `no definition for unitree_go/msg/LowState`, `1000 bytes` and hex, and the rate line `500 Hz`; the image: `30 Hz` in the rate line; `/typed`: `no match` in the rate line | R319, R324, R325 |
| B307 | the server on port 8797, light and dark scheme | take four screenshots into `docs/shots/inspect/` with `SHOTS=1 pixi run e2e`: `node-panel-light.png` (the talker), `topic-panel-dark.png` (`/joint_states`), `rates-light.png` (the rate slots and the notice), `no-definition-dark.png` (`/lowstate`) | four PNG files exist; the builder looks at them | R317, R325, R326 |
| W315 | the queries `''`; `selectColour=false`; `selectColour=no` | `parseSettings`; `settingsQuery` | `selectColour` true by default and the field after `hover`; false; the default for the bad value; the query round-trips | R332 |
| B309 | the server on port 8797; then `?selectColour=false` | click `node:/demo/talker` | its outline colour equals its own colour and it has a halo; the lit `node:/demo/listener` keeps `--accent`; `window.__roslurk.layouts` is unchanged by the toggle in the settings panel; with `selectColour=false` the talker's outline is `--accent` | R332, R330 |
| B308 | the server on port 8797; then `?panelLit=false`; then `?hover=false` | click `node:/robot/viz`; hover its `/joint_states` entry; hover the `/goal_pose` row of `robot/planner`; click the `/joint_states` entry, then its writer `robot/state_publisher` | the hover lights the `/joint_states` row of `robot/viz`, not its `/goal_pose` row; the canvas hover lights the panel's `/goal_pose` entry, not its `/joint_states` entry; the clicks show the topic panel, then the node panel of `/robot/state_publisher` with its card selected. With `panelLit=false` no entry lights; with `hover=false` the entry's hover lights no row | R331 |
| B310 | the server on port 8797; then `?panelType=false` | click the `/joint_states` row of `robot/state_publisher`; click the `header` fold; then the same with `panelType=false` | the `definition` block holds `sensor_msgs/msg/JointState`, `RIHS01 checked` after the first message, the lines `header.stamp.sec` `int32`, `name` `string[]` and `position` `float64[]`; after the click `header.stamp` is hidden; with `panelType=false` there is no `definition` block | R333 |
| C304 | the server on port 8797 | click the `/chatter` row | record the ms from the click to the first decoded message in the block, read in the page; no threshold | R322 |
| C305 | `pixi run web-build` before and after the step `messages` | read the sizes of `web/dist/assets/*.js`, gzipped | record the main chunk's growth and the size of the bundle's own chunk; no threshold. The spike measured 19 848 bytes for the decoder and 61 898 for the package with every distro | R322 |
| H301 | the owner's live system | the owner runs H301 of Design (Owner checks, `inspect`) | the owner writes "look accepted" or a list of what is wrong, and which panel ticks to keep | R317 to R325 |
| H302 | the owner's live system | the owner runs H302 of Design | each rate within 5% of `ros2 topic hz`; one more best-effort subscription while the page is open, none 10 s after; roslurk's CPU recorded | R311, R326, R328 |
| H303 | optional: the page on a second host over Wi-Fi | the owner runs H303 of Design | two rates recorded against `ros2 topic hz` on the robot | R311 |
| H304 | the owner's live Unitree B2, `serve` on its row | click `/lowstate` and `/sportmodestate` | each panel shows a live, decoded message that reads `exact: the type the writer announces`; `path_point` of `/sportmodestate` has 10 entries | R338, R341 |
| F410 | `make_app(ManualObserver())` with a fake source; then `make_app(None, start=Start(None, "dds:5", (Interface("eno1", True), Interface("lo", False)), True, 10))` | `GET /api/start` | `address` `"fake"`, `scan` false; then the start text of [SPEC-snapshot.md](SPEC-snapshot.md)'s form with `address` null and `shell` `dds:5` | R410 |
| F411 | `make_app(None, start=..., opener=...)`; the opener counts its calls and returns `ManualObserver`s | open `/ws?on=77:lo` and `/ws?on=dds:77:lo`; report a raw graph on the first observer; open `/ws?on=78`; `GET /api/snapshot?on=77:lo` and `?on=79` | one opener call for both 77 sockets, and both get the snapshot; the 78 socket gets none of it; a second opener call; 200 and 404 | R410, R411 |
| F412 | F411's app with `/ws?on=dds:77:lo` open | open `/ws?on=77:eno1` | one `refused` frame, reason `busy`, `held_by` `dds:77:lo`, text `domain 77 is open as dds:77:lo in another page`; close code 4409; still one opener call | R412 |
| F413 | F411's app with `linger=0.2`; then a start hub | close the only socket of `dds:77:lo`; wait 0.3 s; then reopen within 0.1 s of a close; then close every socket of the start hub and wait 0.3 s | the observer stopped once and the hub left: `/api/snapshot?on=77:lo` gives 404; with the quick reopen, no stop and one opener call; the start hub's observer never stopped before cleanup | R413 |
| F414 | two hubs, each a `ManualObserver` with taps; caps of 5000 msg/s; hub A's window holds a 4000 Hz topic that its report measures; hub B's window holds a 2000 Hz topic | let both run two rounds; read each socket's `rates` | A's topic `counting`; B's topic `over_budget`; `subscribed` 1 in both `rates`; `used.msgs` about 4000 in both | R414 |
| F415 | a scanner that counts its calls, waits 0.1 s and returns the fixture text; then a scanner that raises; then no scanner; and `cli.scan_command(10, 4242)` | two `GET /api/scan` at once; one more after they end; then the others | one call for the first two, the same 200 text, a second call for the third; 502 with the error's text; 503 with `scan is off for this serve`; the command list of Server for `networks` | R415. Changed 2026-11-30 (R1032): each scanner takes `report`, and the list of `scan_command` holds `--stream` after `--json` |
| F416 | `make_app(None, start=..., opener=...)`; then `make_app(ManualObserver())` | open `/ws?on=abc`; `/ws` with no `on`; then on the second app `/ws?on=dds:5` | `bad_address` with code 4400 and the `parse_address` message; `no_address` with code 4404; `one_address` with code 4403 and `this serve shows fake only` | R416 |
| F417 | `make_app(..., env=lambda address: "export ROS_DOMAIN_ID=77\n")` | `GET /api/env?on=77:lo`; `GET /api/env?on=abc` | 200 and that text; 400 and the `parse_address` message | R410 |
| F420 | `make_app(ManualObserver(), start=Start("dds:77", "dds:0", (), False, 10), opener=..., linger=0.2)`; the opener counts its calls and returns `ManualObserver`s | open `/ws?on=dds:77:lo` while no socket is on the start hub; `GET /api/snapshot`; close it and open `/ws` with no `on` at once; close that and wait 0.3 s; open `/ws?on=dds:77:lo` and keep it open, then open `/ws` | a snapshot, not `refused`; the start observer stopped once; 404; a snapshot, the `dds:77:lo` observer stopped at once, a second opener call; the reopened start observer not stopped; the last socket gets `busy` with `held_by` `dds:77:lo` | R432 |
| F421 | F411's app with `busy_wait=0.5` and `/ws?on=dds:77:lo` open | open `/ws?on=77:eno1`; close the first socket 0.1 s later; then with a socket on `dds:77:eno1` kept open, open `/ws?on=77:lo` | a snapshot on the second socket within 0.5 s, not `refused`; the `dds:77:lo` observer stopped; then `busy` no sooner than 0.5 s after the open | R433 |
| S403 | bench domain 71; `serve --port 8795` with no `--on`, as a child, as S7 starts it | a WebSocket client opens `/ws?on=71`; a second opens `/ws?on=71:lo`; `GET /api/scan`; `GET /api/env?on=71:lo` | a snapshot with `/talker` and `/listener` within 20 s; the second gets `refused`, `busy`, `held_by` `dds:71`, code 4409; the scan has a tranche on domain 71 and no participant with `serve`'s PID; the env text equals the output of `roslurk env 71:lo` | R411, R412, R415 |
| S404 | bench domain 71; `serve --port 8795 --on 71:lo`, as a child | a WebSocket client opens `/ws?on=71` while no client is on `dds:71:lo` | a snapshot with `/talker` and `/listener` within 20 s, not `refused`: Cyclone takes the new config for domain 71 in the same process | R432 |
| C401 | S403's setup | time `GET /api/scan` with the default 10 s | record the wall time; no threshold | R415 |
| C402 | S403's setup | time from opening `/ws?on=71` to the first snapshot with both bench nodes | record the ms; no threshold | R411 |
| W401 | `scan_networks.json`; shells `dds:5` and `dds:0:lo` | `systemRows(scan, shell)` | with `dds:5`: 4 rows, the shell row first with `this shell` and `-` cells, then `dds:0:eno1`, `dds:0:lo`, `dds:71:eno1`; `dds:71:eno1` has `Processes` 2, `Hosts` 2, `Vendors` `Cyclone DDS 1, Fast DDS 1` and the labels `talker[1005] on fake-host` and `listener[1006] on fake-robot`. With `dds:0:lo`: 3 rows, the tag on `dds:0:lo` | R418 |
| W402 | domains 5 and 77; picks none, `["eno1", "lo"]`; the `start` example's interfaces | `formAddress`; `startPicks` | `dds:5`; `dds:77:eno1,lo`; `startPicks` checks `eno1` and `lo`, not `docker0` | R420 |
| W403 | `scan_networks.json`; the same with `skipped` `["wg0"]` and no `probed` | `scanSentence`, `unreadLines`, `serverLines` | `Listened 10 s on 233 domains and 3 interfaces; probed local domains 0, 74 on lo`; then `...and 3 interfaces; skipped wg0`; the `unread:` and two `discovery server:` lines of F407, word for word | R419 |
| W404 | the `start` and `refused` examples; a scan message; `{"type":"start","schema":2}`; a fake socket class and fake timers | `isStart`, `isScan`, `isRefused`; `connect` with `more.onRefused`, sent a `busy` frame and then a `bad_address` frame | true, true, true, false; `onRefused` gets both; after `busy` the socket opens again 2 s later; after `bad_address` it never opens again | R417, R422 |
| W405 | the query `?layout=tiles&table=true&systems=1`; the query `?on=dds:77:lo&layout=tiles` | `withAddress(query, "dds:0:lo")`; `withAddress(second, null)`; `withPanel` open and closed; parse the second with `parseSettings`, change one setting, write it back | `?layout=tiles&table=true&systems=1&on=dds%3A0%3Alo` (key order of the builder's choice, every key kept); `?layout=tiles`; `systems=1` added, then dropped, other keys kept; the rewritten query keeps `on=dds:77:lo`. Changed 2026-11-22 (ADR-064): `withAddress` keeps `systems` | R423 |
| W407 | `systemRows` of `scan_networks.json` with shell `dds:5`, and with shell `dds:0:lo`; the page's address and the field's text | `pickerOptions(rows, "dds:71:eno1", "")`; `pickerOptions(rows, "fake", "")`; `pickerOptions(rows, "dds:71:eno1", "dds:0")`; `pickerOptions(rows, "dds:71:eno1", "  ")`; with shell `dds:0:lo` | the four rows' options, `dds:5 · this shell`, `dds:0:eno1 · 1 process`, `dds:0:lo · 3 processes`, `dds:71:eno1 · 2 processes`; the same four, then `fake`; `dds:0:eno1` and `dds:0:lo` only; all four; `dds:0:lo · this shell, 3 processes` | R429 |
| W408 | a fake socket class and fake timers | `connect`; the socket opens and gets a `busy` frame, then closes; 2 s pass and the second socket opens; it gets a snapshot | the states `live`, then `waiting` at the `busy` frame; no new state at the close or at the second open; `live` with the snapshot; `onSnapshot` called once. W404 then reads `live`, `waiting`, `refused` | R434 |
| W406 | the bounds of Panels | `dragWidth("left", 440, 100)`, `dragWidth("right", 260, 100)`, drags past each bound; `keyWidth` with `ArrowLeft`, `ArrowRight` and another key | 540; 160 is below the right bound, so 200; each bound holds; the left edge moves 16 px left and right; the right edge too, so the right column grows on `ArrowLeft`; another key gives null | R428 |
| B401 | the server on port 8796 | open `/?systems=1`; wait for the scan | the left panel shows beside the fake graph; the shell row `dds:5` with `this shell` first; the rows `dds:0:eno1`, `dds:0:lo`, `dds:71:eno1`; the scan sentence of W403; the `unread:` line, two `discovery server:` lines and the not-checked line; the `dds:71:eno1` details open to two labels | R417 to R419 |
| B402 | the server on port 8796, `/?systems=1&layout=tiles` | click `dds:71:eno1` | the URL holds `on=dds:71:eno1`, `layout=tiles` and `systems=1`; the left panel still shows; the cards of `scenario_small.json` draw; the header shows `dds:71:eno1`. Changed 2026-11-22 (ADR-064): `systems` stays | R418, R421, R423, R427 |
| B403 | the server on port 8796, `/?systems=1` | in the form, uncheck every box; then check `lo`; press `Copy`; press `Open` | the env block reads `export ROS_DOMAIN_ID=5`; then it also holds `CYCLONEDDS_URI` and `NetworkInterface name="lo"`; the button reads `Copied`; the URL holds `on=dds:5:lo` | R420 |
| B404 | the server on port 8796 | page 1 opens `/?on=dds:0:eno1`; page 2 opens `/?on=dds:0:lo`; page 3 opens `/?on=abc`, then presses `Systems list` | page 2 shows `domain 0 is open as dds:0:eno1 in another page; waiting for it to close`; page 3 shows `bad address 'abc'` and opens no second socket in 5 s; the button shows the left panel | R412, R416, R422 |
| B413 | the server on port 8796 | open `/?on=dds:0:eno1&systems=1`; when the cards draw, click the `dds:0:lo` row | the URL holds `on=dds:0:lo`; the cards draw within 1.5 s of the click; the `refused` notice never shows | R432, R433 |
| B405 | the server on port 8799, which has no scan file | open `/`; click `Systems`; click it again | the graph draws as before, with `fake` in the header and no left panel; the panel shows `scan is off for this serve` and the shell row only, the graph still drawn, the URL holds `systems=1`; the second click hides the panel and drops `systems` | R417, R421 |
| B406 | the server on port 8796, light and dark scheme | take three screenshots into `docs/shots/networks/` with `SHOTS=1 pixi run e2e`: `systems-light.png`, `systems-dark.png` (`/?systems=1&on=dds:71:eno1`: the panel after the scan, one details open, the graph beside it), `refused-light.png` (page 2 of B404) | three PNG files; the builder looks at each before the step's box is checked | R418, R422, R427 |
| B407 | the server on port 8799, `/?systems=1`, the settings panel open | drag `resize-left` 100 px right; drag `resize-right` 80 px left; press ArrowRight on `resize-right`; double-click both handles | the left panel 540 px wide; the side column 340 px; then 324 px; then 440 px and 260 px; the canvas fills the rest each time | R428 |
| B409 | the server on port 8796, its `/api/start` answer changed in the browser to `address` null, as a `serve` with no `--on` answers | open `/`; click `dds:71:eno1` in the list | the left panel and the graph of `dds:5` show first (before R431: `no-address`); after the click the URL holds `on=dds:71:eno1` and `systems=1`, the left panel still shows, the cards draw and the picker holds `dds:71:eno1` | R430 |
| B412 | B409's server and changed `/api/start`; `?layout=tiles` | open `/?layout=tiles`; read the URL and the history length; go Back | the URL holds `on=dds:5`, `systems=1` and `layout=tiles`; the picker holds `dds:5`; the cards of `scenario_small.json` draw beside the list; no `no-address`; the scan sentence shows; the history length is the one at load, so Back leaves the page | R431 |
| W1044 | `systemRows` of `scan_networks.json` with shell `dds:5` | `nextAddress` with nothing tried; with each answer tried in turn; with no scan | `dds:0:lo` (3 processes), `dds:71:eno1` (2), `dds:0:eno1` (1), then null; null | R1044 |
| B1044 | B409's server and changed `/api/start`; the sockets of `dds:5` and `dds:0:lo` answered in the browser with an empty snapshot | open `/` and touch nothing; then again with a key press on the empty view | the view of `dds:5` says `Looking for a system that is running`; then `dds:0:lo`, then `dds:71:eno1` with the cards drawn, `systems=1` and the history length at load; with the key press the URL still holds `on=dds:5` after 4 s and the view names `roslurk scan` | R1044 |
| B410 | the server on port 8796, `/?on=dds:71:eno1`, the panel hidden | click the header's address; pick `dds:0:eno1`; open the picker, type `abc` and Enter; open it, type `dds:0` and click the option `dds:0:eno1` | the list's options read `dds:5 · this shell`, `dds:0:eno1 · 1 process`, `dds:0:lo · 3 processes`, `dds:71:eno1 · 2 processes`, the last `aria-selected`; the pick draws the cards of `dds:0:eno1`, the URL holds no `systems` and the panel stays hidden; `abc` shows `bad address 'abc'` and the button reads `abc`; typing `dds:0` leaves two options, `dds:0:eno1` and `dds:0:lo`; the pick draws the cards again | R429 |
| B411 | the server on port 8796, `/?on=dds:71:eno1`; the browser holds each `/api/scan` answer until the test lets it go | wait 1 s; click the header's address; pick `dds:5` while the scan runs; let the scan go; pick `dds:0:eno1` | no `/api/scan` before the click, one after it; `scanning` shows; the options are `dds:5 · this shell` and `dds:71:eno1`; the pick draws the cards of `dds:5` while `scanning` still shows; after the scan, four options and no `scanning`; the second pick draws its cards; one `/api/scan` in all | R429 |
| B408 | the server on port 8796, `/?systems=1` | mark `window`; click `dds:71:eno1`; then `dds:0:eno1`; then go Back | each click draws cards, the header names its address, the mark stays (no reload), the panel shows its rows, and the page sent one `GET /api/scan` in all; Back shows `dds:71:eno1` | R427 |
| H401 | the owner's live system | the owner runs H401 of Design (Owner checks, `networks`) | the owner writes "look accepted" or a list of what is wrong | R417 to R421 |
| H402 | optional: b2 and a Cyclone talker on domain 77 | the owner runs H402 of Design | two rows on domain 77 | R401 of [SPEC-scan.md](SPEC-scan.md) |
| H403 | optional: a Discovery Server and a client on domain 74 | the owner runs H403 of Design | the unread line and two server lines, in the CLI and the page | R403, R404 of [SPEC-scan.md](SPEC-scan.md) |
| F518 | `make_app` with a `FakeObserver` of `scenario_doctor.json`; then with a `ManualObserver` | open `/ws` and read two text frames; on the `ManualObserver` app report a changed raw graph; open a second socket | first the snapshot, then a `doctor` message equal to `doctor_json(diagnose(snapshot, CHECKS, show_hidden=True), snapshot)`, holding `types /scan`, `near-name /joint_state` and the two dead ends; after the change one more snapshot and one more doctor message; the second socket gets the snapshot, then the doctor message | R518 |
| S502 | S501's bench on domain 71 ([SPEC-doctor.md](SPEC-doctor.md)) | `serve --on 71 --port P` as a child process, `P` a free port; open `/ws` and read for 10 s | a doctor message whose findings hold `reliability /doctor_rel`, `durability /doctor_dur` and `types /doctor_types`, and none on `/doctor_ok`. No bench process is left | R518 |
| W501 | the doctor example of SPEC-doctor; the same with `schema` 2; a `rates` message; a fake socket | `isDoctor`; `connect` with `more.onDoctor` | true; false; false; a doctor frame reaches `onDoctor` only, and a snapshot frame `onSnapshot` only | R519 |
| W502 | a message with one finding per check, an info finding on `/rosout` and an error on `/tf_static`; the queries `?check=dead-end`, `?skip=unclaimed,nosuch`, `?ignore=/joint_states`, `?ignore=joint` | `doctorFilters`, then `shownFindings` with `infra` false and true and each `doctorMin` | `dead-end` only with `check`; `nosuch` dropped (from `groundwork`, R604: `nosuch` stays in `check` and in `checksOn`'s list, after `silent`); the near-name finding dropped by its related name; `joint` drops every finding that names a joint topic; the `/rosout` finding hidden unless `infra`; the `/tf_static` error kept; `warning` keeps errors and warnings; the order of R520 | R520 |
| W503 | `cardSnapshot()` with `/a` (one volatile writer), `/b` (transient_local writers only), `/c`; rate entries `silent`, `silent`, `counting` | `silentFindings` | one finding, `silent /a`, with its writer's id and the detail `no message for 5 s from ...` | R521 |
| W504 | a duplicate finding in messages at 0, 10 and 24.9 s, then at 25 s; then a message without it, then with it again | `holdDuplicates` | hidden until 25 s; shown at 25 s; after the gap hidden again for 25 s | R522 |
| W505 | `cardSnapshot()`; findings: `reliability` on a topic with a writer card and a reader card, `unclaimed` on a writer, `duplicate` on a node, `near-name` on two topics, an info and an error on one row | `markedIds` | the writer's `out` row, the reader's `in` row, the row on the process card, the node's title, every row of both near-name topics; the row named twice carries `error` | R523 |
| W506 | the query `?layout=tiles&ignore=/a` | `withIgnore(query, "/b")`; `withIgnore(query, "/a")` | decoded, `?layout=tiles&ignore=/a,/b` (the URL holds `ignore=%2Fa%2C%2Fb`); the query unchanged | R524 |
| W507 | none | `parseSettings` of the four fields with valid and invalid values; `settingsQuery` with `check`, `skip` and `ignore` in the query | defaults `true`, `true`, `true`, `info`; invalid values ignored; the three parameters survive the round trip; W201 names 52 fields | R526 |
| W508 | `snapshot_300.json` and `cardSnapshot()`; a doctor message that names 50 topics | `buildCards` and the card layout with every doctor setting off, then on with the message | equal card widths, row heights and positions | R527 |
| B501 | the server on port 8794 | open `/`; wait 7 s | the `/scan` rows of `/robot/lidar`, `/robot/slam` and `/robot/old_slam` carry `data-doctor="error"`; the `/joint_state` and `/joint_states` rows `info`; the list holds `types /scan`, `near-name /joint_state`, `silent /odom`, in this order; the status bar reads `doctor: 1 error, 2 info`; two screenshots in `docs/shots/doctor/` with `SHOTS=1 pixi run e2e`, looked at | R519, R523 to R525 |
| B502 | B501's page | click the `near-name` entry; then its `ignore` button | the inspect panel shows topic `/joint_state`; then the URL holds `ignore=/joint_state`, the entry leaves the list, and the `/joint_state` and `/joint_states` rows lose their marks | R524 |
| B503 | the server on port 8794 | open `/?check=dead-end`; `/?skip=types`; `/?doctorMarks=false&doctorList=false&doctorBar=false`; `/?doctorMin=error` | two more entries, both `dead-end`; no `types` entry and no `error` mark; no `data-doctor`, no `doctor` panel and no doctor text in the status bar; the `types` entry only | R520, R525, R526 |
| B504 | the server on port 8794, before any other page opened it | open `/`; read the list at 2 s, then until 9 s | no `silent` entry at 2 s; `silent /odom` by 9 s and not before 5 s. Measured: 5.8 to 6.9 s | R521 |
| H502 | the bench pair on domain 71 and the owner's live systems | the owner runs H502 of Design (Owner checks, `doctor`) | the owner's keep or drop per field, and the default of `doctorMin` | R523 to R526 |
| F603 | `doctor.CHECKS`, `query.INFRA_TOPICS`, `budget.QUIET_SECONDS`, `messages.WATCH_MAX` and `address.MAX_DOMAIN` of `src/roslurk`; `web/src/wire.ts` | read each copy's `export const` line in `wire.ts` with a regex, and the Python constant its `copies` comment names | each copy equals its Python value: the checks in order, the topics as a set, the domain count as `MAX_DOMAIN` + 1. With one copy changed by hand, F603 fails | R603 |
| W601 | `CHOICES`, the settings table; `GROUPS`, the settings panel's groups in `settings.ts` | list the fields of every group | each field of `CHOICES` once and no other name. With one field left out of `GROUPS`, W601 fails while `tsc` passes | R217 |
| W602 | a message whose `checks` hold a new check `stale-qos` between `durability` and `types`, with two `stale-qos` findings, a `types`, a `reliability`, an `unclaimed` and an `other` finding; `cardSnapshot()` | `shownFindings` with no query, `skip=stale-qos` and `check=other`; the store's view; two info `stale-qos` findings with `infra` off and on | the two `stale-qos` findings listed and sorted by the message's order; `skip` drops them; `other` only with `check=other`; counts 3 errors, 1 warning, 1 info; the finding on `/parameter_events` hidden unless `infra`, the one on node `/viz` shown | R604 |
| W603 | `cardSnapshot()`; the same with a node `/cmd` beside the topic `/cmd` | `subjectKind` of known and new checks; `findingTarget` | `duplicate` a node, the other known checks a topic, also with no snapshot; a new check a topic, a node or none by the snapshot, a topic before a node of one name; the node's card, the topic's link id, or null | R604 |
| W604 | `cardSnapshot()` and its default view | `markedIds` of new-check findings on `/lowstate`, on `/viz`, and on `/nowhere` with a writer; a `reliability` finding with no endpoint | every `/lowstate` row; the `/viz` card title; only the writer's row; nothing | R604 |
| W605 | a query with `on`, `t`, `plot` twice, `systems`, `check=nosuch`, `layout=tiles` and `density=bogus`; `?expand=none&x=1`; `?expand=all` | `writePage` with a settings patch | the settings keys rewritten (`table=true`; `layout` and `density` gone) and every other key kept in its order; `view=full` written before `expand=none`, and the query reads back as the defaults; `view=condensed` before `expand=all` | R605 |
| W606 | `build()` of `cardSnapshot()`; a fake layout function that takes 100 ms of fake time; fake timers | `LayoutScheduler.submit` of three views with three keys, at once | one run, for the first; then one run for the third, and the second never laid out; only the third drawn, on the second run's layout; `layouts` 2, `lastMs` 100 | R34 |
| W607 | W606's fake; four keys by `density` and `layout`, then the condensed view's | lay out the four; submit a new view with the first key; the fifth key; then the four kept keys and the second | the new view drawn at once on the first layout, with no run and `layouts` unchanged; after the fifth, the second key, the least recently drawn, runs again and the other four do not | R34 |
| W608 | W606's fake, failing for the condensed view | lay out the default view; submit the condensed view twice; then the default view and the condensed view again | one `onFailed` call with the key and the error; `failure()` names it while the condensed view is the newest and is null after the default view; the failed key never runs again; the last drawing stays and `layouts` counts successes only | R34 |
| W609 | a `DefinitionStore` whose bundle loads are counted; `std_msgs/msg/String` with its hash from `type_hashes.json`; then a `definitions` message with its text, a source and `announced` | `pick` twice, `choice`; `add`; `pick` with the hash, with none and with an unknown hash | one promise for both calls; `choice` null until it settles, then that `Choice` (`checked`, from the bundle); one load, one wake; after `add`, `choice` null, then `checked` from the server's source and `announced`; `unchecked`; no definition; four loads for four keys | R324 |
| W610 | W609's store; three `/chatter` samples of `chatter-0.cdr`, one with an unknown hash | `prepare` before and after the pick settles; `decoded`; `prepare` after new texts | null until the pick settles; the decoded message (`Hello World: 4`) already there when the store wakes, the same object on every read; at once once the pick is known; null for the unknown hash; a new result with the server's definition | R322 |
| W611 | a `SampleStore`; listeners of `/a` and `/b`; samples of both | `addSample` before any `keep`; `keep("/a")`, `keep("/b")`, `keep(null)` between samples | nothing kept before `keep`; only `/a`'s listeners wake for `/a`; a sample of a topic not kept is ignored; `keep` of another topic drops the old one and wakes its listeners; `count` counts every sample | R325 |
| W612 | a `SampleStore` with a decoder that records what it prepares | a plain listener, then a decoding listener of `/a` | no `prepare` for a plain listener; each sample prepared before the decoding listener wakes; none after it unsubscribes | R325 |
| W613 | a `GraphSession` on `SendingSocket`; a `busy` refusal; `cardSnapshot()`; a doctor message | make it, `start`, open, send the refusal, the snapshot and the message, `stop`, wait 10 s | no socket before `start`; `connecting`, then `live`; `waiting` with the refusal; the snapshot clears the refusal and reads `live`; `view()` the same object until a change; `doctorMessage()` the message; no socket after `stop` | R33 |
| W614 | W613's session with a hook recorder; `cardSnapshot()` as the doctor store's input; a `rates` message with `/joint_states` `silent`; samples of `/chatter` and `/other`; a `definitions` message | send each frame; `ask("/chatter")`, then `ask(null)` | the rate store holds the entry and the doctor store shows `silent /joint_states` with no call by the page; the hook's `subscribed`, `doctor` and `samples` (2); only `/chatter` kept, and gone after `ask(null)`; the definition store holds the texts | R521 |
| W615 | the default view of `cardSnapshot()`, its layout and a window over all of it; fake timers | `ask` before the open; `setWatch` and `setWindow`; `setWatch(false)`, then true; `ask` again; close and reopen | `inspect` and an empty `watch` on open; `watch` of `visibleTopics` 500 ms after the window, from the newest snapshot; an empty list while no rate shows; `inspect` at once; both again on the new socket | R320 |
| F807 | `make_app` with a `ManualObserver` and a clock the test sets; the two frames of `scenario_small.json` | `report` frame 1, frame 2, frame 1; read the hub's history. The same with `history=0` | three entries with `seq` 1 to 3 and the clock's times; the second holds the changes of F712 ([SPEC-snapshot.md](SPEC-snapshot.md)). With 0: no entry | R807 |
| F808 | F807's app with frame 1 reported | open `/ws`, read three text frames; `report` frame 2, read three more. Then the same with `history=0` | snapshot, doctor, `history` with one entry; snapshot, doctor, `changes` with `seq` 2 and 2 `added`. With 0: no `history` and no `changes` frame | R808 |
| F809 | F807's app after frames 1 and 2, then the frame of `scenario_doctor.json` as seq 3 | `GET /api/snapshot?seq=1`; `?seq=2`; `?seq=9`; with no `seq`; `GET /api/doctor?seq=1`; `?seq=3`; with no `seq` | the wire text of frame 1 with 5 nodes; of frame 2 with 6; 404; the newest; a doctor message whose `source` is the fake source; seq 1 holds only the `dead-end` of `/rosout` and seq 3 the `types` clash of `/scan`, so the two differ; with no `seq`, seq 3's | R809 |
| F810 | a hub over a `ManualObserver`; a snapshot with two participants on this host and one on `other-host`; `host.pid_alive` replaced by a table the test sets | run the stale look three times: all alive; one local PID gone; the remote PID "gone" too | no message; one `stale` message with that participant and one note with its node ids; the remote participant is never stale. A participant whose PID was never alive is never stale | R810 |
| F811 | `cli.cmd_serve` with a fake `server.run`; a temporary folder | `serve --on 71 --record new.ndjson`; the same on a file that exists; `serve --record f` with no `--on`; `serve --source fake:PATH --record f` | the recording path reaches the server; 2 with `exists; name a new file` and the file unchanged; 2 with one line each | R811 |
| F812 | a recording of the two frames written by `recording_json` and `frame_json`; an opener that fails the test if called | `make_app` for `--from` that file; open `/ws`; `GET /api/snapshot?seq=1` | the socket gets the last frame, a doctor frame and a `history` of two entries with the file's times; the first frame's text | R812 |
| S801 | the bench on domain 71; `serve --on 71 --port P` as a child process | open `/ws`; read until a snapshot holds `/talker`; stop the talker with SIGINT; read until a `changes` message holds a `removed` `node:/talker`; `GET /api/snapshot?on=71&seq=N` for the `seq` before it | the message comes within 5 s, with a `time` within 5 s of now; the old snapshot holds `/talker`; no bench process is left | R808, R809 |
| S802 | the bench on domain 71; `serve --on 71` as a child process on the same host | `kill -9` the Fast DDS talker; read frames | a `stale` message that names the talker's participant within 3 s; a `changes` message with the `removed` node 15 to 25 s after the kill | R810 |
| W813 | a `history` message of three entries with `limit` 3; two `changes` messages; after a reopen, a `changes` of seq 9 before a `history` of [8]; after another, a `changes` of seq 8 before a `history` of [7, 8] | feed them to the session's history store | three entries, then the newest three; a second `history` message replaces them; [8, 9]; [7, 8], with the early 8 not appended twice | R813 |
| W814 | the entries of W813, one of which holds only a change on `/rosout`; one stale note | `marks` in `timeline.ts` | no mark for the first entry and none for the `/rosout` entry; one per other entry and one for the note, in time order | R814 |
| W815 | the marks of W814 | `entryBefore(mark)`; `step` back and forward from the newest entry | the entry before the mark; the entry before; the live view. The mark-click half is retired with R1049: `entryBefore` became `markEntry`, tested by W1049; the steps stay | R815 |
| W816 | a session in a past view | read what it asks the server and what the rows show | one `watch` with no topic and one `inspect` with no topic; no rate text; the status text starts `not live:` | R816 |
| W817 | W816's session; a new `changes` message | press Esc in the store; feed the message while in the past view | the live view, and the page names its topics again; the mark count rises and the viewed entry stays | R817 |
| W818 | a query with `at=1795960923` and `layout=tiles`; entries at 1795960921 and 1795960925 | `readPage`; `entryAt`; then a settings change | the entry at 1795960921; `at` stays in the URL after the change; with no entry at or before `at`, the live view and no `at` | R818 |
| W819 | a past snapshot without `/demo/late_node`; the selection `/demo/late_node`, then `/demo/talker` | the panel's text | `not in the graph at` and the time; the talker's facts | R819 |
| W820 | `cardSnapshot()`; a `stale` message that names every participant of one node, and one of the two participants of another | `staleCards` of `timeline.ts` over `buildCards`' view, with `staleMarks` on, then off | the first node's card is stale and `STALE_TEXT` is the words; the second is not; off, neither. `buildCards` reads `VIEW_FIELDS` only (W224), so the flag sits beside the view, not in it | R820 |
| F823 | `tests/fixtures/changes_fold.json`: the change lists of F713's cases with the keys each folds | `changes.folded` of each list | the fixture's keys, list by list | R814 |
| W823 | the same fixture | `folded` of `timeline.ts` | the fixture's keys, list by list | R814 |
| W821 | `CHOICES` and `GROUPS`; `snapshot_300.json` | read the group `Timeline`; lay out with every timeline setting on, then off | five fields with the defaults of Design; the same card sizes and the same layout key | R821 |
| W822 | a session in a past view; a fetch that answers 404; then a socket close | read the view and the status text | the live view and `the history no longer holds` once, each time | R822 |
| B801 | a sixth fake server on a new `scenario_timeline.json`: six nodes, then one node gone after 3 s, no loop | open `/`, wait 5 s, click the mark | one mark; after the click the gone node's card is on the canvas and the status bar starts `not live:`. The click half is retired with R1049: the click shows the graph after the node left, tested by B1049 | R814, R815 |
| B802 | B801's page in the past view | read a row that showed a rate; press Esc | no rate text and no message block; then the live graph without the gone node | R816, R817 |
| B803 | B801's page in the past view | read the URL; reload; then load with `at=1` | `at=` with a number; the same past view after the reload; the live view and no `at` | R818, R822 |
| B804 | a seventh fake server on a new `scenario_stale.json`, whose observer reports a stale participant | open `/` | the node's card carries `data-stale` and the words | R820 |
| C802 | `serve --source fake:tests/fixtures/scenario_300.json` with the history on | time one flush inside the server, mean of 10 | under 50 ms; record the number (29.2 ms without the history, each part measured apart in spike 7) | R807 |
| H801 | the bench on domain 71 and the owner's live system | the owner runs H801 of Design (Owner checks, `timeline`) | the owner's keep or drop per field of the group `Timeline`, and whether the scrub reads right | R814, R815, R821 |
| H802 | the bench on domain 71, on `serve`'s host | the owner runs H802 of Design | the owner's verdict on the stale look | R810, R820 |

Measurements:

| ID | What | Threshold | Measured | Date |
|---|---|---|---|---|
| C3 | layout ms, 300 nodes expanded, in Chrome | 2000 ms | dot page: 496 ms (300 boxes, 31 groups, 296 dots, 2045 edges); 516 ms with the start state built; 492 ms with flow columns. Card page, `?expand=all`: 28, 23 and 24 ms in three runs (300 cards, 0 frames, 1338 lines) | 2026-11-19; 2026-11-21 |
| C4 | layout ms, 300 nodes collapsed start, in Chrome | 300 ms | dot page: 77 ms (6 boxes, 0 groups, 0 dots, 30 edges); 73 ms with the theme built; 31 ms with flow columns. Card page, `?view=condensed&frameBy=namespace`: 93, 84 and 91 ms in three runs (6 boxes, 28 pair lines, one ELK pass) | 2026-11-21 |
| C201 | layout ms, the small card page, default settings, in Chrome | 300 ms | 66, 54 and 56 ms in three runs (5 or 6 cards, 0 frames, 3 or 4 lines, one ELK pass) | 2026-11-21 |
| C202 | layout ms, 300 cards, full view, default settings, in Chrome | 2000 ms (ADR-046's condition) | before ADR-047, in Node: 30 264 and 30 432 ms. With ADR-047, in Chrome: 20, 25 and 24 ms in three runs (300 cards, 0 frames, 1338 lines, flow columns); 8 ms in Node | 2026-11-21 |
| C203 | share of cards moved more than 180 px by W14's add on a one-pass view (the first 30 nodes of `snapshot_300.json`) | none yet | 30 of 30, 100.0% (119 then 122 lines). Cards moved up to 5219 px vertically on a 5431 x 5465 px canvas: one pass reorders the cards. On `cardSnapshot()` with one node added to `/ctrl`, 1 of 5 cards moved (553 px). The owner accepted this on 2026-11-21 until the tile layout (`readable-graph` step 5) | 2026-11-21 |
| C204 | share of cards moved more than 180 px by W14's add, 300 cards, `frameBy=namespace`, flow-column path | under 10% (R31) | 8 of 300, 2.7% (1338 then 1341 lines) | 2026-11-21 |
| C205 | ms from a hover on a linked row of the 300-card page to its `roslurk-lit` class, in Chrome | none yet | 3.6, 3.5 and 3.3 ms in three runs (`/topic_326`, 2 rows lit; `seq` and `layoutMs` unchanged). A scratch run over five rows: `highlight` 2.3 to 3.2 ms to the commit and 12 to 16 ms to the next frame; `fade` 20 to 30 ms to the commit and 75 to 92 ms to the next frame, as about 4000 cards, rows and lines change class | 2026-11-21 |
| C206 | ms from the click on `table` to the commit of the table's rows and to the next frame, 300 cards and 1000 topics, in Chrome | proposed 100 ms to the next frame ([Q10](#q10-gaps-in-the-readable-graph-step-4-text)); not in [CONSTRAINTS.md](../CONSTRAINTS.md) | 39.7, 40.6, 41.9, 44.6, 44.7 and 45.3 ms to the next frame in six runs (11.9 to 14.9 ms to the commit). Before the page kept the view (`VIEW_FIELDS`): 208 to 284 ms; with an HTML `<table>` as well: 256 to 313 ms | 2026-11-22 |
| C207 | layout ms of C3's and C4's setups with the table open, in Chrome | C3's 2000 ms; C4's 300 ms | C3's setup: 16, 16, 17, 17, 18 and 20 ms (300 cards, 1338 lines); C4's: 81, 82, 83, 86, 90 and 99 ms (6 boxes, 28 lines), in six runs. C3 and C4 alone in the final gate run: 21 ms and 83 ms | 2026-11-22 |
| C208 | ms from a hover on a linked row of the 300-card page to its `roslurk-lit` class, to its table row's and to its mini-map rectangle's, table and mini-map on, in Chrome | none yet | 4.3, 4.6, 5.1, 5.8 and 5.8 ms in five runs, the same for all three (`/topic_326`; `seq` and `layouts` unchanged). C205, the same hover with neither: 2.9 to 3.9 ms | 2026-11-22 |
| C209 | layout ms of `layoutTiles` on `snapshot_300.json`, in Node, by part | C3's 2000 ms | With names that cover nothing and 64 px gaps (ADR-050): defaults 109 ms (tiles 2, packing 24, routing and names 83); `frameBy=namespace` 2005 ms (tiles 1961, packing 6, routing 38; 31 frames). Before, with 40 px gaps and no name check: 46 and 50 ms; 1886 and 1880 ms | 2026-11-22 |
| C210 | share of cards moved more than 180 px by W14's add, `layout=tiles` | none while `tiles` is not the default (Q11) | 64 px gaps: C204's setup 83 of 300, 27.7%; defaults 271 of 300, 90.3%. With 40 px gaps: 27.7% and 3 of 300, 1.0%. The share jumps with the gap (ADR-050): the packing reflows its rows when one tile changes size | 2026-11-22 |
| C211 | layout ms of the 300-card page with `?layout=tiles`, in Chrome | C3's 2000 ms | 64 px gaps and the name check: 157 ms (300 cards, 0 frames, 1338 lines); with `frameBy=namespace` 1877 ms (31 frames), under the bound by 123 ms. With 40 px gaps: 82 ms and 1757 ms | 2026-11-22 |
| W14 | share of existing node boxes moved more than 180 px on a one-node add to `/perception/unit0` | under 10% | 2.7%, 8 of 300, on the card view with `frameBy=namespace` (`groundwork` step `prune`, ADR-079). On the dot view: 3.0%, 9 of 300 (flow columns, built, passes). Before: 12.0%, 36 of 300 (deepest-container rule); 52.0%, 156 of 300 (proxy rule) | 2026-11-26; 2026-11-21; 2026-11-19 |
| W14 diagnostic | the same add repeated in each of the 25 namespaces (script kept outside the repo); not a gate | none | flow columns: median 2.0%, min 0.0%, max 3.7%, 25 of 25 under 10% (rerun by the builder). Deepest container: median 3.3%, min 0.0%, max 100.0%, 20 of 25. Proxy edges: median 32.0%, min 1.0%, max 100.0%, 10 of 25 | 2026-11-21; 2026-11-19 |
| serve start | time until `serve` answers | none | about 0.45 s; the first run after `pixi install` missed a 1 s curl | 2026-11-19 |
| C301 | CPU of `serve --on 72` with one page watching 50 topics at 100 Hz (writers of the tap's no-field type), 10 s after 5 s of warm-up | none | 8.0% of one core, 49 of 50 topics counting (4905 msg/s, 352 kB/s); 7.0% and 7.5% in two full slow runs. The 50th topic does not fit the 5000 msg/s cap once its rate is measured | 2026-11-22 |
| C303 | ms from `inspect "/chatter"` to the first `sample` frame, S304's bench | none | 733 ms; 632 and 621 ms in two full slow runs. The talker publishes once per second | 2026-11-22 |
| C304 | ms from a click on the `/chatter` row to its first decoded message, port 8797, in Chrome | none | 125, 87, 115 and 109 ms in four runs | 2026-11-22 |
| C305 | gzipped JS of `web/dist` before and after step `messages` (gzip -9) | none | main chunk 151 396 to 175 018 bytes (+23 622; raw 481 785 to 567 678); the bundle's own chunk 6 560 bytes (raw 57 741), Jazzy types only, loaded at the first decode | 2026-11-22 |
| C802 | ms for one hub flush with the history on, 300-node scenario, inside `serve` | under 50 | 32.9 to 36.1 (four runs), the flush of `_Hub` with `History` in the test process: `assemble`, `to_wire` twice, the doctor message, the pack and the diff. 29.2 without the history, each part apart (spike 7) | 2026-11-30 |
| S801 | s from a SIGINT to the bench talker to the `changes` message with its `removed` node, `serve --on 71` | 5 | 0.4 (one run) | 2026-11-30 |
| S802 | s from a `kill -9` of the Fast DDS talker to the `stale` message; to the `removed` node | 3; 15 to 25 | 0.2; 19.0 (one run). Before the zombie rule, no `stale` message came: the killed child kept `/proc/PID` | 2026-11-30 |
| C401 | wall seconds of `GET /api/scan` with the default 10 s, S403's bench (`serve` with no `--on`, a page on `/ws?on=71`) | none | 10.2 s, twice (S403 alone, then the full slow run); one row `dds:71:eno1`, with no participant of `serve` | 2026-11-22 |
| C402 | ms from `/ws?on=71` open to the first snapshot with `/talker` and `/listener`, S403's bench | none | 3104 ms; 3115 and 3298 ms in two later runs. The hub's observer starts with the socket; S7, whose observer starts with `serve`, read both nodes 3.3 s after its socket opened | 2026-11-22 |
| `rates` gate numbers | W14, C204, C3, C4 with `showRate` on (the default) | 10%, 10%, 2000 ms, 300 ms | W14 3.0% and C204 2.7% (unchanged); C3 24 ms, C4 91 and 126 ms; C201 58 and 65 ms, C202 21 and 24 ms, C207 33 to 43 ms and 97 ms | 2026-11-22 |
| C211 under load | C211 in the `rates` runs, while another program on this machine used 6.5 cores (load average 15 on 32) | C3's 2000 ms | `?layout=tiles` 165 and 191 ms; with `frameBy=namespace` 1932 and 2355 ms, over the bound. A probe of the namespace case, three runs each: 2204, 2243, 2106 ms with `showRate` on and 2212, 2127, 2214 ms with it off. The tile code did not change in `inspect`, so the rise is the load, not the rate slot. To rerun on an idle machine | 2026-11-22 |

Test counts:

| Run | Result | Date |
|---|---|---|
| `pixi run test` at the `skeleton` step 3 gate | 34 passed (F1 to F21 plus extras) | 2026-11-19 |
| `pixi run pytest tests/test_server.py -q` | 8 passed (F15 to F21 plus `test_seq_holds_for_equal_content`) | 2026-11-21 |
| `pixi run web-test` at the `skeleton` step 4 gate | 21 passed (W1 to W12 plus extras); `tsc --noEmit` printed nothing | 2026-11-19 |
| `pixi run web-test` at the `skeleton` step 5 gate | 25 passed, 1 expected fail (W14, 12.0%) | 2026-11-19 |
| `pixi run web-test` now, uncommitted work included | 26 passed, 1 expected fail (W14, 36 of 300, 12.0%); the extra pass is W21 | 2026-11-21 |
| `cd web && pixi run npx tsc --noEmit`, uncommitted work included | no output, exit 0 | 2026-11-21 |
| `pixi run e2e` at Task 0 (header committed) | B1, B2, C3, B9 passed; C3 585 ms | 2026-11-21 |
| `clickable-graph` step 2 gate | `pixi run test` 101 passed; `pixi run web-test` 33 passed (W14 3.0%); `pixi run web-build` exit 0; `pixi run e2e` 14 passed (C3 503 ms, C4 34 ms); `env -u CYCLONEDDS_URI pixi run -e bench test-slow` 16 passed in 139 s, `pgrep` 0 | 2026-11-21 |
| `readable-graph` step 1 gate | `pixi run web-test` 59 passed: W201 to W210 and W212 to W214 (26 tests) beside the 33 older; `cd web && pixi run npx tsc --noEmit` printed nothing. W210 records `buildCards` on `snapshot_300.json` with the defaults: 12.1 ms and 17.9 ms in two runs, 300 cards, 1338 lines | 2026-11-21 |
| `readable-graph` step 2 gate | `pixi run web-test` 56 passed (W5 to W9 and W20 retired; W211, C203, C204 and a W13 extra added); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run web-build` exit 0; `pixi run e2e` 21 passed, 1 skipped (B5); `pixi run test` 101 passed, 16 deselected | 2026-11-21 |
| `readable-graph` step 4 gate | `pixi run web-test` 70 passed (W219 to W224 added: seven tests, two of them W222; W201 lists 33 fields); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run web-build` exit 0, with React Flow's `"use client"` warning; `pixi run e2e` 40 passed, none skipped (B208 to B211, four B212, C206, two C207, C208 added; B203 counts 33 fields): C201 61 ms, C202 24 ms, C3 21 ms, C4 83 ms, C205 2.9 ms, C206 39.7 ms, C207 17 and 82 ms, C208 4.3 ms; `pixi run test` 101 passed, 16 deselected | 2026-11-22 |
| `readable-graph` step 5 gate | `pixi run web-test` 80 passed (W225 twice, W226, W227, W228 three times, W229, C209 and C210 added; W201 lists 34 fields); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run web-build` exit 0 (run by `e2e`); `pixi run e2e` 44 passed, none skipped (B213, C211 and two B214 added; B203 counts 34 fields): C201 48 ms, C202 22 ms, C3 20 ms, C4 82 ms, C211 82 and 1757 ms; W14 3.0% and C204 2.7% unchanged; `pixi run test` 101 passed, 16 deselected. Again after ADR-050 (W229 rewritten): `web-test` 80 passed, `e2e` 44 passed (C201 62 ms, C202 19 ms, C3 21 ms, C4 81 ms, C211 157 and 1877 ms), `test` 101 passed; W14 and C204 unchanged | 2026-11-22 |
| `networks` gate | `pixi run test` 140 passed (F401 to F419, two tests with no id; F141 removed); `pixi run web-test` 109 passed (W401 to W405 added); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run web-build` exit 0; `pixi run e2e` 60 passed (B401 to B406 added): C201 56 ms, C202 23 ms, C3 22 ms, C4 86 ms; W14 3.0% and C204 2.7% unchanged; `env -u CYCLONEDDS_URI pixi run -e bench test-slow` 26 passed in 282 s (S401, S402, S403 added), no bench process and no Discovery Server left. C210 (tiles, no threshold) read 35.7% for C204's setup, where step 5 recorded 27.7%; `networks` changed no layout code | 2026-11-22 |
| Task 86 gate (left panel, ADR-064) | `pixi run web-test` 110 passed (W406 added, W405 changed); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run e2e` 62 passed (B407, B408 added; B401 to B406 changed): C201 54 ms, C202 25 ms, C3 25 ms, C4 93 ms; W14 3.0% and C204 2.7% unchanged; `pixi run test` 140 passed | 2026-11-22 |
| Task 87 gate (header picker, R429, R430) | `pixi run web-test` 111 passed (W407 added); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run e2e` 65 passed (B409 to B411 added; B7, B9 and B401 to B408 unchanged): C201 52 ms, C202 23 ms, C3 23 ms, C4 89 ms; W14 3.0% and C204 2.7% unchanged; `pixi run test` 141 passed | 2026-11-23 |
| Task 89 gate (type tree, R333) | `pixi run web-test` 113 passed (W316 added; W201, W311, W224, W312 name `panelType`); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run e2e` 66 passed (B310 added, B203 counts 48 fields): C201 50 ms, C202 22 ms, C3 23 ms, C4 78 ms; W14 3.0% and C204 2.7% unchanged | 2026-11-23 |
| `readable-graph` step 3 gate | `pixi run web-test` 63 passed (W215 to W218 and a W211 extra added); `cd web && pixi run npx tsc --noEmit` printed nothing; `pixi run web-build` exit 0, with React Flow's `"use client"` warning that HEAD prints too; `pixi run e2e` 28 passed, none skipped (B5 runs again; B203 to B206, a second B205, C205 added): C201 58 ms, C202 20 ms, C3 24 ms, C4 86 ms; `pixi run test` 101 passed, 16 deselected | 2026-11-21 |
| R39 manual check, fake servers on port 8767 | small page: 3 edges, 3 labels; talker selected: 1 label. 300-node page: 30 edges, 30 labels at the collapsed start; `perception` open: 78 edges, 0 labels; `perception/unit0` selected: 15 labels, the 15 focus edges | 2026-11-21 |
| `pixi run e2e` at the `skeleton` step 5 gate | B1, B2, C3 passed | 2026-11-19 |
| `inspect` step `taps` gate | `pixi run test` 105 passed (F301 to F303, F307 added); full slow suite 20 passed in 216 s (S301 to S303, C302 added), `pgrep` 0, no `ros2 topic pub` and no writer left | 2026-11-22 |
| `inspect` step `wire` gate | `pixi run test` 120 passed (F304 to F306, F308 to F314 added; F15 to F21 unchanged); S304 passed, C301 8.0%, C303 733 ms; `pixi run e2e` 46 passed with `--rate-msgs 100` on port 8797. The full slow suite after it: 21 passed, 1 failed: S6, an older test that fails the same way on `HEAD` (SPEC-snapshot, Open Questions) | 2026-11-22 |
| `inspect` step `messages` gate | `pixi run web-test` 100 passed (W303, W304, W306 to W310 added); `tsc --noEmit` printed nothing; `pixi run e2e` 50 passed (B302, B303, B306, C304 added); S305 passed (203 types); the three `@foxglove` packages pinned exact | 2026-11-22 |
| `inspect` checkpoint, the builder's part | `pixi run test` 120 passed; `pixi run web-test` 103 passed; `tsc --noEmit` printed nothing; `pixi run web-build` exit 0; `pixi run e2e` 53 passed; full slow suite 23 passed in 254 s (S304 50.0 Hz, C303 621 ms, C301 7.5%), `pgrep` 0, no `ros2 topic pub` or writer left | 2026-11-22 |
| `inspect` step `rates` gate | `pixi run web-test` 103 passed (W305, W311's second half and W312 added; W201 46 fields); `tsc --noEmit` printed nothing; `pixi run e2e` 53 passed (B304, B305, B307 added; B203 counts 46 fields; B208 counts 7 columns); the four screenshots of `docs/shots/inspect/` looked at | 2026-11-22 |

## Out of Scope (Deferred)

The build order of the slices is in [../tasks/plan.md](../tasks/plan.md).

- A base snapshot plus changes in the history, a history in the page only, and a history that outlives its hub:
  rejected ([ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md)).
- Live rates or messages over a past graph, and a past graph beside the live one: rejected
  ([ADR-090](../docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md)).
- Past messages and past rates: `serve` keeps no sample and no rate history. The plot is its own later work.
- A stale mark for a node on another host, and one for a frozen process: not possible from discovery and `/proc`
  ([ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md)).
- A `doctor` finding that is new or resolved as a mark on the timeline: parked.
- A recording made by default, and one that holds messages: rejected and parked
  ([ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md)).

- Scan list as the entry screen: specified for `networks` as the systems list (R417 to R420).
- Interface picker with checkboxes, `lo` included, with a `localhost` ping when `lo` is picked: specified for
  `networks` as the address form (R420); `interface_config` adds the ping.
- The Cyclone config of the picks as one copyable `export CYCLONEDDS_URI='...'` line with a copy button: specified
  for `networks` as the env block of the address form (R420).
- How a pick reaches the backend: specified for `networks`: the URL names the address (R410, R411,
  [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md)).
- Zenoh rows and Zenoh graphs in the page: built in `zenoh` (R1121 to R1124, R1130). Still out: a Zenoh choice in
  the address form, and the router's name in `sourceLabel` (the header names it through the page's address).
- Another default port than 8765, which `foxglove_bridge` also uses: 8767 from `networks` (R425,
  [ADR-063](../docs/decisions/ADR-063-default-port-8767.md), proposed).
- Two systems on one domain open at the same time in one `serve`: one Cyclone config per domain per process forbids
  it; a child process per address would lift it. Not in `networks` ([ADR-059](../docs/decisions/ADR-059-address-in-the-url.md)).
- A scan on a timer while the list is open. Not in `networks` (Q13).
- Inspect panel, live messages and rates: specified for `inspect` (R310 to R330).
- Parameter values. They need a service call, which [ADR-001](../docs/decisions/ADR-001-observe-only.md) forbids; the
  node panel lists a node's services only. Not planned.
- Rates on lines, a message history, plots of a field over time, recording a topic. Not in `inspect`; owner questions
  in Q12 for the first.
- Messages of services and actions. Not in `inspect`: a tap reads `rt/` topics only.
- A drawing for hub topics with many subscribers: the bus rows of R202 answer it. Focus beyond the fade: R215.
- Mismatch diagnostics in the page: QoS, two types on one topic, dead ends. `timeline` (the CLI gets `roslurk doctor`
  in the `doctor` slice).
- Change timeline with a scrubber; a killed node shows in it; stale nodes are marked. `timeline`.
- Duplicate nodes told apart in the drawing (V1 merges them, [ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md)).
  `timeline`.
- PID and executable for local nodes, and their files. `release`; node-to-PID for rmw_zenoh: `zenoh` (R1117 of
  [SPEC-observer.md](SPEC-observer.md)).
- One-command install, packaging outside this repository, a README demo. `release`.
- Services drawn as edges. Parked.
- Process stats (CPU, memory) for local nodes. Parked.
- A per-host agent for process info on remote machines. Parked.
- Bag or trace replay. Parked.
- TF tree view. Parked.
- Saved layouts, dragging boxes. Parked. Search moved into `readable-graph` (R216); a URL with settings is a saved look (R217).
- Delta messages in place of full snapshots, if large graphs change often ([ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md)).
  Parked.
- Grouping by process when a robot keeps every node in the root namespace: now `frameBy` in `readable-graph` (R206).
- A tile layout with a router that fills the window. `readable-graph` step 5; not specified yet.
- Styles B and C for linked topics (`linked` = `pills`, `pairs`). Each draws and lays out the graph a second way, and
  step 5 replaces the layout, so both come after step 5; not specified yet.
- A table height the owner sets, a table that filters to the search, and a canvas that pans to a topic clicked in the
  table. Open questions of [Q10](#q10-gaps-in-the-readable-graph-step-4-text).

## Open Questions

### Q1. Layout stability (W14)

**Answered 2026-11-21, first attempt: flow columns ([ADR-042](../docs/decisions/ADR-042-flow-columns.md)).** W14 moved 9 of 300 boxes, 3.0%; the 25-namespace
diagnostic gave median 2.0%, max 3.7%, 25 of 25 under 10%. On the small page `camera` stands left of `perception`,
and the driver to detector edge crosses no group. C3 492 ms, C4 31 ms in Chrome. The second attempt was not needed.

**Question.** Which layout rule lets R31 pass with its 10% bound? The owner ruled on 2026-11-21: build
`clickable-graph` step 1 first, then spend a bounded effort, two attempts at most, on option 2 below. Option 1, a
weaker target, is not taken.

**Facts.** W14 adds `/perception/unit0/node_new` to the fully expanded 300-node view and counts node boxes that moved
more than 180 px. Both edge rules miss the 10% bound:

| Edge input to ELK | Moved | Result |
|---|---|---|
| Proxy edges between the children of the shared container ([ADR-017](../docs/decisions/ADR-017-proxy-edges.md)) | 156 of 300, 52.0% | fail |
| Fallback: each edge in the deepest container that holds both ends, no proxies (spike 2 input) | 36 of 300, 12.0% | fail |

The bound was not changed. `layout.ts` holds the fallback rule. The proxy-edge plan named this fallback: "if W14 fails
with proxy edges, give each edge to the deepest group that contains both ends, with no proxy edges; rerun W14 and
record both numbers". Both numbers are recorded above.

The 25-namespace diagnostic (Measurements) shows the shape of the miss. Every miss over 10% moves whole top-level
groups as rigid blocks, 48 or 60 nodes at a time. When one group grows, the root-level layout shifts or reorders its
neighbours. Within a group, movement stays small. `/perception/unit0`, the first namespace, is one of the five misses;
`/perception/unit1`, for example, gives 8.0%. Picking a passing namespace would game the test, so W14 keeps
`/perception/unit0`. Spike 2's 3.3% was measured on a synthetic graph with the new node at the end of the list.

Seen on the `skeleton` step 5 page: with the fallback rule the top-level groups stack in one column with no regard to
data flow. So the `/camera/driver` to `/perception/detector` edge crosses the `demo` group. Any fix for W14 should also
order the top level by data flow.

**Options** (from the owner's ruling):

1. Change the stability target: for example, measure moves relative to each node's top-level group, or bound the
   median over all namespaces. This changes R31 and the layout threshold in [../CONSTRAINTS.md](../CONSTRAINTS.md).
2. Keep R31 and make the root level stable, for example a fixed root arrangement that grows away from its neighbours.
   This is new design work, and it is unmeasured.
3. Finish the rest of `skeleton` step 5 now (connection, canvas, B1, B2, C3), with W14 as a recorded failure, and
   settle the rule before `clickable-graph` step 1. **Chosen** for `skeleton` step 5; that step is done on these
   terms.

**Blocks:** nothing since 2026-11-21. **Done on answering:** W14 is a normal `test()`, [ADR-042](../docs/decisions/ADR-042-flow-columns.md) supersedes ADR-017,
and the CONSTRAINTS.md exception for W14 is closed.

### Q2. The header bar against R41

**Answered 2026-11-21 by the owner:** keep the header bar as the base of R41. R41, B7 and Design (Status bar) now
follow it. The header was built outside the plan, in `App.tsx`, `view.ts`, `view.test.ts`, `styles.css` and
`live.spec.ts`, and was committed as `clickable-graph` Task 0.

| Item | R41 before the ruling | R41 now |
|---|---|---|
| Source | `DDS domain 71` or `fake source` | `dds:71` or `fake`: `sourceLabel`, the CLI's address form without interfaces |
| Counts | `N nodes, M topics` of the snapshot | `N nodes · M topics · K processes`: visible nodes and topics by `visibleCounts`, processes as the snapshot's participants; singular for 1 |
| Title and empty states | none | page title `roslurk - <source>`; three empty states (Design, Status bar) |
| ASCII | not decided | [ADR-029](../docs/decisions/ADR-029-ascii-output.md) binds the terminal only, so the page keeps `·` |
| Colours | theme tokens | theme tokens; the header's state colours became the tokens `--state-live`, `--state-connecting` and `--state-lost` |
| Test names | B7 | the header tests are W21 (`view.test.ts`) and B9 (`live.spec.ts`); they collided with W15 and B3 |

Builder rulings inside the answer, with the cost if wrong:

- The state text is `connecting`, `live`, or `disconnected, retrying every 2 s`. It keeps R41's state word and the
  header's retry hint. Cost: look only.
- The counts follow the infrastructure toggle: `visibleCounts(snapshot, showInfrastructure)`, so they match what the
  canvas draws. Cost: the counts change when the toggle changes.

### Q3. Gaps in the `clickable-graph` step 1 text

**Answered 2026-11-21 by the owner:** apply every proposed default. Each rule below is applied and binds Design
(Interaction and look) and the view types.

| Gap | Rule |
|---|---|
| R36 says "the snapshot has 30 nodes or fewer": which count? | `snapshot.nodes.length`, infrastructure nodes included |
| A click on an expanded group's body, outside its children and toggle | Counts as a background click: it clears the selection |
| The selected element is not in a newer view | The page clears the selection |
| A toggled group leaves and comes back | It keeps its place in `toggled`; the set is never pruned |
| The expanded group header shows "the node count", but `ViewNode` has no count | Add a `count` (visible nodes at any depth, as R25 counts) to group view nodes; `layoutKey` ignores it |

### Q4. The layout of a small card view

**Answered 2026-11-21 by the owner:** option 1. ADR-045 is accepted.

**Question.** May a view of at most 150 lines be laid out in one ELK pass with `INCLUDE_CHILDREN`? Boundaries forbid
`INCLUDE_CHILDREN`, and a change to the layout rule is the owner's.

**Facts** (measured 2026-11-21, in [ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md)). One pass took
81 ms on the live system (24 cards, 18 lines), 258 ms at 146 lines, 881 ms at 359 lines, 2873 ms at 533 lines and
23 s at 1154 lines. The rule in force lays out each container alone, so it routes no line that leaves a frame and
reserves no room for a name on such a line.

**Options.**

1. Accept ADR-045: one pass at 150 lines or fewer, the rule of ADR-042 above. The owner's systems get the look of
   the prototype in step 2. Cost: two layout paths, and an unmeasured stability of the small path (C203).
2. Keep one rule, ADR-042 with cards. No rule changes. Lines between frames cross boxes and carry no name until the
   tile layout with a router exists.
3. Build the tile layout with a router first. The target design; untested, so a spike comes first.

**Blocks:** nothing since 2026-11-21.

### Q5. The start rule against the full view

**Answered 2026-11-21 by the owner:** option 1, on the condition that C202 stays under 2000 ms; else option 2
([ADR-046](../docs/decisions/ADR-046-open-with-the-url-settings.md)).

**Question.** R36 opens a snapshot of over 30 nodes with every group collapsed. The owner's default is `view=full`,
and the owner chose "we just scroll zoom". Which holds above 30 nodes?

**Facts.** The condensed view folds by `frameBy`. On the 300-node fixture every node is its own process, so
`frameBy=process` gives 300 boxes; `frameBy=namespace` gives the 6 groups of today. The layout time of 300 cards in
the full view is not measured (C202).

**Options.**

1. Drop the start rule: the page always opens with the settings of the URL, default `view=full`. B3, B4 and C4 then
   open `?view=condensed&frameBy=namespace`. Cost: a large system opens slowly, with every card.
2. Keep R36's count: above 30 nodes the page opens with `view=condensed` when the URL has no `view`.

**Blocks:** nothing. Step 2 measures C202 and reports it.

**The condition, measured on 2026-11-21.** Before the page switched, the builder timed the default view of the
300-node fixture in Node: every node there is its own process, so no frame forms, and ADR-042 sent 300 cards and 1338
lines to one ELK run: 30 264 ms. Option 2's condensed view gave 300 boxes and 1199 lines: 18 060 ms. Both missed the
bound, so the builder stopped and reported. The owner chose a third rule the same day: a container with more than 150
lines of its own gets flow columns ([ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md)). With
it the default view took 5 ms in Node; C202 in Chrome is in Measurements. So option 1 holds and R36 is superseded.

### Q6. The bus threshold

**Question.** Above how many writer-reader pairs does a topic lose its lines? The prototype uses 12, a builder guess.
Cost if wrong: look only; one constant. **Blocks:** nothing; R202 ships with 12.

### Q7. Gaps in the `readable-graph` step 1 text

**Applied by the builder on 2026-11-21; open for the owner.** Design was silent on each gap below. The builder applied
the rule in the right column, and W201 to W214 test it. Each rule binds until the owner changes it.

| Gap | Rule applied |
|---|---|
| No type for a frame, a quiet list or a line; `Box` has no parent | `Frame { id, kind: 'frame', parent, label, tail, colour }`. `Box.frame`: the open frame around the box. `QuietList { id, kind: 'quiet', frame, titles, width, height }`. `Line { id, kind: 'topic' \| 'action' \| 'pair', source, target, sourcePort, targetPort, links, name, colour }`: `links` holds one row text per link (one on a port line); `name` is `room` (drawn, room kept), `fit` (drawn where a straight run has room) or null |
| `legendEntries` names each colour, but the view holds no key | `buildCards` also returns `swatches`: each palette index in use with its key (the process line with its PID, the namespace or the package), sorted by index |
| The page needs the frame ids for `foldedSet` | `allFrameIds(snapshot, settings)` returns them sorted, as `allGroupIds` does for groups |
| R206 frames a process only around two or more nodes; R207 makes every participant a frame in the condensed view | In the condensed view a toggled one-card process stays a frame around its card, so its toggle can fold it again |
| The tail of a namespace frame | `<n> ROS nodes`, the visible nodes at any depth, as on a process frame; `1 ROS node` for one |
| The size of a quiet list | The widest title plus 24, at least 110; height 12 plus one row height per title |
| A box whose kind differs from `colourBy`, for example a namespace box coloured by process | Null, as its frame would be. A box takes a colour only when `colourBy` names its own kind |
| A process card under `colourBy` = `namespace` | It counts as the root namespace `/` |
| Which cards count for a `package` key | The cards with a row of a linked link of that package |
| One `ColourRegistry` across schemes | One table per `colourBy` value, so the first build under a scheme ranks its keys as a first snapshot does |
| A box foot counts loose rows or loose topics | Distinct loose links per side, before R205 trims |
| A pair line that carries actions only | Dashed, as an action line (`isDashed`); a pair line with a topic is solid |
| The legend has no entry for a box | A `box` entry, "a folded frame: one OS process" or "a folded frame: one namespace", when the view has a box |
| An infrastructure action shown with `infra` on | A bus, as an infrastructure topic is |
| Which endpoints give `BE` and `TL` | The endpoints the link counts; not those of a hidden node |
| An `in` row with no other writer, on a card that writes and reads the topic | It stays `linked` with `port` null; its colour is null |

**Blocks:** nothing. Cost if a rule is wrong: one function and its test.

### Q8. Gaps in the `readable-graph` step 2 text

**Applied by the builder on 2026-11-21; open for the owner.** Design was silent on each gap below. The builder applied
the rule in the right column. Each rule binds until the owner changes it.

Layout:

| Gap | Rule applied |
|---|---|
| `layoutCards(view, elk)` cannot know the row height and the spacing of `density` | `layoutCards(view, elk, density)` and `cardLayoutKey(view, density)` |
| The shape of the result | `{ rects, routes }`. `rects` maps each frame, card, box and quiet list id to `{ x, y, width, height }` in px, relative to its frame, as `layoutView` does. `routes` maps each line id to `{ points, label }` in page coordinates: `points` from the writer's end to the reader's, `label` the rectangle kept for the name, or null |
| Where on a row a line ends ("the row centre") | On the card's edge at the row's middle height: the right edge for an `out` row, the left edge for an `in` row. R210's `12` and `4` split as 8 px above the first row and 8 px under the last; the `in` block comes first, then 5 px, then the `out` block. `rowCentres(card, density)` gives the heights; the drawing places its rows with the same numbers |
| Where a line ends on a box, or a pair line on an open card | At the middle height of the box or card: its right edge as the writer's rep, its left edge as the reader's. In the one pass that element gets an `EAST` or a `WEST` port there, `<id>\|middle-out` or `<id>\|middle-in` |
| Which ELK options carry R211's four spacings | `elk.layered.spacing.nodeNodeBetweenLayers`; `elk.spacing.nodeNode`; `elk.spacing.edgeEdge` with `elk.layered.spacing.edgeEdgeBetweenLayers`; `elk.spacing.edgeNode` with `elk.layered.spacing.edgeNodeBetweenLayers`. They go on the root and on every frame. `elk.json.edgeCoords: ROOT` makes ELK return routes and labels in page coordinates |
| The flow-column path for cards | The card view becomes a `View` for `layoutView`: a frame is an expanded group, a card, a box or a quiet list is a node, a line is an edge. That path keeps `ELK_OPTIONS` and R30's padding (top 32), not R211's spacing |
| The size of a line's name | Its text at 6.82 px per character, plus 8; 14 px high per text line |
| An open frame narrower than its header cut the label and the PID (seen on the first screenshots) | In the one pass a frame is at least as wide as its header: 44 px plus its label in bold (1.08 times 6.82 px per character) and its tail (`frameHeaderWidth`, ELK `elk.nodeSize.minimum`). The flow-column path does not widen a frame; a long header there ends in `…` |
| A pair line lists every link it carries; at 300 nodes one pair line carries over 100 | The drawn name shows every link text while there are 4 or fewer; else the first 3 and `+<n> more links`, as `cap3` does. ELK keeps room for the drawn lines only. The line's SVG title lists every link |
| Where a `fit` name goes | Centred on the longest level segment of the route, when that segment is at least the name's width plus 12 px; else the line carries no name. A name on an upright segment would read sideways |
| C203's one-pass view | The first 30 nodes of `snapshot_300.json`, with the endpoints and participants of those nodes only (`firstNodes` in `testFixtures.ts`): 119 lines with the default settings, where ADR-045's cut gave 146. W14's one-node add goes in `/base/unit0`, the namespace of the first node, and gives 122 lines |
| C204's view | W14's setup with cards: `view=full`, `frameBy=namespace`, every frame open, W14's add in `/perception/unit0`. The add moves to `testFixtures.ts` as `withOneMoreNode(snapshot, namespace)` |
| C203 and C204 call `layoutCards` and need no page | They run under Vitest, as W14 does, and print under `pixi run web-test` |
| How far a card moved | As W14 counts: its top left corner in page coordinates moved more than 180 px |

Drawing and page:

| Gap | Rule applied |
|---|---|
| The `window.__roslurk` fields | `{ seq, layoutMs, cards, frames, boxes, quiet, lines, loadedAt }`. `groups`, `dots` and `edges` leave with the dot view |
| An open frame's toggle under the lines | As R35's expanded group: the frame node draws the ground only, and a header node `<frame id>#header`, a child of the frame at its top, holds the toggle, the label, the tail and the page hooks. React Flow draws a line between two cards of a frame above the frame's own node |
| What a toggle looks like | `v` on an open frame and `>` on a box, `data-testid="group-toggle"`, as R37's toggle. A click on it adds or removes the frame id in `toggled` and never selects |
| R41 names the selected element, but R215 and R219 come in step 3 | A click on a card or a box selects it: it gets `roslurk-selected` (R42), and the status bar shows its title with no detail. A click on the background clears it. Nothing is lit and nothing fades, so R41 and B7 hold unchanged. Rows and lines select in step 3 |
| The `show infrastructure` checkbox before the settings panel exists | It sets `infra` in the page's settings. It writes no URL until R217 |
| The card, frame and box colours | A card and a box: a 3 px left border in their token. A frame: a 1 px border in its token over a ground of 6% of it. A line, its arrowhead and the marks of its two rows: the token. Null is `--edge`, with `--box-border` on cards and frames |
| The parts of a row | An `in` row: the mark at the left edge, the name, the type, the tags. An `out` row, right-aligned: the name, the type, the tags, the mark at the right edge. A `more` row has no mark and muted text |
| The ten palette tokens | The eight hues of the `dataviz` skill's reference palette in its order, then teal and brown. Light: `#2a78d6 #eb6834 #1baf7a #eda100 #e87ba4 #008300 #6250d6 #e34948 #0f8fa0 #9a5b2e`. Dark: `#3987e5 #d95926 #199e70 #c98500 #d55181 #0ca30c #9085e9 #e66767 #1aa3b5 #b5763f`. The skill's validator passed both on `--bg`: worst adjacent colour-blind distance 9.1 light and 8.4 dark (8 is its target). Three light hues stay under 3:1 contrast; every card and frame names its process in text, so colour is never the only cue |
| A line's name over its own line | The name stands on a plate in `--bg`, so the line does not run through the letters |
| How the older browser tests read the card page | B1 opens `?frameBy=namespace`: the small fixture gives each node its own process, so the default page has no frame. B1 reads `cards`. B2, B7, B8 and B9 wait for a card. B3 and C4 count 6 boxes and no card, and B4 opens `ns:/navigation` to four boxes, all at `?view=condensed&frameBy=namespace`. B6 finds `[data-row="/rosout"]`. C3 keeps `?expand=all` and asserts 300 cards. B5 is skipped until R215 is built (CONSTRAINTS.md, Exceptions) |
| Which code of the dot view leaves | `GraphCanvas.tsx`, `showEdgeLabel` and `defaultExpanded`, with W5 to W9, W20 and the `defaultExpanded` half of W18. `view.ts`, `topicShape.ts` and `layout.ts` stay: `cards.ts` uses `view.ts`, the flow-column path uses `layoutView`, and W13 to W15 keep testing R30 to R32. `buildView`'s dots, `focusSet`, `selectionText`, `spreadLabels` and `expandedSet` stay with their tests, unused by the page |

**Blocks:** nothing. Cost if a rule is wrong: look only, or one function and its test.

### Q9. Gaps in the `readable-graph` step 3 text

**Applied by the builder on 2026-11-21; open for the owner.** Design was silent on each gap below. The builder applied
the rule in the right column. Each rule binds until the owner changes it.

Collisions with older tests and rules:

| Gap | Rule applied |
|---|---|
| B5 is skipped until the step 3 gate (CONSTRAINTS.md, Exceptions) | B5 runs again, opened with `?focus=fade`: R215's fade carries R38's rule on the card page. A click on the card `node:/camera/driver` lights its line, the detector's `/camera/image_raw` row and the detector; the talker fades. The skip leaves CONSTRAINTS.md, and R38 stays in force through `focus=fade` |
| R219 moves `show infrastructure` into the settings panel, and B6 clicks `toggle-infrastructure` | The panel's `infra` checkbox keeps `data-testid="toggle-infrastructure"`. B6 first opens the panel with the status bar's `settings` button (`data-testid="open-settings"`), then checks the box. B6 still tests R40 |
| B7 and the R41 text are "Ask first" | Both stay unchanged. The selected element keeps `roslurk-selected`, which B7's `select` helper waits for, and gets `roslurk-lit` too. B7 clicks the middle of the talker card, which is its process line, not a row, so the click still selects the card |
| `legend` is on at load: where does its panel go? | In a column 260 px wide right of the canvas, under the status bar. The canvas takes the rest of the width, and the start zoom fits that canvas, so the legend hides no card. The settings panel opens in the same column, above the legend. Cost: the canvas is 260 px narrower while either panel is open |
| The panel lists `linked` = `pills` and `pairs`, `table` and `minimap`, which draw nothing yet | Each of them is listed, disabled, with `(not built yet)` after its label. A value that the URL sets still shows. `pills` and `pairs` draw as `rows`, as `buildCards` says |
| B2: the viewport stays while nodes come and go | The start zoom runs once per page load, after the first layout with a card or a box, before the page sets `window.__roslurk`, where the fit ran |

Start zoom (R218):

| Gap | Rule applied |
|---|---|
| R218 says "a snapshot that has a card"; the condensed view has boxes only | A box counts: the start zoom runs after the first layout with a card or a box, as R212's fit did |
| What "the window" is, and the margin | The window is the canvas, the React Flow pane. The graph keeps 16 px from each edge: the whole graph must fit the window less 16 px a side, and the top left case puts the graph's top left corner 16 px from the canvas's |
| The bounds of the graph | `layoutBounds(view, layout)` in `cardLayout.ts`: every rectangle at the root and every point of every route |

Settings panel and legend (R214, R217):

| Gap | Rule applied |
|---|---|
| Is the settings panel open at load? | No. The status bar's `settings` button opens and closes it, and so does the panel's own `close` button. Its state is not a setting and stays out of the URL |
| The groups of the panel | View: `view`, `frameBy`, `colourBy`, `density`. Lines: `linked`, `lineName`, `lineShape`, `actions`, `infra`. Rows: `loose`, `quiet`, `clip`, `showType`, `showQos`, `relNames`. Cards: `showProcess`, `showCounts`, `shortIds`, `listNodes`. Finding: `focus`, `hover`, `search`. Panels: `legend`, `table`, `minimap`. A field with the values `true` and `false` is a checkbox; any other field is one radio button per value, so every choice shows at once (the owner's tick-list, ADR-044). Each control carries `data-setting` with its field |
| The research label of `hover` reads "everything else fades", from before ADR-044's highlight ruling | The panel reads "Hover a topic: light it as a click does". `focus` alone decides whether the rest fades |
| What the URL holds after a change | `settingsQuery` only, so `expand` and unknown keys leave on the first change. The page writes nothing at load. Changed in `groundwork` (R605, [ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md)): `settingsQuery` for the keys of the settings table, and every other key as it was, `expand` and unknown keys included; a kept `expand` gets `view` written beside it |
| A switch for the legend outside the panel | The status bar's `legend` button, `data-testid="toggle-legend"` with `aria-pressed`, switches `legend` as the panel's checkbox does |
| How the legend draws its marks | Each entry, `data-mark` with its mark, shows the mark as the canvas draws it: the swatch in its `--k` token, the row marks, the tags, a short solid or dashed line with its arrowhead, `~/`, a small frame, a small box, a dashed list |

Focus, hover and search (R215, R216, R219):

| Gap | Rule applied |
|---|---|
| A selection, a hover and a search at once | The page lights the union of the three sets. With `focus` = `fade` everything outside the union fades |
| `focus` = `fade` while nothing is lit, for example a search with no match | Nothing fades |
| What fades | Cards, boxes, rows and lines, as R215 lists them. Frames, frame headers and quiet lists never fade, as R38's expanded groups never did |
| The rows of a selected card under `fade` | They do not fade. `litSet` of a card lights the rows at the far ends of its lines only (W212), so without this rule the selected card would fade to a header |
| A faded row on a faded card | The row keeps the card's opacity: `.faded .faded` has opacity 1, so 0.12 does not compound to 0.0144 |
| The look of a lit box | As a lit card: a 2 px border in `--accent` |
| The values of `--hl` | `#ffe58f` light, `#5c4b00` dark. Row text keeps `--text` on it: contrast about 14:1 light and 6.9:1 dark, computed from the hex values, not measured on screen. Changed 2026-12-01 by the owner's palettes (R1048): dark `#4f4200`, sepia `#f0d27a`, sequoia `#5a4310`; with each theme's `--text`, 14.0:1 light, 10.2:1 sepia, 7.2:1 dark, 7.1:1 sequoia, computed the same way |
| `matchTopics` gives rows and lines; does a search light their cards? | Yes. `searchSet(view, text)` in `cards.ts` lights every row and line of each topic whose name holds the text, and the cards and boxes they sit on or join, as a row selection does. So with `fade` a lit row never sits on a faded card. `matchTopics` and W214 stay as they are |
| The search text and the URL | The text is not a setting, so it stays out of the URL. While `search` is off the field is gone and the page ignores the text |
| A click on a `more` row | It selects its card |
| The types a selected row or line names | Its topic's types from the snapshot, joined by `, `; a row whose name is no topic takes the action's types. `cardSelectionText` in `uiState.ts` returns null for an id the view does not hold, and the page then clears the selection (Q3) |
| A click on a line, and where its classes go | React Flow gives a line no pointer events unless the canvas has an edge click handler, so the canvas sets one. The line's `<g>` carries `data-view-id`, `data-kind` and the classes, so its arrowhead and its name light and fade with it |
| How a hover stays quick on 300 cards | The lit set lives in a small store inside `CardCanvas.tsx`. Each card, box and line reads its own classes with `useSyncExternalStore`, so a hover re-renders only the elements whose classes change. The view and `cardLayoutKey` do not change. C205 records the time |
| Where the rules of a light state live | `lightState(view, input)` and `lightClass(light, id, card)` in `uiState.ts` (`lights.ts` from `groundwork`), pure, tested by W218 |

Questions for the owner, not blocking:

- The search lights matches anywhere on the canvas, also outside the window. Should the page also show the first
  match, or a count of matches?
- A selected card and a lit card at the far end look the same (both a 2 px `--accent` border). The status bar names
  the selection. Should the selection look different?

**Blocks:** nothing. Cost if a rule is wrong: look only, or one function and its test.

### Q10. Gaps in the `readable-graph` step 4 text

**Applied by the builder on 2026-11-22; open for the owner.** The owner asked for the topic table and the mini-map
with every look choice a setting (ADR-044) and the lighting of R215 and R216. The text left the gaps below. The
builder applied the rule in the right column. Each rule binds until the owner changes it.

Settings (R201, R217):

| Gap | Rule applied |
|---|---|
| R201 has no field for the table's columns and order or the mini-map's corner and size | Eight fields: one on-off field per optional column (`tableState`, `tableType`, `tableWriters`, `tableReaders`, `tableQos`), `tableSort`, `minimapCorner` and `minimapSize`. One tick per column, as the owner picks features one at a time (ADR-044). They sit after `table` and after `minimap` in field order, so the URL writes them there |
| Is the topic column a setting? | No. A table row with no name says nothing |
| Where the new fields sit in the panel | Two groups after `Panels`: `Topic table` with the five columns and the order, and `Mini-map` with the corner and the size. `table` and `minimap` lose `(not built yet)`. The column and order controls work while the table is off, so a look can be set before it shows |
| The mini-map's sizes | `medium` is 200 × 150 px, React Flow's own default; `small` 140 × 105 px; `large` 300 × 225 px. All 4:3 |
| The default corner | Bottom right, React Flow's default. The start zoom puts a large graph's top left at the canvas's top left, so this corner covers the part read last. The legend column sits right of the canvas and never under the mini-map |
| W201 and B203 name 25 fields | Both now name 33. Their ids stay; each test checks every field of R201 as before |

Topic table (R220, R221):

| Gap | Rule applied |
|---|---|
| What one table row stands for | One visible topic or action: a topic entry of `view.topics`, built by `buildCards` beside the cards, so the table and the canvas read one scan of the snapshot |
| Which topics the table lists | Every visible link with a writer or reader card. `infra`, `actions` and hidden nodes act as on the cards. The fold, `loose`, `quiet`, `clip`, `relNames`, `showType` and `showQos` do not: the table is where a name folded or trimmed off the canvas can still be read |
| How the name and the type read | In full: the full topic name and every type with its package (`sensor_msgs/msg/JointState`). A cell too long for its column ends in `…` by CSS and holds the full text in `title` |
| How the writers and readers read | The card titles by rank, joined by `, `; `-` when none. A node inside a folded box keeps its own title. For an action, the writers are its clients and the readers its servers, as in Words |
| The QoS column against `showQos` | The column has its own switch, `tableQos`; `showQos` sets the rows of the cards only |
| The direction of each order | `name`, `type` and `state` run up; `writers` and `readers` run most first, as a busy topic is the one to find. Ties go by name |
| A click on a header | Sets `tableSort` to that column's order and writes the URL. The QoS header does not sort. A second click on the same header changes nothing: there is no reverse order (until R1057: a second click reverses the order) |
| Where the table goes and its height | Under the canvas, left of the side column. 35% of the height under the status bar, at least 120 px (until R1047: 240 px at the start, then dragged); the canvas keeps the rest, so the start zoom fits the canvas above the table. The table scrolls on its own under a fixed header row |
| 1000 rows | All 1000 rows in the DOM, no windowing, so the browser's find and `scrollIntoView` reach every row. Each row is a CSS grid row with `content-visibility: auto`, so Chrome lays out only the rows in view. An HTML `<table>` laid out all 1000 rows: 256 to 313 ms from the click to the next frame, against 208 to 284 ms with grid rows, and 40 to 45 ms once the page also kept the view (next row). The rows keep the ARIA roles `table`, `row`, `columnheader` and `cell`, and each body row carries `data-link`. If C206 misses the budget below, windowing is the next step |
| A setting change rebuilt the card view and redrew all 300 cards, about 70 ms of the table's opening on the 300-card page | `VIEW_FIELDS` lists what `buildCards`, `allFrameIds` and `legendEntries` read, and the page rebuilds the view only when one of them changes. W224 checks that every other field leaves the view equal, so a field the builder forgets fails a test |
| A budget for C206, which CONSTRAINTS.md does not list | Proposed: 100 ms from the click to the next frame at 1000 topics, a common limit for a response that feels instant. Measured 40 to 45 ms, so the budget leaves about twice the room. Not enforced: the owner decides whether it enters CONSTRAINTS.md, in its own commit |

Lighting (R222):

| Gap | Rule applied |
|---|---|
| What a click on a table row selects | Its link id, `link:<kind>:<name>`, a new kind of selection beside cards, rows, lines and boxes |
| What a link id lights | What a click on one of its rows lights, plus the link id and its `ends`. So a topic folded inside a box, or a loose row that `loose` = `hide` trims, still lights the card or the box it lives on, here and on the mini-map |
| When the canvas lights a table row | When its topic has a lit row, a lit line or a lit link id. A card selection lights the table rows of its lines' topics; a loose topic of that card stays unlit, as its row does on the canvas |
| A topic and an action with one name | They light together, as `searchSet` lights by name |
| `fade` in the table | An unlit table row fades to 0.12 while something is lit, as a card does |
| Does the table follow a selection on the canvas? | Yes: when the selection changes, the table scrolls its first lit row, in table order, into view (`block: nearest`). A hover or a search never scrolls it: the table would jump under the pointer |
| The status bar for a link id | The full name, and its types joined by `, `. The selection clears when the entry leaves the view (Q3), for example `/parameter_events` after `infra` goes off |
| Where the light store lives | It moves from `CardCanvas.tsx` to `lights.ts`. The page creates one store and sets its input; the canvas, the table and the mini-map read it. Each table row reads its own class, so a hover re-renders only the rows that change |

Mini-map (R223):

| Gap | Rule applied |
|---|---|
| What the mini-map draws | One rectangle per frame, card, box and quiet list. React Flow's `MiniMap` draws nodes only, so no lines; a frame header draws nothing |
| How the test hooks avoid the canvas locators | The rectangles carry `data-mini` and `data-mini-kind`, never `data-view-id` or `data-kind`. B3 counts `[data-kind="box"]` and B4 clicks `[data-view-id=...]`; both would also find a mini-map rectangle |
| How a lit rectangle reads | Fill `--hl` inside a 2 px `--accent` outline drawn with `vector-effect: non-scaling-stroke`, so it keeps 2 px at any scale. In 200 px wide, a card of the 300-card page is about 3 px; a stroke in flow units would vanish. A colour fill alone could match a palette hue |
| The frame of the mini-map | Ground `--box`, a 1 px `--box-border` border; the part outside the window under `--bg` at 60%; the window outlined 1.5 px in `--accent` |
| Pan, zoom and click | `pannable` and `zoomable`; a click centres the canvas on the point at the same zoom. A click on a rectangle selects nothing: a 3 px target is too small to aim at |
| The page hook | `window.__roslurk` gains `layouts`, the count of layouts since load. `layoutMs` alone cannot show that no layout ran: a new run can take the same rounded ms |

Questions for the owner, not blocking:

- Should the table's height be a setting, or a split the owner drags?
- A click on a table row lights the topic but does not move the canvas. Should the canvas also pan to its first card?
- Should the search filter the table to its matches, not only light them?
- On a graph that fits the window the mini-map shows the same picture smaller. Should it hide then?

**Blocks:** nothing. Cost if a rule is wrong: look only, or one function and its test.

### Q11. Gaps in the `readable-graph` step 5 text

**Applied by the builder on 2026-11-22; open for the owner.** The owner accepted the tile layout as a setting, with
our own router, on the spike's numbers ("ok proceed", [ADR-049](../docs/decisions/ADR-049-tile-layout.md)). The
proposal left the gaps below. The builder applied the rule in the right column. Each rule binds until the owner
changes it.

| Gap | Rule applied |
|---|---|
| R31 against `tiles` | R31, W14 and C204 stay as written and bind the default, `flow`. C210 records the share on `tiles` with no threshold. The spike measured 27.7% on C204's setup and 1.0% with the defaults, so `tiles` does not become the default while it misses R31 |
| Names on lines inside a dense tile | `lineName` acts inside a tile as in R211's one pass, with no cap. On the 300-node fixture with `frameBy=namespace` that costs about 1.9 s in Node (C209) and 1757 ms in Chrome (C211, under 2000 ms by 243 ms); with `lineName=fit` about 1.0 s in Node (spike) |
| Names on lines between tiles | Changed by the owner's words on 2026-11-22, who asked why text overlapped the lines and for more space between the tiles ([ADR-050](../docs/decisions/ADR-050-names-between-tiles-cover-nothing.md)). A name sits only where it covers no other line, name, card or frame header (R228); else the rows alone carry it. Before, the longest level run took it with no check: on the live snapshot 4 of 7 names lay over another line. Room for every name needs wider channels, not built |
| Tile order | View order: each tile or container takes the place of its first element in cards, then boxes, then quiet lists. Packing in data-flow order is not built: the spike did not test it, and it may cut the lines that loop round (about half) |
| The ratio the packer aims at | 1568 : 968, the canvas of a 1600 × 1000 browser. Following the live window would lay out again on every resize |
| The packer's width | ELK's own approximation. A width fixed to a power of 1.25 removed the moves on two of four views in the spike, not on the others; not built |
| The gap between tiles | 64 px (ADR-050): one channel holds four level runs 18 px apart, each with room for its name. The live snapshot's fitted text: 10.6 px with defaults, 11.6 px with `frameBy=namespace`. The moved share jumps with the gap (on the 300-node defaults 0 at 56 and 72 px, 271 of 300 at 64 px), so the gap follows the room for names, not the fixture's score |
| A row with lines to several tiles | One port on the frame's edge and one leg, so the fan-out happens between tiles |
| The router's constants | The spike's: clearance 4 px, margin 24 px, 30 px per jog, 6 px per path already through a border, 4 px between upright tracks; 18 px between level tracks (ADR-050) |
| Which router | Our own (`channelRouter.ts`). `libavoid-js` took 10.6 s at 300 lines and 82 s at 400 in the spike, and adds an LGPL dependency (ADR-049) |
| Where `layout` sits | After `lineShape` in field order, so the URL writes it there; in the panel group `View` |
| `lineShape=curved` with tiles | One curve from row to row, as R212 draws it today; the route is not followed |

Questions for the owner, not blocking:

- May `tiles` become the default once a packer keeps the old places (R31)?
- Should tiles be packed in data-flow order?
- Should a line between tiles keep room for its name?
- Should the packer aim at the live window's ratio?

**Blocks:** nothing. Cost if a rule is wrong: look only, or one function and its test.

### Q12. Gaps in the `inspect` text

**Applied by the builder in the spec on 2026-11-22; open for the owner.** The owner's five answers of 2026-11-22
(ADR-052 to ADR-056) left the gaps below. The builder wrote the spec on the rule in the right column. Each rule binds
until the owner changes it. The observer's rules are in [SPEC-observer.md](SPEC-observer.md) and the wire's in
[SPEC-snapshot.md](SPEC-snapshot.md), under Open Questions.

Server and budget (R310 to R316):

| Gap | Rule applied |
|---|---|
| The order in which topics take the budget | Each page's selected topic first, then each page's window list in the page's order, nearest the window's centre first. Pages go in connection order |
| A tap whose rate is not measured yet | It counts as 0 until it has a rate. At most 50 new taps per round of 1 s, so a jump to a window of 1000 topics opens them over several seconds and the caps catch up. A guess: the spike opened 200 taps at once, at 10 Hz each |
| What gets dropped | Greedy, in order: a topic that does not fit is left out, and the next one may still fit. Dropping from the end of the list would drop small topics for one large one |
| A dropped topic | It stays out while any page asks for it, so its tap does not open and close every second. Each open and close is one discovery announcement to the whole system |
| The selected topic against the caps | Outside the caps: one topic per page, asked by a click. That is how a large type gets counted "on click" (ADR-034). Its bytes show in its panel |
| Large types | `Image`, `CompressedImage`, `PointCloud2` and `PointCloud` of `sensor_msgs`, and `nav_msgs/msg/OccupancyGrid`; and any topic whose samples average over 64 KiB. The 64 KiB is a guess |
| The reader cap | 200, the most taps the spike ran at once: 1.6% of one core at 10 Hz each |
| A tap no page asks for | It closes 5 s after the last ask. Panning back and forth would otherwise open and close readers |
| Samples per second to a page | At most 10: the newest per 100 ms. A person reads no faster, and every sample of a 30 Hz image would put about 27 MB/s on the socket |
| How often rates go out | Once per second, and at once after a request changes. The window of the counter is 5 s (R303) |
| A way to keep `serve` observe-only | `serve --no-subscribe`. Then every topic reads `off` and the status bar says `not subscribing`. For a system where the owner must not subscribe |
| How the user names a robot's `share/` folders | A `serve` option, `--msgs DIR`, repeatable. Not a URL setting: a URL must not steer which files the server reads. From 2026-11-23 a `DIR` may be a whole colcon `install/` folder (R337) |
| Where the ROS install is | `AMENT_PREFIX_PATH` only. No guess at `/opt/ros/<distro>`: the hash check would catch a wrong distro, but a guess reads files the user did not point at |
| A name the snapshot lacks | Ignored. A page cannot make the server subscribe to a name nothing publishes; each tap is visible to the whole system |
| A topic with two types | One tap, on the first type in sort order. The panel lists both types |
| Writers that disagree on the hash | The hash most matched writers announce; on a tie, the first in sort order |

The page (R317 to R330):

| Gap | Rule applied |
|---|---|
| Where the panel sits | At the top of the side column, above the settings panel and the legend. The canvas keeps its width rule: the side column takes the panel's width while it shows |
| Is the panel's state its own? | No. The panel shows the selection, so a click, the background, the table and the search all drive it, as R215 lights them |
| What a box or a pair line shows | A box: its process or namespace and the titles of its nodes, as plain text (a node inside a box is not on the canvas, so it cannot be selected). A pair line: its links, each a button that selects the link |
| What "drawn in the canvas window" means (ADR-055) | A row on an open card whose centre lies in the window. Lines and boxes do not count: the rate shows on rows only |
| The order of the window list | Nearest the window's centre first, then by name. The budget then serves what the owner looks at |
| Table rows | They do not count as visible. A table cell shows the rate only of a topic the canvas window or a selection counts; else nothing |
| When the page sends `watch` | 500 ms after the last pan, zoom or view change, and only when the list changed. `inspect` goes at once |
| The topic the page asks for | The topic of a selected row, line or link id, while `panel` is on and `panelMessage` or `panelRate` is on. A card selection asks for none: its topics are on the canvas |
| A rate that changes a card's width | Never: each topic row keeps an 8-character slot while `showRate` is on, so the layout runs only when `showRate` changes |
| The rate words | `9.9 Hz`, `50 Hz`, `1.2k Hz`, `12k Hz`; `0 Hz`, `…`, `budget`, `large`, `no match` (R326). Each fits 8 characters. The slot's `title` gives the whole sentence |
| The best-effort guard in the page | The slot's `title` and the legend say the rate is what roslurk receives and may read low on a lossy network |
| Where the bundle loads | A dynamic `import()` at the first decode that needs it, so the first paint does not pay for it. The spike measured 61 898 bytes gzipped for the package with every distro |
| Who computes the type hash | The page, for every candidate, so one rule checks the install's texts and the bundle alike |
| A writer with no hash | The first candidate is used, marked `unchecked`. ADR-054 rules out a mismatch, and no hash is not a mismatch |
| The message tree | Plain indented text in one block, not a tree that folds. Arrays capped by `arrayCap`; byte arrays as a count and 16 hex bytes; 64-bit integers in decimal |
| Pause | A button, not a setting: it is an action, not a look |
| The table's rate column | No sort. `tableSort` keeps its five values |
| W201 and B203 | They name 44 fields after step `panel` (with `panelLit`, R331) and 46 after step `rates`. Their ids stay |

Applied by the builder in step `panel` (2026-11-22), where the text above is silent. Each binds until the owner
changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| The four fields that draw nothing before step `messages`: `panelRate`, `panelMessage`, `msgView`, `arrayCap` | The settings panel lists them disabled and marked `(not built yet)`, as it lists `pills` and `pairs`. The URL still takes them | Look only: one list in `SettingsPanel.tsx` |
| A node's services | They follow `infra` by the hidden-name rule, as its topics and actions do. `ros2 node info` hides hidden names too | A hidden service is missing from the panel while `infra` is off; one filter |
| A node with two endpoints on one topic whose QoS differ | The entry names each value once, joined by `, ` | Look only |
| An endpoint of a node the view hides (a hidden name while `infra` is off) | The topic panel leaves it out, as the cards do | The panel lists fewer readers than `ros2 topic info -v`; one filter |
| The names in the topic, action and box panels | Card titles, as the cards write them under `frameBy` and `shortIds` | Look only |
| Whether a row names a topic or an action | A topic when the view's topic entry of that name ends on the row's card; else the action of that name | A topic and an action with one name on one card could show the wrong panel. No fixture has one |
| The side column's width | `panelWidth` while the panel shows, else 260 px as before. The settings panel and the legend take the same width | Look only: one style rule |
| The panel's words | A head line `node`, `process`, `namespace`, `topic`, `action` or `links`, then the name; blocks headed `process`, `publishes`, `subscribes`, `serves`, `calls`, `writers`, `readers`. QoS as `reliable · volatile` | Look only |

Applied by the builder in steps `taps` to `rates` (2026-11-22), where the text above is silent. Each binds until the
owner changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| A lingering tap against the reader cap (rule 8) | Asked topics take reader slots first; a tap no page asks for keeps its slot for its 5 s only while slots are left. Had it come first, a quick pan across 300 topics would mark the new window `over_budget` for as long as it stays in view (rule 6) | One loop order in `admit` |
| Which sockets get `rates` (R313) | Only a socket that sent one valid `inspect` or `watch`; the page sends both on every open, so every page of this version gets them ([ADR-057](../docs/decisions/ADR-057-rates-only-to-a-naming-page.md), Proposed). F16 to F18 pass unchanged | One condition |
| The `sample` header's `type_hash` when writers disagree | The first of the tap's hashes in sort order. `TapState.type_hashes` holds each hash once, so "the hash most writers announce" cannot be counted | A wrong tie-break for writers of mixed distros; one more field in `TapState` |
| A page that reads its socket slowly | It skips a sample while its last one is still being sent, so the server never queues images for it | A slow page sees fewer than 10 samples per second |
| `definitions` when the selected topic's type is not in the snapshot yet | Sent at the next round that finds it | None |
| `admit`'s clock | The tap report's `at`, the observer's clock, so the fake clock and the taps' `opened_at` agree | None |
| `byte` fields and the type hash (R323) | The parser and the bundle read `byte` as `uint8`. `Definitions` carries the fields declared `byte`: from the `.msg` texts, and for the bundle from a list of four Jazzy fields (`DiagnosticStatus.level`, `ParameterValue.byte_array_value`, `Byte.data`, `ByteMultiArray.data`). Without the list 7 of 150 bundled types fail, `/diagnostics` and `/parameter_events` among them. The bundle's `time` and `duration` hash as the nested `builtin_interfaces` types; a type with no field gets rosidl's placeholder field | The list must follow the bundle's version; W307 fails when they part |
| What "a row whose centre lies in the window" measures (R321) | The row's centre: the middle of its card, at the row's height. `visibleTopics` takes the density as a fifth argument, for the row heights | One condition |
| An action row in `visibleTopics` | A row is a topic when the view's topic entry of that name ends on the row's card, as `facts.ts` rules; the `ACT` tag is empty while `showQos` is off | None |
| The rate line's words (R319) | `10 Hz · 240 B/s · 1 writer matched`; with no rate, the slot's word, `no writer`, `not subscribing: serve --no-subscribe`, or `…` before the first `rates` | Look only |
| The message block before a sample and while checking | `waiting for a message`; `checking the definition`; a failed decode says `decode failed: <error>` and shows the hex view | Look only |
| Where the subscribed notice sits | In the status bar after the counts | Look only |
| The legend's state words | One entry per state word a slot in view shows now, `data-mark="rate-<state>"`; its mark column grows to fit the word | Look only |
| Where `showRate` and `tableRate` sit in the settings panel | `showRate` in `Rows` after `showQos`; `tableRate` in `Topic table` after `tableQos` | Look only |
| Older tests that pin the defaults (W210, W211, W213, B208) | `showRate` and `tableRate` are on by default, so W213 and B208 expect `Hz` and a seventh column; W210's and W211's cases that need a narrow card run with `showRate=false`, and W210 also checks the card with the slot (spec rows updated first) | None: each check stays as strong |

Questions for the owner, not blocking:

- Should the bundle come from the bench install, with the hashes of its `.json` files (203 types in 23 packages, no
  RIHS01 code of ours), instead of `@foxglove/rosmsg-msgs-common` (151 types, no hashes)? Partly answered on
  2026-11-23 ([ADR-065](../docs/decisions/ADR-065-built-in-message-database.md)): the server now carries 418 RoboStack
  Jazzy types with their hashes as its last source (R335); the page keeps its bundle and its RIHS01 code.
- Should table rows in view count as visible topics too?
- Should rates also show on the lines?
- Should a message fold and unfold per field?
- Should `serve` look in `/opt/ros/<distro>/share` when no ROS is sourced?
- Should H302 set the byte cap from a real run, in place of the guess of 4 MB/s?
- Should the panel show a message's age from its `header.stamp`?

**Blocks:** nothing. Cost if a rule is wrong: look only, one function and its test, or one constant of `budget.py`.

### Q13. Gaps in the `networks` text

The spec writer's rules, 2026-11-22, each with its cost if wrong. The builder adds each rule of its own here, in this
form. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| Which interfaces the address form checks at the start (the open decision "all interfaces, or physical NICs only") | The physical interfaces and `lo`. A scan row keeps the interfaces of its own address | Opening a domain by the form merges a `lo` system and a NIC system on that domain; the user unchecks one box |
| How long a hub waits before it stops | 10 s (`HUB_LINGER_SECONDS`) | A second page on the same domain waits up to 10 s after the first closes |
| How the scan inside `serve` avoids its own observers | A child process with `--drop-pid` of `serve` (R405, R415) | One Python start per scan, likely under 1 s |
| Whether a scan result is kept between requests | No. Concurrent requests share one run | Each list open costs a full listening time |
| How the caps hold across hubs | Each round subtracts the other hubs' last use | Two hubs that admit in the same second may pass the caps for one round, by at most 50 new taps' rates |
| Whether `serve --on X` lets a page open another address | Yes: the opener is on in every `dds` mode | A page can watch a system that the command line did not name; the footprint rules of `inspect` hold for it |
| What a fake source serves for a named address | A new `FakeObserver` of the same scenario, so the browser tests can open rows | Only tests and demos see it |
| The ready line | `roslurk: systems list, http://...`, `roslurk: dds:77:lo, http://...`, `roslurk: fake source, http://...` | A script that read `dds source` breaks; none is known |

Applied by the builder in step `groups` (2026-11-22), where the text is silent. Each binds until the owner changes
it. The same rows are in [SPEC-scan.md](SPEC-scan.md), Networks.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| A socket-table Discovery Server with no port below 32768 | Its line drops ` on udp ...`: `discovery server: fast-discovery-[PID]; roslurk cannot read its clients` | Look only |
| A port holder that `ss` gives no name | It prints as `pid N`, as a participant label does; `Holder.process_name` is the empty text | Look only; `ss` names every PID it prints |
| A `ROS_DISCOVERY_SERVER` entry with a port | An entry whose text after its last `:` is all digits keeps its port; any other entry gets `:11811` | A `[::1]` IPv6 entry with no port reads as port 1; none is known |
| The scan fixture's `seconds` | `10.0`, a float, as a real scan with the default prints | None: JSON readers see the number 10 |
| How the bench starts S402's server | `fast-discovery-server -i 0 -l 127.0.0.1 -p 11871`, the program that `fastdds discovery` runs. `fastdds` is a shell script that runs Python, so a signal to it may not reach the server | None: the same program and options |
| The `lo` node of S401 | b2's own config: `lo` only, `AllowMulticast spdp`, no peers. `lo` has no MULTICAST flag on this host, so it sends no multicast | On a host whose `lo` carries multicast, S401 hears the listener by multicast and fails |
| When S401 and S402 scan | 3 s after the nodes start, since the scan reads the socket table once at its start | 3 s more per test |
| The order of the JSON key `unread` and its build | F404 reads `unread`, so the key lands with R403 (Task 69), before `servers` and the text lines (Task 72) | None |

Applied by the builder in step `hubs` (2026-11-22), where the text is silent. Each binds until the owner changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| `GET /api/snapshot?on=` with a text that is no address | 404, as for an address with no open hub | A script cannot tell a typo from a closed hub |
| `GET /api/env` when `make_app` has no `env` | 503, plain text `env is off for this serve`, as `/api/scan` without a scanner. `serve` always passes `env`, so only tests meet it | None outside tests |
| `GET /api/env` with no `on` | 400 with the message of `parse_address("")` | None |
| The body of a 502 from the child scanner | One line that names the failure (`the scan exited with code N`, `the scan printed no scan message`, `the scan did not end within S s`), then at most 20 lines of the child's standard error. A scanner that raises gives its message | Look only |
| A test of the child scanner's three failures | `test_child_scanner_answers_only_a_scan_message`, with no spec id, as `test_scan_drops_its_own_probe_participants` has none. F415 tests a scanner that raises; S403 the child that works | One test name; an id may follow if the owner wants one |
| Where the child runner lives | `server.child_scanner(command, seconds)` in `server.py`, given `cli.scan_command(...)`, so `server.py` imports no `cli` | None |
| `--scan-file` with the `dds` source | The file replaces the child scanner there too | A `dds` serve with `--scan-file` shows a stale list; only on request |
| `one_address` with no start hub | `this serve opens no address`. Only `make_app(None)` with no opener reaches it: tests only | Look only |
| What a refused socket gets | The WebSocket opens, takes the `refused` frame, then closes with the reason's code and the reason word as the close message. No HTTP error | None |
| A named fake hub's domain | The domain of its address key, so two fake addresses on one domain are `busy`, as B404 needs. The `fake` start hub holds no domain and is never `busy` | None outside tests and demos |
| The caps left for a hub | The `serve` caps minus the other hubs' last use, cut down to whole msg/s and bytes/s | Less than 1 msg/s and 1 B/s of the caps unused |
| Who stops a hub at its linger | The event loop calls `observer.stop()` directly. A `DdsObserver` joins its threads, which wake every 0.2 s | The loop stalls up to about 0.2 s once per hub stop: one late snapshot or sample |
| A raw graph that the observer thread handed over just before its hub stopped | Dropped | None |
| `start.scan_seconds` from `serve` | The float of `--scan-seconds`, so the JSON reads `10.0` where the example reads `10` | None: JSON readers see the number 10 |
| The opener and `env` on an interface the host lacks | Both raise the `ValueError` of `dds_config` (`dds_config.py`) with its text; `roslurk env` turns the same error into its `CliError` | None |
| The `--port` help text | `the port to serve on (default 8767; foxglove_bridge takes 8765)` | Look only |
| An opened hub whose observer fails in `start` (spike 5 met `DDS_RETCODE_PRECONDITION_NOT_MET` on a second config) | The hub stops and never joins the registry; the socket gets `refused`, reason `bad_address`, text `cannot open KEY: ERROR`, so the page stops. Tested by `test_an_observer_that_fails_to_start_holds_no_domain`, with no spec id | Without it the hub stayed registered with no socket, and its domain read `busy` for the life of `serve` |

Applied by the builder in step `systems-list` (2026-11-22), where the text is silent. Each binds until the owner
changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| What the page shows while `/api/start` runs | `Waiting for the roslurk server...`; the socket opens after the answer | One more round trip before the first snapshot, under 10 ms on `127.0.0.1` |
| `systems=1` when `/api/start` fails | The graph, as the load rule says for a failed request: a server older than `networks` has no list | None |
| What `systems` must hold | Exactly `1`; any other value is ignored | None |
| The link to the list | `withAddress(query, null)` writes `systems=1` and drops `on`; `withSettings(query, settings)` keeps `on` and `systems` through a settings change. Both live in `url.ts` | None |
| The form's first domain | The page reads the number after `dds:` in `start.shell`, which the server writes in full. It parses no address a person typed | None |
| A domain field that is empty or out of range | The page asks `/api/env` anyway; the server's 400 text shows in the env block, and `Open` is disabled | Look only |
| The form's address text | Shown above the env block, so the person sees what `Open` loads | Look only |
| A clipboard that refuses | The button reads `Copy failed` for 2 s | Look only |
| One joined interface | The scan sentence says `1 interface`, as the CLI's listening line does | Look only |
| A failed scan | Its text (the 502 or 503 body, or the network error) takes the scan sentence's place, in the lost-state colour | Look only |
| The scan bar | A CSS fill over `start.scan_seconds`; the server sends no progress. From `early-rows` the rows come while it fills (R1033) | The bar may end before or after the scan |
| The list page's header | No status bar: the title line `roslurk systems` and the scan button; the tab title `roslurk - systems` | Look only |
| The header of the graph page | The address replaces the source label (`dds:71` before); the tab title is `roslurk - ADDRESS` | Look only; B9 still finds `fake` |
| A refusal other than `busy` | The connection state `refused`: the header reads `refused by the server`, not `retrying every 2 s`, since the page stops. W404 also checks the states | One state word |
| A refused page that held a graph | It draws no graph, only the notice, as R422 says | None |
| The shell row's process cell | `-`, with no `<details>` | None |
| The test ids of the list | `systems`, `systems-table`, `scan-button`, `scan-bar`, `scan-sentence`, `unread-line`, `server-line`, `not-checked`, `address-form`, `form-address`, `env-block`, `refused`, and `address` in the header | None |
| The fourth Playwright server's environment | The command starts with `env -u CYCLONEDDS_URI ROS_DOMAIN_ID=5`, since a Playwright `env` only adds variables | None |
| The interfaces of the fake server's form | The host's own, as `serve` reads them for every source. Changed 2026-11-30 (Task 188) for the browser tests only: the systems server of `web/e2e/servers.ts` runs `web/e2e/serve.py`, which replaces this host's interface list with four invented names before it runs `cli.entry`: `lo`, `eth0`, `wlan0` and `docker0`, with `eth0` and `wlan0` physical. `serve` for a user lists the host's own as before. So B406's three screenshots show no interface name of a real machine; before, they showed the build machine's bridges, veths and VPN interface | The seam replaces `host.interface_names` and `host.physical_interfaces`; a later reader of the host's interfaces that `serve` calls by another name would show real names again, and B406's screenshots are the place to look |

Applied by the builder for the owner's left panel (ADR-064, Task 86, 2026-11-22), where the owner's words are silent.
Each binds until the owner changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| The panels' widths | Left: 440 px at the start, 240 to 900 px. Right: the old rule at the start, 200 to 900 px. 440 px fits the five columns with one process list open | Look only: one table in `panels.ts` |
| Where a dragged width lives | Page state only: it holds across address switches, not across a reload, and is not in the URL (ADR-064, Alternatives) | The owner drags again after a reload |
| How a switch reaches the URL | `pushState` for a row click and `Open`, so Back returns to the last address; `replaceState` for the `Systems` button and for settings, as before | None |
| What a switch keeps | The left panel, its scan and its form, the panel widths and the settings. The graph page starts afresh: a new socket, no selection, fold, search or rates | A selection does not follow to the next address |
| The left panel's height | The full window, beside the graph page's header, not under it | Look only |
| The main area with no address and no start hub | `Pick a system: click its address in the list, or build one with the form.`; no header; the tab title `roslurk - systems`. Replaced by R431 (ADR-066): the page opens the shell's address | Look only |
| `Systems` and the notice's `Systems list` when `/api/start` failed | Hidden: an older server has no list | None |
| The list in a narrow panel | The table takes the panel's width; Vendors and Found by wrap; a process label breaks only at a space, its second line indented | Look only |
| The handle's look | 6 px wide with a 1 px line, the panel's border; 3 px in `--accent` on hover and focus; the `col-resize` cursor | Look only |
| A modifier click on a row (Ctrl, Shift, Alt, Cmd, middle button) | The browser's own: a new tab or window on the row's URL | None |

Applied by the builder for the owner's header picker (R429, R430, Task 87, 2026-11-23), where the owner's words are
silent. Each binds until the owner changes it.

| Gap | Rule applied | Cost if wrong |
|---|---|---|
| A native `<select>`, a text field in the header, or a button with a pop-up | A button that shows the address, with a pop-up that holds a text field and the list, as a branch picker does. A `<select>` takes no typed text. A text field in the header hides the address from the header's text, which R41 and B7 read; both are "Ask first" (Boundaries) | One component of our own, `AddressPicker.tsx`; one click more than a field before typing |
| When the page scans with the panel hidden | The first time the picker opens, not at load: a scan probes local domains, so a page opened on one address starts none until the person reaches for another | The list holds the shell row only until the first open, then fills about 10 s later |
| Where the scan lives | In the page (`useScan`), not in the list: the picker and the list show one scan, and `Systems` no longer starts a new scan each time it shows the panel | The person presses `Scan again` for fresh rows |
| A typed address in another form, as `77:lo` | Sent as typed; the header shows it as typed and the list shows it below the rows, since the page never parses an address | `77:lo` and the row `dds:77:lo` show as two options for one system |
| The option text | `ADDR · this shell`, `ADDR · N processes`, `ADDR · this shell, N processes`; the page keeps `·` (ADR-029) | Look only |
| The filter | Substring of the address, case as typed, while the field holds text | Look only |
| The row link's `href` for a new tab | Holds `systems=1`, so a new tab shows what a plain click shows | None |

Questions left for the owner: accept [ADR-063](../docs/decisions/ADR-063-default-port-8767.md) (port 8767); keep or
change the form's start picks; whether the list should scan again on a timer.

### Q14. Gaps in the `doctor` text

The spec writer's rules for the page, 2026-11-23, each with its cost if wrong. The rules of the checks and the
command are in [SPEC-doctor.md](SPEC-doctor.md) (Builder's rules). The builder adds each rule of its own here, in
this form. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| How long the page holds a `duplicate` back | 25 s: after a restart in spike 6 the old participant stayed about 20 s for Fast DDS and about 9 s for Cyclone | A real duplicate shows 25 s late; a system with a lease over 25 s still shows a restart |
| Which writers let a `silent` finding count | At least one volatile writer | An event topic, such as a lifecycle `transition_event`, gives an info line; `skip=silent` drops it |
| Where the free-text filters live | The URL parameters `check`, `skip` and `ignore`, outside the settings table, since a setting takes a fixed list of values | A long ignore list makes a long URL |
| What the server sends | Every check's findings, infrastructure included, so the page filters with no round trip | One message holds every dead end: 74 on the 300-node fixture, likely under 20 KB |
| The page's infrastructure rule | The rule of `names.ts` (of `view.ts` before `groundwork`), which equals `query.py`'s ([ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md)) | None: one rule in two languages, as today |
| The mark | A 3 px bar over the row's left padding, in the colours of R523 | Look only; H502 judges it |
| Where the list sits | In the side column, under the inspect panel, above the settings panel | Look only; H502 judges it |
| The default of `doctorMin` | `info`, as the CLI lists info | A few info lines more on a busy page; H502 sets it |
| The place of `silent` in the order | After `dead-end` | None |
| The status bar before the first doctor message | Nothing | None |
| Which doctor text a socket gets after a snapshot frame | The hub's newest, read when the frame goes out, on connect and on each new snapshot | Under a send that waits on a full buffer, a page may get the newer doctor message before the newer snapshot, which then follows; its last doctor frame is never older than its last snapshot |
| How the server tests read a snapshot | `next_snapshot` in `tests/test_server.py` reads the snapshot and then requires the doctor frame right after it; the slow tests' `first_snapshot_with` skips frames that are not snapshots. F15 to F21 keep their bodies | Every server test that reads a snapshot also checks R518; a future frame sent between the two would break 26 tests at once |
| When a held `duplicate` is checked again | A timer in `DoctorStore` releases it 25 s after its first message, since `serve` sends a message only when the graph changes | One timer per page while a duplicate is held |
| A repeated parameter (`?ignore=/a&ignore=/b`) | Every repeat counts, split on commas. `withSettings` keeps repeats as they are; `withIgnore` merges them into one comma list | None known |
| An empty comma item | Dropped: as an ignore pattern, the empty text would match every name | None |
| How deep `isDoctor` checks | Each finding's fields too, not only the envelope, since the marks index into its lists | A message with one bad finding is dropped whole |
| The page before the first doctor message | No list, no counts, no marks, no legend entries and no `silent` findings | A `serve` without R518 shows no `silent` either |
| What gets a mark | Only the card rows and card titles the view draws. A row inside a folded frame, the folded box and the topic table's rows get none. The legend names only the severities drawn | A finding inside a folded frame shows only in the list and the status bar |
| Where the title mark sits | `data-doctor` and the bar go on `.roslurk-card-head` | Look only; H502 judges it |
| Where the bar sits | At the row's left edge, over the card's 3 px colour stripe | Look only; H502 judges it |
| "20% lighter" in the dark scheme | 20% white mixed in, in sRGB: `#de5253`, `#ebb233`, `#78c3ed` | Look only |
| What a click on a list entry selects | `link:topic:<subject>`, as a table row does; `node:<subject>` for `duplicate` | A duplicate inside a folded frame selects nothing |
| How `withIgnore` writes | Through `URLSearchParams`, so the URL holds `ignore=%2Fa%2C%2Fb`, as `on` is already encoded | A less readable bookmark |
| A `silent` finding's other lists | `readers` and `participants` are empty | Only the writer rows get the mark |
| A hover on a list entry | Lights nothing | Look only |
| The colour of the status bar's doctor text | Plain muted text | Look only |
| When B504 reads the `silent` entry | No entry at 2 s; then it waits for `silent /odom` until 9 s and checks it came after 5 s. The tap opens after the page's 500 ms watch delay, and `serve` reports `silent` on its once-a-second rates: the entry came 5.8 to 6.9 s after the page opened, so a read at 7 s was flaky | The test allows 2 s more than the first text of the row |

### Q15. Gaps in the `timeline` text

The spec writer's rules, 2026-11-29, each with its cost if wrong. The history's and the recording's rules are in
[SPEC-snapshot.md](SPEC-snapshot.md). The builder adds each rule of its own here, in this form. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| What a click on a mark shows | The graph just before that change, as the checkpoint asks. Superseded by R1049 ([ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md)): the mark's own entry | A click on an `added` mark shows a graph without the new node; one step forward shows it |
| The clock of the history | The server's wall clock at the flush | A clock that jumps (NTP, a suspend) puts marks out of order; the page sorts by `seq` |
| The form of `at` | The entry's time, not its `seq`: a `seq` starts again at 1 when a hub restarts | Two entries in one millisecond share a time; the page takes the newer |
| What the server sends in `changes` | Every change, nothing hidden; the page hides by its own infrastructure rule | A change on a name only Python counts as infrastructure shows on the page; the parity test of [ADR-080](../docs/decisions/ADR-080-page-keeps-unknown-names.md) guards the topic list |
| Findings of a past view | Computed on request from the kept text | About 15 ms per request at 300 nodes (5 ms to read, 10 ms for the doctor message, spike 7); not kept |
| Taps in a past view | Closed: the page names no topic | A return to live starts each rate at `waiting` again |
| Stale in a past view | Not drawn: stale is about now. The note's mark stays on the strip | A past graph shows a dead node as alive, which it was announced as |
| How often a PID is checked | Once per second, with the rates round | A crash shows up to 1 s late, and 300 local PIDs cost 300 `stat` calls a second (not measured) |
| "This host" | The participant's `host` equals `socket.gethostname()` | Two hosts with one name, or a container that shares the host name, give a wrong match; the trust rule then never trusts a PID it never saw |
| A reused PID | A new process with the old PID makes the participant read as alive again | Rare inside 20 s; the node then leaves at its lease end with no stale mark |
| `--record` and the systems list | Only the start hub of `--on ADDR` records | A page that picks another address records nothing; one line says so |
| `--record` on a file that exists | Refused | The user names a new file per run |
| `serve --from FILE` and `--on` | Refused together, as for every command | None |
| The sixth fake server's port | 8793 | None |

The builder's rules, 2026-11-30 (Tasks 154 to 171), each with its cost if wrong. Open for the owner.

| Gap | Rule | Cost if wrong |
|---|---|---|
| Where a mark's words come from | The page copies `folded` and writes one line per shown change ([ADR-094](../docs/decisions/ADR-094-the-page-copies-the-fold-rule.md), Proposed) | A change to the fold rule in Python must be copied; F823 and W823 fail until it is |
| Lines with `?` | No new rule before H702: a link change with no node is a change the page shows, and its entry gets a mark | A Fast DDS start or restart may draw a second mark 3 s after the first, for the links its node claims late |
| The flush budget | The history's pack and diff run in the hub's flush, on the event loop, while C802 stays under 50 ms | A larger graph than the 300-node scenario may stall the page's frames for the length of one flush |
| The older server tests and the history | `run` and `serve` in `tests/test_server.py` pass `history=0` unless a test asks for a history; F15 to F21 and every networks test keep their bodies | Those tests do not see a history frame; F807 to F809 cover a hub with one |
| A `changes` message that comes before the socket's `history` | The page holds it until the `history` message, then keeps it when its `seq` is newer than the history's newest | None: a flush between a new socket's snapshot and its `history` frame no longer loses an entry |
| A `changes` message whose `seq` is not newer than the newest entry | Dropped | None |
| The stale look's rounds | Every second, in a loop of the hub's own, with or without a page | 300 local PIDs cost 300 `stat` calls a second while `serve` runs, page or not |
| How long a note stays | While its participant is stale, or while the history holds an entry older than it | With `--history 0` a note goes when its node leaves |
| Which observer's processes a hub checks | The `processes` an observer carries, else this host's name and `/proc`. `FakeObserver` carries `fake-host` and the scenario's `ended` section | A scenario file can end a process; no other observer can |
| What a click on a stale mark shows | The newest entry at or before the note's time: the graph as it was when the process ended | None |
| A step back from the live view | The entry before the newest, as a step back from the newest entry: the newest entry is the live graph | None |
| What `pastNext` lights | The cards of the nodes the next entry names, by a node change or a link's node | A change on a topic's entry alone lights nothing |
| The stale words | Over the card's process line, in the card's own space | The process line is hidden while the node is stale |
| B804's server | A seventh fake server on port 8791, `scenario_stale.json`, so B801's one-mark count holds | One more process for `pixi run e2e` |
| `at` and an address switch | A click in the systems list or a pick in the header drops `at`: a time names an entry of one address's history | A shared link with `at` and another `on` opens live |
| `at` before the history arrives | The page keeps `at` in the URL until the `history` message names an entry, or none | A server with `--history 0` sends no `history` message, so its page keeps a stale `at` in the URL |
| How a replay's page knows it shows a recording | The server sends the file's own `recording` line after the `history` message; the page reads `recording` at schema 1 | None: no message type changes |
| What a replay's status bar names | The recording's address and start time, `replay: dds:71 recorded from 13:02:11 2026-11-30`, not the file name: the `recording` line holds none, and a new key would raise its schema | Two recordings of one address that start in the same second read alike on the page; the terminal's ready line names the file |
| A replay's first view | The last frame as the page's newest graph, labelled `replay:`, with no `live` button; a mark opens a past view as on a live page, and Esc returns to the last frame | None |
| How many frames a replay keeps | All of them: its history's count is the number of frames, not `--history` | A recording of more than 128 MB packed drops its oldest frames, as a live history does |
| `--record` and `--from` together, or `--from` with `--source` | Refused with one line and exit 2 | None |
| A zombie process | Not alive: `host.pid_alive` reads `/proc/PID/stat` and takes state `Z` as ended. S802 found it: a node killed by a parent that has not reaped it keeps `/proc/PID` | A process stopped in `D` or `T` state reads as alive, as ADR-091 says of SIGSTOP |
| A change on a service | Gets no mark and no words: the page draws no service ([ADR-021](../docs/decisions/ADR-021-default-view.md)), and it holds no copy of the parameter services | A service that comes or goes on a staying node shows only in `roslurk watch` |
| What a past view does with the live messages | The session drops each `rates` and `sample` message, and keeps the newest doctor message for the return to live; the doctor store shows the past findings, so no `silent` finding shows | A rates message in flight when the page returns to live is not lost: serve sends the next within 1 s |
| A socket state other than `live` in a past view | Returns to live with the lost-history line, as a close does: the history ends with its socket's hub | A `busy` reconnect also ends the past view |
| The older settings tests and the group `Timeline` | W201 lists the five fields' defaults; W507 finds the doctor fields last before the group `Timeline`; W224 lists the five fields outside `VIEW_FIELDS`. Each test keeps its id | None |

### Answered

| Question | Answer |
|---|---|
| Does elkjs run in Node for W13 and W14? | Yes, under Vitest (`skeleton` step 5). No Playwright fallback needed |
| Does the 10% stability bound hold on the 300-node fixture? | Not with ELK placing groups: 12.0%. With flow columns, yes: 3.0% ([ADR-042](../docs/decisions/ADR-042-flow-columns.md), Q1) |

## Decisions

- [ADR-001](../docs/decisions/ADR-001-observe-only.md): observe only; the page sends nothing to the backend, except `inspect` and `watch` from `inspect` (ADR-056).
- [ADR-002](../docs/decisions/ADR-002-cli-first.md): the CLI comes first; browser work paused after `skeleton` step 5.
- [ADR-004](../docs/decisions/ADR-004-fresh-code.md): fresh code, nothing copied from `ros2graph_explorer`.
- [ADR-005](../docs/decisions/ADR-005-spec-driven-docs.md): this docs layout.
- [ADR-007](../docs/decisions/ADR-007-wire-schema-boundary.md): the wire schema is the boundary to every reader.
- [ADR-008](../docs/decisions/ADR-008-full-snapshot-per-change.md): a full snapshot per change, at most one per 250 ms (R18).
- [ADR-009](../docs/decisions/ADR-009-node-id-is-full-name.md): a node id is its full name, so a restarted node keeps its place.
- [ADR-013](../docs/decisions/ADR-013-loopback-systems.md): systems bound to `lo` (H3 on b2, `--on 77:lo`).
- [ADR-014](../docs/decisions/ADR-014-aiohttp.md): `aiohttp` serves HTTP, WebSocket and files.
- [ADR-015](../docs/decisions/ADR-015-elk-and-react-flow.md): ELK.js, React Flow, TypeScript, Vite.
- [ADR-016](../docs/decisions/ADR-016-per-group-layout.md): each group laid out on its own, model order fixed.
- [ADR-017](../docs/decisions/ADR-017-proxy-edges.md): proxy edges between groups; superseded by ADR-042.
- [ADR-042](../docs/decisions/ADR-042-flow-columns.md): containers of groups stand in data-flow columns; only containers of nodes go to ELK (R30, R31).
- [ADR-018](../docs/decisions/ADR-018-readability-in-first-browser-slices.md): collapsed start over 30 nodes, bundles, focus fade in the `skeleton` and `clickable-graph` slices.
- [ADR-019](../docs/decisions/ADR-019-bundle-collapsed-ends.md): a topic with any collapsed end is bundled for all its pairs.
- [ADR-020](../docs/decisions/ADR-020-topic-drawing.md): edge for one-to-one, dot otherwise; the shape rule is the owner's (H4). Superseded by ADR-043; in force on the page until `readable-graph` step 2.
- [ADR-021](../docs/decisions/ADR-021-default-view.md): default view; services not drawn; infrastructure behind one toggle.
- [ADR-022](../docs/decisions/ADR-022-infrastructure-rule.md): the CLI's infrastructure rule extends the web rule.
- [ADR-023](../docs/decisions/ADR-023-expand-url-parameter.md): `expand=all` and `expand=none`.
- [ADR-024](../docs/decisions/ADR-024-playwright-installed-chrome.md): Playwright with the installed Chrome.
- [ADR-025](../docs/decisions/ADR-025-shared-fixtures.md): one Python generator for the fixtures both sides test against.
- [ADR-026](../docs/decisions/ADR-026-address-option.md): `--on ADDR` replaces `--domain` (R43, S7, H3).
- [ADR-027](../docs/decisions/ADR-027-no-saved-context.md): with no `--on`, `serve` follows `ROS_DOMAIN_ID` and `CYCLONEDDS_URI`.
- [ADR-029](../docs/decisions/ADR-029-ascii-output.md): ASCII program text in the terminal; it does not bind the page, which keeps `·` (Q2).
- [ADR-034](../docs/decisions/ADR-034-rates.md): rates come to the browser in the `inspect` slice.
- [ADR-043](../docs/decisions/ADR-043-port-cards.md): a node is a card with one row per topic; loose and bus topics get no line (R202 to R208). Supersedes ADR-020.
- [ADR-044](../docs/decisions/ADR-044-settings-frames-and-views.md): every look choice is a setting in the URL; frames by process, namespace or none; full and condensed views; highlight as the default focus (R201, R206, R207, R209, R214 to R219).
- [ADR-045](../docs/decisions/ADR-045-one-pass-for-small-views.md): one ELK pass for a card view of at most 150 lines; the flow columns above (R211, Q4).
- [ADR-046](../docs/decisions/ADR-046-open-with-the-url-settings.md): the page opens with the settings of the URL; R36's count goes if C202 stays under 2000 ms (Q5).
- [ADR-047](../docs/decisions/ADR-047-flow-columns-for-large-containers.md): a container with more than 150 lines of its own gets flow columns, not ELK (R30, R211, Q5).
- [ADR-049](../docs/decisions/ADR-049-tile-layout.md): the tile layout is the value `tiles` of a new setting `layout`, routed by our own channel router; `flow` stays the default (R225 to R229, Q11).
- [ADR-052](../docs/decisions/ADR-052-subscribe-to-named-topics.md): `serve` subscribes to the topics the page names, best effort, with no node, only while named (R311, R312).
- [ADR-053](../docs/decisions/ADR-053-decode-in-the-page.md): the page decodes with `@foxglove/rosmsg2-serialization`; the server forwards raw bytes (R314, R322).
- [ADR-054](../docs/decisions/ADR-054-definitions-install-bundle-paths.md): definitions from `--msgs` folders, a ROS install, then a bundled Jazzy set; a hash mismatch is not used (R315, R323, R324).
- [ADR-055](../docs/decisions/ADR-055-rate-budget.md): the topics in the canvas window, up to 5000 msg/s and 4 MB/s (R311, R316, R321).
- [ADR-056](../docs/decisions/ADR-056-page-names-topics-on-ws.md): the page sends `inspect` and `watch` on `/ws` (R19, R310, R320).
- [ADR-059](../docs/decisions/ADR-059-address-in-the-url.md): the URL names the address; one hub per address; one config per domain (R410 to R416, R417).
- [ADR-060](../docs/decisions/ADR-060-serve-opens-the-systems-list.md): `serve` with no `--on` opens the systems list (R417).
- [ADR-062](../docs/decisions/ADR-062-discovery-server-named-not-read.md): the list names a Discovery Server and the unread domains (R419).
- [ADR-123](../docs/decisions/ADR-123-serve-streams-the-scan-and-remembers-the-last-one.md), proposed: `GET /api/scan` streams the scan, `serve` remembers the last one, the list says its age (R1030 to R1036).
- [ADR-063](../docs/decisions/ADR-063-default-port-8767.md): port 8767 by default, proposed (R21, R425).
- [ADR-070](../docs/decisions/ADR-070-doctor-checks-and-severities.md): the checks and their severities (R518 to R523).
- [ADR-071](../docs/decisions/ADR-071-doctor-cli-first-then-page.md): the checks live once, in Python; `serve` sends the doctor message (R518, R519).
- [ADR-073](../docs/decisions/ADR-073-silence-by-flags-and-url.md): the URL's `check`, `skip` and `ignore`; the `ignore` button (R520, R524).
- [ADR-075](../docs/decisions/ADR-075-silent-check-in-the-page-only.md): the `silent` check on the page's own taps (R521).
- [ADR-087](../docs/decisions/ADR-087-history-in-memory-plus-a-named-file.md): `serve --record FILE` and `serve --from FILE`; no file by default (R811, R812).
- [ADR-088](../docs/decisions/ADR-088-history-lives-in-serve-as-packed-snapshots.md): each hub keeps packed snapshots; a late page gets the history (R807 to R809, R813).
- [ADR-090](../docs/decisions/ADR-090-a-past-view-freezes-the-live-parts.md): a past view freezes the live parts; the URL holds `at` (R815 to R819).
- [ADR-091](../docs/decisions/ADR-091-stale-by-pid-on-own-host.md): stale by PID on roslurk's own host (R810, R820).
- [ADR-131](../docs/decisions/ADR-131-topic-table-opens-with-its-own-filter.md), proposed: the table opens by default, with its own filter and a dragged height (R1045 to R1047).
- [ADR-132](../docs/decisions/ADR-132-theme-setting.md), proposed: the setting `theme` and its button (R1048).
- [ADR-133](../docs/decisions/ADR-133-a-mark-click-shows-that-marks-snapshot.md), proposed: a mark click shows the mark's own snapshot (R1049).
- Layout thresholds (300 ms collapsed, 2000 ms expanded, 10% moved): [../CONSTRAINTS.md](../CONSTRAINTS.md).
- Edge path style: a builder call, in Design, Interaction and look.
- [ADR-151](../docs/decisions/ADR-151-zenoh-in-the-server-and-the-page.md), proposed: a Zenoh address opens a hub as any other; its exclusive key is its full text (R1121 to R1124).
