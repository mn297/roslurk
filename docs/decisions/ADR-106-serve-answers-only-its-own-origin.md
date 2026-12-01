# ADR-106: `serve` answers only requests addressed to it, and only its own pages; it has no login

## Status
Proposed: a builder's ruling, open for the owner.

## Date
2026-11-30

## Context
`roslurk serve` has no login. It binds `127.0.0.1` by default, so no other machine reaches it. A page from another
site in the same browser still could:

- A WebSocket has no same-origin rule. A script on any site can open `ws://127.0.0.1:8767/ws` and name topics, and
  `serve` then subscribes to them and sends their messages to that script.
- DNS rebinding: a site's name first resolves to its own server, then to `127.0.0.1`. The browser then treats
  `serve`'s answers as that site's own and lets its script read `/api/snapshot`, `/api/scan` and `/api/env`.

`--host` binds another address, and nothing warned that the port is then open to everyone on that network. The
security review before the first public release listed both (its findings 1 and 2).

Decided by: the builder, on the review's proposal.

## Decision
- One aiohttp middleware checks every request before its route.
- **Host.** The request's `Host` header must name the port `serve` listens on and one of these hosts, without case:
  `127.0.0.1`, `localhost`, `[::1]`, or the `--host` value (an IPv6 literal in brackets). With a wildcard `--host`,
  `0.0.0.0` or `::`, a host that is an IP address literal also passes: a rebinding attack always names a domain, so a
  literal address cannot be one. Any other `Host`, or none, gets 403.
- **Origin on `/ws`.** An `Origin` header must equal `http://` plus the request's `Host`, without case. Any other
  gets 403 before the handshake. A request with no `Origin` passes: every browser sends one on a WebSocket handshake,
  so a request without one comes from a program, such as the project's tests, `curl` or `websocat`, which the Host
  check already limits.
- **`Sec-Fetch-Site` on `/api/*`.** A value other than `same-origin` or `none` gets 403. A request without the header
  passes, for the same reason.
- A `--host` that is not `localhost` and not a loopback address prints one line on standard error: anyone who can
  reach the port can read the graph and subscribe.
- `serve` gets no login. `SECURITY.md` says so: bind it to loopback, and reach it from another machine through an SSH
  tunnel to the same port number.

## Alternatives Considered
### A secret token in the URL
Rejected for now. It needs a way to hand the token to the browser, and every link, test and README line of `serve`
changes. The checks above close the two browser attacks; a user who binds to a network still trusts that network.

### Any port for the loopback names
Rejected. The review named the exact `Host` list. The port check costs one case: an SSH tunnel from another local port
number gets 403.

### An `Origin` check on `/api/*` in place of `Sec-Fetch-Site`
Rejected. A browser sends no `Origin` on a same-origin `GET`, so a missing `Origin` there says nothing.
`Sec-Fetch-Site` is sent on every request by current browsers.

## Consequences
- Cost if wrong: a setup we did not foresee gets 403: a reverse proxy that rewrites `Host` or terminates TLS (the
  `Origin` then starts with `https://`), a tunnel to another local port number, a page opened by a host name while
  `serve` binds a wildcard address. The 403 text names what was refused.
- The page's dev mode (`npm run dev`) proxies to port 8767. `web/vite.config.ts` sets the backend's `Host`, and sets
  the backend's `Origin` on a WebSocket only when the browser's `Origin` is the dev server's own, so the check keeps
  its meaning there.
- `run` passes the port to `make_app`. A `make_app` with no port (the tests) takes the local port of each request's
  connection.
- Binds [../../spec/SPEC-web.md](../../spec/SPEC-web.md) (R951 to R953) and `SECURITY.md`.
