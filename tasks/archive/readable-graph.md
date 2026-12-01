# Done tasks: `readable-graph`

Moved word for word from [../todo.md](../todo.md) on 2026-11-29; only the link paths changed. Tasks with an open
box stay there.

## `readable-graph` step 1: the card view model

The goal: the pure functions that turn a snapshot and the settings into cards, rows, frames, boxes and lines. Nothing
on the page changes in this step. The rules are R201 to R210 and R214 to R216 in
[../spec/SPEC-web.md](../../spec/SPEC-web.md) (Cards, frames and settings); the test rows W201 to W214 are there too.
Every test builds from `cardSnapshot()` in `web/src/testFixtures.ts` (Testing Strategy). The owner checks of
`find-and-look` and `clickable-graph` (Tasks 1 and 14) stay open; the owner set them aside on 2026-11-21.

### Task 15: R201 settings

**Description:** The `Settings` type with its 25 fields and defaults, and the URL form.

Passed 2026-11-21: `pixi run web-test` 37 passed (4 W201 tests beside the 33 older); `tsc --noEmit` printed nothing;
`grep` finds no React, React Flow or elkjs import in `settings.ts`.

**Acceptance criteria:**
- [x] `web/src/settings.ts` exports `Settings`, `DEFAULTS`, `parseSettings` and `settingsQuery`, and imports nothing
  from React, React Flow or elkjs.
- [x] W201 passes.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W201 and every older test)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** none

**Files likely touched:**
- `web/src/settings.ts` (new), `web/src/settings.test.ts` (new)

**Estimated scope:** Small

### Task 16: R202 to R205 links, cards and rows

**Description:** `buildCards` classes each link as linked, bus or loose, makes the cards with their rows and texts,
trims loose rows and handles quiet cards. Frames, fold, lines and colour come in Task 17; until then every card has
`frame` null and `colour` null, and `lines` is empty.

Passed 2026-11-21: `pixi run web-test` 44 passed (7 card tests beside the 37); `tsc --noEmit` printed nothing. The
builder wrote `cards.ts` whole, frames, lines and colour included, and ran these tests before Task 17's. Two deliberate
breaks (bus threshold 11, clip head one character longer) failed W202 and W204; the restored file passed.

**Acceptance criteria:**
- [x] `cardSnapshot()` exists in `web/src/testFixtures.ts` as the spec describes it.
- [x] `web/src/cards.ts` exports the card view types and `buildCards`, and stays pure.
- [x] W202 (without its line counts), W203, W204 and W205 (without its frame part) pass.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing

**Dependencies:** Task 15

**Files likely touched:**
- `web/src/cards.ts` (new), `web/src/cards.test.ts` (new), `web/src/testFixtures.ts`

**Estimated scope:** Medium

### Task 17: R206 to R210 and R214 to R216 frames, fold, lines, colour and the three helpers

**Description:** Frames by process, namespace or none; `foldedSet` and boxes; port lines and pair lines;
`ColourRegistry`; the order. Then the three pure helpers the page needs later: `legendEntries`, `litSet` and
`matchTopics`.

Passed 2026-11-21: `pixi run web-test` 59 passed (22 card tests beside the 37); `tsc --noEmit` printed nothing. W210
printed `buildCards on snapshot_300.json took 12.1 ms: 300 cards, 1338 lines`, and 17.9 ms in an earlier run. Three
deliberate breaks (colour rank by key only, the near row lit, no "inside" count) failed W209, W212, and W207 with
W208 and W212. `pixi run test` 101 passed and `pixi run e2e` 14 passed (C3 454 ms, C4 29 ms): the page is unchanged.
The rules the builder added where the spec was silent are Q7 in [../spec/SPEC-web.md](../../spec/SPEC-web.md).

**Acceptance criteria:**
- [x] W206 to W210 pass, and the parts of W202 and W205 that Task 16 left out.
- [x] W212, W213 and W214 pass.
- [x] `buildCards` on `tests/fixtures/snapshot_300.json` with the default settings returns in under 100 ms in Node.
  Print the time; it is a record, not a gate.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing

**Dependencies:** Task 16

**Files likely touched:**
- `web/src/cards.ts`, `web/src/cards.test.ts`

**Estimated scope:** Medium

## Checkpoint: `readable-graph` step 1

- [x] `pixi run web-test` passes W201 to W210 and W212 to W214 beside every older test; the count is recorded in
  [../spec/SPEC-web.md](../../spec/SPEC-web.md) (Test counts).
- [x] The Status cells of R201 to R210 and R214 to R216 read "built, passing" for their W tests.
- [x] The owner has ruled on Q4 and Q5 of the spec: both option 1, on 2026-11-21 (ADR-045, ADR-046).

## `readable-graph` step 2: drawing and layout

The goal: the page draws the card view, so the owner can open it and judge it. The rules are R211 to R213 in
[../spec/SPEC-web.md](../../spec/SPEC-web.md) (Cards, frames and settings), Q4, Q5 and the step 2 gate under Testing
Strategy. The decisions are [ADR-043](../../docs/decisions/ADR-043-port-cards.md),
[ADR-045](../../docs/decisions/ADR-045-one-pass-for-small-views.md) and
[ADR-046](../../docs/decisions/ADR-046-open-with-the-url-settings.md). The settings panel, the legend panel, focus and
hover, search and the start zoom belong to step 3. Where the spec is silent, the builder applies a rule and records it
in Q8 of the spec. If C202 (300 cards, full view, in Chrome) is over 2000 ms, the builder stops and reports: R36's
count then stays for large snapshots.

### Task 18: Retire the dot drawing in the spec and in CONSTRAINTS.md

**Description:** The switch to cards retires R26, R27, R36 and R39 (ADR-043, ADR-046). The spec marks them superseded,
with their tests W5 to W9, W20 and the `defaultExpanded` half of W18. Q8 records the rules for the step 2 gaps,
among them how the older browser tests read the card page: B3, B4 and C4 open `?view=condensed&frameBy=namespace`
(Q5), and B5 waits for R215 in step 3. The Exceptions entry in CONSTRAINTS.md goes in its own commit, before the
feature commit, when the owner says to commit.

