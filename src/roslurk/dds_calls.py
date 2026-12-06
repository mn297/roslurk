"""Call one ROS service over DDS with a request writer and a reply reader that live only for that call.

Both are made on the observer's own participant and announce no XTypes type, so they match a server by topic name
and type name, as the taps do. The request goes out as the bytes the caller gives, in the form `calls.call_form`
picked for the server's vendor, and the reply comes back as bytes.
"""

import secrets
import time

from cyclonedds.core import Policy, Qos
from cyclonedds.idl import IdlStruct
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader
from cyclonedds.topic import Topic

from roslurk.calls import MATCH_SECONDS, CallFailed, Reply, split_id, with_id
from roslurk.dds_readers import name_matched
from roslurk.dds_taps import _raw_type, _RawBytes
from roslurk.names import dds_type

POLL_SECONDS = 0.01  # s between two looks for a match or a reply; the bench servers answered in 0.02 s
_SEQUENCE = 1  # every call has a guid of its own, so one number serves them all
# The QoS of a ROS 2 service endpoint (`rmw_qos_profile_services_default`): reliable, volatile, the last 10 kept.
_QOS = Qos(Policy.Reliability.Reliable(1_000_000_000), Policy.Durability.Volatile, Policy.History.KeepLast(10))

_request_types: dict[str, type] = {}


def _request_type(dds_type_name: str) -> type:
    """Return the writer type that carries a DDS type name and writes each sample's `payload` bytes untouched.

    It declares no field, as the taps' reader type does. One class per DDS type name, kept for the life of the
    process.
    """
    if dds_type_name not in _request_types:

        class Request(IdlStruct, typename=dds_type_name):
            def serialize(self, buffer=None, endianness=None, use_version_2=None):
                return self.payload

        _request_types[dds_type_name] = Request
    return _request_types[dds_type_name]


def pick_reply(form: str, samples: list[bytes], guid: int, sequence: int) -> Reply | None:
    """Find a call's reply among the samples its reply reader took, oldest first.

    In the `id` form it is the sample that repeats the call's guid and sequence number, returned without them. In
    the `plain` form no sample names its call, so it is the first one.
    """
    for sample in samples:
        if form == "plain":
            return Reply(bytes(sample), False)
        found = split_id(bytes(sample))
        if found is not None and found[:2] == (guid, sequence):
            return Reply(found[2], True)
    return None


def _exchange(reader, writer, service: str, payload: bytes, form: str, guid: int, seconds: float) -> Reply | CallFailed:
    deadline = time.monotonic() + MATCH_SECONDS
    # A server answers on its reply writer only to the readers it has matched, and volatile data is not sent again.
    while not (writer.get_matched_subscriptions() and reader.get_matched_publications()):
        if time.monotonic() >= deadline:
            return CallFailed(f"the server of {service} did not match in {MATCH_SECONDS:g} s")
        time.sleep(POLL_SECONDS)
    sample = writer.data_type()
    sample.payload = payload
    writer.write(sample)
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        taken = [s for s in reader.take(N=10) if isinstance(s, _RawBytes)]
        if (reply := pick_reply(form, taken, guid, _SEQUENCE)) is not None:
            return reply
        time.sleep(POLL_SECONDS)
    return CallFailed(f"no reply from {service} in {seconds:g} s")


def call(participant, service: str, ros_type: str, request: bytes, form: str, seconds: float) -> Reply:
    """Send one request to the servers of `service` and wait up to `seconds` for the reply, or raise `CallFailed`.

    `form` is `plain` for a Fast DDS server and `id` for a Cyclone DDS server. The writer and the reader are deleted
    before this returns or raises, so the watched system lists a client only while the call runs.
    """
    guid = secrets.randbits(64)
    payload = with_id(request, guid, _SEQUENCE) if form == "id" else request
    # The reader comes first: the server must know it before it answers the request.
    reader = name_matched(DataReader, participant, Topic(
        participant, f"rr{service}Reply", _raw_type(dds_type(ros_type + "_Response"))), _QOS)
    writer = name_matched(DataWriter, participant, Topic(
        participant, f"rq{service}Request", _request_type(dds_type(ros_type + "_Request"))), _QOS)
    outcome = _exchange(reader, writer, service, payload, form, guid, seconds)
    # Dropping the last references deletes both entities; a raised error would hold them in its traceback.
    del reader, writer
    if isinstance(outcome, CallFailed):
        try:
            raise outcome
        finally:
            # The error's traceback holds this frame; a local that holds the error would close a cycle and keep the
            # participant on the domain until the garbage collector runs.
            del outcome
    return outcome
