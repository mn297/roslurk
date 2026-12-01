import dataclasses
import json
import os
import sys
from pathlib import Path

import pytest

from roslurk import host
from roslurk.assemble import assemble
from roslurk.fake_observer import FakeObserver
from roslurk.model import Local, Participant, Program, Snapshot, Source, from_wire, to_wire
from roslurk.programs import LocalPrograms, bounded, program_of, program_words, with_local
from roslurk.scenario import FAKE_SOURCE, load_scenario
from roslurk.stale import ProcFacts, Processes
from tests.helpers import FIXTURES

TALKER_ID = "010f00000000000300000000000001c1"  # /demo/talker of snapshot_small.json, PID 1003
TALKER_EXE = "/opt/ros/jazzy/lib/demo_nodes_cpp/talker"


def test_f921_to_wire_writes_schema_2_with_the_local_section(small):
    local = Local("fake-host", (Program(TALKER_ID, TALKER_EXE, (TALKER_EXE,)),))
    text = to_wire(dataclasses.replace(small, local=local))
    assert text.startswith('{"type":"snapshot","schema":2,')
    assert text.endswith(
        ',"local":{"host":"fake-host","programs":[{"participant":"' + TALKER_ID + '","exe":"' + TALKER_EXE
        + '","argv":["' + TALKER_EXE + '"]}]}}'
    )
    assert to_wire(small).endswith('"actions":[],"local":null}')


def test_f922_from_wire_reads_schema_1_and_2():
    fixture = json.loads((FIXTURES / "snapshot_small.json").read_text())
    old = {key: value for key, value in fixture.items() if key != "local"} | {"schema": 1}
    stray = old | {"local": {"host": "x", "programs": []}}
    for obj in (old, stray):
        snapshot = from_wire(json.dumps(obj))
        assert snapshot.local is None
        assert to_wire(snapshot) == (FIXTURES / "snapshot_small.json").read_text().rstrip("\n")

    with_local = fixture | {"local": {"host": "fake-host", "programs": [
        {"participant": TALKER_ID, "exe": None, "argv": [TALKER_EXE]}]}}
    assert from_wire(json.dumps(with_local)).local == Local("fake-host", (Program(TALKER_ID, None, (TALKER_EXE,)),))

    missing = {key: value for key, value in fixture.items() if key != "local"}
    for bad in (missing, fixture | {"local": 3}):
        with pytest.raises(ValueError, match="snapshot field 'local' is missing or malformed"):
            from_wire(json.dumps(bad))
    with pytest.raises(ValueError, match=r"^schema is 3; roslurk reads schema 1, 2$"):
        from_wire(json.dumps(fixture | {"schema": 3}))


def _participant(host="fake-host", pid=1003, name="talker", guid=TALKER_ID):
    return Participant(guid, "Cyclone DDS", host, pid, name)


def test_f924_read_proc_gives_three_ascii_facts_and_never_raises(monkeypatch, tmp_path):
    (tmp_path / "41").mkdir()
    os.symlink(TALKER_EXE, tmp_path / "41" / "exe")
    (tmp_path / "41" / "cmdline").write_bytes(b"talker\0--ros-args\0")
    (tmp_path / "41" / "comm").write_bytes(b"talker\n")
    (tmp_path / "42").mkdir()
    (tmp_path / "42" / "cmdline").write_bytes(b"a\x1bb\xff\xc3\xa9\\c\xe4\xb8\xad\0")
    (tmp_path / "43").mkdir()
    monkeypatch.setattr(host, "PROC", tmp_path)

    assert host.read_proc(41) == ProcFacts(TALKER_EXE, ("talker", "--ros-args"), "talker")
    odd = host.read_proc(42)
    slash = chr(92)  # one backslash, written by its code so that no editor turns an escape into its character
    word = f"a{slash}x1bb{slash}xff{slash}u00e9{slash}{slash}c{slash}u4e2d"
    assert odd == ProcFacts(None, (word,), None) and odd.argv[0].isascii()
    assert host.read_proc(43) is None and host.read_proc(44) is None

    # A process of another user: each of its three files refuses with PermissionError, as /proc does.
    (tmp_path / "45").mkdir()
    real_readlink, real_read_bytes = os.readlink, Path.read_bytes

    def refuse(path):
        raise PermissionError(13, "Permission denied", str(path))

    with monkeypatch.context() as patch:
        patch.setattr(os, "readlink",
                      lambda path: refuse(path) if b"/45/" in os.fsencode(path) else real_readlink(path))
        patch.setattr(host, "open", lambda path, mode: refuse(path), raising=False)
        patch.setattr(Path, "read_bytes",
                      lambda self: refuse(self) if self.parent.name == "45" else real_read_bytes(self))
        assert host.read_proc(45) is None
        patch.setattr(host, "open", open, raising=False)
        (tmp_path / "45" / "cmdline").write_bytes(b"secret\0")
        assert host.read_proc(45) == ProcFacts(None, ("secret",), None)

    monkeypatch.undo()
    own = host.read_proc(os.getpid())
    assert own is not None and own.exe == os.path.realpath(sys.executable) and own.argv
    assert all(text.isascii() for text in (own.exe, *own.argv, own.comm))


