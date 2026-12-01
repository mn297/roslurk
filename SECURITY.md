# Security

## Report a vulnerability

Report it in private, through GitHub's private vulnerability reporting:

https://github.com/mn297/roslurk/security/advisories/new

That is the repository's Security tab, then "Report a vulnerability". Do not open a public issue for it.

Say which version you run (`roslurk --version`), the command you ran, what happened and what you expected.

## Which versions get fixes

The newest release.

## What roslurk opens

- `roslurk serve` has no login, no token and no TLS. Whoever reaches its port reads the graph, the scan of the
  machine's DDS systems and the live messages of the topics a page names, and makes `serve` subscribe to them. Keep
  it bound to loopback, the default `127.0.0.1`. To watch from another machine, forward the port over SSH to the same
  port number. `--host` binds another address, and `serve` then prints a warning; do it only on a network you trust.
- `serve` refuses (403) a request whose `Host` header is not `127.0.0.1`, `localhost` or `[::1]` with its port, or
  the `--host` value; a WebSocket whose `Origin` is not its own; and an `/api/` request that a browser marks as sent
  by another site's page (`Sec-Fetch-Site`). So a page of another site in the same browser cannot use it, through
  DNS rebinding or a direct WebSocket. Every answer carries `X-Content-Type-Options: nosniff` and a
  Content-Security-Policy that allows the page's own origin only.
- `serve` bounds what a page or the network can make it hold: page frames of at most 256 KiB, the newest frame of
  each kind for a page that reads slowly, a socket closed past 100 waiting change messages, at most 4096 kept
  `ros_discovery_info` samples and 10 000 scan sightings per domain.
- Names come from the watched system. The command line prints them with every character outside printable ASCII
  escaped, and its JSON output is ASCII, so a name cannot send control sequences to your terminal.
- A snapshot names the machines and the processes it saw. The file of `roslurk dump`, a recording of
  `serve --record` and the snapshots `serve` sends to its pages hold the host name of every process in the graph, and
  the `local` section holds the host name of the machine that runs roslurk and the executable path of each of its
  processes in the graph, such as `/home/USER/ws/install/.../talker`. Read a file before you share it, and keep
  `serve` on loopback where those names are private.
- No other command serves anything. Each graph command joins a DDS domain as a read-only participant.
  `roslurk scan` listens for DDS discovery packets and probes the local domains on `lo`. It also probes the
  domain of `ROS_DOMAIN_ID` on each physical interface that holds one IPv4 address, as a read-only participant, for
  its listening time;
  `scan --passive` sends nothing. The systems list of `serve` runs such a scan each time it scans.
- roslurk publishes nothing, calls no service and sets no parameter on the system it watches.
