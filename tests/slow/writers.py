"""Publish `std_msgs/msg/String` topics from plain Cyclone DDS writers at a fixed rate, as a non-ROS program would.

These writers announce their XTypes type, as ROS writers do not. With `--layout string` the
announced field is `data: string`, which a tap's reader type, a struct with no field, does not
match: the typed-writer trap. With `--layout bytes` the announced type has no field, the tap's
own layout, so a tap matches and reads every message; each message is a `sequence<uint8>` of
`--size` bytes. Only test domains 71 to 73 are accepted: live systems may run on 0 and 77.
Usage: `python tests/slow/writers.py --domain 72 --layout bytes --rate 100 /load_0 /load_1`.
"""

import argparse
import sys
import time
from dataclasses import dataclass

from cyclonedds.core import Policy, Qos
from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import sequence, uint8
from cyclonedds.pub import DataWriter
from cyclonedds.topic import Topic


@dataclass
class TextString(IdlStruct, typename="std_msgs::msg::dds_::String_"):
    data: str


@dataclass
class ByteString(IdlStruct, typename="std_msgs::msg::dds_::String_"):
    data: sequence[uint8]


class RawString(IdlStruct, typename="std_msgs::msg::dds_::String_"):
    """Ready CDR bytes that a writer sends as they are, under a type that declares no field."""

    def __init__(self, cdr: bytes):
        self.cdr = cdr

    def serialize(self, buffer=None, endianness=None, use_version_2=None) -> bytes:
        return self.cdr


def main() -> None:
    parser = argparse.ArgumentParser(prog="writers.py")
    parser.add_argument("--domain", type=int, required=True)
    parser.add_argument("--layout", choices=["string", "bytes"], required=True)
    parser.add_argument("--rate", type=float, required=True)
    parser.add_argument("--size", type=int, default=64, help="payload bytes per message")
    parser.add_argument("topics", nargs="+", help="ROS topic names")
    args = parser.parse_args()
    if not 71 <= args.domain <= 73:
        sys.exit("writers.py runs on test domains 71 to 73 only")
    kind, payload = (TextString, TextString("x" * args.size)) if args.layout == "string" else (
        RawString, RawString(ByteString(list(b"x" * args.size)).serialize()))
    participant = DomainParticipant(args.domain)
    qos = Qos(Policy.Reliability.BestEffort, Policy.History.KeepLast(1))
    writers = [DataWriter(participant, Topic(participant, "rt" + name, kind), qos=qos) for name in args.topics]
    period, tick = 1 / args.rate, time.perf_counter()
    try:
        while True:
            for writer in writers:
                writer.write(payload)
            tick += period
            time.sleep(max(0.0, tick - time.perf_counter()))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
