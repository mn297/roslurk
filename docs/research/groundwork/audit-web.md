# Audit of the roslurk web page (`web/`): abstraction design

Date: 2026-11-24. Scope: `web/src`, `web/e2e`, web config, the TypeScript side of the wire. Read-only review.

Checks run, with their real output:

| Check | Result |
|---|---|
| `pixi run web-test` | `Test Files 18 passed (18)`, `Tests 131 passed (131)`, 11.08 s |
| `cd web && npx tsc --noEmit` | exit 0, no output |
| `npx tsc --noEmit --noUnusedLocals --noUnusedParameters` | 2 errors: `src/tileLayout.ts(212,26)` unused `view`; `e2e/cards.spec.ts(96,29)` unused `page` |
| Exports with no production use outside their own file (grep) | 77, of which about 25 are used by tests only |
| `web/dist/assets` | `elk-worker.min` 1.63 MB, `index` 600 kB, `index.esm` (the lazy Jazzy bundle) 58 kB, CSS 34 kB |
| Playwright e2e | not run (fixed ports), so every e2e statement below comes from reading the specs |

Terms. **Card view**: the `CardView` object that `buildCards` makes (cards, frames, boxes, lines). **Dot view**: the older
`View` object that `buildView` makes; the page no longer draws it. **Store**: a class outside React state that components
read through `useSyncExternalStore`. **Hook**: `window.__roslurk`, the object the browser tests read.

## 1. Verdict

The foundation is sound. The pure modules (`cards.ts`, `settings.ts`, `facts.ts`, `doctor.ts`, `channelRouter.ts`,
`decode.ts`) hold the rules, import no React, and carry 131 fast tests; the stores keep a 300-card page from redrawing
on each hover or rate. The weak part is the glue: `GraphPage` in `App.tsx`, `CardCanvas.tsx` and `InspectPanel.tsx` hold
the session, the layout scheduler and the decode pipeline inside React hooks, where only Playwright guards them and where
`timeline` and the plot must change them. The three changes that matter most:

1. Pull the session out of `GraphPage` into a hook-free object that owns the socket, the stores and the snapshots
   (W1). `timeline` needs a ring of snapshots and a "shown" snapshot; today there is one `useState`.
2. Put the wire in one module, and stop the page from hard-wiring names the server owns (W2, W3, W4). A new doctor check
   is dropped by the page today, with no error.
3. Remove the dot view and give the flow-column layout its own input type (W5). About 330 lines of non-test code and
   250 lines of tests describe a page that no longer exists, and a new reader meets them first (`view.ts`, `uiState.ts`).

## 2. Findings, ranked

Cost: S = hours, M = a day or two, L = more. Every finding is CONFIRMED by reading the cited lines unless marked
PLAUSIBLE.

### W1. `GraphPage` is the session, the URL writer and the deriver in one component
- **Status:** CONFIRMED. **Where:** `web/src/App.tsx:134-349`. **Category:** long component; state ownership.
- **What is wrong.** `GraphPage` makes 36 hook calls in lines 134 to 275. It opens the socket, owns four stores, parses
  and writes the URL, builds the view, computes the watch list, and picks the body. The snapshot is one value:
  ```ts
  const [snapshot, setSnapshot] = useState<Snapshot | null>(null)            // App.tsx:135
  const snapshotRef = useRef<Snapshot | null>(null)                          // App.tsx:136
  useLayoutEffect(() => doctor.setInput({ view, snapshot, filters: doctorUrl, settings }), [...])  // App.tsx:264
  ```
  The same snapshot then lives in three places (state, ref, `DoctorStore.input`), and the view in six (the memo,
  `LightStore.input`, `DoctorStore.input`, `latest.current` and `drawing` in the canvas, `lastWindow.current` in
  `App.tsx:239`). The canvas hands its drawn view and layout back up (`onWindow`, `CardCanvas.tsx:391-396`) so that
  `App.tsx:240-251` can compute `visibleTopics`. `DoctorStore` keeps only the latest doctor message
  (`doctor.ts:333`) and pairs it with whatever snapshot the page set last.
- **Proposed change.** A hook-free `GraphSession` class in `session.ts`: it calls `connect`, owns `RateStore`,
  `SampleStore`, `DoctorStore` and `PageRequests`, and keeps a ring of `{ snapshot, doctor, receivedAt }` with a `shown`
  pointer (live = the newest). `useGraphSession(on)` creates and stops it. `GraphPage` keeps only: settings, selection,
  fold, search, and the drawing. Move the watch list into the session (`session.setWindow(rect, view, layout)`).
- **Tests that guard it.** W16, W17, W303, W408, W404 (`connect`, `PageRequests`); W501, W504, W505 (`DoctorStore`);
  W305 (`visibleTopics`). The wiring itself: e2e B1, B2, B301 to B305, B402, B404, B408, B501 to B504 only. Write a Vitest test of
  `GraphSession` with the `FakeSocket` of `connection.test.ts` before moving code.
- **Cost:** M. **Risk:** medium; the effect order (`ask` after the socket effect, the two layout effects) is easy to
  break and only e2e sees it.
- **Unblocks:** `timeline` (ring, scrub, change events from two neighbours in the ring); the plot (a per-topic sample
  feed); a Zenoh graph next to the DDS graph (two sessions).
- **Wire note for the Python reviewer.** The `doctor` message carries no `seq` (`server.py:463-465`), and a snapshot
  carries no time. A ring needs both, or the page stamps arrival time and pairs by arrival order.

### W2. The wire boundary is spread over four files, and five server constants are copied by hand
- **Status:** CONFIRMED. **Where:** `wire.ts:1-57`, `messages.ts:15-82`, `doctor.ts:32-75`, `systems.ts:11-84`.
  **Category:** module boundary; duplication of a rule the Python side owns.
- **What is wrong.** `wire.ts` holds the snapshot only. `rates`, `definitions`, `sample`, `inspect` and `watch` sit in
  `messages.ts` beside two stateful classes; `doctor` sits in `doctor.ts`; `start`, `scan` and `refused` sit in
  `systems.ts`. Each file has its own `isObject` (`messages.ts:46`, `doctor.ts:58`, `systems.ts:64`).
  `connection.ts:2-5` imports guards from all four. Five constants copy Python values with no test that reads both sides
  (`grep "web/src" tests/*.py` finds nothing):
  ```ts
  const INFRA_TOPICS = new Set(['/rosout', '/parameter_events', '/clock', '/tf', '/tf_static'])  // view.ts:48; query.py:10
  export const CHECKS = ['reliability', 'durability', 'types', 'duplicate', ...] as const        // doctor.ts:17; doctor.py:14
  const QUIET_S = 5                                                                              // doctor.ts:30; budget.py:18
  export const WATCH_MAX = 1000                                                                  // messages.ts:11; messages.py:17
  `Listened ${String(scan.seconds)} s on 233 domains and ...`                                    // systems.ts:135; text.py:178
  ```
