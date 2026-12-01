import signal
import subprocess
import sys
import time

import pytest

pytestmark = pytest.mark.slow


def test_s601_ctrl_c_ends_dump_by_sigint_with_no_traceback():
    # Domain 71 with no process: dump only listens, so the 10 s are cut short by the signal.
    dump = subprocess.Popen([sys.executable, "-m", "roslurk.cli", "dump", "--on", "71", "--seconds", "10"],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
    time.sleep(1.0)
    dump.send_signal(signal.SIGINT)
    try:
        _, err = dump.communicate(timeout=5)
    finally:
        dump.kill()
    assert dump.returncode == -signal.SIGINT
    assert "Traceback" not in err
