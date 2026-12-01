# Groundwork: a clean-up before `trace`, from two design audits

Written 2026-11-24. Status: **accepted** on 2026-11-25; **built** on 2026-11-26; **merged** to
`main` on 2026-11-29. The owner chose the recommendation on all four decisions below
([ADR-077](../decisions/ADR-077-groundwork-before-trace.md) to
[ADR-080](../decisions/ADR-080-page-keeps-unknown-names.md)). The slice is Phase 9 of
[tasks/plan.md](../../tasks/plan.md), with Tasks 108 to 136 in
[tasks/archive/groundwork.md](../../tasks/archive/groundwork.md).

Two reviews read the code on `main` at `74e1ca8` and changed nothing. The full reports are:

- [groundwork/audit-python.md](groundwork/audit-python.md): `src/roslurk`, `tests`, `tests/slow`. It has 25 findings
  (P1 to P25), a keep list, a module map and a 16-step order.
- [groundwork/audit-web.md](groundwork/audit-web.md): `web/src`, `web/e2e`, the web config. It has 25 findings (W1 to
  W25), a keep list, a module map and an 18-step order.

When the reviews ran, the fast suite passed (175 tests in 18.12 s), and so did Vitest (131 tests in 11.08 s) and
`tsc`. The slow suite and Playwright did not run. So each report marks every claim about live DDS or about the e2e
behaviour PLAUSIBLE, not CONFIRMED.

## Verdict

The foundation is sound. The pure rule modules on both sides stay as they are. On the Python side these are `names`,
`model`, `assemble`, `query`, `doctor`, `budget`, `rates`, `address` and `messages`. On the web side they are
`cards`, `facts`, `channelRouter`, `decode` and the settings table `CHOICES`.

The debt sits in two places:

- **The glue.** In Python: `server.py`, `dds_observer.py`, `cli.py` and `scan.py`. In the page: `App.tsx`,
  `CardCanvas.tsx` and `InspectPanel.tsx`. Each holds several jobs.
- **Five server facts that the page copies by hand, with no test that they match:** `CHECKS`, `INFRA_TOPICS`,
  `QUIET_S`, `WATCH_MAX` and the 233 domains.

## What was checked again

After the reviews, these claims were opened again in the code, and each one held:

| Claim | Lines |
|---|---|
| Three copies of "watch, take the last raw graph, assemble". Only the hub's copy drops equal content and numbers it | `src/roslurk/server.py:186-200`, `src/roslurk/cli.py:223-234`, `src/roslurk/scan.py:422-436` |
| A tap's reader QoS is fixed, and a tap keeps only its newest sample, with no time | `src/roslurk/dds_observer.py:346`, `:365-366` |
| One `SCHEMA = 1` for every message, and `from_wire` takes that value only | `src/roslurk/model.py:6`, `:151` |
| A crash exits 1, the code for "found nothing" | `src/roslurk/cli.py:361-367` catches only `CliError` and `BrokenPipeError` |
| The check list is written twice, and two functions are named `doctor_text` | `src/roslurk/doctor.py:14`, `web/src/doctor.ts:17`; `src/roslurk/server.py:463`, `src/roslurk/text.py:279` |
| `buildView`, `layoutKey` and `matchTopics` have no caller outside tests | `web/src/view.ts:90`, `web/src/layout.ts:237`, `web/src/cards.ts:648` |
| The dev proxy points at 8765, and `serve` defaults to 8767 | `web/vite.config.ts:3`, `src/roslurk/cli.py:124` |
| `useDefinition` runs twice for one topic | `web/src/InspectPanel.tsx:97`, `:170` |
| `withSettings` keeps a closed list of URL keys, so a new key is lost at the first settings change | `web/src/systems.ts:198` |

## The plan, in four phases

| Phase | Python | Web | Cost | Guard |
|---|---|---|---|---|
| A. Mechanical, no behaviour change | Shared test helpers and a `conftest.py`: the server tests spend 16.7 s of 18 s waiting on wall-clock constants (P20, P21). Small dedupes, such as the highest domain, which is in 4 files (P23, P24). Every JSON document built in `messages.py` (P8). One function per CLI command, in place of an 80-line `if` chain (P10). One table of doctor checks with a stable finding id (P7) | `noUnusedLocals` (2 errors). Proxy port 8765 to 8767 (W23). One `wire.ts` (W2). One `url.ts` (W8). One `ids.ts` (W4). Card geometry written once (W11). Shared e2e helpers, and e2e stops rewriting `docs/shots/` on every run (W15) | about 4 days | 175 fast tests, 131 Vitest tests, `tsc` |
| B. Delete dead code | Fixture writers move out of `src/` into `tools/` (P15) | The dot view: `buildView`, `topicShape.ts`, `layoutKey`, `matchTopics` and half of `uiState.ts`. That is about 330 lines with no caller (W5) | about 1 day | A CONSTRAINTS.md exception, in its own commit |
| C. Foundation for the next slices | `feed.py`: one snapshot feed for the hub, the CLI and the scan (P1). One place builds an observer (P3). `_Hub` split into hub, tap desk and ledger (P4). A `TapSpec` record (P5). `dds_observer.py` split in four (P12), after fast tests for its pure parts (P22) | `buildCards` scans the snapshot once (W10). `layoutScheduler.ts` comes out of `CardCanvas`, with tests (W6). `definitionStore.ts` takes decoding out of hooks (W7). `session.ts` owns the socket and the stores (W1) | about 2.5 weeks | The slow suite for the observer split. New unit tests for the web stores come first |
| D. Inside their slices | A `GraphIndex` for `trace` (P17). The silent rule moves into `RateCounter` (P13). For `timeline`: the hub takes snapshots, a ring, replay, and the schema rule for files (P2, P9, P16). For the plot: a sample queue with a time (P6) | The ring and the scrubber on `session.ts`. The plot on `definitionStore.ts` | per slice | |