- **Proposed change.** One `wire.ts` (or a `wire/` folder) with every message type, every guard, one `isObject`, and one
  block of copied constants that names the Python line each comes from. Move `PageRequests` to `requests.ts` and
  `SampleStore` to `samples.ts`. Add one Python test that reads the TS constants with a regex and compares, or have
  `pixi run goldens` write a `wire_constants.json` that both sides load.
- **Tests that guard it.** W1, W16, W304, W404, W501 (guards). Pure moves: tsc is the guard.
- **Cost:** S for the moves, S for the parity test. **Risk:** low.
- **Unblocks:** change-event shapes shared with `trace`; `timeline` messages; fits ADR-007 (the wire schema is the
  boundary) better than today.

### W3. A doctor check the page does not know is dropped, and the page infers the subject's kind from the check's name
- **Status:** CONFIRMED (read, not run). **Where:** `doctor.ts:17-20, 87-95, 167-168, 181-189, 280-286`,
  `DoctorPanel.tsx:21`. **Category:** rule duplicated from Python; wrong coupling.
- **What is wrong.** The checks shown are a filter of the page's own list:
  ```ts
  checks: PAGE_CHECKS.filter((check) => (DEFAULT_ON.has(check) || added.has(check)) && !skipped.has(check)),  // doctor.ts:92
  on.has(finding.check) &&                                                                                   // doctor.ts:185
  ```
  A finding of a check added to `doctor.py` and not to `doctor.ts:17` never shows, even with `?check=<name>`. The message
  already carries `checks` (`doctor.ts:49`); the page never reads it, nor `counts`, nor `hidden`. Three places decide
  "is the subject a node or a topic" from the check name:
  ```ts
  finding.check === 'duplicate' ? hasHiddenSegment(finding.subject) : isInfraTopic(finding.subject)   // doctor.ts:168
  if (finding.check === 'duplicate') mark('node:' + finding.subject, finding.severity)                // doctor.ts:282
  finding.check === 'duplicate' ? 'node:' + finding.subject : linkId('topic', finding.subject)         // DoctorPanel.tsx:21
  ```
- **Proposed change.** Take the check list from `message.checks` plus `silent`; keep only "off by default" (`dead-end`)
  as page knowledge. One `subjectKind(finding)` function, used by all three places. Better: the finding carries
  `subject_kind` on the wire, and a mark rule (`ends`, `title`, `topic rows`) so a new check needs no page edit.
- **Constraint.** `spec/SPEC-web.md:1875` says "an unknown check name is dropped". Update the spec first (AGENTS.md).
  A `subject_kind` field is a wire change: SPEC-snapshot and SPEC-doctor first.
- **Tests that guard it.** W502, W505, W501; e2e B501 to B504. W502's title names the rule to change.
- **Cost:** S for the page; S more with the wire field. **Risk:** low.
- **Unblocks:** more doctor checks and marks.

### W4. The id grammar is parsed in five places, and a row does not say whether it is a topic or an action
- **Status:** CONFIRMED. **Where:** `cards.ts:202-205, 598-619`, `uiState.ts:65-72, 97-123`, `facts.ts:101-108, 203-250`,
  `doctor.ts:260, 282`, `DoctorPanel.tsx:21`. **Category:** missing abstraction.
- **What is wrong.** Ids are strings (`node:/a`, `proc:<guid>`, `pg:<guid>`, `ns:/a`, `<card>|<side>|<name>`,
  `link:<kind>:<name>`, `line:...`). `linkId` and `rowId` build two of them; every reader takes them apart by hand:
  ```ts
  if (selected.includes('|')) return topicsLit(view, new Set([selected.split('|')[2]]))   // cards.ts:608
  if (id.startsWith('link:')) names.add(id.slice(id.indexOf(':', 5) + 1))                 // uiState.ts:68
  const [cardId, side, name] = selected.split('|') // a row id: "<card id>|<side>|<topic>" // facts.ts:211
  ```
  `Row` (`cards.ts:17-27`) has no `kind`, and neither has a row id. Three heuristics fill the gap: "a topic and an action
  of one name light together" (`uiState.ts:65`), "a row names a topic when the view's entry of that topic ends on the
  row's card; else the action" (`facts.ts:214`), and `typesOf(topic, null)`, which tries the topic first
  (`uiState.ts:103-107, 120`).
- **Proposed change.** `ids.ts`: one constructor per id kind and `parseId(id)` that returns a tagged union. Add
  `kind: 'topic' | 'action'` to `Row`. Step 1 changes no id text, so no test string changes. Step 2 (optional) puts the
  kind into the row id and removes the three heuristics.
- **Tests that guard it.** W212, W216, W217, W218, W222 (lighting and selection text); W313, W314 (`panelFacts`); W505
  (marks). All pure and fast.
- **Cost:** M. **Risk:** low for step 1; step 2 changes ids that W212, W222 and W313 spell out.
- **Unblocks:** services drawn as edges (a third kind in every union: `Link.kind`, `LinkText.kind`, `Line.kind`,
  `TopicEntry.kind`); change events that name a subject; new doctor marks.

### W5. The dot view is dead, and the live flow-column layout still takes its type
- **Status:** CONFIRMED. **Where:** `view.ts:11-32, 81-236`, `topicShape.ts:1-12`, `uiState.ts:42-45, 125-210`,
  `cards.ts:647-658` (`matchTopics`), `layout.ts:100-170, 236-239`, `cardLayout.ts:221-231`. **Category:** dead code;
  misleading names.
- **What is wrong.** The file says so itself:
  ```ts
  // `expandedSet`, `focusSet`, `selectionText` and `spreadLabels` belong to the dot view; the card page does not use
  // them, and they stay as tested code beside `buildView`.                                   // uiState.ts:4-6
  ```
  `buildView`, `allGroupIds`, `topicShape`, the four `uiState` functions, `matchTopics` and `layoutKey` have no
  production caller (grep). `view.ts` also holds live code (`OrderRegistry`, `hasHiddenSegment`, `isInfraTopic`,
  `prefixes`, `sourceLabel`, `visibleCounts`), so a reader cannot skip the file. `layoutView` is live as the large-view
  path, and `cardLayout.ts` feeds it a made-up dot view:
  ```ts
  ...view.frames.map((f) => ({ id: f.id, kind: 'group' as const, parent: f.parent, label: f.label, collapsed: false, count: 0, width: 0, height: 0 })),  // cardLayout.ts:224
  edges: view.lines.map((l) => ({ id: l.id, kind: 'topic' as const, source: l.source, target: l.target, names: [], label: '' })),                        // cardLayout.ts:229
  ```
  No card view has a `dot`, so the lane code of `placeInColumns` (`layout.ts:102-104, 111-114, 123-129, 152-167`) never
  runs on the page.