Done 2026-11-21. Before the spec work, a Node timing showed that C202 could not pass under ADR-042 as written:
30 264 ms for the default 300-card view, and 18 060 ms for ADR-046's condensed fallback. The builder stopped and
reported; the owner chose flow columns for any container with more than 150 lines of its own
([ADR-047](../../docs/decisions/ADR-047-flow-columns-for-large-containers.md)): 5 ms in Node. `git diff CONSTRAINTS.md`
adds five rows under Exceptions and nothing else.

**Acceptance criteria:**
- [x] The Status cells of R26, R27, R36 and R39 read "superseded", each with the ADR that supersedes it.
- [x] Q8 lists every rule the builder applies where the step 2 text is silent, in the form of Q7.
- [x] The test rows of B1 to B8, C3 and C4 describe what each test does on the card page.
- [x] CONSTRAINTS.md lists W5 to W9, W20, the first half of W18, and B5 under Exceptions, each with a reason and an
  expiry.

**Verification:**
- [x] Manual check: `git diff CONSTRAINTS.md` adds rows under Exceptions and changes no rule and no threshold.

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-web.md`, `CONSTRAINTS.md`

**Estimated scope:** Small

### Task 19: R211 card layout

**Description:** `layoutCards` places every frame, card, box and quiet list, and routes every line. A view of 150
lines or fewer goes to ELK in one layered pass with fixed ports. A larger view keeps the flow columns of ADR-042,
through `layoutView`, and each line runs from row to row with no name. `cardLayoutKey` says when the layout must run
again.

Passed 2026-11-21: `pixi run web-test` 66 passed (W211 four tests, C203, C204, and a W13 extra for
[ADR-047](../../docs/decisions/ADR-047-flow-columns-for-large-containers.md)); `tsc --noEmit` printed nothing. The default
300-card view took 8 ms in Node. C204: 8 of 300 cards moved, 2.7%. C203: 30 of 30 cards moved, 100%, with vertical
jumps up to 5219 px on a 5431 x 5465 px canvas: one pass reorders the cards on a one-node add. W14 still prints
3.0%.

**Acceptance criteria:**
- [x] `web/src/cardLayout.ts` exports `layoutCards`, `cardLayoutKey` and the row geometry the drawing shares, and
  imports elkjs types only.
- [x] W211 passes on the one-pass path and on the flow-column path.
- [x] C203 prints the share of cards moved by a one-node add on a one-pass view.
- [x] C204 prints the share on W14's setup with cards, and the share is under 10% (R31).
- [x] A test prints the Node time of `layoutCards` on the 300-node fixture with the default settings. It is a record
  that foretells C202, not a gate.

**Verification:**
- [x] Tests pass: `pixi run web-test` (W211 and every older test; W14 still prints its share)
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 18

**Files likely touched:**
- `web/src/cardLayout.ts` (new), `web/src/cardLayout.test.ts` (new)
- `web/src/testFixtures.ts` (W14's one-node add moves here, so two test files share it), `web/src/layout.test.ts`

**Estimated scope:** Medium

### Task 20: R212 and R213 the card page

**Description:** React Flow draws the card view: frames, cards with their rows and marks, boxes, quiet lists, and
lines with arrowheads, action lines dashed. Each element carries the page hooks. `App.tsx` reads the settings from
the URL (ADR-046), keeps the `toggled` set of R207, and draws `CardCanvas` in place of `GraphCanvas`. The palette
tokens `--k0` to `--k9` join the theme. The older browser tests move to the card page as Q8 says, and the dot view's
page code leaves.

Passed 2026-11-21: B201, B202, C201 and C202 failed on the dot page first (4 failed), then passed on the card page.
`pixi run e2e` 21 passed, 1 skipped (B5): C201 54 to 66 ms, C202 20 to 25 ms, C3 23 to 28 ms, C4 84 to 93 ms over
three runs. `pixi run web-test` 56 passed; `tsc --noEmit` printed nothing; `pixi run web-build` exit 0. The
`clickable-graph` screenshots were restored with `git checkout` after each run.

**Acceptance criteria:**
- [x] B201 and B202 pass; they are written first and fail on the dot page.
- [x] C201 and C202 print their layout times. If C202 is over 2000 ms, stop and report.
- [x] B1 to B4 and B6 to B9, C3 and C4 pass on the card page; B5 is skipped as CONSTRAINTS.md lists it.
- [x] `GraphCanvas.tsx`, `showEdgeLabel`, `defaultExpanded` and the tests W5 to W9, W20 and the first half of W18
  are gone; no file imports them.
- [x] `styles.css` holds `--k0` to `--k9` in the light and the dark scheme.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing
- [x] Build succeeds: `pixi run web-build`
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/` restores the old screenshots

**Dependencies:** Task 19

**Files likely touched:**
- `web/src/CardCanvas.tsx` (new), `web/src/App.tsx`, `web/src/styles.css`
- `web/src/GraphCanvas.tsx` (removed), `web/src/uiState.ts`, `web/src/uiState.test.ts`, `web/src/view.test.ts`,
  `web/src/topicShape.test.ts` (removed)
- `web/e2e/cards.spec.ts` (new), `web/e2e/live.spec.ts`, `web/e2e/interaction.spec.ts`

**Estimated scope:** Large: one drawing, one page switch, and eleven older browser tests moved.

### Task 21: R212 screenshots

**Description:** B207 saves the small and the 300-node page, light and dark, into `docs/shots/readable-graph/`. The
builder opens each screenshot, fixes what overlaps or cannot be read, and records what each one shows.

Passed 2026-11-21: B207 wrote the four files. The first look found three faults, fixed before the gate: a line ran
through its own name, an open process frame cut its label and PID (a W211 extra now guards the frame width), and
React Flow's attribution sat on a light plate in the dark scheme. The 300-card shots are too small to read at the fit
zoom; R218's start zoom (step 3) fixes that. The spec records what each shot shows (R212, Design).

**Acceptance criteria:**
- [x] B207 passes and writes `small-light.png`, `small-dark.png`, `300-light.png` and `300-dark.png`.
- [x] The builder has looked at the four files; the spec records what they show.