def test_f925_only_local_participants_are_read_and_a_reused_pid_is_dropped(small):
    here = Processes("fake-host", lambda pid: True)
    assert here.local(_participant())
    assert not here.local(_participant(host="robot"))
    assert not here.local(_participant(host=None))
    assert not here.local(_participant(pid=None))

    def kept(name, argv, comm=None):
        return program_of(_participant(name=name), ProcFacts(None, tuple(argv), comm)) is not None

    assert kept("talker", ["/opt/x/talker"])
    assert kept("python3", ["/usr/bin/python3", "/opt/l"], "l")
    assert kept("/opt/x/talker", ["talker"])
    assert kept("a_very_long_process", ["/x/other"], "a_very_long_pro")
    assert kept(None, ["/usr/bin/bash"])
    assert not kept("talker", ["/usr/bin/bash"], "bash")
    assert program_of(_participant(), None) is None
    assert program_of(_participant(), ProcFacts(None, (), "talker")) is None

    calls: list[int] = []

    def read(pid):
        calls.append(pid)
        return ProcFacts(TALKER_EXE, (TALKER_EXE,), "talker") if pid == 1003 else None

    people = (
        _participant(),
        _participant(pid=1004, name="detector", guid="b" * 32),
        _participant(host="robot", pid=1005, guid="c" * 32),
        _participant(pid=None, guid="d" * 32),
    )
    first = dataclasses.replace(small, participants=people)
    look = LocalPrograms(Processes("fake-host", lambda pid: True, read))
    expected = Local("fake-host", (Program(TALKER_ID, TALKER_EXE, (TALKER_EXE,)),))
    assert look.local(first) == expected and look.local(first) == expected
    assert sorted(calls) == [1003, 1004]
    assert look.local(dataclasses.replace(small, participants=people[1:])) == Local("fake-host", ())
    assert look.stamp(first).local == expected and sorted(calls) == [1003, 1003, 1004]


def test_f926_program_words_and_the_cut():
    cpp = ["/opt/x/talker", "--ros-args", "-r", "x"]
    assert program_words(cpp) == ("/opt/x/talker",)
    assert program_words(["/usr/bin/python3", "/opt/l", "--ros-args"]) == ("/usr/bin/python3", "/opt/l")
    assert program_words(["/usr/bin/python3.12", "s.py"]) == ("/usr/bin/python3.12", "s.py")
    assert program_words(["python3", "-m", "x"]) == ("python3",)
    assert program_words(["/opt/pythonista/run", "secret"]) == ("/opt/pythonista/run",)
    assert program_words([]) == ()
    assert program_words(cpp, cmdline=True) == tuple(cpp)

    assert bounded(["x" * 600]) == ("x" * 509 + "...",)
    assert bounded(["a" * 300, "b" * 300]) == ("a" * 300, "b" * 208 + "...")
    assert bounded(["a" * 510, "b"]) == ("a" * 510, "b")
    assert bounded(["a" * 511, "bcdef"]) == ("a" * 511,)
    for words in (["x" * 600], ["a" * 300, "b" * 300], ["a" * 510, "b"], ["a" * 511, "bcdef"]):
        assert len(" ".join(bounded(words))) <= 512
    exe = program_of(_participant(name=None), ProcFacts("/" + "e" * 600, (), None)).exe
    assert exe == "/" + "e" * 508 + "..."


