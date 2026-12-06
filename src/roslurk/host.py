"""Read this host's facts: its interfaces and their order, its IPv4 addresses, its socket tables and its processes.

The readers run `ip` and `ss` or ask the kernel, and change nothing. The parsers take the programs' text and return
values, so tests feed them recorded text.
"""

import functools
import ipaddress
import os
import re
import socket
import subprocess
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from roslurk.programs import ascii_text
from roslurk.stale import ProcFacts, Processes

Addresses = Mapping[str, tuple[ipaddress.IPv4Interface, ...]]  # interface name -> its IPv4 addresses, in order


MACHINE_ID_FILE = Path("/etc/machine-id")


@functools.cache
def machine_id() -> str | None:
    """Return this host's machine ID, the 32 hex digits of `/etc/machine-id`, or None when the file cannot be read."""
    try:
        return MACHINE_ID_FILE.read_text(encoding="ascii").strip() or None
    except (OSError, UnicodeDecodeError):
        return None


def host_name(announced: str) -> str:
    """Give this host's name for this host's machine ID, and every other text as it is.

    Fast DDS 3 announces the machine ID of a process's host where Fast DDS 2 announces the host's name.
    """
    return socket.gethostname() if announced == machine_id() else announced


def loopback_name() -> str:
    """Give the kernel's name for this host's loopback interface: `lo0` on macOS, `lo` on Linux."""
    return "lo0" if sys.platform == "darwin" else "lo"


def interface_names() -> dict[int, str]:
    """Map each network interface of this host, by its kernel index, to its name, and the loopback one to `lo`.

    An address names the loopback interface `lo` on every host, so a scan on macOS lists `lo` where the kernel says
    `lo0`.
    """
    own = loopback_name()
    return {index: "lo" if name == own else name for index, name in socket.if_nameindex()}


def physical_interfaces() -> frozenset[str]:
    """Name the interfaces backed by a device, such as `eno1`, as opposed to `lo`, bridges and tunnels."""
    return frozenset(name for _, name in socket.if_nameindex() if Path(f"/sys/class/net/{name}/device").exists())


def interface_order(names: Mapping[int, str], physical: frozenset[str]) -> list[tuple[int, str]]:
    """Sort `(index, name)` pairs as the scan joins them and the page lists them: physical, then `lo`, then by name."""
    return sorted(names.items(), key=lambda pair: (pair[1] not in physical, pair[1] != "lo", pair[1]))


def parse_addresses(ip_text: str) -> dict[str, tuple[ipaddress.IPv4Interface, ...]]:
    """Read `ip -o -4 addr show` text into each interface's IPv4 addresses with their prefixes, in the listed order."""
    found: dict[str, list[ipaddress.IPv4Interface]] = {}
    for line in ip_text.splitlines():
        fields = line.split()
        if len(fields) < 4 or fields[2] != "inet":
            continue
        try:
            address = ipaddress.IPv4Interface(fields[3])
        except ValueError:
            continue
        found.setdefault(fields[1].partition("@")[0], []).append(address)
    return {name: tuple(addresses) for name, addresses in found.items()}