**Verification:**
- [x] Browser tests pass: `pixi run e2e`
- [x] Manual check: the four screenshots, opened one by one

**Dependencies:** Task 20

**Files likely touched:**
- `web/e2e/cards.spec.ts`, `web/src/CardCanvas.tsx`, `web/src/styles.css`, `docs/shots/readable-graph/` (new)

**Estimated scope:** Small

## Checkpoint: `readable-graph` step 2

Passed 2026-11-21: `pixi run web-test` 56 passed; `cd web && pixi run npx tsc --noEmit` printed nothing;
`pixi run web-build` exit 0; `pixi run e2e` 21 passed, 1 skipped (B5, CONSTRAINTS.md Exceptions); `pixi run test` 101
passed, 16 deselected. Not committed: the owner says when.

- [x] `pixi run web-test`, `cd web && pixi run npx tsc --noEmit` (prints nothing), `pixi run web-build`,
  `pixi run e2e` and `pixi run test` all pass.
- [x] C201 to C204 are in [../spec/SPEC-web.md](../../spec/SPEC-web.md) (Measurements) with real numbers and dates;
  C202 is under 2000 ms.
- [x] The Status cells of R211 to R213 read "built, passing" for their tests; H201 stays open for the owner.
- [x] The four screenshots in `docs/shots/readable-graph/` are looked at; `docs/shots/clickable-graph/` is unchanged.
- [x] The owner's command to see the cards on the live system is in the report:
  `pixi run roslurk serve --on 77:lo --port 8767`.

## `readable-graph` step 3: settings panel, legend, focus, search, start zoom

The goal: the owner reads the live system at a readable size, switches every look choice on the page, and finds and
lights any topic. The rules are R214 to R219 in [../spec/SPEC-web.md](../../spec/SPEC-web.md) (Cards, frames and
settings), Q7 and Q8, and the step 3 gate under Testing Strategy. The decisions are
[ADR-044](../../docs/decisions/ADR-044-settings-frames-and-views.md),
[ADR-046](../../docs/decisions/ADR-046-open-with-the-url-settings.md) and
[ADR-047](../../docs/decisions/ADR-047-flow-columns-for-large-containers.md); the panel's labels come from the settings
table of [../docs/research/readable-graph.md](../../docs/research/readable-graph.md). Where the spec is silent, the
builder applies a rule and records it in Q9 of the spec. Not in this step: the mini-map, the topic table, the styles
`pills` and `pairs`, the tile layout, the details panel (`inspect`). Lighting changes classes only: a click, a hover
or a search never changes `cardLayoutKey`, so it never runs the layout.

### Task 22: Q9 and the step 3 test rows in the spec; B5 leaves the Exceptions

**Description:** Before any page change, the spec records the rules the step 3 text leaves open (Q9): B5 and B6
against R215 and R219, where the legend and the settings panel go, how the panel shows a choice that draws nothing
yet, what lights when a selection, a hover and a search meet, and the start zoom's margin. New ids come from the
"Next free ids" line: W216 to W218 and C205. B5 runs again on `?focus=fade`, so its row leaves the Exceptions of
CONSTRAINTS.md; that change goes in its own commit, before the feature commit, when the owner says to commit.

Done 2026-11-21. Q9 holds 29 rules in four tables and two questions for the owner. `git diff CONSTRAINTS.md`
removes the B5 row under Exceptions and nothing else.