- **Proposed change.** (1) Give `layoutView` its own input: `{ nodes: { id, parent, width, height, container }[],
  edges: { id, source, target }[] }`, and drop the lanes. (2) Move the live helpers to `names.ts` (the name rules) and
  `order.ts` (`OrderRegistry`). (3) Delete the dot view, `topicShape.ts`, `matchTopics`, `layoutKey`.
- **Constraint.** CONSTRAINTS.md forbids deleted tests without an Exceptions entry. W1 to W4, W10 to W12, W18, W19, W22,
  W23 and the `matchTopics` half of W214 go; W13 to W15 need a new input. The Exceptions rows go in their own commit, as
  W5 to W9 and W20 did. The "Measured" table cites W14 (3.0%); C204 measures the same rule on cards (2.7%), so re-feed
  W13 and W14 from a card view and keep their ids. W1 (`isSnapshot`) and W21 (`sourceLabel`, `visibleCounts`) test live
  code and stay.
- **Tests that guard it.** C204, W211 (the large path through `layoutView`); tsc for the moves.
- **Cost:** M. **Risk:** low.
- **Eases:** every feature, and the first hour of a new developer.

### W6. `CardCanvas.tsx` holds six jobs; its layout scheduler has no unit test and remembers one layout
- **Status:** CONFIRMED. **Where:** `CardCanvas.tsx:27-61` (hook), `116-232` (node components), `234-310` (line and
  arrowheads), `314-350` (mini-map), `383-465` (scheduler, start zoom, window report). **Category:** long component;
  untested logic.
- **What is wrong.** The rule "one layout at a time, the newest view wins, an unchanged key reuses the last layout, a
  failed key is not retried" lives in six refs and a recursive callback:
  ```ts
  const last = useRef<{ key: string; layout: CardLayout; ms: number } | null>(null)   // CardCanvas.tsx:398
  if (last.current?.key === key) {                                                    // CardCanvas.tsx:408
  ...finally(() => { running.current = false; schedule() })                           // CardCanvas.tsx:425-428
  ```
  Vitest never runs it (`vite.config.ts:9` includes `src/**/*.test.ts` only). The cache holds one entry, so a scrub
  between two past snapshots runs ELK again on each step. The dispatch between `layoutCards` and `layoutTiles` sits here
  (`CardCanvas.tsx:415`) while the key that names the choice sits in `cardLayout.ts:260`.
- **Proposed change.** `layoutScheduler.ts`: a class `submit(job)`, `onDrawn(callback)`, with a small LRU by
  `cardLayoutKey` and a visible failure state; test it in Vitest with a fake layout function and fake timers. One
  `layoutFor(view, { density, layout }, elk)` in the layout module. Then split the file: `canvasNodes.tsx`,
  `LineEdge.tsx`, `MiniNode.tsx`, `CardCanvas.tsx` (React Flow and the wiring).
- **Tests that guard it.** None in Vitest today. e2e: B2 (viewport stays), B203, B301 and B304 (`layouts` unchanged by a click
  or a rate), C3, C4, C201, C202. Write the scheduler test first.
- **Cost:** M. **Risk:** medium; e2e is the only guard for the drawing.
- **Unblocks:** `timeline` (cheap scrub); any new mark on a row or card.

### W7. The decode pipeline lives in React hooks, runs twice per topic, and the sample store keeps one sample
- **Status:** CONFIRMED. **Where:** `InspectPanel.tsx:59-84, 90-131, 166-190`, `messages.ts:125-157`.
  **Category:** component that fetches, derives and draws; fitness for the plot.
- **What is wrong.** `useDefinition` picks and hash-checks a definition inside an effect. Two blocks call it for the
  same topic, each with its own state and its own `typeHash` run:
  ```ts
  const choice = useDefinition(type, hash, shown !== undefined)               // InspectPanel.tsx:97  (MessageBlock)
  const choice = useDefinition(type, newest?.header.type_hash ?? null, true)  // InspectPanel.tsx:170 (TypeBlock)
  ```
  Decoding happens in a `useMemo` during render (`InspectPanel.tsx:99-102`). `SampleStore` keeps the newest sample per
  topic, wakes every listener for every topic, and never drops a topic:
  ```ts
  this.latestByTopic.set(sample.header.topic, sample)   // messages.ts:134
  this.notify()                                         // messages.ts:135
  ```
  A plot needs each sample decoded once, outside render, into a ring per plotted field.
- **Proposed change.** `definitionStore.ts`: `pick(type, hash)` cached by `type|hash|source|announced`, one promise per
  key, read by both blocks. `samples.ts`: `subscribe(topic, listener)` per topic, and drop a topic when the page stops
  asking for it. A `decodedFeed(topic)` that decodes each sample once; the message block and the plot both read it.
  Split `InspectPanel.tsx` into `inspect/` (`MessageBlock`, `TypeBlock`, the fact blocks).
- **Tests that guard it.** W306 to W308, W317 (decode and pick); W309 (`messageView`); W316 (`typeTree`); W304 (frames).
  The hooks: e2e B302, B303, B306, B310 only.
- **Cost:** M. **Risk:** medium.
- **Unblocks:** the plot of numeric fields over time.
- **Wire notes for the Python reviewer.** `serve` sends at most 10 samples a second to a page (`server.py:50`,
  `SAMPLE_SECONDS = 0.1`), and the sample header has `received` (a count) and no time (`messages.py:86-93`). "Fed by
  every sample" needs a batch frame or a time stamp per sample.

### W8. The URL has three owners and five writers, and a settings change drops every key not on a fixed list
- **Status:** CONFIRMED. **Where:** `settings.ts:70, 87-112`, `systems.ts:170-202`, `doctor.ts:78-95, 291-298`,
  `App.tsx:47-50, 58, 92, 102, 141, 151, 196-197, 210`, `SystemsList.tsx:19`. **Category:** state ownership.
- **What is wrong.** Three modules each parse a part of `location.search`, and `App.tsx` composes the URL by hand five
  times (`${location.pathname}${...}${location.hash}`). `GraphPage` keeps three parsed copies (`place`, `settings`,
  `doctorUrl`). `withSettings`, which writes settings, lives in the systems-list module and keeps a closed list:
  ```ts
  for (const key of ['on', 'systems', ...DOCTOR_PARAMS]) {      // systems.ts:198
    for (const value of old.getAll(key)) params.append(key, value)
  ```
  A new key (a timeline position, the plotted fields) vanishes at the first settings change unless someone adds it here.
  `queryText` exists twice (`systems.ts:170-173`, `doctor.ts:296-297`).
