# ADR-014: `aiohttp` serves HTTP, WebSocket and static files

## Status
Accepted

## Date
2026-11-19

## Context
`roslurk serve` needs an HTTP route for the latest snapshot, a WebSocket that pushes snapshots, the built web files,
and a test client for the fast tests.

Decided by: planner.

## Decision
`aiohttp` serves HTTP, the WebSocket and the static files, and its test client runs the server tests. In `src/`, only
`server.py` imports `aiohttp`. `cli.py` imports `roslurk.server` only inside `serve`, so the other commands do not load
`aiohttp`.

## Alternatives Considered
### Starlette with uvicorn
Rejected. `aiohttp` is one dependency that gives the server, the WebSocket, static files and a test client.

### `websockets`
Rejected for the same reason.

## Consequences
- Cost if wrong: swap `server.py`, about 150 lines.
- Tests use `aiohttp.test_utils.TestServer` and `TestClient` inside `asyncio.run`, with no pytest plugin.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md).
