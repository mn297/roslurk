"""Start and stop real ROS demo nodes on a test domain, for the slow tests and by hand.

Run `python -m tests.slow.bench up --domain 71` in the bench environment to start a Fast DDS
talker and a Cyclone listener; Ctrl-C stops them. Domain 0 is refused: a live system may use it.
With `--zenoh` it starts an rmw_zenoh router on 127.0.0.1:17447 and five rmw_zenoh processes instead.

The nodes come from the ROS 2 install that `ROSLURK_DISTRO` names: `humble`, `jazzy`, `kilted`,
`lyrical` or `rolling` for the pixi environment of that distribution, or `iron` for the Docker
image that `docker build -t roslurk-bench-iron tests/slow/docker` builds. With the variable unset
they come from the running interpreter's own environment.
"""

import argparse
import functools
import itertools
import json
import os
import shutil
import signal
import subprocess
import sys
import time
from collections.abc import Mapping
from pathlib import Path

FAST = "rmw_fastrtps_cpp"
CYCLONE = "rmw_cyclonedds_cpp"
ZENOH = "rmw_zenoh_cpp"
# The bench router's port. An rmw_zenoh process connects to 127.0.0.1:7447 by default, where the owner's live router
# may run, so the bench's router listens here and its Zenoh nodes connect here.
ZENOH_PORT = 17447
ZENOH_NODES = ("/add_two_ints_server", "/fibonacci_action_server", "/listener", "/ns1/deep/talker2", "/talker")
# The owner's b2 binds Cyclone this way. `lo` has no MULTICAST flag, so such a node sends no multicast and is
# found only by pings to its participant-index ports.
B2_LO_XML = (
    '<CycloneDDS><Domain><General><Interfaces><NetworkInterface name="lo"/></Interfaces>'
    "<AllowMulticast>spdp</AllowMulticast></General></Domain></CycloneDDS>"
)
ROOT = Path(__file__).resolve().parents[2]
# The pixi environment of each distribution that RoboStack serves; `bench` also holds roslurk itself.
PIXI_ENVIRONMENTS = {"humble": "bench-humble", "jazzy": "bench", "kilted": "bench-kilted",
                     "lyrical": "bench-lyrical", "rolling": "bench-rolling"}
DOCKER_IMAGES = {"iron": "roslurk-bench-iron"}
DISTROS = (*PIXI_ENVIRONMENTS, *DOCKER_IMAGES)


def _qos_flags(qos: tuple[str, str] | None) -> list[str]:
    return [] if qos is None else ["--qos-reliability", qos[0], "--qos-durability", qos[1]]


def bench_domain() -> int:
    return int(os.environ.get("ROSLURK_BENCH_DOMAIN") or 71)


class Install:
    """One ROS 2 install on this host: its distribution, its prefix, and the environment its programs start in."""

    def __init__(self, distro: str, prefix: Path, env: Mapping[str, str]):
        self.distro = distro
        self.prefix = prefix
        self.env = env

    def node(self, package: str, executable: str) -> list[str]:
        """Give the command of one node program, `<prefix>/lib/<package>/<executable>`."""
        return [str(self.prefix / "lib" / package / executable)]

    def tool(self, name: str) -> list[str]:
        """Give the command of one program of the install's `bin/` folder, such as `ros2`."""
        return [str(self.prefix / "bin" / name)]

    def popen(self, command: list[str], env: Mapping[str, str]) -> subprocess.Popen:
        """Start `command` in the install's environment with `env` on top, its output thrown away."""
        return subprocess.Popen(command, env={**self.env, **env}, stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL)

    def run(self, command: list[str], env: Mapping[str, str], timeout: float = 60) -> subprocess.CompletedProcess:
        """Run `command` to its end in the install's environment with `env` on top, and keep its output as text."""
        return subprocess.run(command, env={**self.env, **env}, capture_output=True, text=True, timeout=timeout)

    def pid(self, process: subprocess.Popen) -> int:
        """Give the PID that the started program itself has on this host."""
        return process.pid

    def remove(self, process: subprocess.Popen) -> None:
        """Free what a stopped program left behind; a program of a local install leaves nothing."""