- **Proposed change.** `url.ts` owns the query: `readPage(query)` gives `{ on, systems, settings, doctor }`;
  `writePage(query, patch)` rewrites the settings keys and keeps the rest; `pushQuery` and `replaceQuery` wrap
  `history`. `settings.ts` keeps `CHOICES`, `DEFAULTS` and the types.
- **Constraint.** `spec/SPEC-web.md:2882` states "`expand` and unknown keys leave on the first change". Keeping unknown
  keys changes that rule: spec first. The move alone (one module, the same list) changes no behaviour.
- **Tests that guard it.** W201, W219, W225, W311, W315, W507 (settings); W405 (`withAddress`, `withPanel`,
  `withSettings`); W502, W506 (doctor lists). e2e B203, B402, B408, B409.
- **Cost:** S to M. **Risk:** low.
- **Unblocks:** `timeline` (scrub position in the URL, ADR-059 style), the plot (plotted fields in the URL).

### W9. "Which card does this endpoint sit on, and what stands for that card" is derived three times
- **Status:** CONFIRMED. **Where:** `cards.ts:242-251, 367`, `doctor.ts:260-273`, `facts.ts:101-108`.
  **Category:** duplication of a derivation.
- **What is wrong.** `buildCards` knows the card of each endpoint and the folded frame that stands for each card, and
  throws both away. Two other modules rebuild them from the id grammar:
  ```ts
  const cardOf = (end: Endpoint) => (end.node === null ? 'proc:' + end.participant : 'node:' + end.node)   // doctor.ts:260
  const card = node === null ? 'proc:' + participant : 'node:' + node.id                                   // facts.ts:102
  const candidates = ['pg:' + owner, ...(node === null ? [] : prefixes(node.namespace).map((ns) => 'ns:' + ns))]  // facts.ts:106
  ```
  `facts.ts:86-95, 110-113, 190-195` also repeats the hidden-node and infrastructure filters of `cards.ts:232, 265, 276`.
- **Proposed change.** `CardView` carries an index: `cardOfEndpoint: Map<endpoint id, card id>` and
  `drawnAs: Map<card id, card or box id | null>`. `markedIds`, `standIn` and the panel entries read it.
- **Tests that guard it.** W505 (marks), W313, W314 (`standIn`), W220 (`TopicEntry.ends`), W224 (the view stays equal
  for outside settings; the index must not break that).
- **Cost:** S to M. **Risk:** low; note that `cardLayoutKey` must ignore the index.
- **Unblocks:** more doctor marks; marks on a folded box (today "a row inside a folded frame gets no mark",
  `doctor.ts:251-252`); change events drawn on the canvas.

### W10. `buildCards` scans the snapshot twice per view, and `cards.ts` holds six concerns in 692 lines
- **Status:** CONFIRMED. **Where:** `App.tsx:219-220`, `cards.ts:230-318, 332-572, 574-692`. **Category:** boundary.
- **What is wrong.**
  ```ts
  const folded = foldedSet(allFrameIds(snapshot, viewSettings), viewSettings.view, toggled)   // App.tsx:219  -> scan()
  return buildCards(snapshot, viewSettings, folded, order, colours)                           // App.tsx:220  -> scan() again
  ```
  The cost is small (W210 records 10.5 ms for one `buildCards` on the 300-node fixture), so this is a shape problem, not
  a speed problem: the caller must know to call three functions in order. The file holds the view types, the build, the
  pixel sizes, the colour registry, the table order, the lighting sets and the legend. `buildCards` itself runs 240
  lines.
- **Proposed change.** `buildCards(snapshot, settings, toggled, order, colours)` folds inside, from one scan. Split:
  `cards.ts` (types and build), `lit.ts` (`litSet`, `searchSet`, plus `lightState` and `lightClass` from `uiState.ts`),
  `legend.ts`, `topicRows.ts` (`tableRows`). Cut `buildCards` into `buildLines`, `buildRows`, `buildBoxes`.
- **Tests that guard it.** W202 to W210, W212, W213, W216, W220 to W222, W224, W508. Strong.
- **Cost:** M. **Risk:** low.
- **Eases:** services as edges; new row marks.

### W11. A card's geometry is written twice in TypeScript and a third time in CSS
- **Status:** CONFIRMED. **Where:** `cards.ts:124-128, 186-191, 489-500, 523-524, 546-547`, `cardLayout.ts:26-33, 67-72,
  84-91`. **Category:** duplication.
- **What is wrong.** The height of a card and the place of its rows use the same numbers under different names:
  ```ts
  const body = rows.length === 0 ? 0 : 12 + rows.length * rowPx + (inRows.length && outRows.length ? 5 : 0) + 4   // cards.ts:496
  const ROWS_TOP = 8 // px from the header to the first row, and from the last row to the card's foot             // cardLayout.ts:26
  const BLOCK_GAP = 5 // px between the in rows and the out rows                                                  // cardLayout.ts:27
  ```
  `12 + 4` is `2 * ROWS_TOP`, and `5` is `BLOCK_GAP`. Widths add bare `34`, `20`, `30`, `110`, `24`. The mini-map and
  panel sizes appear as numbers in `CardCanvas.tsx:314`, `InspectPanel.tsx:21`, the comments of `settings.ts:47, 49`, and
  the labels of `SettingsPanel.tsx:81-86`.
- **Proposed change.** `cardGeometry.ts`: the named constants, `cardSize`, `boxSize`, `quietSize`, `rowCentres`,
  `rowWidth`. `cards.ts` and `cardLayout.ts` import it. Build the settings labels from `MINIMAP_PX` and `PANEL_PX`.
- **Tests that guard it.** W210 (sizes at 6.82 px per character), W211 (`checkLayout` uses `rowCentres`), W312.
- **Cost:** S. **Risk:** low.
- **Eases:** any new mark that changes a row's width (doctor marks, a plot mark, a "gone" mark from `timeline`).

### W12. Four copies of "page position of an element", and the two ELK layouts repeat their glue
- **Status:** CONFIRMED. **Where:** `watch.ts:28-42`, `cardLayout.ts:96-100, 232-243`, `tileLayout.ts:243-253, 284-289`,
  `cardLayout.test.ts:21-39`; `cardLayout.ts:143-152, 193-196, 210-217` against `tileLayout.ts:134-142, 177-180, 192-203`.
  **Category:** duplication.