Python and web can run in parallel. Each step is one commit, and each step keeps every suite green. The specs name
files and functions (for example `spec/SPEC-web.md:150-200` and the module table of
[spec/capability-map.md](../../spec/capability-map.md)). So each move edits its spec in the same change, as
[AGENTS.md](../../AGENTS.md) asks.

## Decisions, answered by the owner on 2026-11-25

Each one changes behaviour or a rule, so it needs the owner's yes and a spec edit first.

1. **Exit codes.** A crash exits 2, and Ctrl-C exits 130. Today both exit 1, the code for "found nothing"
   (`spec/SPEC-cli.md:198`, ADR-028). Recommendation: yes. Scripts that use `wait` and `diff` must tell "no change"
   from "could not run". Answered yes ([ADR-078](../decisions/ADR-078-crash-exits-2-ctrl-c-130.md)). Correction of
   2026-11-25: only the crash exits 1. Ctrl-C on `dump` already exits 130, by Python's SIGINT, but with a
   traceback; Ctrl-C on `serve` exits 0, and ADR-078 keeps that.
2. **The dot view.** Delete it and its tests. This needs a CONSTRAINTS.md Exceptions entry in its own commit.
   Recommendation: yes. Answered yes ([ADR-079](../decisions/ADR-079-delete-the-dot-view.md)).
3. **What the page does with names it does not know.** Today the page drops an unknown doctor check and drops URL
   keys outside its list, and says nothing (`spec/SPEC-web.md:1875`, `:2882`). The proposal: the page shows the
   unknown check and keeps the unknown key, and one new test compares the five copied server facts with Python.
   Recommendation: yes. Answered yes ([ADR-080](../decisions/ADR-080-page-keeps-unknown-names.md)).
4. **Scope.** Recommendation: phases A, B and C now, and phase D with each slice. Every item in C has two or more
   users today. The items in D have none yet, so building them now would guess their shape. Answered yes
   ([ADR-077](../decisions/ADR-077-groundwork-before-trace.md)).

Two options from the Python report would need a new ADR, so they stay open until their slice: a fake source written
as an address, `fake:PATH` (ADR-026), and one schema version per message type (ADR-007). The second one must be
settled before the first recording file exists (P9).

## Next step

Done on 2026-11-25: `groundwork` is a slice before `trace` in [tasks/plan.md](../../tasks/plan.md), with its tasks
in [tasks/archive/groundwork.md](../../tasks/archive/groundwork.md). Phase A starts with Task 109 (Python) and Task 115 (web).

## Phase D items, checked again on 2026-11-29

The audit read the code at `74e1ca8`, before `groundwork` moved it. Before the `trace` and `timeline` specs were
written, each phase D claim was opened again in the code on `groundwork-merged` (`bfd40ca`). Every claim still
holds; the lines moved.

| Item | The audit's claim | Today | Lines today |
|---|---|---|---|
| P2 | A hub takes raw DDS graphs only | Holds. The feed sits between the observer and the hub since P1, and it too takes a `RawGraph`. The fake source still spells ROS names as DDS names so that `assemble` can turn them back | `src/roslurk/observer.py:30`, `src/roslurk/server.py:354-363`, `src/roslurk/feed.py:34`, `src/roslurk/scenario.py:37` |
| P9 | One `SCHEMA` covers every message type, and each reader takes that one value | Holds | `src/roslurk/model.py:6`, `:151-152`; `src/roslurk/messages.py:159`, `:177` |
| P16 | A hub's start and stop run on the event loop | Holds: `_Hubs.join` calls the opener and `hub.start()`, and `_close` and `_expire` call `hub.stop()`, with no executor. `stop` joins the graph thread and the taps thread, which may sit in a type fetch of up to 2 s | `src/roslurk/server.py:475`, `:480`, `:507`, `:513`; `src/roslurk/dds_observer.py:99`; `src/roslurk/dds_taps.py:34`, `:142` |
| P16 | One flush takes 25.7 ms on the 300-node fixture | 29.2 ms on `scenario_300.json` (spike 7, each part apart): `assemble` 5.1 ms, `to_wire` 6.8 ms, which still runs twice, once in the feed and once in the hub, and the doctor message 10.4 ms | `src/roslurk/feed.py:36-37`, `src/roslurk/server.py:363-368` |
| P17 | Each reader builds its own table of the snapshot | Holds. The per-finding endpoint table moved from `text.py` to `doctor.py` with P7. Two participant tables are left in `text.py`, and one in `doctor.py` | `src/roslurk/doctor.py:168`, `:177`; `src/roslurk/text.py:45`, `:101` |

What the two specs do with them: `trace` builds the index of P17 (R701, and R726 for the existing readers, in
[../../spec/SPEC-cli.md](../../spec/SPEC-cli.md)). `timeline` settles P9 first
([ADR-089](../decisions/ADR-089-one-schema-version-per-message-type.md), R801), needs P2 only for its recording step
(R812) and measures P16's flush before it moves anything off the event loop (C802 in
[../../spec/SPEC-web.md](../../spec/SPEC-web.md)).
