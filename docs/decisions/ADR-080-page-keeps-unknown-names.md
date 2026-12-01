# ADR-080: The page keeps names it does not know, and one test checks the facts it copies from Python

## Status
Accepted. Changes two rules of [../../spec/SPEC-web.md](../../spec/SPEC-web.md): R520 ("an unknown check name is
dropped") and the rule "unknown keys leave on the first change" of the settings panel's gaps.

## Date
2026-11-25

## Context
The page drops names it does not know, and says nothing:

- A doctor finding whose check is not in the page's own list (`doctor.ts:17`) never shows, even with
  `?check=<name>`. The `doctor` message already carries `checks`; the page does not read it (item W3 of
  [../research/groundwork/audit-web.md](../research/groundwork/audit-web.md)).
- An unknown check name in the URL's `check=` or `skip=` is dropped (SPEC-web R520).
- `withSettings` keeps a closed list of URL keys (`systems.ts:198`). Any other key leaves at the first settings
  change (item W8). `timeline` and the plot will add keys.

The page also copies five facts from Python, with no test that reads both sides (item W2):

| Fact | Page | Python |
|---|---|---|
| The check names | `doctor.ts:17` `CHECKS` | `doctor.py:14` `CHECKS` |
| The infrastructure topics | `view.ts:48` `INFRA_TOPICS` | `query.py:10` |
| The quiet time of a tap | `doctor.ts:30` `QUIET_S` | `budget.py:18` `QUIET_SECONDS` |
| The most topics a page may watch | `messages.ts:11` `WATCH_MAX` | `messages.py:17` |
| The number of domains the scan reads | `systems.ts:135` "233 domains" | `text.py:178` |

The owner was asked on 2026-11-25, with three choices: show, keep and test; the test only; no change.

Decided by: the owner, on 2026-11-25 (the builder's recommendation).

## Decision
- The page takes the list of checks from the `doctor` message, plus its own `silent`. A finding of a check the page
  does not know is listed and counted like any other. It marks the row or card whose name is its subject, by the
  rule that SPEC-web writes first.
- A check name in `check=`, `skip=` or `ignore=` stays in the URL, known or not.
- When a setting changes, the page rewrites the keys of the settings table only. Every other key stays as it is.
- One fast test reads the five facts above on both sides and fails when a copy differs.

## Alternatives Considered
### The parity test only
Rejected by the owner. A new check in `doctor.py` would pass the test only after a page edit, and the page would
still drop the URL keys that `timeline` adds.

### No change
Rejected by the owner.

### Send the facts on the wire
Not chosen now. The `start` message could carry the infrastructure names, and the `doctor` message each check's
severity and default. That is a wire change (SPEC-snapshot and SPEC-doctor first). It can come later, and the
parity test then shrinks.

## Consequences
- A new check in `doctor.py` shows on the page with no page edit.
- A stale key, such as `expand`, stays in the URL. The page ignores it.
- Cost if wrong: a typo in `check=` stays in the URL and matches nothing. Today it is dropped, and the user does not
  see it either.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R520, the settings panel's gaps, Doctor on the page).