- **What is wrong.** `CardLayout.rects` are relative to the parent frame (`cardLayout.ts:20`), so each reader walks the
  parents again. The test file has its own copy of the production walk. Both layouts convert ELK sections to points and
  drop repeats with the same line:
  ```ts
  points: points.filter((p, i) => i === 0 || p.x !== points[i - 1].x || p.y !== points[i - 1].y),   // cardLayout.ts:214
  const points = raw.filter((p, i) => i === 0 || p.x !== raw[i - 1].x || p.y !== raw[i - 1].y)       // tileLayout.ts:136
  ```
- **Proposed change.** Export `pageRects(view, layout)` from the layout module; `watch.ts`, the two layouts and the tests
  use it. `elkGlue.ts`: `LAYERED_OPTIONS`, `routeOf(edge)`, `nameLabel(line)`, `rectOf(node)`.
- **Tests that guard it.** W211, W215, W226 to W229, W305.
- **Cost:** S. **Risk:** low.

### W13. Four hand-written stores, two paths to the rate store, and a pushed copy of the rates
- **Status:** CONFIRMED. **Where:** `lights.ts:25-30`, `rates.ts:69-74`, `messages.ts:147-156`, `doctor.ts:366-371`;
  `App.tsx:164-165, 236, 309-311`; `InspectPanel.tsx:23, 36, 91`. **Category:** duplication; state ownership.
- **What is wrong.** Each store repeats `listeners`, `subscribe` and the notify loop. Three stores reach components by
  context; `SampleStore` goes by prop, and `RateStore` goes both ways:
  ```ts
  const live = useMemo(() => ({ rates, samples, settings }), [rates, samples, settings])   // App.tsx:236
  <Rates.Provider value={rates}>                                                            // App.tsx:309
  ```
  The page copies each rates message into the doctor store by hand (`doctor.setRates(message.topics)`, `App.tsx:165`).
- **Proposed change.** A 10-line `Emitter` base class. One `Session` context that gives all four stores (with W1).
  `DoctorStore` subscribes to `RateStore` itself.
- **Tests that guard it.** W310, W314, W501, W504, W505.
- **Cost:** S. **Risk:** low.

### W14. No fast test reaches the 2353 lines of `.tsx`
- **Status:** CONFIRMED. **Where:** `web/vite.config.ts:8-11`, `web/package.json:12-20`. **Category:** tests.
- **What is wrong.**
  ```ts
  include: ['src/**/*.test.ts'], // keeps vitest away from the Playwright files in e2e/    // vite.config.ts:9
  ```
  There is no DOM test environment. The effect order in `GraphPage`, the scheduler, `useDefinition`, `useScan`, the
  address picker's keys and the resize handle's pointer logic have only the Playwright tests (61 `test(` calls), which need five servers
  on fixed ports and one worker. A refactor of W1, W6 or W7 gets feedback in minutes, not seconds.
