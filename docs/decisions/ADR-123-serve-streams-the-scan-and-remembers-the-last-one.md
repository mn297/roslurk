# ADR-123: `serve` streams the scan to the page as JSON lines and remembers the last finished scan

## Status
Proposed: a builder's ruling, open for the owner. Changes R415 of [../../spec/SPEC-web.md](../../spec/SPEC-web.md):
the scan child runs with `--stream`, and "nothing is kept between scans" no longer holds.

## Date
2026-11-30

## Context
`GET /api/scan` answered one scan message when the scan child ended, and the server kept nothing between requests.
The page showed the shell row alone for the 10 s of each scan, also on a reload one second after the last scan.

With [ADR-121](ADR-121-the-scan-reports-partial-results.md) the scan reports its result so far. The page needs a way
to get each one, and something to show before the first one.

Decided by: the builder. The orchestrator of `early-rows` fixed the outline: a stream, one shared run, a late joiner
gets the newest partial result at once, the last finished scan is remembered in memory only and shown with its age.

## Decision
- **One path, two answers.** `GET /api/scan` with `Accept: application/x-ndjson` answers a stream of JSON lines.
  Without that header it answers one scan message when the scan ends, as before. Both share one run (R415).
- **The lines.** Each line is one scan message. The last line of a scan that ends well has `done` true. A scan that
  fails ends the stream with one `scan_failed` line that holds the text the 502 answer held.
- **A late joiner** gets the run's newest partial result at once: as its first line, or as its second after the
  remembered scan.
- **The last finished scan** stays in the server's memory. Every stream opens with it when there is one, with one
  more key, `age`: the seconds since that scan ended. A request that joins a running scan gets it too, right
  before the newest partial result, so a page that reloads in a scan's first second does not show an empty list.
  Nothing is written to disk, and the memory ends with `serve`.
- **The child.** `serve` runs `roslurk scan --json --stream`, reads its standard output by line, and hands each line
  with `done` false to the open streams.
- **The page** asks for the stream and replaces the scan it holds with each line. One rule beside "replace": a
  partial result with no row leaves a remembered result in place, so the remembered rows do not blink away in the
  scan's first second. The first partial result with a row, or the final one, replaces them.
- **The words.** While the list shows a remembered result it says `Rows from a scan N s ago.`, and
  `Rows from a scan N s ago. A new scan is running.` while a scan runs; N counts up, and reads `N min` from 120 s.
  The scan sentence starts with `Listening` and `probing` while the scan runs, `Listened` and `probed` after.

## Alternatives Considered
### Server-sent events
`EventSource` reads them with no code for lines. Rejected: it reconnects by itself when the stream ends, and each
reconnect would start a scan; it cannot send an `Accept` header, so it needs a path of its own; and a failed scan
needs a named event either way.

### A path of its own, `/api/scan/stream`
Clearer in a route table. Not chosen: the page still makes one `GET /api/scan` per scan, so the browser tests that
count or hold that request (B408, B411) keep testing the page as it is, and `curl /api/scan` keeps its one
document. Cost if wrong: a proxy that drops `Accept` gives the page the old answer, which the page still reads.

### The scan on the page's WebSocket
Rejected: the socket belongs to one hub and one address; the scan belongs to the whole `serve`.

### Keep the remembered scan in a file
Rejected by the outline: memory only. A fresh `serve` shows the first rows about one second after the page opens.

### Merge remembered and fresh rows in the page
The remembered rows of systems not yet heard would stay, marked old, until the scan ends. Rejected by the outline: no
merge logic in the page. Cost: after the first fresh row comes, the rows of slower systems leave the list until the
scan hears them again; a task in [../../tasks/todo.md](../../tasks/todo.md) holds the question for the owner.

## Consequences
- Cost if wrong: one more message type (`scan_failed`), one more key (`age`), and a stream reader in the page.
- A remembered result has no age limit. The list says how old it is; a scan started with the same request replaces
  it within the listening time.
- A page that leaves mid-stream does not end the scan: the run belongs to the server, and the next request joins it.
- `--scan-file` reads a file of several lines as partial results and a final one, so the browser test of an early row
  needs no network.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R1030 to R1036) and
  [../../spec/SPEC-cli.md](../../spec/SPEC-cli.md) (R1037).
