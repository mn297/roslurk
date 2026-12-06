import json
import os
import subprocess
import sys
import time

import pytest

from tests.slow.bench import Bench
from tests.slow.helpers import EXPECTED, ours, start_pairs

pytestmark = pytest.mark.slow


def doctor(domain: int, *flags: str) -> tuple[int, dict]:
    done = subprocess.run([sys.executable, "-m", "roslurk.cli", "doctor", "--on", str(domain), "--seconds", "6",
                           "--json", *flags], capture_output=True, text=True, timeout=60, env=os.environ)
    return done.returncode, json.loads(done.stdout)


def test_s501_doctor_flags_the_bench_mismatches():
    with Bench() as bench:
        start_pairs(bench)
        time.sleep(6)
        code, message = doctor(bench.domain)
        print(f"S501: exit {code}; findings on /doctor_*: {ours(message)}")
        assert code == 1 and ours(message) == EXPECTED
        code, message = doctor(bench.domain, "--skip", "reliability", "--skip", "durability", "--skip", "types")
        assert code == 0 and message["checks"] == ["duplicate", "no-server", "unclaimed", "near-name"]