- **Proposed change.** First choice: move logic out of components into hook-free modules and test those (W1, W6, W7).
  Second, if the owner accepts two dev dependencies: `jsdom` and `@testing-library/react` for about ten component tests
  (the picker, the handle, the settings panel's field list, the inspect panel on fixed facts).
- **Cost:** M. **Risk:** none to the product.
- **Eases:** every later step of this list.

### W15. The e2e specs repeat their helpers, name ports twice, lean on class names, and rewrite tracked screenshots
- **Status:** CONFIRMED by reading; e2e not run. **Where:** `e2e/live.spec.ts:5-6`, `interaction.spec.ts:6-7, 82-97`,
  `cards.spec.ts:6-7`, `inspect.spec.ts:4-5, 196-220`, `doctor.spec.ts:7-8, 35-60`, `systems.spec.ts:5, 124-134`,
  `e2e/servers.ts:2-6`, `playwright.config.ts:19-25`. **Category:** tests.
- **What is wrong.** `hook` and `drawn` are defined in each spec, with two meanings of "drawn":
  ```ts
  const drawnWithNodes = (page: Page) => page.waitForFunction(() => (window.__roslurk?.cards ?? 0) > 0)                                       // live.spec.ts:6
  const drawnWithNodes = (page: Page) => page.waitForFunction(() => (window.__roslurk?.cards ?? 0) + (window.__roslurk?.boxes ?? 0) > 0)   // interaction.spec.ts:7
  ```
  Ports 8794 to 8799 are typed in `servers.ts` and again in `playwright.config.ts`. The specs match the page's CSS classes 46 times
  (`roslurk-lit` 18, `roslurk-selected` 9, `faded` 8, `roslurk-row-type` 3, eight others once each), so a class rename breaks tests that check behaviour.
  Four specs write PNG files into `docs/shots/`, which git tracks (20 files), on every run.
- **Proposed change.** `e2e/helpers.ts` (`hook`, `drawn`, `card`, `row`, `select`). One table of servers that both files
  read. Write screenshots under `test-results/` unless `SHOTS=1`. Optional, with a spec change: `data-lit` and
  `data-selected` attributes for the tests.
- **Cost:** S. **Risk:** low; needs one e2e run to confirm.

### W16. The test hook lives in the canvas, so the inspect panel imports the canvas
- **Status:** CONFIRMED. **Where:** `CardCanvas.tsx:27-61, 448-459`, `InspectPanel.tsx:10, 107`,
  `App.tsx:16, 41, 166, 172, 187-192, 298`. **Category:** module boundary.
- **What is wrong.**
  ```ts
  import { patchHook } from './CardCanvas'          // InspectPanel.tsx:10
  import { CardCanvas, patchHook } from './CardCanvas'   // App.tsx:16
  ```
  A side panel depends on the module that starts the ELK worker. Three files write the hook, one with a second writing
  style (`window.__roslurk = { ...window.__roslurk, ...}`, `CardCanvas.tsx:448`). `loadedAt` travels as a prop through
  two components only to land in the hook. One global also assumes one graph per page.
- **Proposed change.** `testHook.ts`: the `RoslurkHook` type, `patchHook`, `loadedAt`. The first, smallest step.
- **Tests that guard it.** tsc; every e2e spec reads the hook.
- **Cost:** S. **Risk:** low.

### W17. The 5 s of "silent" is typed into two page texts
- **Status:** CONFIRMED. **Where:** `doctor.ts:30, 216`, `rates.ts:32`. **Category:** rule owned by Python.
- **What is wrong.**
  ```ts
  const QUIET_S = 5 // s, the time with no message after which serve reports a tapped topic `silent`   // doctor.ts:30
  silent: { text: '0 Hz', title: 'no message in the last 5 s' },                                       // rates.ts:32
  ```
  The server decides (`budget.py:18`, `QUIET_SECONDS = 5.0`). When "`silent` read sooner" changes that number, both texts
  lie.
- **Proposed change.** The `rates` message carries `quiet_s` (wire change: SPEC-snapshot first; note for the Python
  reviewer). Until then, one exported constant in the wire module (W2), used by both texts.
- **Tests that guard it.** W310, W503; e2e B504 (times the 5 s).
- **Cost:** S. **Risk:** low. **Unblocks:** `silent` read sooner.

### W18. Names that mislead or that mean two things
- **Status:** CONFIRMED. **Category:** naming. **Cost:** S each, M together. **Risk:** low; tsc guards renames, and
  `spec/SPEC-web.md:150-200` names files and exports, so the spec's file table changes with them.

| Name | Where | Problem | Proposed |
|---|---|---|---|
| `window` as a parameter | `watch.ts:22`, `App.tsx:247`, `uiState.ts:28` | shadows the browser's `window` | `canvasWindow`, `viewRect` |
| `Rates`, `Doctor` | `rates.ts:78`, `doctor.ts:398` against `messages.ts:17`, `doctor.ts:45` | a context and a message share a word; `rates.ts:9` imports `Rates as RatesMessage` | `RatesContext`, `DoctorContext` |
| `Actions` | `CardCanvas.tsx:82`, `InspectPanel.tsx:262`, `wire.ts:29` | canvas callbacks, a list component, a ROS action | `CanvasActions`, `ActionList` |
| `Box` | `cards.ts:51`, `layout.ts:36`; `Rect` in `cardLayout.ts:16` | a folded frame and a rectangle; two names for a rectangle | keep `Box` for the folded frame, `Rect` for rectangles |
| `Side` | `panels.ts:8`, `tileLayout.ts:24` | left or right; in or out | `PanelSide`, `PortSide` |
| `view` | `settings.ts:11`, `CardView`, `View`, `DoctorView`, `data-view-id` | five meanings | `View` goes with W5; `DoctorView` to `DoctorShown` |
| `topics`, `Row.topic` | `cards.ts:108, 18` | hold actions too; the code's word is "link" | `CardView.links`, `Row.name` |
| `panel` | `App.tsx:107` (systems list), `settings.ts:48` (inspect), `panels.ts` (widths) | three things | `showSystems`, keep `panel*` for inspect, `sidePanels.ts` |
| `selected`, `selection`, `shown` | `App.tsx:144, 226, 227`; `doctor.ts:337` | id, text, id-if-still-there; `shown` also means the doctor's findings | `selectedId`, `selectionText`, `liveSelectedId` |
| `uiState.ts` | whole file | holds no state: three pure rule sets | split by W5 and W10 |
| `MoreHandlers`, `connect(url, onSnapshot, onState, WebSocketImpl, more)` | `connection.ts:24, 44-50` | "more" records history; the page must pass `WebSocket` to reach the fifth argument (`App.tsx:161`) | `connect(url, handlers, { WebSocketImpl })` |
| `group-toggle` | `CardCanvas.tsx:96` | the code's word is "frame" | `frame-toggle` (changes e2e) |

### W19. Small helpers copied between files
- **Status:** CONFIRMED. **Category:** duplication. **Cost:** S. **Risk:** low.
- `compare`: `cards.ts:182`, `doctor.ts:164`, `facts.ts:66`, and inline in `watch.ts:59`, `systems.ts:95`,
  `tileLayout.ts:312`, `channelRouter.ts:62`.
- `plural`, with two signatures: `cards.ts:192`, `InspectPanel.tsx:31`, `StatusBar.tsx:10`, `DoctorPanel.tsx:12`.
- `lastSegment`: `cards.ts:183`, `view.ts:57`. `PALETTE_SIZE`: `cards.ts:123`, `CardCanvas.tsx:65`.
- `long` and `TIME_TYPES`: `decode.ts:29, 120` and `typeTree.ts:22, 26`.
- A process as text, four ways: `cards.ts:212-215`, `systems.ts:87-90`, `view.ts:142`, `InspectPanel.tsx:239`
  (`` `${p.name} · pid ${p.pid}` ``, which is `processLine`).
- **Proposed change.** `text.ts` (`compare`, `plural`, `lastSegment`); export `long` and `TIME_TYPES` from `decode.ts`;
  `ProcessFacts` carries the ready `line`.

### W20. No tool checks unused code or hook dependencies, and one import has no declared dependency
- **Status:** CONFIRMED. **Where:** `web/tsconfig.json:2-11`, `web/package.json:12-29`, `decode.ts:8`, `typeTree.ts:8`,
  `App.tsx:216`, `InspectPanel.tsx:80`. **Category:** tooling; dependency.
- **What is wrong.** `tsconfig.json` sets `strict` and no unused-code flag; with both flags on, tsc reports two errors
  (table at the top). There is no linter. Two effects leave values out of their dependency lists on purpose, and
  nothing tells those from an accident:
  ```ts
  const viewSettings = useMemo(() => settings, [viewKey])   // App.tsx:216
  }, [key, ready])                                          // InspectPanel.tsx:80
  ```
  `@foxglove/message-definition` is imported for types in two files, and `package.json` does not list it; it resolves
  only because `@foxglove/rosmsg` depends on it.
- **Proposed change.** Turn on `noUnusedLocals` and `noUnusedParameters` (two fixes). Add
  `@foxglove/message-definition` to `devDependencies` at the version `@foxglove/rosmsg` pins (0.5.0). Later, if the owner
  accepts the dependency: ESLint with `react-hooks`, and a line comment on the two deliberate cases (a plain comment, not
  a suppression of the kind CONSTRAINTS.md forbids; an `eslint-disable` line would need the owner's ruling).
- **Cost:** S. **Risk:** low.

### W21. Tests sit beside the wrong module, and five test files carry the same builders
- **Status:** CONFIRMED. **Category:** tests. **Cost:** S. **Risk:** none; ids stay.
- `tileLayout.ts` (375 lines) and `lights.ts` have no test file. The tile tests are W226 to W229, C209 and C210 in
  `cardLayout.test.ts:250-361`. The only test of `LightStore` is the second W314, in `facts.test.ts:182`.
- W404 tests `connect` from `systems.test.ts:69`. W1 tests `isSnapshot` from `view.test.ts:17`. W508 tests
  `DoctorStore` and `layoutCards` from `cards.test.ts:529`. W312 tests `RateStore` from `cardLayout.test.ts:362`.
- `settingsWith` and `build` are redefined in `cards.test.ts:14-16`, `cardLayout.test.ts:15-18`, `facts.test.ts:10-12`,
  `doctor.test.ts:39`, each with another signature.
- **Proposed change.** Move each test to the file of the module it calls, keep the id in the name. Put `settingsWith`
  and one `buildView(snapshot, patch)` in `testFixtures.ts`.

### W22. Two tests count the settings, in two suites
- **Status:** CONFIRMED. **Where:** `settings.test.ts:5-17`, `e2e/cards.spec.ts:61`. **Category:** tests that break on a
  harmless change.
- **What is wrong.**
  ```ts
  expect(Object.keys(DEFAULTS)).toHaveLength(52)   // settings.test.ts:17
  expect(fields).toBe(52) // every field of the settings table, the four of the Doctor group included   // cards.spec.ts:61
  ```
  Each new setting (the plot and `timeline` will add some) edits both, plus the literal list of W224
  (`cards.test.ts:511-516`). W201's full literal and W224's list are real guards: they force a choice per field. The two
  bare counts add nothing to them.
- **Proposed change.** Keep W201's literal and W224's list. Drop the two counts, or make the e2e compare the panel's
  fields with the `CHOICES` keys.
- **Cost:** S. **Risk:** none.

### W23. `npm run dev` proxies to port 8765; `serve` listens on 8767
- **Status:** CONFIRMED (numbers read; dev server not run). **Where:** `web/vite.config.ts:3`,
  `src/roslurk/cli.py:124`, `spec/SPEC-web.md:137`. **Category:** config.
- **What is wrong.**
  ```ts
  const backend = 'http://127.0.0.1:8765'   // vite.config.ts:3
  ```
  `cli.py:125` says "default 8767; foxglove_bridge takes 8765". The spec already warns that the proxy "likely reaches
  foxglove, not roslurk (inferred, not checked)". A new developer who runs `roslurk serve` and `npm run dev` gets no
  graph.
- **Proposed change.** 8767 in `vite.config.ts`, or read `ROSLURK_PORT`. Update `SPEC-web.md:137` first.
- **Cost:** S. **Risk:** none.

### W24. A setting's group lives only in the settings panel
- **Status:** CONFIRMED. **Where:** `settings.ts:10-63`, `SettingsPanel.tsx:13-118`, `cards.ts:112-120`,
  `cardLayout.test.ts:375`. **Category:** abstraction.
- **What is wrong.** `Settings` is 52 flat fields. `LABELS` is a `Record<Field, Label>`, so tsc catches a missing label.
  `GROUPS` is a plain list, so a field left out of it is never drawn, with no type error. Code that wants "the inspect
  settings" filters by name: `f.startsWith('panel') || f === 'msgView' || f === 'arrayCap' || f === 'tableRate'`
  (`cardLayout.test.ts:375`).
- **Proposed change.** One Vitest test: every field is in exactly one group. Or move the group next to the values in
  `settings.ts`. Do not nest the `Settings` object: the flat form maps one to one onto URL keys (ADR-046).
- **Cost:** S. **Risk:** none.

### W25. A failed layout leaves the canvas as it was, with only a console line
- **Status:** PLAUSIBLE (read; no failure triggered). **Where:** `CardCanvas.tsx:412, 421-424`. **Category:** error path.
- **What is wrong.**
  ```ts
  failedKey.current = key // Retrying the same view would fail the same way.   // CardCanvas.tsx:422
  console.error('roslurk: layout failed', error)                               // CardCanvas.tsx:423
  ```
  The status bar still reads `live`, and the canvas shows the last drawing or nothing.
- **Proposed change.** The scheduler of W6 exposes the failure; the status bar says `layout failed`.
- **Cost:** S, inside W6. **Risk:** low.

## 3. Keep list: designs to leave alone

- The rule "nothing here imports React, React Flow or elkjs" for the model modules: `cards.ts:8`, `settings.ts:5-6`,
  `facts.ts:6`, `channelRouter.ts:9`, `watch.ts:5`, `messageView.ts:5`.
- `CHOICES` as the one source of the settings type, the defaults, the URL order and the panel order: `settings.ts:10-79`.
  Tolerant `parseSettings`: `settings.ts:87-105`.
- `VIEW_FIELDS` with the `viewKey` memo, so a look setting outside the view runs no layout: `cards.ts:112-115`,
  `App.tsx:215-221`; guarded by W224 and W223.
- `OrderRegistry` and `ColourRegistry`, which give stable order and colour across snapshots: `view.ts:35-46`,
  `cards.ts:163-180`; guarded by W210, W209, C204.
- Stores read through `useSyncExternalStore` per card, row and table row: `lights.ts:1-8, 57-60`, `rates.ts:47-75`,
  `doctor.ts:330-395`. Keep the equality checks that stop redraws: `rates.ts:56-58`, `doctor.ts:389-390`.
- `cardLayoutKey` and the "same key, same layout" skip: `cardLayout.ts:260-269`, `CardCanvas.tsx:407-411`; guarded by
  W211, W223, W225, W312.
- `connect` with an injected socket and its `waiting` and `refused` states: `connection.ts:44-114`; W17, W408, W404.
- `PageRequests` (ask at once, watch after 500 ms, resend on reopen): `messages.ts:88-122`; W303.
- `GraphPage` keyed by the address, so a switch starts clean: `App.tsx:116-118`.
- `channelRouter.ts` as one closed, pure module: `channelRouter.ts:35-76`; W228. `tileLayout.ts`'s four stages:
  `tileLayout.ts:49-59`.
- The three layout paths with their measured limits in comments: `cardLayout.ts:25, 122-124`, `layout.ts:24`. Which of
  `flow` and `tiles` stays is the owner's check H202, not a refactor choice.
- `decode.ts`: hash check before use, lazy import of the Jazzy bundle, a reader cache per definition:
  `decode.ts:75-91, 93-107, 184-205, 226-238`; W306 to W308.
- `facts.ts` as the panel's view model and a `Body` that only draws: `facts.ts:203-250`, `InspectPanel.tsx:314-397`.
- `holdDuplicates` as a pure function with the clock passed in: `doctor.ts:232-244`; W504.
- The `fnmatch` port, which keeps `ignore=` equal to `--ignore`: `doctor.ts:97-160`; W502; ADR-073.
- The `linked` setting's three values and `NOT_BUILT`: `settings.ts:14`, `SettingsPanel.tsx:121-126`. ADR-051 keeps them.
- Decode in the page and the page naming its topics: ADR-053, ADR-056. The `silent` check in the page: ADR-075.
- `TopicTable`'s grid rows with memoised rows: `TopicTable.tsx:69-84, 115-117`.
- `systems.ts`'s pure rows and lines: `systems.ts:99-158`; W401 to W403, W407.
- Test ids in test names, and the Python-written fixtures that both suites load: `testFixtures.ts:6-15`; ADR-025.
- The `select` retry helper for a page that moves: `e2e/interaction.spec.ts:30-35`.
- React Flow and ELK themselves: ADR-015. The page uses React Flow for the viewport, the mini-map and node placement
  only, which is a fair use of it.

## 4. Target module map

A map is needed. Keep `web/src` flat until step 15; folders are optional and cost a second edit of the file table in
`spec/SPEC-web.md:150-200`.

| Today | Proposed | Responsibility |
|---|---|---|
| `wire.ts`; types and guards of `messages.ts`, `doctor.ts`, `systems.ts` | `wire.ts` | every message type, every guard, the constants copied from Python |
| `messages.ts` (`PageRequests`) | `requests.ts` | what the page asks the server for |
| `messages.ts` (`SampleStore`); `useDefinition` of `InspectPanel.tsx` | `samples.ts`, `definitionStore.ts` | samples per topic; the picked definition per type and hash |
| `connection.ts` | `connection.ts` | unchanged; `connect(url, handlers, options)` |
| `GraphPage` of `App.tsx` | `session.ts` (`GraphSession`, `useGraphSession`) | socket, stores, requests, the snapshot ring |
| URL code of `settings.ts`, `systems.ts`, `doctor.ts`, `App.tsx` | `url.ts` | read and write the query; `pushQuery`, `replaceQuery` |
| `settings.ts` | `settings.ts` | `CHOICES`, `DEFAULTS`, `Settings`, the field groups |
| `view.ts` (live part) | `names.ts`, `order.ts` | hidden and infrastructure name rules, `prefixes`, `sourceLabel`, `visibleCounts`; `OrderRegistry` |
| `view.ts` (`buildView`), `topicShape.ts`, dot half of `uiState.ts` | deleted | the dot view |
| id code in `cards.ts`, `uiState.ts`, `facts.ts`, `doctor.ts` | `ids.ts` | id constructors and `parseId` |
| `cards.ts` | `cards.ts`, `cardGeometry.ts`, `legend.ts`, `topicRows.ts` | view types and build; px sizes and `rowCentres`; legend; table order |
| `litSet`, `searchSet` of `cards.ts`; `lightState`, `lightClass` of `uiState.ts`; `lights.ts` | `lights.ts` | what lights, and the store |
| `cardSelectionText` of `uiState.ts` | `selection.ts` | the status bar's text for an id |
| `startZoom` of `uiState.ts` | `viewport.ts` | the first picture |
| `layout.ts` | `flowColumns.ts` | flow columns on its own input type |
| `cardLayout.ts`, `tileLayout.ts` | same, plus `elkGlue.ts` | `layoutFor`, `pageRects`, the shared ELK options and result readers |
| scheduler of `CardCanvas.tsx` | `layoutScheduler.ts` | newest-wins queue, LRU of layouts, failure state |
| `CardCanvas.tsx` | `CardCanvas.tsx`, `canvasNodes.tsx`, `LineEdge.tsx`, `MiniNode.tsx` | React Flow wiring; nodes; line; mini-map |
| hook code of `CardCanvas.tsx` | `testHook.ts` | `window.__roslurk` |
| `InspectPanel.tsx` | `InspectPanel.tsx`, `MessageBlock.tsx`, `TypeBlock.tsx` | fact blocks; live message; type tree |
| `doctor.ts` | `doctor.ts`, `glob.ts` | filters, marks, store; the `fnmatch` port |
| `compare`, `plural`, `lastSegment` copies | `text.ts` | small text helpers |
| `useScan` of `SystemsList.tsx` | `useScan.ts` | the page's scan |
| helpers of each e2e spec | `e2e/helpers.ts` | `hook`, `drawn`, locators, `select` |

## 5. Refactor order

Each step keeps `pixi run web-test` and `npx tsc --noEmit` green. Steps that touch `.tsx` or `e2e/` also need
`pixi run e2e`. Each step that moves a file or an export edits the file table of `spec/SPEC-web.md` in the same commit;
each step marked "spec first" changes behaviour and edits the spec before the code.

1. `tsconfig.json`: `noUnusedLocals`, `noUnusedParameters`; fix the two hits. Declare
   `@foxglove/message-definition` (W20).
2. `vite.config.ts` port; spec line 137 first (W23).
3. `testHook.ts` (W16).
4. `text.ts`; export `long` and `TIME_TYPES` once (W19). `Emitter` base class (W13, first half).
5. Move tests to their modules; shared builders in `testFixtures.ts` (W21). Drop the two counts of 52 (W22). Add the
   "every field in one group" test (W24).
6. `e2e/helpers.ts`, one server table, screenshots out of `docs/` by default (W15). Needs one e2e run.
7. `wire.ts` holds every message and guard; `requests.ts`, `samples.ts`; the parity test for the copied constants (W2,
   W17 page half).
8. `url.ts` with today's rules (W8, move only).
9. `ids.ts` with constructors and `parseId`, no id text changed; `Row.kind` (W4 step 1).
10. `cardGeometry.ts`; `pageRects`; `elkGlue.ts`; `layoutFor` (W11, W12).
11. `flowColumns.ts` on its own input type; `names.ts` and `order.ts`; re-feed W13 to W15 from a card view. Then, in two
    commits: the CONSTRAINTS.md Exceptions rows alone, then the deletion of the dot view and its tests (W5).
12. `buildCards` from one scan with the fold inside; the index of W9; split `lights.ts`, `legend.ts`, `topicRows.ts`,
    `selection.ts`, `viewport.ts` (W9, W10). `uiState.ts` is then empty and goes.
13. Doctor: checks from `message.checks`, `subjectKind` (W3). Spec first (`SPEC-web.md:1875`).
14. `layoutScheduler.ts` with its Vitest test, then the split of `CardCanvas.tsx`; show a layout failure (W6, W25).
15. `definitionStore.ts`, per-topic `samples.ts`, split of `InspectPanel.tsx` (W7).
16. `session.ts` with its Vitest test, `useGraphSession`, one session context (W1, W13 second half).
17. Renames of W18, one name per commit.
18. Optional, each with its spec or ADR first: keep unknown URL keys (W8); row ids that carry the kind (W4 step 2);
    wire fields `seq` on `doctor`, a time on `snapshot` and `sample`, `quiet_s` on `rates`, `subject_kind` on a finding
    (W1, W3, W7, W17); a DOM test layer (W14).

Steps 1 to 10 are mechanical and can each land in under a day. Steps 11 to 16 are the ones that buy `timeline` and the
plot; do 14 to 16 only after their new unit tests exist.
