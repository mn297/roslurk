import asyncio
import dataclasses
import io
import json
import os
import re
import shlex
import signal
import subprocess
import sys
import time
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest

from roslurk import cli, host
from roslurk.address import Address
from roslurk.cli import CliError, dds_config, default_domain, main
from roslurk.dds_config import LOCALHOST_XML, RANGE_XML, interface_config, pick_config, shell_config
from tests.helpers import A, BIG_FILE, F133_SIGHTINGS, IP_TEXT, SMALL_FILE, SS_TEXT, run_main, ss_line


@pytest.mark.parametrize(
    "environ, expected",
    [
        ({}, None),
        ({"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST"}, RANGE_XML),
        ({"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST", "ROS_LOCALHOST_ONLY": "1"}, RANGE_XML),
        ({"ROS_AUTOMATIC_DISCOVERY_RANGE": "SUBNET", "ROS_LOCALHOST_ONLY": "1"}, LOCALHOST_XML),
        ({"ROS_LOCALHOST_ONLY": "1"}, LOCALHOST_XML),
        ({"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST", "CYCLONEDDS_URI": "file:///tmp/x.xml"}, None),
    ],
)
def test_f12_pick_config(environ, expected):
    assert pick_config(environ) == expected


def test_f1002_the_shell_config_drops_the_element_old_cyclone_refuses_and_roslurk_takes_it_back():
    for names in (["lo"], ["lo", "eno1"]):
        full = interface_config(names)
        shell = shell_config(full)
        assert "InitialLocatorPruneDelay" not in shell
        assert full.replace("<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay>", "") == shell
        ET.fromstring(shell)
        assert pick_config({"CYCLONEDDS_URI": shell}) == full
        assert pick_config({"CYCLONEDDS_URI": shell, "ROS_LOCALHOST_ONLY": "1"}) == full
    assert shell_config(interface_config(["eno1"])) == interface_config(["eno1"])
    assert pick_config({"CYCLONEDDS_URI": interface_config(["eno1"])}) is None
    assert pick_config({"CYCLONEDDS_URI": interface_config(["lo"])}) is None


def test_f1006_the_range_config_stays_on_the_default_interface_with_no_multicast_and_no_index():
    root = ET.fromstring(RANGE_XML)
    assert root.find("Domain/General/Interfaces") is None
    assert root.findtext("Domain/General/AllowMulticast") == "false"
    discovery = root.find("Domain/Discovery")
    assert discovery.findtext("ParticipantIndex") == "none"
    assert [peer.get("Address") for peer in discovery.iter("Peer")] == ["localhost"]
    # The two elements that keep an observer pinging the ports of nodes that start after it.
    assert (discovery.findtext("InitialLocatorPruneDelay"), discovery.findtext("SPDPInterval")) == ("inf", "1 s")


def test_f13_default_domain():
    assert default_domain({"ROS_DOMAIN_ID": "42"}) == 42
    assert default_domain({}) == 0


def test_interface_config_binds_names_and_pings_localhost_for_lo():
    both = interface_config(["lo", "eno1"])
    assert f'<NetworkInterface name="{host.loopback_name()}"/>' in both and '<NetworkInterface name="eno1"/>' in both
    assert '<Peer Address="localhost"/>' in both
    assert "<ParticipantIndex>none</ParticipantIndex>" in both
    assert "<InitialLocatorPruneDelay>inf</InitialLocatorPruneDelay>" in both
    assert "<SPDPInterval>1 s</SPDPInterval>" in both
    eno1 = interface_config(["eno1"])
    assert "<Peer" not in eno1 and "SPDPInterval" not in eno1 and "InitialLocatorPruneDelay" not in eno1
    odd = ET.fromstring(interface_config(['a"b<']))
    assert [n.get("name") for n in odd.iter("NetworkInterface")] == ['a"b<']


def test_f106_dds_config_checks_interface_names():
    assert dds_config(("lo",), {"ROS_AUTOMATIC_DISCOVERY_RANGE": "LOCALHOST"}) == interface_config(["lo"])
    assert dds_config((), {"ROS_LOCALHOST_ONLY": "1"}) == LOCALHOST_XML
    with pytest.raises(CliError, match="nosuch0"):
        dds_config(("lo", "nosuch0"), {})


def test_f424_an_address_entry_binds_one_ipv4_address(monkeypatch):
    monkeypatch.setattr(host, "read_addresses", lambda: host.parse_addresses(IP_TEXT))
    config = ET.fromstring(dds_config(("192.168.123.222", "lo"), {}))
    assert [n.attrib for n in config.iter("NetworkInterface")] == [
        {"address": "192.168.123.222"}, {"name": host.loopback_name()}]
    with pytest.raises(CliError, match="no address 192.168.9.9 on this host; it has 10.36.21.9, 127.0.0.1"):
        dds_config(("192.168.9.9",), {})


def test_f1237_the_entry_lo_binds_the_kernels_loopback_name(monkeypatch):
    from roslurk import dds_config as configs

    monkeypatch.setattr(host, "loopback_name", lambda: "lo0")
    monkeypatch.setattr(host, "interface_names", lambda: {1: "lo", 2: "en0"})
    both = ET.fromstring(interface_config(["lo", "en0"]))
    assert [n.get("name") for n in both.iter("NetworkInterface")] == ["lo0", "en0"]
    discovery = both.find("Domain/Discovery")
    assert [peer.get("Address") for peer in discovery.iter("Peer")] == ["localhost"]
    assert (discovery.findtext("InitialLocatorPruneDelay"), discovery.findtext("SPDPInterval")) == ("inf", "1 s")
    assert '<Peer Address="localhost"/>' in interface_config(["lo0"])
    assert configs.dds_config(("lo0",), {}) == configs.dds_config(("lo",), {}) == interface_config(["lo"])
    with pytest.raises(ValueError, match="no interface lo1 on this host"):
        configs.dds_config(("lo1",), {})