def test_f927_the_fake_observer_reads_the_scenarios_programs(fixtures_dir):
    path = fixtures_dir / "scenario_inspect.json"
    processes = FakeObserver(path).processes
    listener = "/opt/ros/jazzy/lib/demo_nodes_py/listener"
    assert processes.read(1002) == ProcFacts(TALKER_EXE, (TALKER_EXE, "--ros-args", "-r", "__ns:=/demo"), None)
    assert processes.read(1001) == ProcFacts(
        "/usr/bin/python3.12", ("/usr/bin/python3", listener, "--ros-args", "-p", "token:=not-for-the-page"),
        "listener")
    assert processes.read(1003) is None

    snapshot = with_local(assemble(load_scenario(path)[0][1], FAKE_SOURCE, 1), processes)
    names = {p.id: p.process_name for p in snapshot.participants}
    assert snapshot.local.host == "fake-host"
    assert {names[p.participant]: p.argv for p in snapshot.local.programs} == {
        "talker": (TALKER_EXE,), "listener": ("/usr/bin/python3", listener)}


def _counting_table() -> tuple[list[int], Processes]:
    calls: list[int] = []

    def read(pid):
        calls.append(pid)
        return ProcFacts(TALKER_EXE, (TALKER_EXE,), "talker") if pid == 1003 else None

    return calls, Processes("fake-host", lambda pid: True, read)


def test_f923_a_feed_with_processes_stamps_every_snapshot_and_reads_each_pid_once():
    from roslurk.feed import SnapshotFeed
    from roslurk.model import RawGraph

    frame_1 = load_scenario(FIXTURES / "scenario_small.json")[0][1]
    talker = Local("fake-host", (Program(TALKER_ID, TALKER_EXE, (TALKER_EXE,)),))
    calls, processes = _counting_table()
    feed = SnapshotFeed(FAKE_SOURCE, processes)
    assert feed.snapshot.local == Local("fake-host", ())
    first = feed.push(frame_1)
    assert first.seq == 1 and first.local == talker
    assert feed.push(frame_1) is None
    empty = feed.push(RawGraph())
    assert empty.seq == 2 and empty.local == Local("fake-host", ())
    assert feed.push(RawGraph()) is None
    assert sorted(calls) == [1000, 1002, 1003, 1004, 1005]

    plain = SnapshotFeed(FAKE_SOURCE)
    assert plain.snapshot.local is None and plain.push(frame_1).local is None


class _Delivering:
    """Report one raw graph the moment it starts, as a DDS observer does once discovery has run."""

    def __init__(self, graph):
        self.source = Source("dds", 71)
        self._graph = graph

    def start(self, on_change):
        on_change(self._graph)

    def stop(self):
        pass


