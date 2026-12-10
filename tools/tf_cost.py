"""Measure what `FrameTree.fold` costs per `/tf` sample of 5 transforms, for the Cost line of R1248 (C1115).

`pixi run -e bench python tools/tf_cost.py` folds 50000 samples, from 2 writers, in 5 rounds, and prints the time per
sample of the fastest round and what share of one core a `/tf` at 50000 samples/s would take.
"""

import struct
import time

from roslurk.observer import TapSample
from roslurk.tf import FrameTree

SAMPLES = 50_000
ROUNDS = 5
WRITERS = ("010f0000000000040000000000000103", "01100000000000050000000000000103")


def tf_message(count: int, stamp: float) -> bytes:
    """Write one little-endian `TFMessage` of `count` transforms `base_link → link_i`."""
    body = bytearray(struct.pack("<I", count))
    for i in range(count):
        body.extend(bytes(-len(body) % 4))
        body += struct.pack("<iI", int(stamp), int(stamp % 1 * 1e9))
        for name in ("base_link", f"link_{i}"):
            body.extend(bytes(-len(body) % 4))
            text = name.encode() + b"\0"
            body += struct.pack("<I", len(text)) + text
        body.extend(bytes(-len(body) % 8))
        body += struct.pack("<7d", 0.1 * i, 0.0, 0.2, 0.0, 0.0, 0.0, 1.0)
    return b"\x00\x01\x00\x00" + bytes(body)


def main() -> None:
    data = [tf_message(5, 1765263372.0 + i / 1000) for i in range(100)]
    samples = [TapSample(data[i % 100], 1765263372.0 + i / 50_000, 1765263372.001 + i / 50_000, WRITERS[i % 2])
               for i in range(SAMPLES)]
    best = float("inf")
    for _ in range(ROUNDS):
        tree = FrameTree()
        started = time.perf_counter()
        for sample in samples:
            tree.fold("/tf", sample, WRITERS)
        best = min(best, time.perf_counter() - started)
    assert len(tree.transforms) == 5 and tree.undecoded == 0
    per = best / SAMPLES
    print(f"C1115: fold takes {per * 1e6:.1f} µs per sample of 5 transforms (best of {ROUNDS} rounds of {SAMPLES}); "
          f"a /tf at 50000 samples/s would take {per * 50_000:.0%} of one core")


if __name__ == "__main__":
    main()