@pytest.mark.parametrize(
    "argv, environ",
    [
        (["dump", "--on", "zenoh:73:robot-pc:0"], {}),
        (["dump", "--on", "71:nosuch0"], {}),
        (["dump"], {"ROS_DOMAIN_ID": "abc"}),
    ],
)
def test_f107_errors_exit_2(argv, environ, monkeypatch, capsys, no_network):
    for key, value in environ.items():
        monkeypatch.setenv(key, value)
    assert main(argv) == 2
    out, err = capsys.readouterr()
    assert out == ""
    assert len(err.splitlines()) == 1 and err.startswith("roslurk: ")
    if argv[-1] == "zenoh:73:robot-pc:0":
        assert err == "roslurk: bad address 'zenoh:73:robot-pc:0': port must be a number from 1 to 65535\n"


def test_f107_old_flag_is_gone(no_network):
    with pytest.raises(SystemExit) as info:
        main(["dump", "--domain", "71"])
    assert info.value.code == 2


def test_f108_dump_export_line(monkeypatch, capsys, empty_snapshot):
    seen = []

    def observe(address, seconds, environ):
        seen.append(address)
        return empty_snapshot(address.domain)

    monkeypatch.setattr(cli, "observe", observe)
    monkeypatch.setenv("ROS_DOMAIN_ID", "42")
    assert main(["dump", "--on", "71:lo"]) == 0
    out, err = capsys.readouterr()
    assert len(err.splitlines()) == 1 and err.startswith("export CYCLONEDDS_URI=")
    assert len(out.splitlines()) == 1 and json.loads(out)["type"] == "snapshot"
    assert main(["dump"]) == 0
    out, err = capsys.readouterr()
    assert "export" not in err and json.loads(out)["source"]["domain"] == 42
    assert seen == [Address("dds", 71, ("lo",)), Address("dds", 42, ())]


LS_SMALL = """\
NODES 5
  /camera/driver        driver[1000] on fake-host    Fast DDS
  /demo/listener        listener[1002] on fake-host  Fast DDS
  /demo/talker          talker[1003] on fake-host    Fast DDS
  /perception/detector  detector[1004] on fake-host  Fast DDS
  /perception/tracker   tracker[1005] on fake-host   Fast DDS
TOPICS 3
  /camera/image_raw  sensor_msgs/msg/Image             /camera/driver -> /perception/detector
  /chatter           std_msgs/msg/String               /demo/talker -> /demo/listener
  /detections        vision_msgs/msg/Detection2DArray  /perception/detector -> /perception/tracker
hidden: 1 topic (--all shows them)
"""


def test_f114_ls_text(capsys, no_network):
    code, out, _ = run_main(["ls", "--from", SMALL_FILE], capsys)
    assert code == 0
    assert out.splitlines() == LS_SMALL.splitlines()
    assert all(line == line.rstrip() for line in out.splitlines())
    assert out.isascii()


def test_f116_ls_json(capsys, no_network):
    code, out, _ = run_main(["ls", "/demo", "--from", SMALL_FILE, "--json"], capsys)
    fixture = json.loads(Path(SMALL_FILE).read_text())
    message = json.loads(out)
    assert code == 0 and out.count("\n") == 1
    assert (message["type"], message["schema"], message["source"]) == ("selection", 1, fixture["source"])
    by_id = {n["id"]: n for n in fixture["nodes"]}
    assert [n["id"] for n in message["nodes"]] == ["/demo/listener", "/demo/talker"]
    assert all(n == by_id[n["id"]] for n in message["nodes"])


def test_f117_ls_exit_codes(capsys, no_network, tmp_path):
    assert run_main(["ls", "nosuch", "--from", SMALL_FILE], capsys)[:2] == (1, "")
    code, out, _ = run_main(["ls", "nosuch", "--from", SMALL_FILE, "--json"], capsys)
    message = json.loads(out)
    assert code == 1 and [message[k] for k in ("nodes", "topics", "services", "actions")] == [[], [], [], []]
    assert run_main(["ls", "--from", "/nonexistent"], capsys)[0] == 2
    assert run_main(["ls", "--from", SMALL_FILE, "--on", "71"], capsys)[0] == 2
    bad = tmp_path / "bad.json"
    bad.write_text('{"type":"snapshot","schema":1}')
    code, out, err = run_main(["ls", "--from", str(bad)], capsys)
    assert (code, out) == (2, "") and err.startswith("roslurk: ") and "Traceback" not in err


def test_f118_ls_from_stdin(capsys, monkeypatch, no_network):
    monkeypatch.setattr("sys.stdin", io.StringIO(Path(SMALL_FILE).read_text()))
    code, out, _ = run_main(["ls", "--from", "-"], capsys)
    assert code == 0 and out.splitlines() == LS_SMALL.splitlines()


def test_f119_options_before_command(capsys, no_network):
    code, out, _ = run_main(["--from", SMALL_FILE, "ls"], capsys)
    assert code == 0 and out.splitlines() == LS_SMALL.splitlines()
    code, out, _ = run_main(["--json", "ls", "--from", SMALL_FILE], capsys)
    assert code == 0 and json.loads(out)["type"] == "selection"


def test_c101_ls_type_on_300_nodes(capsys, no_network, budget_scale):
    start = time.perf_counter()
    code = main(["ls", "--from", BIG_FILE, "--type", "PointCloud2"])
    seconds = time.perf_counter() - start
    out, _ = capsys.readouterr()
    assert code == 0 and out.splitlines()[0] == "TOPICS 204"
    with capsys.disabled():
        print(f"\nC101: ls --type PointCloud2 on 300 nodes took {seconds:.3f} s")
    assert seconds < 1.0 * budget_scale


def test_f606_ls_from_a_file_runs_without_cyclonedds():
    # None in sys.modules makes every `import cyclonedds` fail, as on a host without the package.
    code = ("import sys; sys.modules['cyclonedds'] = None; from roslurk.cli import main; "
            f"sys.exit(main(['ls', '--from', {SMALL_FILE!r}]))")
    child = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, timeout=30)
    assert (child.returncode, child.stderr) == (0, "")
    assert child.stdout.splitlines() == LS_SMALL.splitlines()