class DockerInstall(Install):
    """One ROS 2 install inside a Docker image, each program in its own container on the host's network.

    A container shares the host's network, PID and IPC namespaces, so its node is on the host's DDS
    domain, announces a host PID, and reaches Fast DDS shared memory. The image's entry point sets the
    ROS environment up; only the variables a caller passes go into the container.
    """

    _serial = itertools.count()

    def __init__(self, distro: str, image: str):
        super().__init__(distro, Path("/opt/ros") / distro, {})
        self.image = image

    def tool(self, name: str) -> list[str]:
        return [name]  # The entry point puts the install's `bin/` on PATH.

    def _docker(self, env: Mapping[str, str]) -> tuple[str, list[str]]:
        name = f"roslurk-bench-{os.getpid()}-{next(self._serial)}"
        # As this user, since `ss` names the process of a socket only to its owner; ROS writes its logs under HOME.
        flags = [flag for key, value in sorted({"HOME": "/tmp", **env}.items()) for flag in ("-e", f"{key}={value}")]
        return name, ["docker", "run", "--rm", "--name", name, "--network", "host", "--pid", "host",
                      "--ipc", "host", "--user", f"{os.getuid()}:{os.getgid()}", *flags, self.image]

    def popen(self, command: list[str], env: Mapping[str, str]) -> subprocess.Popen:
        name, docker = self._docker(env)
        # The `docker run` client passes SIGINT and SIGTERM on to the program in the container.
        process = subprocess.Popen([*docker, *command], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        process.container = name
        return process

    def run(self, command: list[str], env: Mapping[str, str], timeout: float = 60) -> subprocess.CompletedProcess:
        name, docker = self._docker(env)
        try:
            return subprocess.run([*docker, *command], capture_output=True, text=True, timeout=timeout)
        finally:
            subprocess.run(["docker", "rm", "-f", name], capture_output=True)

    def pid(self, process: subprocess.Popen) -> int:
        deadline = time.monotonic() + 10
        while time.monotonic() < deadline:
            done = subprocess.run(["docker", "inspect", "--format", "{{.State.Pid}}", process.container],
                                  capture_output=True, text=True)
            if done.returncode == 0 and int(done.stdout) > 0:
                return int(done.stdout)
            time.sleep(0.1)
        raise RuntimeError(f"container {process.container} did not start")

    def remove(self, process: subprocess.Popen) -> None:
        # A killed `docker run` client leaves its container running.
        subprocess.run(["docker", "rm", "-f", process.container], capture_output=True)


def _pixi_install(distro: str) -> Install:
    environment = PIXI_ENVIRONMENTS[distro]
    pixi = os.environ.get("PIXI_EXE") or shutil.which("pixi")
    if pixi is None:
        raise RuntimeError(f"ROSLURK_DISTRO={distro} needs pixi, to start nodes from the {environment} environment")
    # `shell-hook` installs the environment when it is missing, and prints the variables its activation sets.
    hook = subprocess.run([pixi, "shell-hook", "--locked", "--json", "-e", environment], cwd=ROOT,
                          capture_output=True, text=True)
    if hook.returncode != 0:
        raise RuntimeError(f"pixi could not activate {environment}: {hook.stderr.strip()}")
    return Install(distro, ROOT / ".pixi" / "envs" / environment,
                   {**os.environ, **json.loads(hook.stdout)["environment_variables"]})


@functools.cache
def ros_install() -> Install:
    """Return the ROS 2 install that `ROSLURK_DISTRO` names, or the running interpreter's own environment."""
    distro = os.environ.get("ROSLURK_DISTRO")
    if not distro:
        return Install(os.environ.get("ROS_DISTRO", ""), Path(sys.prefix), os.environ)
    if distro in DOCKER_IMAGES:
        return DockerInstall(distro, DOCKER_IMAGES[distro])
    if distro not in PIXI_ENVIRONMENTS:
        raise ValueError(f"ROSLURK_DISTRO={distro}: the bench has {', '.join(DISTROS)}")
    return _pixi_install(distro)


class Bench:
    """Own the ROS processes started on one test domain, and stop only those."""

    def __init__(self, domain: int | None = None):
        self.domain = bench_domain() if domain is None else domain
        if self.domain == 0:
            raise ValueError("the bench never runs on domain 0")
        self.processes: list[subprocess.Popen] = []
        self.install = ros_install()
        self._of_install: list[subprocess.Popen] = []  # the install's programs, not this interpreter's scripts
        # More `KEY=VALUE` config entries for the router and every Zenoh program, such as shared memory on.
        self.zenoh_entries: tuple[str, ...] = ()

    def __enter__(self) -> "Bench":
        return self

    def __exit__(self, *exc) -> None:
        self.stop_all()

    def rmw_env(self, rmw: str) -> dict[str, str]:
        """Give the variables that put a program on `rmw`; a Zenoh program also gets the bench router's endpoint."""
        if rmw != ZENOH:
            return {"RMW_IMPLEMENTATION": rmw}
        override = ";".join((f'connect/endpoints=["tcp/127.0.0.1:{ZENOH_PORT}"]', *self.zenoh_entries))
        return {"RMW_IMPLEMENTATION": rmw, "ZENOH_CONFIG_OVERRIDE": override}

    def router(self) -> subprocess.Popen:
        """Start `rmw_zenohd` listening on 127.0.0.1:`ZENOH_PORT` only, the router of the bench's Zenoh programs."""
        override = ";".join((f'listen/endpoints=["tcp/127.0.0.1:{ZENOH_PORT}"]', *self.zenoh_entries))
        return self._start(self.install.node("rmw_zenoh_cpp", "rmw_zenohd"), {"ZENOH_CONFIG_OVERRIDE": override})

    def zenoh_nodes(self) -> list[subprocess.Popen]:
        """Start the five rmw_zenoh processes of the Zenoh bench, whose nodes are `ZENOH_NODES`."""
        return [
            self.start("demo_nodes_cpp", "talker", ZENOH),
            self.start("demo_nodes_cpp", "listener", ZENOH),
            self.start("demo_nodes_cpp", "add_two_ints_server", ZENOH),
            self.start("action_tutorials_cpp", "fibonacci_action_server", ZENOH),
            self.start("demo_nodes_cpp", "talker", ZENOH,
                       ["--ros-args", "-r", "__ns:=/ns1/deep", "-r", "__node:=talker2", "-r", "chatter:=chat/ter"]),
        ]

    def start(self, package: str, executable: str, rmw: str, extra_args=(), env=None) -> subprocess.Popen:
        """Start the install's `lib/<package>/<executable>` on this domain with the given RMW."""
        return self._start([*self.install.node(package, executable), *extra_args],
                           {**self.rmw_env(rmw), **(env or {})})

    def pid(self, process: subprocess.Popen) -> int:
        """Give the PID a started node has on this host, which its DDS participant announces."""
        return self.install.pid(process)

    def ros2(self, *args: str, rmw: str | None = None, env: Mapping[str, str] | None = None) -> str:
        """Run the install's `ros2 ARGS` on this domain to its end, and return what it printed."""
        child_env = {"ROS_DOMAIN_ID": str(self.domain), **(self.rmw_env(rmw) if rmw else {}), **(env or {})}
        done = self.install.run([*self.install.tool("ros2"), *args], child_env)
        if done.returncode != 0:
            raise RuntimeError(f"ros2 {' '.join(args)} exited {done.returncode}: {done.stderr.strip()}")
        return done.stdout

    def pub(self, topic: str, type_name: str, values: str, rate: float, rmw: str,
            qos: tuple[str, str] | None = None, history: str | None = None) -> subprocess.Popen:
        """Start `ros2 topic pub -r RATE` on this domain, like a ROS node that publishes one topic.

        `qos` is a (reliability, durability) pair, such as `("best_effort", "volatile")`, and `history` is
        `keep_last` or `keep_all`; without them the writer keeps the defaults of `ros2 topic pub`.
        """
        return self._start(
            [*self.install.tool("ros2"), "topic", "pub", "-r", str(rate), *_qos_flags(qos),
             *(["--qos-history", history] if history else []), topic, type_name, values],
            self.rmw_env(rmw),
        )

    def echo(self, topic: str, type_name: str, rmw: str, qos: tuple[str, str]) -> subprocess.Popen:
        """Start `ros2 topic echo --no-daemon` on this domain: one reader with the (reliability, durability) pair."""
        return self._start(
            [*self.install.tool("ros2"), "topic", "echo", "--no-daemon", *_qos_flags(qos),
             topic, type_name],
            self.rmw_env(rmw),
        )

    def writer(self, topics: list[str], layout: str, rate: float, size: int = 64) -> subprocess.Popen:
        """Start plain Cyclone writers of `std_msgs/msg/String` topics that announce their XTypes type (`writers.py`)."""
        script = Path(__file__).with_name("writers.py")
        return self._spawn(
            [sys.executable, str(script), "--domain", str(self.domain), "--layout", layout,
             "--rate", str(rate), "--size", str(size), *topics],
            {},
        )

    def humble_process(self) -> subprocess.Popen:
        """Start a plain Cyclone process that names its node `/humble_talker` as Humble does (`humble_process.py`)."""
        script = Path(__file__).with_name("humble_process.py")
        return self._spawn([sys.executable, str(script), "--domain", str(self.domain)], {})

    def discovery_server(self, port: int) -> subprocess.Popen:
        """Start a Fast DDS Discovery Server with id 0 on `127.0.0.1:PORT`, as `fastdds discovery` does."""
        # The binary itself, not the `fastdds` wrapper script, so that `stop` reaches the server process.
        return self._start([*self.install.tool("fast-discovery-server"), "-i", "0", "-l", "127.0.0.1",
                            "-p", str(port)], {})

    def _start(self, command: list[str], env: Mapping[str, str]) -> subprocess.Popen:
        process = self.install.popen(command, {"ROS_DOMAIN_ID": str(self.domain), **env})
        self.processes.append(process)
        self._of_install.append(process)
        return process

    def _spawn(self, command: list[str], env: dict[str, str]) -> subprocess.Popen:
        child_env = {**os.environ, "ROS_DOMAIN_ID": str(self.domain), **env}
        process = subprocess.Popen(command, env=child_env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        self.processes.append(process)
        return process

    def stop(self, process: subprocess.Popen, sig: int = signal.SIGINT) -> None:
        if process.poll() is None:
            process.send_signal(sig)
            process.send_signal(signal.SIGCONT)  # A frozen process acts on the first signal only after this.
            try:
                process.wait(5)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()
        if process in self._of_install:
            self.install.remove(process)

    def stop_all(self) -> None:
        for process in self.processes:
            self.stop(process)


def main() -> None:
    parser = argparse.ArgumentParser(prog="python -m tests.slow.bench")
    parser.add_argument("command", choices=["up"])
    parser.add_argument("--domain", type=int, default=bench_domain())
    parser.add_argument("--zenoh", action="store_true",
                        help=f"start rmw_zenohd on 127.0.0.1:{ZENOH_PORT} and five rmw_zenoh processes instead")
    args = parser.parse_args()
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))  # Unwinds the with block, so `kill` also stops the nodes.
    with Bench(args.domain) as bench:
        if args.zenoh:
            bench.router()
            bench.zenoh_nodes()
            print(f"bench: router on 127.0.0.1:{ZENOH_PORT} and {', '.join(ZENOH_NODES)} on rmw_zenoh, domain "
                  f"{bench.domain}; Ctrl-C stops them", flush=True)
        else:
            bench.start("demo_nodes_cpp", "talker", FAST)
            bench.start("demo_nodes_cpp", "listener", CYCLONE)
            print(f"bench: {bench.install.distro or 'ROS'} talker (Fast DDS) and listener (Cyclone DDS) on domain "
                  f"{bench.domain}; Ctrl-C stops them")
        try:
            signal.pause()
        except KeyboardInterrupt:
            # `pixi run` forwards the terminal's Ctrl-C as a second SIGINT, which would cut `stop_all` short.
            signal.signal(signal.SIGINT, signal.SIG_IGN)


if __name__ == "__main__":
    main()