def read_addresses() -> dict[str, tuple[ipaddress.IPv4Interface, ...]]:
    """Return this host's IPv4 addresses by interface from `ip -o -4 addr show`, or none when `ip` fails."""
    try:
        done = subprocess.run(["ip", "-o", "-4", "addr", "show"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return {}
    return parse_addresses(done.stdout) if done.returncode == 0 else {}


PROC = Path("/proc")


def pid_alive(pid: int) -> bool:
    """Tell whether process `pid` runs on this host, by `/proc/PID/stat`; on a host with no `/proc`, always true.

    A zombie has ended, though its `/proc/PID` stays until its parent reaps it, so state `Z` reads as not alive.
    """
    if not PROC.is_dir():
        return True
    try:
        stat = (PROC / str(pid) / "stat").read_text()
    except OSError:
        return False
    return stat.rpartition(")")[2].split()[:1] != ["Z"]


CMDLINE_BYTES = 4096  # bytes of /proc/PID/cmdline read; a kept program holds at most 512 characters


def read_proc(pid: int) -> ProcFacts | None:
    """Read what this host's process table says about `pid`: its program file, command line words and short name.

    Each text is ASCII, by `programs.ascii_text`. A file that cannot be read gives None or no words, and when none can
    the answer is None: a process may end, or belong to another user, at any moment, and the reader raises nothing.
    """
    folder = PROC / str(pid)
    try:
        exe: str | None = ascii_text(os.readlink(os.fsencode(folder / "exe")))
    except OSError:
        exe = None
    try:
        with open(folder / "cmdline", "rb") as file:
            words = file.read(CMDLINE_BYTES).split(b"\0")
    except OSError:
        words = [b""]
    if words[-1] == b"":
        words.pop()  # The kernel ends the last word with a NUL too.
    try:
        comm: str | None = ascii_text((folder / "comm").read_bytes().removesuffix(b"\n"))
    except OSError:
        comm = None
    argv = tuple(map(ascii_text, words))
    if exe is None and not argv and comm is None:
        return None
    return ProcFacts(exe, argv, comm)


def local_processes() -> Processes:
    """Name this host as its processes' host, with `pid_alive` as the check and `read_proc` as the reader."""
    return Processes(socket.gethostname(), pid_alive, read_proc)


def processes_of(observer: object) -> Processes:
    """Give the processes an observer carries, as a fake one names its own host, else this host's."""
    return getattr(observer, "processes", None) or local_processes()


def read_socket_table() -> str | None:
    """Return what `ss -H -ulnp` prints, or None when `ss` is missing or fails."""
    try:
        done = subprocess.run(["ss", "-H", "-ulnp"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired):
        return None
    return done.stdout if done.returncode == 0 else None


_USER = re.compile(r'\("([^"]*)",pid=(\d+)')
_PID = re.compile(r"pid=(\d+)")


@dataclass(frozen=True)
class SocketRow:
    """One line of `ss -H -ulnp` that names its processes: the local UDP port and who holds it."""

    port: int
    users: tuple[tuple[str, int], ...]  # (process name, pid) of each user whose name `ss` prints in plain quotes
    pids: tuple[int, ...]  # every `pid=N` of the line, also of a user whose name holds a quote


def socket_rows(ss_text: str) -> list[SocketRow]:
    """Read `ss -H -ulnp` text into one row per line that has a `users:` part and a numeric local port in field 4."""
    rows = []
    for line in ss_text.splitlines():
        fields = line.split()
        port = fields[3].rpartition(":")[2] if len(fields) >= 4 else ""
        if "users:" not in line or not port.isdecimal():
            continue
        users = tuple((name, int(pid)) for name, pid in _USER.findall(line))
        rows.append(SocketRow(int(port), users, tuple(int(pid) for pid in _PID.findall(line))))
    return rows


def read_tcp_table() -> str | None:
    """Return what `ss -H -tnp` prints, or None when `ss` is missing or fails, or prints a byte that is not UTF-8."""
    try:
        done = subprocess.run(["ss", "-H", "-tnp"], capture_output=True, text=True, timeout=10)
    except (OSError, subprocess.TimeoutExpired, UnicodeDecodeError):
        return None
    return done.stdout if done.returncode == 0 else None


def _tcp_end(text: str) -> tuple[str, int] | None:
    # An IPv4-mapped address, `[::ffff:127.0.0.1]`, is the IPv4 socket that a router listening on `[::]` sees.
    address, _, port = text.rpartition(":")
    if address.startswith("[::ffff:") and address.endswith("]"):
        address = address[len("[::ffff:"):-1]
    return (address, int(port)) if port.isascii() and port.isdecimal() and len(port) <= 5 else None


def tcp_owners(ss_text: str) -> dict[tuple[tuple[str, int], tuple[str, int]], tuple[str, int] | None]:
    """Map each TCP socket of `ss -H -tnp` text, by its local and peer address and port, to its first process.

    The process is a name and PID, or None: `ss` names a socket's process only to the user who owns it, and cuts the
    name to 15 characters.
    """
    owners = {}
    for line in ss_text.splitlines():
        fields = line.split()
        if len(fields) >= 5 and (local := _tcp_end(fields[3])) and (peer := _tcp_end(fields[4])):
            user = _USER.search(line)
            owners[local, peer] = (user[1], int(user[2])) if user else None
    return owners