def test_ls_into_closed_pipe_is_quiet():
    child = subprocess.Popen(
        [sys.executable, "-m", "roslurk.cli", "ls", "--from", BIG_FILE],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
    )
    child.stdout.close()  # The reader is gone before roslurk writes, as after `head -1`.
    assert child.stderr.read() == "" and child.wait(30) == 0


SHOW_DETECTOR = """\
node /perception/detector
  process  detector[1004] on fake-host  Fast DDS
  publishes
    /detections  vision_msgs/msg/Detection2DArray  reliable  volatile  -> /perception/tracker
  subscribes
    /camera/image_raw  sensor_msgs/msg/Image  reliable  volatile  <- /camera/driver
"""


def test_f122_summary_small(capsys, no_network):
    code, out, _ = run_main(["--from", SMALL_FILE], capsys)
    lines = out.splitlines()
    assert code == 0
    assert lines[0] == "fake  5 nodes  3 topics  0 services  0 actions"
    header = lines.index(next(line for line in lines if line.startswith("NAMESPACE")))
    groups = lines[header + 1:lines.index("", header)]
    assert len(groups) == 4
    assert LS_SMALL.splitlines()[8] in lines  # the /chatter row of the listing


def test_f123_summary_300_fits_one_screen(capsys, no_network):
    code, out, _ = run_main(["--from", BIG_FILE], capsys)
    assert code == 0 and len(out.splitlines()) <= 20
    assert not any(line.startswith("NODES") for line in out.splitlines())


def test_f124_summary_json_and_all(capsys, no_network):
    code, out, _ = run_main(["--from", SMALL_FILE, "--json"], capsys)
    message = json.loads(out)
    assert code == 0 and message["type"] == "summary" and message["visible"]["topics"] == 3
    code, out, _ = run_main(["--from", SMALL_FILE, "--all"], capsys)
    assert code == 0 and "4 topics" in out.splitlines()[0]
    assert not any(line.startswith("hidden:") for line in out.splitlines())


def test_f126_show_text(capsys, no_network):
    code, out, _ = run_main(["show", "/perception/detector", "--from", SMALL_FILE], capsys)
    assert code == 0 and out.splitlines() == SHOW_DETECTOR.splitlines()
    code, out, _ = run_main(["show", "/chatter", "--from", SMALL_FILE], capsys)
    lines = out.splitlines()
    assert code == 0 and lines[:2] == ["topic /chatter", "  type  std_msgs/msg/String"]
    row = lines[lines.index("  publishers") + 1].split()
    assert row[:3] == ["/demo/talker", "reliable", "volatile"] and " ".join(row[3:]) == "talker[1003] on fake-host"


def test_f127_show_names(capsys, no_network):
    code, out, _ = run_main(["show", "chatter", "--from", SMALL_FILE], capsys)
    assert code == 0 and out.startswith("topic /chatter\n")
    code, out, err = run_main(["show", "chattr", "--from", SMALL_FILE], capsys)
    assert (code, out) == (1, "") and err == "roslurk: nothing is named /chattr. Close names: /chatter\n"
    code, _, err = run_main(["show", "zzz", "--from", SMALL_FILE], capsys)
    assert code == 1 and "Close names" not in err


def test_f128_empty_snapshot_file(capsys, empty_file, no_network):
    for argv in (["--from", empty_file], ["ls", "--from", empty_file]):
        code, out, err = run_main(argv, capsys)
        assert (code, out) == (1, "") and "the snapshot is empty" in err


def test_f129_nothing_seen(capsys, monkeypatch, empty_snapshot):
    # A real observe stamps the snapshot with the domain it watched.
    monkeypatch.setattr(cli, "observe", lambda address, seconds, environ: empty_snapshot(address.domain))
    code, out, err = run_main(["--on", "71"], capsys)
    assert (code, out) == (1, "")
    assert err == "roslurk: nothing seen on dds:71 in 4 s. Run 'roslurk scan' to find active systems.\n"
    code, out, err = run_main(["--on", "71", "--seconds", "0.5", "--json"], capsys)
    message = json.loads(out)
    assert code == 1 and "in 0.5 s" in err
    assert message["type"] == "summary"
    assert all(v == 0 for part in ("visible", "hidden") for v in message[part].values())


def fake_listen(sightings, interfaces):
    def listen(seconds, joined, addresses=None):
        joined(interfaces, ())
        yield from sightings

    return listen


def test_f135_scan_command(capsys, monkeypatch):
    from roslurk import host, scan

    monkeypatch.setattr(host, "physical_interfaces", lambda: frozenset({"eno1"}))
    monkeypatch.setattr(scan, "listen", fake_listen((), ()))
    not_checked = "not checked: Fast DDS Discovery Server, shared-memory-only systems, Zenoh\n"
    assert run_main(["scan", "--seconds", "0", "--passive"], capsys)[:2] == (1, not_checked)
    code, out, _ = run_main(["scan", "--seconds", "0", "--passive", "--json"], capsys)
    assert code == 1 and json.loads(out)["tranches"] == []
    monkeypatch.setattr(scan, "listen", fake_listen(F133_SIGHTINGS, ("eno1", "lo")))
    code, out, err = run_main(["scan", "--seconds", "0", "--passive"], capsys)
    assert code == 0 and any(line.startswith("dds:71:eno1 ") for line in out.splitlines())
    assert "roslurk: listening 0 s on 233 domains and 2 interfaces\n" in err
    assert "roslurk: heard dds:71 on eno1 after " in err


def test_f142_env(capsys):
    code, out, err = run_main(["env", "77:lo"], capsys)
    lines = out.splitlines()
    assert code == 0 and lines[0] == "export ROS_DOMAIN_ID=77" and len(lines) == 2
    name, _, value = lines[1].removeprefix("export ").partition("=")
    assert name == "CYCLONEDDS_URI" and shlex.split(value) == [shell_config(interface_config(["lo"]))]
    assert "rmw_cyclonedds_cpp" in err
    assert run_main(["env", "77"], capsys) == (0, "export ROS_DOMAIN_ID=77\n", "")
    assert run_main(["env", "77:nosuch0"], capsys)[:2] == (2, "")


