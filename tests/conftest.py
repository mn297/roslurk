"""Fixtures any test takes by name: the fixture folder, the small and big snapshots, no network, empty snapshots.

Three more apply to every test: a fast test runs with no ROS shell variable and with no Zenoh router for its scan,
and a slow test with a test-domain shell.
"""

import os
from collections.abc import Callable
from pathlib import Path

import pytest

from roslurk import cli, scan
from roslurk.assemble import assemble
from roslurk.model import RawGraph, Snapshot, Source, from_wire, to_wire
from tests.helpers import BIG_FILE, FIXTURES, ROS_SHELL, SMALL_FILE


@pytest.fixture(autouse=True)
def no_ros_shell(request, monkeypatch):
    """Unset the variables of a sourced ROS shell for each fast test, so it runs as in a plain shell.

    A slow or distro test keeps them: it hands the shell's values to the ROS nodes it starts on purpose.
    """
    if request.node.get_closest_marker("slow") or request.node.get_closest_marker("distro"):
        return
    for name in ROS_SHELL:
        monkeypatch.delenv(name, raising=False)


SLOW_SHELL_DOMAIN = "71"  # the `ROS_DOMAIN_ID` of every slow test: one of the test domains, 71 to 73


# The bench router: a slow test's scan asks it in place of rmw_zenoh's default router on port 7447, where the owner's
# live router may run.
SLOW_ZENOH_ROUTER = "127.0.0.1:17447"


@pytest.fixture(autouse=True)
def test_domain_shell(request, monkeypatch):
    """Put the shell of each slow test on a test domain and the bench router, so it never reaches a live system.

    A scan probes the domain of `ROS_DOMAIN_ID` on `lo` and on each physical interface, and asks one Zenoh router. A
    shell on rmw_zenoh would also turn the default address into a Zenoh one at port 7447. The bench names each node's
    domain and RMW itself, and a test that needs another shell domain sets its own.
    """
    if request.node.get_closest_marker("slow") or request.node.get_closest_marker("distro"):
        monkeypatch.setenv("ROS_DOMAIN_ID", SLOW_SHELL_DOMAIN)
        for name in ("RMW_IMPLEMENTATION", "ZENOH_CONFIG_OVERRIDE", "ZENOH_SESSION_CONFIG_URI"):
            monkeypatch.delenv(name, raising=False)
        monkeypatch.setenv("ROSLURK_ZENOH_ROUTER", SLOW_ZENOH_ROUTER)


@pytest.fixture(autouse=True)
def no_zenoh_router(request, monkeypatch):
    """Give the scan of each fast test no Zenoh router, so it never asks port 7447, where the owner's may run.

    A slow test's scan asks the bench router that `test_domain_shell` names.
    """
    if not (request.node.get_closest_marker("slow") or request.node.get_closest_marker("distro")):
        monkeypatch.setattr(scan, "router_look", lambda router: {})


@pytest.fixture
def fixtures_dir() -> Path:
    """Return `tests/fixtures`, the folder of the scenarios, snapshots, samples and tables the tests read."""
    return FIXTURES


@pytest.fixture(scope="session")
def small() -> Snapshot:
    """Read `snapshot_small.json`: 5 nodes and 4 topics of the fake source, `/rosout` among them."""
    return from_wire(Path(SMALL_FILE).read_text())


@pytest.fixture(scope="session")
def big() -> Snapshot:
    """Read `snapshot_300.json`: 300 nodes and 1000 topics, the scale target."""
    return from_wire(Path(BIG_FILE).read_text())


@pytest.fixture(scope="session")
def budget_scale() -> float:
    """Give the factor that each time budget of a fast test is multiplied by: 1, or `ROSLURK_BUDGET_SCALE`.

    The budgets are the numbers of the builder's machine. A shared CI runner ran the flush of C802 in 50.7 ms against
    a budget of 50 ms and 30 ms on the builder's machine, so the workflows set the variable to 3.
    """
    return float(os.environ.get("ROSLURK_BUDGET_SCALE", "1"))


@pytest.fixture
def no_network(monkeypatch):
    """Make `cli.observe` fail the test if a command reaches the network."""

    def observe(*args):
        raise AssertionError("observe was called")

    monkeypatch.setattr(cli, "observe", observe)


@pytest.fixture
def empty_snapshot() -> Callable[..., Snapshot]:
    """Give a builder of the snapshot that a DDS observer returns when it sees nothing on a domain."""

    def build(domain: int = 0) -> Snapshot:
        return assemble(RawGraph(), Source("dds", domain), 0)

    return build


@pytest.fixture
def empty_file(tmp_path, empty_snapshot) -> str:
    """Write the empty snapshot of domain 0 to a file, and return its path as a `--from` argument."""
    path = tmp_path / "empty.json"
    path.write_text(to_wire(empty_snapshot(0)))
    return str(path)