def test_f928_observe_stamps_the_snapshot_with_this_hosts_programs(monkeypatch, capsys):
    import socket

    from roslurk import cli, sources
    from roslurk.address import Address
    from roslurk.model import RawGraph, RawParticipant

    me = RawParticipant(bytes(range(16)), (("__Hostname", socket.gethostname()), ("__Pid", str(os.getpid()))))
    monkeypatch.setattr(sources, "open_observer", lambda address, environ: _Delivering(RawGraph((me,))))
    own = host.read_proc(os.getpid())

    assert cli.main(["dump", "--on", "71", "--seconds", "0"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["schema"] == 2 and printed["local"]["host"] == socket.gethostname()
    assert printed["local"]["programs"] == [
        {"participant": me.guid.hex(), "exe": os.path.realpath(sys.executable), "argv": list(program_words(own.argv))}]

    full = cli.observe(Address("dds", 71, ()), 0, {}, cmdline=True)
    assert full.local.programs[0].argv == bounded(own.argv)


LISTENER_ID = "010f00000000000200000000000001c1"  # /demo/listener of snapshot_small.json, PID 1002
DETECTOR_ID = "010f00000000000400000000000001c1"  # /perception/detector, PID 1004
LISTENER_SCRIPT = "/opt/ros/jazzy/lib/demo_nodes_py/listener"


def _shown(small) -> Snapshot:
    programs = (
        Program(LISTENER_ID, "/usr/bin/python3.12", ("/usr/bin/python3", LISTENER_SCRIPT)),
        Program(TALKER_ID, TALKER_EXE, (TALKER_EXE,)),
    )
    participants = tuple(dataclasses.replace(p, host="robot") if p.id == DETECTOR_ID else p for p in small.participants)
    return dataclasses.replace(small, participants=participants, local=Local("fake-host", programs))


def test_f929_show_prints_the_program_or_why_none_under_each_process(small, tmp_path, capsys):
    from roslurk.cli import main
    from roslurk.programs import program_rows

    path = tmp_path / "local.json"
    path.write_text(to_wire(_shown(small)))
    blocks = []
    for name in ("/demo/talker", "/demo/listener", "/perception/detector"):
        assert main(["show", name, "--from", str(path)]) == 0
        blocks.append(capsys.readouterr().out)
    assert blocks[0] == "\n".join([
        "node /demo/talker",
        "  process  talker[1003] on fake-host  Fast DDS",
        "    executable  " + TALKER_EXE,
        "  publishes",
        "    /chatter  std_msgs/msg/String  reliable  volatile  -> /demo/listener",
    ]) + "\n"
    assert blocks[1] == "\n".join([
        "node /demo/listener",
        "  process  listener[1002] on fake-host  Fast DDS",
        "    executable  /usr/bin/python3.12",
        "    command     /usr/bin/python3 " + LISTENER_SCRIPT,
        "  subscribes",
        "    /chatter  std_msgs/msg/String  reliable  volatile  <- /demo/talker",
    ]) + "\n"
    assert blocks[2].splitlines()[:4] == [
        "node /perception/detector",
        "  process  detector[1004] on robot  Fast DDS",
        "    executable  not read: not on fake-host",
        "  publishes",
    ]
    for block in blocks:
        assert block.isascii() and not any(line.endswith(" ") for line in block.splitlines())

    local = Local("fake-host", ())
    assert program_rows(_participant(host=None), local) == [("executable", "not read: no host name")]
    assert program_rows(_participant(pid=None), local) == [("executable", "not read: no PID")]
    assert program_rows(_participant(), local) == [
        ("executable", "not read: /proc/1003 is gone, closed, or runs another program")]
    assert program_rows(_participant(), None) == [] and program_rows(None, local) == []

    assert main(["show", "/perception/detector", "--from", str(FIXTURES / "snapshot_small.json")]) == 0
    assert "executable" not in capsys.readouterr().out


def test_f930_only_show_takes_cmdline_and_hands_it_to_observe(small, monkeypatch, capsys):
    from roslurk import cli

    seen = []

    def observe(*args, **options):
        seen.append((len(args), options))
        return small

    monkeypatch.setattr(cli, "observe", observe)
    assert cli.main(["show", "/demo/talker", "--on", "71", "--cmdline"]) == 0
    assert cli.main(["show", "/demo/talker", "--on", "71"]) == 0
    assert seen == [(3, {"cmdline": True}), (3, {})]
    with pytest.raises(SystemExit) as stopped:
        cli.main(["ls", "--on", "71", "--cmdline"])
    assert stopped.value.code == 2 and "--cmdline" in capsys.readouterr().err


def test_f931_a_hub_stamps_each_snapshot_with_the_processes_it_shares_with_its_stale_look():
    import asyncio

    from aiohttp.test_utils import TestClient, TestServer

    from roslurk.server import make_app
    from tests.helpers import ManualObserver

    calls, table = _counting_table()
    looked: list[int] = []
    processes = Processes("fake-host", lambda pid: looked.append(pid) is None, table.read)
    frame_1 = load_scenario(FIXTURES / "scenario_small.json")[0][1]

    async def main():
        observer = ManualObserver()
        app = make_app(observer, FIXTURES / "nonexistent", throttle=0.01, rates_every=0.05, history=0,
                       processes=processes)
        async with TestClient(TestServer(app)) as client:
            start = await (await client.get("/api/snapshot")).json()
            assert start["local"] == {"host": "fake-host", "programs": []}
            observer.report(frame_1)
            for _ in range(200):
                snap = await (await client.get("/api/snapshot")).json()
                if snap["seq"] == 1:
                    break
                await asyncio.sleep(0.01)
            assert snap["local"] == {"host": "fake-host", "programs": [
                {"participant": TALKER_ID, "exe": TALKER_EXE, "argv": [TALKER_EXE]}]}
            await asyncio.sleep(0.2)  # s: four rounds of the stale look at 0.05 s each

    asyncio.run(main())
    assert sorted(calls) == [1000, 1002, 1003, 1004, 1005]
    assert {1000, 1002, 1003, 1004, 1005} <= set(looked)  # The stale look asked the same processes.