def must_not_call(name):
    def fail(*args):
        raise AssertionError(f"{name} was called")

    return fail


def test_f143_passive_reads_no_table_and_probes_nothing(capsys, monkeypatch):
    from roslurk import host, scan

    monkeypatch.setattr(scan, "listen", fake_listen((), ()))
    monkeypatch.setattr(scan, "probe", must_not_call("probe"))
    monkeypatch.setattr(host, "read_socket_table", must_not_call("read_socket_table"))
    assert run_main(["scan", "--seconds", "0", "--passive"], capsys)[0] == 1


def test_f144_scan_probes_local_domains(capsys, monkeypatch):
    from roslurk import host, scan

    from roslurk.address import parse_address
    from roslurk.host import parse_addresses

    probes = []

    def no_sighting(targets, seconds, stopped=None):
        probes.append(tuple(targets))
        return []

    monkeypatch.setattr(scan, "listen", fake_listen((), ("lo",)))
    monkeypatch.setattr(host, "read_socket_table", lambda: None)
    monkeypatch.setattr(host, "physical_interfaces", lambda: frozenset({"eno1"}))
    monkeypatch.setattr(host, "read_addresses", lambda: parse_addresses(
        "1: lo    inet 127.0.0.1/8 scope host lo\n2: eno1    inet 192.168.0.10/24 scope global eno1\n"))
    monkeypatch.setattr(scan, "probe", no_sighting)
    code, out, _ = run_main(["scan", "--seconds", "0", "--json"], capsys)
    message = json.loads(out)
    assert code == 1 and message["not_checked"][-1] == "local sockets (ss not found)" and message["probed"] == []
    # With no socket table the scan probes no local domain, and still looks at the shell's domain.
    assert probes == [(parse_address("dds:0:lo"), parse_address("dds:0:eno1"))]
    monkeypatch.setattr(host, "read_socket_table", lambda: SS_TEXT)
    monkeypatch.setattr(scan, "probe", lambda domains, seconds, stopped=None: [])
    code, out, err = run_main(["scan", "--seconds", "0", "--json"], capsys)
    message = json.loads(out)
    assert message["probed"] == [71] and len(message["not_checked"]) == 3
    assert err.splitlines()[0].endswith("; probing local domains 71 on lo")


def test_f404_scan_lists_unread_domains(capsys, monkeypatch):
    from roslurk import host, scan

    talker_74 = [ss_line(port, f'users:(("talker",pid=17,fd={fd}))') for fd, port in ((3, 25910), (4, 25911))]
    monkeypatch.setattr(scan, "listen", fake_listen((), ("lo",)))
    monkeypatch.setattr(host, "read_socket_table", lambda: SS_TEXT + "\n".join(talker_74) + "\n")
    monkeypatch.setattr(scan, "probe", lambda domains, seconds, stopped=None: [scan.Sighting(71, A, "lo", "probe")])
    code, out, _ = run_main(["scan", "--seconds", "0", "--json"], capsys)
    message = json.loads(out)
    assert code == 0 and message["probed"] == [71, 74]
    assert [t["address"] for t in message["tranches"]] == ["dds:71:lo"]
    assert message["unread"] == [{"domain": 74, "processes": [{"pid": 17, "process_name": "talker"}]}]


def test_f406_scan_drops_named_pids(capsys, monkeypatch):
    import socket

    from roslurk import host, scan
    from roslurk.model import RawParticipant

    def here(n: int, pid: int) -> RawParticipant:
        return RawParticipant(bytes.fromhex("0110") + bytes([n]) + bytes(9) + bytes.fromhex("000001c1"),
                              (("__Hostname", socket.gethostname()), ("__Pid", str(pid))))

    listened = [scan.Sighting(72, here(1, 4242), "lo", "multicast"),
                scan.Sighting(71, here(2, 4243), "lo", "multicast")]
    monkeypatch.setattr(scan, "listen", fake_listen(listened, ("lo",)))
    monkeypatch.setattr(scan, "probe",
                        lambda domains, seconds, stopped=None: [scan.Sighting(71, here(3, 4242), "lo", "probe")])
    monkeypatch.setattr(host, "read_socket_table", lambda: SS_TEXT)
    heard = []
    result = scan.scan(0, on_first=lambda *args: heard.append(args), drop_pids=(4242,))
    assert [(t.address.domain, [p.pid for p in t.participants]) for t in result.tranches] == [(71, [4243])]
    assert [args[0] for args in heard] == [71]
    code, out, _ = run_main(["scan", "--seconds", "0", "--drop-pid", "4242", "--json"], capsys)
    tranches = json.loads(out)["tranches"]
    assert code == 0 and [(t["domain"], [p["pid"] for p in t["participants"]]) for t in tranches] == [(71, [4243])]
    with pytest.raises(SystemExit):
        main(["scan", "--help"])
    assert "--drop-pid" not in capsys.readouterr().out


def test_f418_serve_modes(capsys, monkeypatch):
    from roslurk import server
    from roslurk.dds_observer import DdsObserver
    from roslurk.fake_observer import FakeObserver

    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append((observer, port, options)))
    monkeypatch.setenv("ROS_DOMAIN_ID", "5")
    monkeypatch.delenv("CYCLONEDDS_URI", raising=False)
    assert main(["serve"]) == 0
    observer, port, options = runs[-1]
    assert (observer, port, options["label"]) == (None, 8767, "systems list")
    assert (options["start"].address, options["start"].shell, options["start"].scan) == (None, "dds:5", True)
    assert callable(options["opener"]) and callable(options["scanner"]) and callable(options["env"])
    assert main(["serve", "--on", "77:lo"]) == 0
    observer, port, options = runs[-1]
    assert isinstance(observer, DdsObserver) and observer.source.domain == 77 and port == 8767
    assert (options["start"].address, options["label"]) == ("dds:77:lo", "dds:77:lo")
    scan_file = "tests/fixtures/scan_networks.json"
    assert main(["serve", "--source", "fake:tests/fixtures/scenario_small.json", "--scan-file", scan_file,
                 "--scan-seconds", "3"]) == 0
    observer, port, options = runs[-1]
    assert isinstance(observer, FakeObserver) and port == 8767 and options["label"] == "fake source"
    assert (options["start"].address, options["start"].scan_seconds) == ("fake", 3)
    reports = []
    assert asyncio.run(options["scanner"](reports.append)) == Path(scan_file).read_text(encoding="utf-8")
    assert reports == []
    assert isinstance(options["opener"](Address("dds", 0, ("lo",))), FakeObserver)
    capsys.readouterr()
    assert main(["serve", "--on", "77:nosuch0"]) == 2
    assert "no interface nosuch0 on this host" in capsys.readouterr().err
    assert len(runs) == 3


