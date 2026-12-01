"""Act as one ROS 2 Humble process: a `/chatter` writer and a `ros_discovery_info` message with 24-byte Gids.

It is a plain Cyclone DDS program, so it needs no Humble install. The message names one node,
`/humble_talker`, which owns the writer. Its writer announces the 16-byte layout that the
observer's reader has, because the two must match before the bytes are sent; a real Humble writer
announces no type. Only test domains 71 to 73 are accepted: live systems may run on 0 and 77.
Usage: `python tests/slow/humble_process.py --domain 72`.
"""

import argparse
import signal
import sys
from dataclasses import dataclass

from cyclonedds.core import Policy, Qos
from cyclonedds.domain import DomainParticipant
from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import sequence
from cyclonedds.pub import DataWriter
from cyclonedds.topic import Topic

from roslurk.dds_observer import Gid, NodeEntitiesInfo, _Gid24, _NodeEntitiesInfo24, _ParticipantEntitiesInfo24


@dataclass
class TextString(IdlStruct, typename="std_msgs::msg::dds_::String_"):
    data: str


@dataclass
class ReadyInfo(IdlStruct, typename="rmw_dds_common::msg::dds_::ParticipantEntitiesInfo_"):
    """Ready CDR bytes that a writer sends as they are, under the 16-byte layout."""

    gid: Gid
    node_entities_info_seq: sequence[NodeEntitiesInfo]

    def serialize(self, buffer=None, endianness=None, use_version_2=None) -> bytes:
        return self.cdr


def gid24(guid: bytes) -> _Gid24:
    return _Gid24(list(guid.ljust(24, b"\0")))


def main() -> None:
    parser = argparse.ArgumentParser(prog="humble_process.py")
    parser.add_argument("--domain", type=int, required=True)
    args = parser.parse_args()
    if not 71 <= args.domain <= 73:
        sys.exit("humble_process.py runs on test domains 71 to 73 only")
    participant = DomainParticipant(args.domain)
    chatter = DataWriter(participant, Topic(participant, "rt/chatter", TextString))
    qos = Qos(Policy.Reliability.Reliable(1_000_000_000), Policy.Durability.TransientLocal, Policy.History.KeepLast(1))
    info = DataWriter(participant, Topic(participant, "ros_discovery_info", ReadyInfo, qos=qos), qos=qos)
    sample = ReadyInfo(Gid([0] * 16), [])
    sample.cdr = _ParticipantEntitiesInfo24(
        gid24(participant.guid.bytes),
        [_NodeEntitiesInfo24("/", "humble_talker", [], [gid24(chatter.guid.bytes)])],
    ).serialize()
    info.write(sample)
    try:
        signal.pause()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