**Acceptance criteria:**
- [x] Q9 lists every rule the builder applies where the step 3 text is silent, in the form of Q7 and Q8, with the
  settled collisions (B5, B6, B7, the legend's place, the choices that draw nothing yet, B2 and the start zoom).
- [x] The test rows of B5, B6, W216 to W218 and C205 say what each test does; "Next free ids" moves past them.
- [x] `git diff CONSTRAINTS.md` removes the B5 row under Exceptions and changes nothing else.

**Verification:**
- [x] Manual check: `git diff CONSTRAINTS.md` and `git diff spec/SPEC-web.md`, read once each.

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-web.md`, `CONSTRAINTS.md`

**Estimated scope:** Small

### Task 23: R218 start zoom

**Description:** `startZoom(graph, window)` in `uiState.ts` returns the scale and the offset of the first picture:
the whole graph when its 11 px text stays at 10 px or more, else its top left at 10 px text; never above 1.25. The
page calls it once, after the first layout of a snapshot with a card or a box and before it sets
`window.__roslurk`, in place of today's fit. The `fit` button keeps showing the whole graph.

Passed 2026-11-21: W215 failed first (`startZoom is not a function`, `layoutBounds is not a function`), then
passed with its extras. `pixi run e2e` 21 passed, 1 skipped (B5), B2 included; C201 55 ms, C202 20 ms, C3 23 ms, C4
90 ms. The 300-card shot opens at 10 px text from the top left; the small shot shows the whole graph at 1.25.

**Acceptance criteria:**
- [x] W215 passes; it is written first and fails because `startZoom` does not exist.
- [x] The page opens the 300-card fixture at 10 px text from the top left, and the small fixture whole.
- [x] B2 still passes: the start zoom runs once, so the viewport stays while nodes come and go.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/`

**Dependencies:** Task 22

**Files likely touched:**
- `web/src/uiState.ts`, `web/src/uiState.test.ts`, `web/src/cardLayout.ts` (the bounds of a layout),
  `web/src/CardCanvas.tsx`

**Estimated scope:** Small

### Task 24: R217 settings panel and URL; R219 moves `show infrastructure`

**Description:** The status bar's `settings` button opens the panel, `data-testid="settings"`, in a column right of
the canvas. The panel lists every field of R201 by group, with the research labels; a choice that draws nothing yet
is listed, disabled, with `(not built yet)`. A change rebuilds the view and writes `settingsQuery` with
`history.replaceState`; the page never reloads. The `show infrastructure` checkbox leaves the status bar and becomes
the panel's `infra` control, with the same test id, so B6 keeps testing R40.

Passed 2026-11-21: B203 and the new B6 failed first (no `open-settings` button: click timeout), then passed.
`pixi run e2e` 22 passed, 1 skipped (B5), B7 unchanged. A W211 extra shows that `focus`, `hover`, `search`,
`legend`, `table`, `minimap` and `lineShape` keep `cardLayoutKey`, and `showType` changes it. The panel shot (kept
outside the repository) shows each group with every choice at once; `pills` and `pairs` are grey with
`(not built yet)`.

**Acceptance criteria:**
- [x] B203 passes; it is written first and fails on today's page (no panel).
- [x] B6 opens the panel and passes on its `infra` checkbox; B7 passes unchanged.
- [x] A change of `focus`, `hover`, `search`, `legend`, `table` or `minimap` gives the same `cardLayoutKey`.

**Verification:**
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/`
- [x] Type check prints nothing

**Dependencies:** Task 23

**Files likely touched:**
- `web/src/SettingsPanel.tsx` (new), `web/src/App.tsx`, `web/src/StatusBar.tsx`, `web/src/settings.ts` (export the
  choices), `web/src/styles.css`, `web/e2e/cards.spec.ts`, `web/e2e/interaction.spec.ts`

**Estimated scope:** Medium

### Task 25: R214 legend panel

**Description:** While `legend` is on, the column right of the canvas shows `legendEntries(view, settings)`, one
entry per mark the view draws, each with the mark drawn as the canvas draws it. The status bar's `legend` button
switches `legend`, as the panel's checkbox does. The start zoom fits the canvas left of the column, so the legend
hides no card.

Passed 2026-11-21: B204 failed first (no `legend` element), then passed. `pixi run e2e` 23 passed, 1 skipped
(B5). B204 checks that every card's right edge stays left of the legend at the start zoom. The `small-dark.png`
shot shows the six colour keys, the triangle and the solid line beside a canvas that holds every card.

**Acceptance criteria:**
- [x] B204 passes; it is written first and fails on today's page (no legend).
- [x] The legend open at load hides no card at the start zoom (Q9 says why).

**Verification:**
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/`
- [x] Type check prints nothing

**Dependencies:** Task 24

**Files likely touched:**
- `web/src/Legend.tsx` (new), `web/src/App.tsx`, `web/src/StatusBar.tsx`, `web/src/styles.css`,
  `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 26: R215 focus and hover; R219 status bar names

**Description:** A click on a card, a row, a line or a box selects it; a click on the background clears it. The page
gives `roslurk-lit` to `litSet` of the selection and of the row or line under the pointer (while `hover` is on); with
`focus` = `fade` every other card, box, row and line gets `faded`. A lit line is 3 px wide, a lit row sits on `--hl`,
a lit card or box has a 2 px border in `--accent`. The classes come from a small store that each element reads on
its own, so a hover re-renders only the elements that change and never runs the layout. The status bar names a row
or a port line by its topic and types, a pair line by its two ends and `N links`, a card or a box by its title.

Passed 2026-11-21: W217 and W218 failed first (`cardSelectionText is not a function`, `lightState is not a
function`); B205 (two tests), C205 and B5 failed first on the page (no `roslurk-selected` on a row, no `faded`). Then
`pixi run web-test` 62 passed and `pixi run e2e` 27 passed, none skipped, B7 unchanged. C205: 3.6 ms from the hover
to `roslurk-lit` on 300 cards. A scratch run over five rows: `highlight` 2.3 to 3.2 ms to the commit and 12 to 16 ms
to the next frame; `fade` 20 to 30 ms to the commit and 75 to 92 ms to the next frame, as every card, row and line
changes class.

**Acceptance criteria:**
- [x] W217 (status bar names) and W218 (the classes of a light state) pass; written first, they fail on missing
  functions.
- [x] B205 passes; it is written first and fails on today's page (rows do not select, nothing is lit).
- [x] B5 runs again on `?focus=fade` and passes; B7 passes unchanged.
- [x] C205 prints the time from a hover on a row of the 300-card page to its `roslurk-lit` class.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/`

**Dependencies:** Task 25

**Files likely touched:**
- `web/src/uiState.ts`, `web/src/uiState.test.ts`, `web/src/CardCanvas.tsx`, `web/src/App.tsx`,
  `web/src/styles.css` (`--hl`, lit and faded looks), `web/e2e/cards.spec.ts`, `web/e2e/interaction.spec.ts`

**Estimated scope:** Medium

### Task 27: R216 search

**Description:** While `search` is on, the status bar holds the field `data-testid="search"`. While it holds text,
the page lights every row and line whose topic holds that text, ignoring case, and the cards and boxes they sit on or
join, as a row selection does (`searchSet`, W216). The text is not a setting and stays out of the URL.

Passed 2026-11-21: W216 failed first (`searchSet is not a function`) and B206 failed first (no `search` field:
fill timeout); then `pixi run web-test` 63 passed (W212 still passes on the shared topic helper) and `pixi run e2e` 28
passed. B206 reads every `/chatter` row at one moment, since `late_node` comes and goes every 3 s.

**Acceptance criteria:**
- [x] W216 passes; it is written first and fails because `searchSet` does not exist.
- [x] B206 passes; it is written first and fails on today's page (no field).

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Browser tests pass: `pixi run e2e`; then `git checkout docs/shots/clickable-graph/`

**Dependencies:** Task 26

**Files likely touched:**
- `web/src/cards.ts`, `web/src/cards.test.ts`, `web/src/StatusBar.tsx`, `web/src/App.tsx`, `web/src/CardCanvas.tsx`,
  `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 28: Screenshots of step 3, and the spec's record

**Description:** B207 saves the four `readable-graph` screenshots at the start zoom with the legend open. The builder
opens each one, and takes one more shot of a lit selection with `?focus=fade` (kept outside the repository). The
spec records what each shot shows, the C205 number, the test counts and the Status cells of R214 to R219.

Passed 2026-11-21: the four B207 shots of the gate run were opened one by one, and one `?focus=fade` shot of the
talker's `/chatter` row and one highlight shot of the 300-card page, both kept outside the repository. The spec
records what each shows (R212, Design), C205 (Measurements), the step 3 gate (Test counts), the Status cells of R214
to R219, and the built files. `git status docs/shots/clickable-graph/` shows no change after `git checkout`.

**Acceptance criteria:**
- [x] The builder has looked at the four files and at the `focus=fade` shot; the spec records what they show.
- [x] The Status cells of R214 to R219 read "built, passing" with their tests; H201 stays open for the owner.

**Verification:**
- [x] Manual check: the five screenshots, opened one by one
- [x] `git status docs/shots/clickable-graph/` shows no change

**Dependencies:** Task 27

**Files likely touched:**
- `docs/shots/readable-graph/`, `spec/SPEC-web.md`, `tasks/plan.md`, `START-HERE.md`

**Estimated scope:** Small

## Checkpoint: `readable-graph` step 3

Passed 2026-11-21: `pixi run web-test` 63 passed; `cd web && pixi run npx tsc --noEmit` printed nothing;
`pixi run web-build` exit 0 (React Flow's `"use client"` warning, which a clean HEAD build prints too);
`pixi run e2e` 28 passed, none skipped; `pixi run test` 101 passed, 16 deselected. Not committed: the owner says
when, CONSTRAINTS.md first in its own commit.

- [x] `pixi run web-test`, `cd web && pixi run npx tsc --noEmit` (prints nothing), `pixi run web-build`,
  `pixi run e2e` and `pixi run test` all pass, with W215 and B203 to B206.
- [x] B5 runs and passes; CONSTRAINTS.md lists no exception for it.
- [x] The four screenshots in `docs/shots/readable-graph/` and one `focus=fade` shot are looked at;
  `docs/shots/clickable-graph/` is unchanged.
- [x] Q9 is in the spec, open for the owner.
- [x] The owner's command to see step 3 on the live system is in the report:
  `pixi run roslurk serve --on 77:lo --port 8767`.

## `readable-graph` step 4: the topic table and the mini-map

The goal: the owner reads every topic of the system in one table under the graph, finds where a topic lives from
the table or from a mini-map in a corner, and sets every look choice of both in the settings panel. The rules are
R220 to R224 in [../spec/SPEC-web.md](../../spec/SPEC-web.md) (Cards, frames and settings), the new fields of R201, and
the step 4 gate under Testing Strategy. The decisions are
[ADR-044](../../docs/decisions/ADR-044-settings-frames-and-views.md) (every look choice is a setting in the URL),
[ADR-046](../../docs/decisions/ADR-046-open-with-the-url-settings.md) and
[ADR-047](../../docs/decisions/ADR-047-flow-columns-for-large-containers.md). Where the spec is silent, the builder
applies a rule and records it in Q10 of the spec. Not in this step: styles B and C (`linked` = `pills`, `pairs`),
which wait until after step 5; the tile layout (step 5); the details panel (`inspect`); any subscription
([ADR-001](../../docs/decisions/ADR-001-observe-only.md)). The table and the mini-map change classes and the viewport
only: they never change `cardLayoutKey`, so they never run the layout.

### Task 29: Q10 and the step 4 test rows in the spec; styles B and C move after step 5

**Description:** Before any code, the spec holds R220 to R224, the eight new fields of R201, the test rows W219 to
W223, B208 to B212 and C206 to C208, and Q10: the rules the builder applies where the step 4 text is silent, with a
proposed budget for C206. New ids come from the "Next free ids" line, which moves past them. The step 4 line of
[plan.md](../plan.md) names the table and the mini-map only, and styles B and C get their own step after step 5.

Done 2026-11-22. The spec holds R220 to R224, 33 fields in R201's table, 14 test rows (W224 came with Task 33) and
Q10 with 31 rules in four tables and four questions for the owner. The plan's step 4 line names the table and the
mini-map; styles B and C are step 6, after the tile layout.

**Acceptance criteria:**
- [x] R220 to R224 and their Design text are in the spec; the R201 table lists 33 fields.
- [x] Q10 lists every rule the builder applies, in the form of Q9, with a C206 budget proposal and the open
  questions for the owner.
- [x] Out of Scope, Project Structure, Testing Strategy and "Next free ids" (R225, W224, B213, C209) follow.
- [x] The step 4 line of [plan.md](../plan.md) says styles B and C wait until after step 5, and why.

**Verification:**
- [x] Manual check: `git diff spec/SPEC-web.md tasks/plan.md`, read once.

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-web.md`, `tasks/plan.md`, `tasks/todo.md`

**Estimated scope:** Small

### Task 30: R201 the eight fields of the table and the mini-map; R224 keeps the layout key

**Description:** `settings.ts` gains `tableState`, `tableType`, `tableWriters`, `tableReaders`, `tableQos`,
`tableSort`, `minimapCorner` and `minimapSize`, in field order after `table` and `minimap`. The settings panel lists
them in two new groups, `Topic table` and `Mini-map`, and `table` and `minimap` lose `(not built yet)`. W223 shows
that none of the eight, nor `table` or `minimap`, changes `cardLayoutKey`.

Passed 2026-11-22: W219 and the 33-field W201 failed first (the fields did not exist), then passed; W223 passed;
`pixi run web-test` 65 passed; B203 counted 33 fields in the next `pixi run e2e`.

**Acceptance criteria:**
- [x] W219 passes; it is written first and fails because the fields do not exist.
- [x] W201 lists the 33 fields and their defaults; B203 counts 33 fields in the panel.
- [x] W223 passes.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 29

**Files likely touched:**
- `web/src/settings.ts`, `web/src/settings.test.ts`, `web/src/SettingsPanel.tsx`, `web/src/cardLayout.test.ts`,
  `web/e2e/cards.spec.ts` (B203's count)

**Estimated scope:** Small

### Task 31: R220 topic list and R221 table order

**Description:** `buildCards` returns `topics`, one entry per visible topic and action with a writer or reader card:
its link id, kind, full name, types, state, tags, writer and reader titles, and `ends`, the cards and boxes that
stand for its ends. The fold, `loose`, `quiet`, `clip`, `relNames`, `showType` and `showQos` do not change which
entries it holds. `tableRows(view, sort)` returns them in the order of `tableSort`.

Passed 2026-11-22: W220 and W221 failed first (`view.topics` undefined, `tableRows` not a function), then
passed; `pixi run web-test` 67 passed, every older test unchanged.

**Acceptance criteria:**
- [x] W220 passes; it is written first and fails because `view.topics` does not exist.
- [x] W221 passes; it is written first and fails because `tableRows` does not exist.
- [x] Every older web test passes: the new field changes no card, row, line or layout key.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing

**Dependencies:** Task 30

**Files likely touched:**
- `web/src/cards.ts`, `web/src/cards.test.ts`

**Estimated scope:** Small

### Task 32: R222 what a link id lights, and its name in the status bar

**Description:** `litSet` of a link id lights what a click on one of its rows lights, plus the link id and its
`ends`. `lightState` lights the link id of every topic with a lit row, line or link id, so the canvas lights the
table. `cardSelectionText` names a link id by its full name and types, and returns null for one the view does not
hold. All three are pure; the page uses them in Task 33.

Passed 2026-11-22: both W222 tests failed first (a link id lit only itself and named nothing), then passed;
`pixi run web-test` 69 passed with W212, W216, W217 and W218.

**Acceptance criteria:**
- [x] W222 passes; it is written first and fails because a link id lights nothing and names nothing.
- [x] W212, W216, W217 and W218 still pass: rows, lines, cards and boxes light as before.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing

**Dependencies:** Task 31

**Files likely touched:**
- `web/src/cards.ts`, `web/src/uiState.ts`, `web/src/cards.test.ts`, `web/src/uiState.test.ts`

**Estimated scope:** Small

### Task 33: R221 and R222 the table on the page

**Description:** The light store moves from `CardCanvas.tsx` to `lights.ts`; the page creates it and sets its input,
and the canvas and the table read it. While `table` is on, `TopicTable.tsx` draws `data-testid="topic-table"` under
the canvas, 35% of the height, at least 120 px: one `<tr data-link>` per row of `tableRows`, the columns that their
settings switch on, a header click that sets `tableSort`. A click on a row selects its link id, a hover lights it,
and each row takes its classes from the store. When the selection changes, the table scrolls its first lit row into
view.

Passed 2026-11-22: B208, B209, C206 and both C207 failed first (no table), then passed; `pixi run e2e` 33 passed.
C207: C3 18 ms and C4 83 ms with the table open, under 2000 and 300 ms. C206 first read 256 to 313 ms to the next
frame with an HTML `<table>`; grid rows with `content-visibility: auto` gave 208 to 284 ms; `VIEW_FIELDS`, so a
setting the view does not read keeps the view and the 300 cards (W224, written first, failed on the missing list),
gave 41 to 45 ms. Both rules are in Q10.

**Acceptance criteria:**
- [x] B208 and B209 pass; each is written first and fails on today's page (no table).
- [x] C206 prints the time from the click on `table` to the table's 1000 rows on the 300-card page.
- [x] C207 prints C3's and C4's layout times with the table open. If C3 is over 2000 ms or C4 over 300 ms, stop and
  report.
- [x] B5, B205, B206 and C205 still pass: the canvas lights as before.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing
- [x] Browser tests pass: `pixi run e2e`; then `git checkout -- docs/shots/clickable-graph/`

**Dependencies:** Task 32

**Files likely touched:**
- `web/src/lights.ts` (new), `web/src/TopicTable.tsx` (new), `web/src/CardCanvas.tsx`, `web/src/App.tsx`,
  `web/src/styles.css`, `web/e2e/cards.spec.ts`

**Estimated scope:** Medium

### Task 34: R223 the mini-map

**Description:** While `minimap` is on, the canvas shows React Flow's `MiniMap` in the corner `minimapCorner`, at the
size `minimapSize` gives. It draws one rectangle per frame, card, box and quiet list, each with `data-mini` and
`data-mini-kind`; cards and boxes take their colour and their classes from the light store. A drag pans, the wheel
zooms, and a click centres the canvas on the point at the same zoom.

Passed 2026-11-22: B210 and C208 failed first (no mini-map), then passed; `pixi run e2e` 35 passed, B3, B4, B5
and B201 to B207 unchanged. C208: 5.1 ms to light the row, its table row and its mini-map card at once.

**Acceptance criteria:**
- [x] B210 passes; it is written first and fails on today's page (no mini-map).
- [x] C208 prints the time from a hover on a row of the 300-card page to its `roslurk-lit` class and to its table
  row's, with the table and the mini-map on.
- [x] B3, B4, B5 and B201 to B207 still pass: no canvas locator finds a mini-map rectangle.

**Verification:**
- [x] Browser tests pass: `pixi run e2e`; then `git checkout -- docs/shots/clickable-graph/`
- [x] Type check prints nothing

**Dependencies:** Task 33

**Files likely touched:**
- `web/src/CardCanvas.tsx`, `web/src/App.tsx`, `web/src/styles.css`, `web/e2e/cards.spec.ts`

**Estimated scope:** Medium

### Task 35: R224 no layout from the table and the mini-map

**Description:** `window.__roslurk` gains `layouts`, the count of layouts since load. B211 opens the static 300-card
page, works every control of the table and the mini-map, clicks and hovers table rows, and reads `layouts` and `seq`
unchanged.

Passed 2026-11-22: B211 failed first (no `layouts` in the hook), then passed. Its last step proves the count moves:
`density=compact` adds one layout. A first try with `showType` added none: on the 300-card page the node title,
not the rows, sets each card's width, so the layout key stays.

**Acceptance criteria:**
- [x] B211 passes; it is written first and fails because the hook has no `layouts`.

**Verification:**
- [x] Browser tests pass: `pixi run e2e`; then `git checkout -- docs/shots/clickable-graph/`
- [x] Type check prints nothing

**Dependencies:** Task 34

**Files likely touched:**
- `web/src/CardCanvas.tsx`, `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 36: Screenshots of step 4, and the spec's record

**Description:** B212 saves four screenshots beside the four of B207: `small-table-light.png` and
`300-table-dark.png` with the table on, `small-minimap-dark.png` and `300-minimap-light.png` with a large mini-map and
a search that lights it. The builder opens each one, and the four of B207, which now show the mini-map. The spec
records what each shot shows, C206 to C208, the test counts, the built files and the Status cells of R220 to R224;
Q10 gets the measured C206 next to its budget.

Passed 2026-11-22: the gate run wrote the eight shots of `docs/shots/readable-graph/`; each was opened. The spec
records what the four new ones show and how the four of B207 changed, C206 to C208, the gate counts, the built
files and the Status cells of R220 to R224; Q10 proposes 100 ms for C206. `git status docs/shots/clickable-graph/`
shows no change after `git checkout -- docs/shots/clickable-graph/`.

**Acceptance criteria:**
- [x] The builder has looked at the eight files of `docs/shots/readable-graph/`; the spec records what the four new
  ones show.
- [x] The Status cells of R220 to R224 read "built, passing" with their tests; H201 stays open for the owner.

**Verification:**
- [x] Manual check: the eight screenshots, opened one by one
- [x] `git status docs/shots/clickable-graph/` shows no change

**Dependencies:** Task 35

**Files likely touched:**
- `docs/shots/readable-graph/`, `spec/SPEC-web.md`, `tasks/plan.md`, `START-HERE.md`

**Estimated scope:** Small

## Checkpoint: `readable-graph` step 4

Passed 2026-11-22: `pixi run web-test` 70 passed; `cd web && pixi run npx tsc --noEmit` printed nothing;
`pixi run web-build` exit 0 (React Flow's `"use client"` warning, as before); `pixi run e2e` 40 passed, none
skipped; `pixi run test` 101 passed, 16 deselected. C206 39.7 ms, C207 17 ms (C3's setup) and 82 ms (C4's), C208
4.3 ms. Not committed: the owner says when. CONSTRAINTS.md is unchanged.

- [x] `pixi run web-test`, `cd web && pixi run npx tsc --noEmit` (prints nothing), `pixi run web-build`,
  `pixi run e2e` and `pixi run test` all pass, with W219 to W223 and B208 to B212.
- [x] C206 to C208 are printed; with the table open, C3 stays under 2000 ms and C4 under 300 ms.
- [x] The four new screenshots and the four of B207 are looked at; `docs/shots/clickable-graph/` is unchanged.
- [x] Q10 is in the spec, open for the owner.
- [x] The owner's command to see step 4 on the live system is in the report:
  `pixi run roslurk serve --on 77:lo --port 8767`, then http://127.0.0.1:8767/?table=true

## `readable-graph` step 5: the tile layout

The goal: the owner ticks `layout=tiles` and sees the graph packed to the window, each frame laid out alone, with
right-angle lines routed between the tiles and none over a card. The rules are R225 to R229 in
[../spec/SPEC-web.md](../../spec/SPEC-web.md) (Cards, frames and settings), the field `layout` of R201, and the step 5
gate under Testing Strategy. The decision is [ADR-049](../../docs/decisions/ADR-049-tile-layout.md), on the numbers of
`spikes/tiles/RESULT.md` (branch `spike/tiles`). Where the spec is silent, the builder applies a rule and records it in Q11 of the spec.
Not in this step: `tiles` as the default (it misses R31 on C204's setup); packing in data-flow order; room for names
between tiles; styles B and C (parked, ADR-051); the details panel (`inspect`); any subscription
([ADR-001](../../docs/decisions/ADR-001-observe-only.md)). The code of the spike is not copied blind: each part comes
over with its test.

### Task 37: Q11 and the step 5 rows in the spec; ADR-049 accepted

**Description:** Before any code, the spec holds R225 to R229, the field `layout` of R201, the test rows W225 to
W229, B213, B214, C209 to C211 and H202, the step 5 gate, and Q11: the rules the builder applies where the step 5
text is silent. ADR-049 reads Accepted, and ADR-045 and ADR-047 name it in their status.

Done 2026-11-22. The spec holds R225 to R229, 34 fields in R201's table, the test rows W225 to W229, B213, B214,
C209 to C211 and H202, the step 5 gate and Q11 with 12 rules and four questions. ADR-049 reads Accepted; ADR-045,
ADR-047 and the index name it.

**Acceptance criteria:**
- [x] R225 to R229 and their Design text are in the spec; the R201 table lists 34 fields.
- [x] Q11 lists every rule the builder applies, in the form of Q10, and the open questions for the owner.
- [x] Project Structure, Testing Strategy and "Next free ids" (R230, W230, B215, C212, H203) follow.

**Verification:**
- [x] Manual check: `git diff spec/SPEC-web.md tasks/plan.md docs/decisions`, read once.

**Dependencies:** none

**Files likely touched:**
- `spec/SPEC-web.md`, `tasks/plan.md`, `tasks/todo.md`, `docs/decisions/`

**Estimated scope:** Small

### Task 38: R225 the field `layout` and the layout key

**Description:** `settings.ts` gains `layout` (`flow`, `tiles`) after `lineShape`. The settings panel lists it in the
group `View`. `cardLayoutKey` takes `layout` as a third argument, `flow` when left out. W224 names `layout` among the
fields outside `VIEW_FIELDS`.

Passed 2026-11-22: W225 (both halves), the 34-field W201 and W224 failed first (no field, no key argument), then
passed; B203 counted 34 fields in the gate run.

**Acceptance criteria:**
- [x] W225 passes; it is written first and fails because the field does not exist.
- [x] W201 lists 34 fields; W224 passes with `layout` outside `VIEW_FIELDS`; B203 counts 34 fields.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 37

**Files likely touched:**
- `web/src/settings.ts`, `settings.test.ts`, `SettingsPanel.tsx`, `cardLayout.ts`, `cardLayout.test.ts`,
  `cards.test.ts`, `web/e2e/cards.spec.ts` (B203's count)

**Estimated scope:** Small

### Task 39: R227 the channel router

**Description:** `channelRouter.ts` holds `routeChannels(obstacles, requests)`: the free space cut into cells, A* over
the cells, runs in the middle of their channels, shared channels spread 4 px apart. Pure: no React, no elkjs.

Passed 2026-11-22: W228's three tests failed first (`Cannot find module './channelRouter'`), then passed.

**Acceptance criteria:**
- [x] W228 passes; it is written first and fails because the module does not exist.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Task 37

**Files likely touched:**
- `web/src/channelRouter.ts`, `web/src/channelRouter.test.ts`

**Estimated scope:** Medium

### Task 40: R226 and R228 the tile layout

**Description:** `tileLayout.ts` holds `layoutTiles(view, elk, density)`: tiles cut from the view, frame tiles laid
out by ELK with ports on their own edge, the tiles packed by ELK `rectpacking`, and lines between tiles routed by
`routeChannels`, with names where a level run has room. C209 and C210 print the time and the moved share.

Passed 2026-11-22: W226, W227 and W229 failed first (`Cannot find module './tileLayout'`), then passed. C209:
50 ms (defaults) and 1880 ms (`frameBy=namespace`) in Node; C210: 1.0% and 27.7%.

**Acceptance criteria:**
- [x] W226, W227 and W229 pass; each is written first and fails because the module does not exist.
- [x] C209 and C210 print under `pixi run web-test`.

**Verification:**
- [x] Tests pass: `pixi run web-test`
- [x] Type check prints nothing: `cd web && pixi run npx tsc --noEmit`

**Dependencies:** Tasks 38 and 39

**Files likely touched:**
- `web/src/tileLayout.ts`, `web/src/cardLayout.ts`, `web/src/cardLayout.test.ts` (the tests reuse W211's checks)

**Estimated scope:** Medium

### Task 41: R229 the tile page

**Description:** The canvas lays out with `layoutTiles` when `layout` is `tiles`, and the layout key holds the value.
`CardCanvas.tsx` takes `fitPlace` from `cardLayout.ts`. B213 opens `?layout=tiles` and switches back to `flow`;
C211 records the layout time of the 300-card page with tiles.

Passed 2026-11-22: B213 passed; C211 82 ms and 1757 ms, under 2000 ms.

**Acceptance criteria:**
- [x] B213 passes; C211 is printed and under 2000 ms, or the builder stops and reports.

**Verification:**
- [x] Tests pass: `pixi run e2e`
- [x] Build succeeds: `pixi run web-build`

**Dependencies:** Task 40

**Files likely touched:**
- `web/src/CardCanvas.tsx`, `web/src/App.tsx`, `web/e2e/cards.spec.ts`

**Estimated scope:** Small

### Task 42: Screenshots of step 5, and the spec's record

**Description:** B214 saves `small-tiles-light.png` and `300-tiles-dark.png`. The builder opens both. The spec
records what each shows, C209 to C211, the test counts and the Status cells of R225 to R229.

Passed 2026-11-22: the gate run wrote `small-tiles-light.png` and `300-tiles-dark.png`; both were opened. The
spec records what they show, C209 to C211, the gate counts and the Status cells of R225 to R229. The run also
rewrote four older shots of the `flow` page, which step 5 does not change; they were restored with `git checkout`.

**Acceptance criteria:**
- [x] The builder has looked at the two new files; the spec records what they show.
- [x] The Status cells of R225 to R229 read "built, passing" with their tests; H202 stays open for the owner.

**Verification:**
- [x] Manual check: the two screenshots, opened one by one
- [x] `git status docs/shots/clickable-graph/` shows no change

**Dependencies:** Task 41

**Files likely touched:**
- `docs/shots/readable-graph/`, `spec/SPEC-web.md`, `tasks/plan.md`, `START-HERE.md`

**Estimated scope:** Small

### Task 43: Names between tiles cover nothing; more space between tiles

**Description:** The owner opened the tile layout and asked why text overlapped the lines, and for more space between
the tiles. On the live snapshot 4 of 7 names between tiles lay over another line and 4 over another name: R228 put each
name on the longest level run with no check, and the router spread lines 4 px apart. Now a name sits only where it
covers no other line, name, card or frame header; level runs that share a channel stand up to 18 px apart; tiles
stand 64 px apart ([ADR-050](../../docs/decisions/ADR-050-names-between-tiles-cover-nothing.md)). W229 checks the
rule on four views.

Passed 2026-11-22: `spikes/tiles/overlap.ts` counts 0 names over anything on the four views at every gap tried; W229
passes; on the live snapshot 7 of 8 lines between tiles keep their name, fitted text 10.6 px. C211 1877 ms with
`frameBy=namespace`. C210 on the 300-node defaults rose to 90.3% at 64 px (1.0% at 40 px): recorded, not tuned.

**Acceptance criteria:**
- [x] No name between tiles covers another line, name, card or frame header (W229, four views).
- [x] ADR-050 records the owner's words, the rule, the gap and the numbers; ADR-049 names it in its status.

**Verification:**
- [x] Tests pass: `pixi run web-test`, `pixi run e2e`
- [x] Manual check: `small-tiles-light.png` and `300-tiles-dark.png`, opened again

**Dependencies:** Task 42

**Files likely touched:**
- `web/src/tileLayout.ts`, `web/src/channelRouter.ts`, `web/src/cardLayout.test.ts`, `spec/SPEC-web.md`,
  `docs/decisions/`

**Estimated scope:** Small

## Checkpoint: `readable-graph` step 5

Passed 2026-11-22: `pixi run web-test` 80 passed; `cd web && pixi run npx tsc --noEmit` printed nothing;
`pixi run web-build` exit 0; `pixi run e2e` 44 passed, none skipped; `pixi run test` 101 passed, 16 deselected.
C211 82 ms and 1757 ms; W14 3.0% and C204 2.7%. Not committed: the owner says when. CONSTRAINTS.md is unchanged.

- [x] `pixi run web-test`, `cd web && pixi run npx tsc --noEmit` (prints nothing), `pixi run web-build`,
  `pixi run e2e` and `pixi run test` all pass, with W225 to W229, B213 and B214.
- [x] C209 to C211 are printed; C211 under 2000 ms; W14 and C204 stay under 10%.
- [x] The two new screenshots are looked at; `docs/shots/clickable-graph/` is unchanged.
- [x] Q11 is in the spec, open for the owner.
- [x] The owner's command to see step 5 on the live system is in the report.