def test_f419_env_text(capsys, monkeypatch):
    from roslurk.address import parse_address
    from roslurk.cli import env_text, scan_command

    monkeypatch.delenv("ROS_DOMAIN_ID", raising=False)
    for text in ("77:lo", "77"):
        code, out, _ = run_main(["env", text], capsys)
        assert code == 0 and env_text(parse_address(text), {}) == out
    assert scan_command(10, 4242) == [
        sys.executable, "-m", "roslurk.cli", "scan", "--json", "--stream", "--seconds", "10", "--drop-pid", "4242"]


def test_f314_serve_budget_and_definition_options(capsys):
    args = cli.build_parser().parse_args(["serve"])
    assert (args.rate_msgs, args.rate_bytes, args.msgs, args.subscribe) == (5000, 4000000, [], True)
    args = cli.build_parser().parse_args(
        ["serve", "--rate-msgs", "100", "--rate-bytes", "0", "--msgs", "a", "--msgs", "b", "--no-subscribe"])
    assert (args.rate_msgs, args.rate_bytes, args.msgs, args.subscribe) == (100, 0, ["a", "b"], False)
    with pytest.raises(SystemExit) as stopped:
        cli.main(["serve", "--rate-msgs", "-1"])
    assert stopped.value.code == 2
    assert "--rate-msgs" in capsys.readouterr().err


def test_f601_an_unexpected_error_exits_2_with_its_traceback(monkeypatch, capsys):
    def observe(address, seconds, environ):
        raise RuntimeError("boom")

    monkeypatch.setattr(cli, "observe", observe)
    code, out, err = run_main(["dump", "--on", "71"], capsys)
    assert code == 2
    assert out == ""
    assert "Traceback" in err
    assert err.splitlines()[-1] == "roslurk: unexpected error: RuntimeError: boom"


def test_f602_ctrl_c_returns_130_and_entry_ends_by_sigint(monkeypatch, capsys):
    def observe(address, seconds, environ):
        raise KeyboardInterrupt

    monkeypatch.setattr(cli, "observe", observe)
    assert run_main(["dump", "--on", "71"], capsys) == (130, "", "")

    calls = []
    monkeypatch.setattr(cli.signal, "signal", lambda sig, handler: calls.append(("signal", sig, handler)))
    monkeypatch.setattr(cli.os, "kill", lambda pid, sig: calls.append(("kill", pid, sig)))
    monkeypatch.setattr(cli, "main", lambda: 130)
    assert cli.entry() == 130
    assert calls == [("signal", signal.SIGINT, signal.SIG_DFL), ("kill", os.getpid(), signal.SIGINT)]

    calls.clear()
    monkeypatch.setattr(cli, "main", lambda: 1)
    assert cli.entry() == 1
    assert calls == []


ODD = {  # node and topic names that a process on the network may announce: ESC, a C1 character, newline, tab, letters
    "/a\x1b[31mb": {"/café": "std_msgs/msg/String", "/t\x9b2J": "std_msgs/msg/String"},
    "/line\nbreak": {"/tab\there": "std_msgs/msg/String"},
    "/smile\U0001f600": {},
}


def odd_snapshot_file(tmp_path) -> str:
    from roslurk.assemble import assemble
    from roslurk.model import to_wire
    from roslurk.scenario import FAKE_SOURCE, frames

    nodes = [{"name": name, "pubs": pubs, "subs": {"/café": "std_msgs/msg/String"} if not pubs else {}}
             for name, pubs in ODD.items()]
    (_, raw), = frames({"frames": [{"at": 0, "nodes": nodes}]})
    path = tmp_path / "odd.json"
    path.write_text(to_wire(assemble(raw, FAKE_SOURCE, 1)), encoding="utf-8")
    return str(path)


def printable_or_newline(text: str) -> bool:
    return all(char == "\n" or " " <= char <= "~" for char in text)


def test_f963_names_from_the_watched_system_print_escaped(tmp_path, capsys, no_network):
    from roslurk.text import printable

    odd = odd_snapshot_file(tmp_path)
    code, out, err = run_main(["ls", "--from", odd, "--all"], capsys)
    assert code == 0 and printable_or_newline(out + err)
    for escaped in ("/a\\x1b[31mb", "/caf\\u00e9", "/t\\u009b2J", "/line\\x0abreak", "/tab\\x09here",
                    "/smile\\U0001f600"):
        assert escaped in out, escaped
    lines = out.splitlines()
    nodes = lines[lines.index("NODES 3") + 1:lines.index("NODES 3") + 4]
    starts = {re.match(r"  (\S+)( +)\S", line).end(2) for line in nodes}
    assert len(starts) == 1, nodes  # The process column starts at one place on every node row.
    for argv in (["show", "/a\x1b[31mb", "--from", odd], ["--from", odd], ["graph", "--from", odd],
                 ["doctor", "--from", odd, "--check", "dead-end"], ["show", "/none\x1b]0;title\x07", "--from", odd],
                 ["ls", "--from", str(tmp_path / "no\x1b[2Jfile.json")]):
        code, out, err = run_main(argv, capsys)
        assert printable_or_newline(out + err), (argv, out, err)
        assert "\x1b" not in out + err
    assert printable("a\\x1bé\n\x1b", keep_newline=True) == "a\\x1b\\u00e9\n\\x1b"
    assert printable("a\nb", keep_newline=False) == "a\\x0ab"
    assert printable("\x7f\x00\U00010000") == "\\x7f\\x00\\U00010000"
    import logging

    record = logging.LogRecord("roslurk.dds_taps", logging.WARNING, "", 0, "no type from the writer of %s", ("/a\x1bb",),
                               None)
    assert cli._PrintableFormatter("%(message)s").format(record) == "no type from the writer of /a\\x1bb"


def test_f964_every_json_document_of_the_command_line_is_ascii(tmp_path, capsys, monkeypatch, no_network):
    from roslurk.messages import ascii_json
    from roslurk.model import from_wire

    odd = odd_snapshot_file(tmp_path)
    for argv in (["ls", "--from", odd, "--all", "--json"], ["show", "/a\x1b[31mb", "--from", odd, "--json"],
                 ["--from", odd, "--json"], ["graph", "--from", odd, "--json"]):
        code, out, _ = run_main(argv, capsys)
        assert out.isascii() and printable_or_newline(out), argv
        json.loads(out)
    _, out, _ = run_main(["ls", "--from", odd, "--all", "--json"], capsys)
    names = {node["id"] for node in json.loads(out)["nodes"]}
    assert names == set(ODD)
    snapshot = from_wire(Path(odd).read_text(encoding="utf-8"))
    monkeypatch.setattr(cli, "observe", lambda address, seconds, environ: snapshot)
    code, out, _ = run_main(["dump", "--on", "71"], capsys)
    assert out.isascii() and from_wire(out) == snapshot
    value = {"kéy": ["\x1b", "\x7f", "\x9b", "é", "\U0001f600", "\ud800", "plain \"quoted\" \\ \n\t"], "n": 1.5}
    assert ascii_json(json.dumps(value, ensure_ascii=False)) == json.dumps(value, ensure_ascii=True)


class ClosedPipe(io.TextIOBase):
    """Stand for a standard output whose reader left: with `early` each write fails, else the flush does."""

    def __init__(self, fd: int, early: bool):
        self.fd, self.early = fd, early

    def write(self, text: str) -> int:
        if self.early:
            raise BrokenPipeError(32, "Broken pipe")
        return len(text)

    def flush(self) -> None:
        if not self.early:
            raise BrokenPipeError(32, "Broken pipe")

    def fileno(self) -> int:
        return self.fd


def test_f977_a_closed_pipe_keeps_the_exit_code_of_the_answer(tmp_path, monkeypatch, empty_file, no_network):
    fd = os.open(tmp_path / "out", os.O_WRONLY | os.O_CREAT)
    doctor = ["doctor", "--check", "dead-end", "--all", "--fail-on", "info", "--from", SMALL_FILE]
    try:
        for early in (False, True):
            for argv, code in ((["diff", SMALL_FILE, empty_file], 1), (doctor, 1), (["ls", "--from", SMALL_FILE], 0),
                               (["ls", "nothing", "--json", "--from", SMALL_FILE], 1),
                               (["diff", SMALL_FILE, SMALL_FILE], 0)):
                monkeypatch.setattr(sys, "stdout", ClosedPipe(fd, early))
                assert main(argv) == code, (early, argv)
    finally:
        os.close(fd)


def forged_snapshot_file(tmp_path) -> str:
    """Write `snapshot_small.json` with a newline in a node, host and process name and a carriage return in a topic."""
    text = Path(SMALL_FILE).read_text(encoding="utf-8")
    for old, new in (('"/demo/talker"', '"/demo/talker\\nFORGED node"'), ('"fake-host"', '"fake-host\\nFORGED host"'),
                     ('"talker"', '"talker\\nFORGED process"'), ('"/chatter"', '"/chatter\\rFORGED topic"')):
        assert old in text, old
        text = text.replace(old, new)
    path = tmp_path / "forged.json"
    path.write_text(text, encoding="utf-8")
    return str(path)


def test_f979_a_newline_inside_a_value_never_starts_a_line(tmp_path, capsys, no_network):
    from dataclasses import replace

    from roslurk.text import base_line, scan_text
    from tools.write_fixtures import fixture_result

    forged = forged_snapshot_file(tmp_path)
    talker, chatter = "/demo/talker\nFORGED node", "/chatter\rFORGED topic"
    printed = ""
    for argv in (["--from", forged], ["ls", "--from", forged, "--all"], ["show", talker, "--from", forged],
                 ["show", chatter, "--from", forged], ["show", "/demo/talke", "--from", forged],
                 ["graph", "--from", forged, "--all"], ["graph", "--mermaid", "--from", forged, "--all"],
                 ["path", talker, "/demo/listener", "--from", forged],
                 ["path", "/demo/listener", talker, "--from", forged],
                 ["doctor", "--check", "dead-end", "--all", "--from", forged], ["diff", SMALL_FILE, forged, "-v"],
                 ["ls", "--from", str(tmp_path / "no\nFORGED file.json")]):
        _, out, err = run_main(argv, capsys)
        printed += out + err
        assert not [line for line in (out + err).splitlines() if line.startswith("FORGED")], (argv, out, err)
        assert "\r" not in out + err, argv
    for words in ("node", "host", "process"):
        assert f"\\x0aFORGED {words}" in printed, words
    assert "\\x0dFORGED topic" in printed

    result = fixture_result()
    tranche = result.tranches[0]
    odd = replace(tranche.participants[0], process_name="p\nFORGED", host="h\nFORGED")
    result = replace(result, tranches=(replace(tranche, participants=(odd, *tranche.participants[1:])),
                                       *result.tranches[1:]))
    text = scan_text(result, True)
    assert "\\x0aFORGED" in text and not [line for line in text.splitlines() if line.startswith("FORGED")]
    from roslurk.model import from_wire

    snapshot = from_wire(Path(forged).read_text(encoding="utf-8"))
    odd_source = replace(snapshot, source=replace(snapshot.source, transport="dds\nFORGED"))
    assert "\n" not in base_line(odd_source, 0.0, True)


def test_f980_mermaid_labels_escape_quotes_and_hashes():
    from roslurk.text import mermaid_text
    from roslurk.trace import Link, Reach, Step, Walk

    link = Link("topic", '/t"x#y', ("std_msgs/msg/String",), '/a"b#c', "/d")
    walk = Walk(('/a"b#c',), 1, 1, (Reach('/a"b#c', 0, 0), Reach("/d", None, 1)), (Step(link, None, 1),))
    assert mermaid_text(walk).splitlines() == [
        "flowchart LR", '  n0["/a#quot;b#35;c"]', '  n1["/d"]', '  n0 -->|"/t#quot;x#35;y"| n1']


def test_f981_a_scan_that_hears_nothing_says_what_to_try(capsys, monkeypatch):
    from roslurk import scan
    from tools.write_fixtures import fixture_result

    heard = fixture_result()
    empty = dataclasses.replace(heard, tranches=())
    hint = ('roslurk: heard no DDS system in 3 s. Try a longer --seconds, or name the domain and interface: '
            'roslurk --on DOMAIN:INTERFACE. The README section "What the scan cannot hear" lists what a scan misses\n')
    for result, json_option, code in ((empty, [], 1), (empty, ["--json"], 1), (heard, [], 0)):
        monkeypatch.setattr(scan, "scan", lambda *args, result=result, **kwargs: result)
        found, out, err = run_main(["scan", "--passive", "--seconds", "3", *json_option], capsys)
        assert found == code and err.endswith(hint) == (code == 1), (json_option, err)
    readme = (Path(__file__).parent.parent / "README.md").read_text()
    assert "\n### What the scan cannot hear\n" in readme


def test_f1131_a_scan_that_asked_a_router_and_found_nothing_names_zenoh(capsys, monkeypatch):
    from roslurk import scan
    from tools.write_fixtures import fixture_result

    heard = fixture_result()
    empty = dataclasses.replace(heard, tranches=())
    rest = (' in 3 s. Try a longer --seconds, or name the domain and interface: roslurk --on DOMAIN:INTERFACE. '
            'The README section "What the scan cannot hear" lists what a scan misses\n')
    for result, passive, code, line in ((empty, [], 1, "found no DDS or Zenoh system"),
                                        (empty, ["--passive"], 1, "heard no DDS system"), (heard, [], 0, None)):
        monkeypatch.setattr(scan, "scan", lambda *args, result=result, **kwargs: result)
        found, out, err = run_main(["scan", "--seconds", "3", *passive], capsys)
        assert found == code, (passive, err)
        assert ("roslurk: found no" in err or "roslurk: heard no" in err) == (line is not None), err
        if line:
            assert err.endswith(f"roslurk: {line}{rest}"), err


def test_f984_serve_help_lists_no_scan_file_and_serve_still_takes_it(capsys):
    with pytest.raises(SystemExit):
        main(["serve", "--help"])
    out = capsys.readouterr().out
    assert "--scan-file" not in out and "--history" in out
    from roslurk.cli import build_parser

    assert build_parser().parse_args(["serve", "--scan-file", "x.json"]).scan_file == "x.json"


def test_f1026_scan_stream_prints_each_partial_result_then_the_final_one(capsys, monkeypatch):
    from dataclasses import replace

    from roslurk import scan
    from tools.write_fixtures import fixture_result

    final = fixture_result()
    calls = []

    def fake_scan(seconds, on_start=None, on_first=None, on_partial=None, **options):
        calls.append(on_partial)
        if on_partial is not None:
            on_partial(replace(final, tranches=(), unread=(), done=False))
            on_partial(replace(final, tranches=final.tranches[:1], unread=(), done=False))
        return final

    monkeypatch.setattr(scan, "scan", fake_scan)
    code, out, _ = run_main(["scan", "--seconds", "0", "--json", "--stream"], capsys)
    lines = [json.loads(line) for line in out.splitlines()]
    assert code == 0 and [(m["type"], m["done"], len(m["tranches"])) for m in lines] == [
        ("scan", False, 0), ("scan", False, 1), ("scan", True, 3)]
    code, out, _ = run_main(["scan", "--seconds", "0", "--json"], capsys)
    assert code == 0 and calls[-1] is None and [json.loads(line)["done"] for line in out.splitlines()] == [True]
    count = len(calls)
    code, out, err = run_main(["scan", "--stream"], capsys)
    assert (code, out, err) == (2, "", "roslurk: --stream prints JSON lines; give it with --json\n")
    assert len(calls) == count


def test_f1034_a_scan_file_of_several_lines_plays_as_partial_results_and_a_final_one(tmp_path, capsys, monkeypatch):
    from dataclasses import replace

    from roslurk import server
    from roslurk.messages import scan_json
    from tools.write_fixtures import early_scan, fixture_result

    final = fixture_result()
    lines = [scan_json(replace(final, tranches=(), unread=(), done=False)),
             scan_json(replace(final, tranches=final.tranches[:1], unread=(), done=False)), scan_json(final)]
    path = tmp_path / "scan.ndjson"
    path.write_text("".join(line + "\n" for line in lines), encoding="utf-8")
    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append(options))
    assert main(["serve", "--source", "fake:tests/fixtures/scenario_small.json", "--scan-file", str(path)]) == 0
    reports = []
    assert asyncio.run(runs[-1]["scanner"](reports.append)) == lines[2] + "\n"
    assert reports == lines[:2]
    # The fixture of the browser tests is such a file, and equals what its generator writes.
    early = Path("tests/fixtures/scan_early.ndjson").read_text(encoding="utf-8")
    assert early == early_scan() and [json.loads(line)["done"] for line in early.splitlines()] == [False, False, True]
    with pytest.raises(SystemExit):
        main(["serve", "--help"])
    assert "--scan-file" not in capsys.readouterr().out
    assert cli.build_parser().parse_args(["serve", "--scan-file-pause", "2"]).scan_file_pause == 2.0


@pytest.mark.parametrize("environ, expected", [
    ({"RMW_IMPLEMENTATION": "rmw_zenoh_cpp", "ROS_DOMAIN_ID": "80"}, Address("zenoh", 80, ())),
    ({"RMW_IMPLEMENTATION": "rmw_zenoh_cpp"}, Address("zenoh", 0, ())),
    ({"RMW_IMPLEMENTATION": "rmw_cyclonedds_cpp", "ROS_DOMAIN_ID": "80"}, Address("dds", 80, ())),
    ({"ROS_DOMAIN_ID": "80"}, Address("dds", 80, ())),
])
def test_f1125_the_default_address_follows_rmw_implementation(environ, expected):
    assert cli.resolve_address(None, environ) == expected


def test_f1125_a_zenoh_shell_with_a_bad_domain_fails_and_serve_names_the_zenoh_shell(monkeypatch):
    from roslurk import server

    with pytest.raises(CliError, match="ROS_DOMAIN_ID is 'abc'"):
        cli.resolve_address(None, {"RMW_IMPLEMENTATION": "rmw_zenoh_cpp", "ROS_DOMAIN_ID": "abc"})
    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append(options))
    monkeypatch.setenv("RMW_IMPLEMENTATION", "rmw_zenoh_cpp")
    monkeypatch.setenv("ROS_DOMAIN_ID", "80")
    assert main(["serve"]) == 0
    assert runs[-1]["start"].shell == "zenoh:80"


class StandIn:
    """An observer of `zenoh:80` that delivers its one graph at start, and says whether a router answered."""

    def __init__(self, graph, answered):
        from roslurk.model import Source

        self.source = Source("zenoh", 80)
        self.graph, self.answered = graph, answered

    def start(self, on_change):
        if self.graph is not None:
            on_change(self.graph)

    def stop(self):
        pass


def stand_ins(monkeypatch, graph, answered):
    """Make every observer `cli` opens a `StandIn`, and every call of `dds_config` fail the test."""
    from roslurk import sources

    opened = []

    def factory(address, environ):
        opened.append(address)
        return StandIn(graph, answered)

    monkeypatch.setattr(sources, "open_observer", factory)
    monkeypatch.setattr(sources, "dds_config", must_not_call("dds_config"))
    return opened


def one_node():
    from roslurk.model import RawGraph, RawNodeClaim, RawParticipant

    guid = bytes.fromhex("07cd00a2d1f9074376305f69a7771d91")
    return RawGraph((RawParticipant(guid, (("roslurk.vendor", "Zenoh"),)),), (),
                    (RawNodeClaim(guid, "/", "talker", frozenset()),))


def test_f1126_every_command_takes_a_zenoh_address_and_none_prints_a_cyclone_line(monkeypatch, capsys):
    from roslurk import server

    opened = stand_ins(monkeypatch, one_node(), True)
    code, out, err = run_main(["ls", "--on", "zenoh:80", "--seconds", "0"], capsys)
    assert code == 0 and "/talker" in out and err == ""
    code, out, err = run_main(["dump", "--on", "zenoh:80:robot-pc", "--seconds", "0"], capsys)
    assert (code, err) == (0, "") and json.loads(out)["source"] == {"transport": "zenoh", "domain": 80}
    runs = []
    monkeypatch.setattr(server, "run", lambda observer, host, port, **options: runs.append((observer, options)))
    code, out, err = run_main(["serve", "--on", "zenoh:80"], capsys)
    assert code == 0 and "export" not in out + err
    assert isinstance(runs[-1][0], StandIn) and runs[-1][1]["start"].address == "zenoh:80"
    assert opened == [Address("zenoh", 80, ()), Address("zenoh", 80, ("robot-pc",)), Address("zenoh", 80, ())]
    code, out, err = run_main(["dump", "--on", "zenoh:73:robot-pc:0"], capsys)
    assert (code, out) == (2, "")
    assert err == "roslurk: bad address 'zenoh:73:robot-pc:0': port must be a number from 1 to 65535\n"


def test_f1128_the_empty_line_says_whether_the_zenoh_router_answered(monkeypatch, capsys):
    stand_ins(monkeypatch, None, True)
    assert run_main(["ls", "--on", "zenoh:80", "--seconds", "0"], capsys) == (
        1, "", "roslurk: nothing seen on zenoh:80 in 0 s; the Zenoh router at 127.0.0.1:7447 answered. "
               "Run 'roslurk scan' to find active systems.\n")
    stand_ins(monkeypatch, None, False)
    assert run_main(["ls", "--on", "zenoh:80", "--seconds", "0"], capsys) == (
        1, "", "roslurk: nothing seen on zenoh:80 in 0 s; no Zenoh router answered at 127.0.0.1:7447.\n")
    code, out, err = run_main(["ls", "--on", "zenoh:80:robot-pc:7448", "--seconds", "0", "--json"], capsys)
    selection = json.loads(out)
    assert code == 1 and [selection[k] for k in ("nodes", "topics", "services", "actions")] == [[], [], [], []]
    assert err == "roslurk: nothing seen on zenoh:80 in 0 s; no Zenoh router answered at robot-pc:7448.\n"


@pytest.mark.parametrize("address, third", [
    ("zenoh:80", None),
    ("zenoh:80:robot-pc", "tcp/robot-pc:7447"),
    ("zenoh:80:10.0.0.5:7448", "tcp/10.0.0.5:7448"),
])
def test_f1127_env_of_a_zenoh_address_puts_a_shell_on_rmw_zenoh(address, third, capsys, monkeypatch):
    from roslurk import sources

    monkeypatch.setattr(sources, "dds_config", must_not_call("dds_config"))
    code, out, err = run_main(["env", address], capsys)
    lines = out.splitlines()
    assert code == 0 and lines[:2] == ["export RMW_IMPLEMENTATION=rmw_zenoh_cpp", "export ROS_DOMAIN_ID=80"]
    for line in lines:
        words = shlex.split(line)
        assert len(words) == 2 and words[0] == "export" and "=" in words[1]
    if third is None:
        assert (len(lines), err) == (2, "")
        return
    assert len(lines) == 3
    assert shlex.split(lines[2])[1] == f'ZENOH_CONFIG_OVERRIDE=connect/endpoints=["{third}"]'
    assert err == "roslurk: ZENOH_CONFIG_OVERRIDE was checked on rmw_zenoh_cpp 0.2.11; older releases may ignore it\n"
    assert "CYCLONEDDS_URI" not in out
