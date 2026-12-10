import math
import time
import uuid
from dataclasses import dataclass
from pathlib import Path
from types import SimpleNamespace

import cyclonedds.idl.annotations as annotate
import pytest
from cyclonedds.idl import IdlEnum, IdlStruct
from cyclonedds.idl._xt_builder import XTInterpreter
from cyclonedds.idl.types import array, bounded_str, float32, float64, int16, sequence, uint8, uint32

from roslurk.dds_taps import WriterIds, _DdsTaps, _RawBytes, _Tap, _raw_type, plan_taps, takes_announced_type, type_hash
from roslurk.observer import EVERY_MAX, Every, TapSpec
from roslurk.rates import RateCounter
from roslurk.xtypes_msg import msg_texts

HASH = "RIHS01_df668c740482bbd48fb39d76a70dfd4bd59db1288021743503259e948f6b1a18"


def test_f301_rate_counter():
    counter = RateCounter()
    for i in range(51):
        counter.add(i * 0.02, 120)
    state = counter.state(1.0, 0.0)
    assert state.hz == pytest.approx(50.0, abs=0.01)
    assert state.mean_size == 120
    assert state.bytes_per_s == pytest.approx(51 * 120 / 1.0)

    # The first sample is taken alone at 0 s, the other 50 in five takes 0.2 s apart, as a 20 ms poll batches them.
    batched = RateCounter()
    for i in range(51):
        batched.add(math.ceil(i / 10) * 0.2, 120)
    state = batched.state(1.0, 0.0)
    assert state.hz == pytest.approx(50.0, abs=0.01)
    assert state.mean_size == 120

    slow = RateCounter()
    slow.add(0.0, 24)
    assert slow.state(0.0, 0.0).hz is None
    slow.add(8.0, 24)
    assert slow.state(8.0, 0.0).hz == pytest.approx(0.125)
    later = slow.state(39.0, 0.0)
    assert later.hz is None
    assert later.bytes_per_s == 0
    assert later.mean_size == 0


def test_f302_type_hash():
    assert type_hash(f"typehash={HASH};".encode()) == HASH
    assert type_hash(f"enclave=/;typehash={HASH};".encode()) == HASH
    assert type_hash(b"") is None
    assert type_hash(b"typehash=RIHS01_xyz;") is None
    assert type_hash(f"typehash=RIHS02_{'0' * 64};".encode()) is None


def test_f1007_a_tap_takes_the_announced_type_of_a_writer_with_no_ros_hash_only():
    # Lyrical's service writers add a second key after the type hash.
    lyrical = f"typehash={HASH};sertypehash=RIHS01_{'e1' * 32};".encode()
    assert type_hash(lyrical) == HASH
    assert takes_announced_type("type-id", None) and takes_announced_type("type-id", b"")
    assert takes_announced_type("type-id", b"enclave=/;")
    assert not takes_announced_type("type-id", f"typehash={HASH};".encode())
    assert not takes_announced_type("type-id", lyrical)
    assert not takes_announced_type(None, None) and not takes_announced_type(None, f"typehash={HASH};".encode())


def test_f316_the_reader_type_declares_no_field():
    name = "sensor_msgs::msg::dds_::Imu_"
    raw = _raw_type(name)
    # Cyclone builds its check of each received message from this announced type object.
    structs = [pair.type_object.complete.struct_type
               for pair in raw.__idl__.get_type_mapping().identifier_object_pair_complete]
    assert [(s.header.detail.type_name, list(s.member_seq)) for s in structs] == [(name, [])]
    sample = Path("tests/fixtures/samples/goal_pose-0.cdr").read_bytes()
    assert raw.deserialize(sample) == sample
    assert _raw_type(name) is raw


@dataclass
@annotate.final
class Point(IdlStruct, typename="roslurk_test::msg::dds_::Point_"):
    x: float32
    label: bounded_str[8]


@dataclass
@annotate.final
class State(IdlStruct, typename="roslurk_test::msg::dds_::State_"):
    head: array[uint8, 2]
    tick: uint32
    flag: bool
    name: str
    origin: Point
    path: array[Point, 3]
    trail: sequence[float64]
    recent: sequence[int16, 4]


STATE = State([0xFE, 0xEF], 7, True, "b2", Point(1.5, "o"), [Point(float(i), f"p{i}") for i in range(3)],
              [0.25, 0.5], [-1, 2])
STATE_SAMPLE = Path("tests/fixtures/samples/announced_state-0.cdr")


@dataclass
@annotate.mutable
class Loose(IdlStruct, typename="roslurk_test::msg::dds_::Loose_"):
    x: float32


class Mode(IdlEnum, typename="roslurk_test::msg::dds_::Mode_"):
    IDLE = 0
    WALK = 1


@dataclass
@annotate.final
class WithEnum(IdlStruct, typename="roslurk_test::msg::dds_::WithEnum_"):
    mode: Mode


@dataclass
@annotate.final
class NotRos(IdlStruct, typename="Plain::Thing"):
    x: float32


def announced(struct: type) -> type:
    """Rebuild a type from the type object it announces, as `cyclonedds.dynamic` does with a writer's reply."""
    info, mapping = struct.__idl__.get_type_info(), struct.__idl__.get_type_mapping()
    objects = {pair.type_identifier: pair.type_object for pair in mapping.identifier_object_pair_complete}
    return XTInterpreter.xt_to_class(info.complete.typeid_with_size.type_id, objects)[0]


def test_f323_msg_texts_spell_the_type_a_writer_announces():
    assert msg_texts(announced(State)) == (
        ("roslurk_test/msg/Point", "float32 x\nstring<=8 label\n"),
        ("roslurk_test/msg/State", "uint8[2] head\nuint32 tick\nbool flag\nstring name\nroslurk_test/Point origin\n"
                                  "roslurk_test/Point[3] path\nfloat64[] trail\nint16[<=4] recent\n"),
    )
    # The sample that W317 decodes with these texts is this value, as a Cyclone writer sends it.
    assert STATE_SAMPLE.read_bytes() == STATE.serialize()
    assert [msg_texts(announced(t)) for t in (Loose, WithEnum, NotRos)] == [None, None, None]


class StubReader:
    """A tap's reader that hands out the samples a test puts into `samples` and names their writers by handle."""

    def __init__(self, writers):
        self.samples: list = []
        self.writers = writers  # publication handle -> the GUID bytes of its writer, or an exception to raise
        self.lookups: list[int] = []  # each handle `get_matched_publication_data` was asked for

    def take(self, N):
        taken, self.samples = self.samples[:N], self.samples[N:]
        return taken

    def get_matched_publications(self):
        return []

    def get_matched_publication_data(self, handle):
        self.lookups.append(handle)
        found = self.writers[handle]
        if isinstance(found, Exception):
            raise found
        return SimpleNamespace(key=uuid.UUID(bytes=found))


def raw_sample(data: bytes, handle: int, sent_ns: int):
    sample = _RawBytes(data)
    sample.sample_info = SimpleNamespace(source_timestamp=sent_ns, publication_handle=handle)
    return sample


def stub_taps(topic: str, spec: TapSpec, reader: StubReader) -> _DdsTaps:
    """Give a taps holder with one open tap on `reader`, as the taps thread leaves it after opening it."""
    taps = _DdsTaps()
    taps._wanted = {topic: spec}
    taps._taps = {topic: _Tap(reader, 0.0, spec)}
    return taps


TF = "tf2_msgs/msg/TFMessage"
WRITER_A, WRITER_B = bytes.fromhex("010f0000000000040000000000000103"), bytes.fromhex("01100000000000050000000000000103")


def test_f1240_an_every_tap_hands_each_sample_in_take_order_and_keeps_at_most_every_max():
    reader = StubReader({1: WRITER_A})
    taps = stub_taps("/tf", TapSpec(TF, every=True), reader)
    reader.samples = [raw_sample(bytes([n]) * 8, 1, 1_000_000_000 + n) for n in range(5)]
    before = time.time()
    taps._poll_taps()
    (every,) = taps.take_every().values()
    assert [s.data for s in every.samples] == [bytes([n]) * 8 for n in range(5)] and every.dropped == 0
    assert [s.sent for s in every.samples] == [(1_000_000_000 + n) / 1e9 for n in range(5)]
    assert all(before <= s.seen <= time.time() for s in every.samples)
    assert taps.take_every() == {"/tf": Every((), 0)}  # the take cleared them
    assert taps.tap_report().newest["/tf"][:3] == (5, bytes([4]) * 8, 1.000000004)  # the newest stays as it was

    # Past 20000 samples between two takes the oldest go, and `dropped` counts them; a poll takes at most 1000.
    taps = stub_taps("/tf", TapSpec(TF, every=True), reader)
    reader.samples = [raw_sample(n.to_bytes(2, "big"), 1, n) for n in range(EVERY_MAX + 2)]
    while reader.samples:
        taps._poll_taps()
    (every,) = taps.take_every().values()
    assert len(every.samples) == EVERY_MAX == 20_000 and every.dropped == 2
    assert every.samples[0].data == (2).to_bytes(2, "big") and every.samples[-1].data == (20_001).to_bytes(2, "big")

    # A change of `every` alone keeps the tap and its counts; with `every` off, the tap keeps no sample.
    tap = taps._taps["/tf"]
    taps.set_taps({"/tf": TapSpec(TF)})
    reader.samples = [raw_sample(b"\x09", 1, 9)]
    taps._poll_taps()
    assert taps._taps["/tf"] is tap and tap.received == EVERY_MAX + 3 and taps.take_every() == {}
    assert plan_taps({"/tf": TapSpec(TF, every=True)}, {"/tf": (TapSpec(TF), None)}, {}) == ([], {})
    assert plan_taps({"/tf": TapSpec(TF, latched=True, every=True)}, {"/tf": (TapSpec(TF, every=True), None)},
                     {}) == (["/tf"], {"/tf": TapSpec(TF, latched=True, every=True)})


def test_f1241_a_dds_sample_names_its_writer_by_the_matched_publication_key_looked_up_once():
    reader = StubReader({1: WRITER_A, 2: WRITER_B, 3: RuntimeError("no such handle")})
    taps = stub_taps("/tf", TapSpec(TF, every=True), reader)
    reader.samples = [raw_sample(b"a", 1, 1), raw_sample(b"b", 2, 2), raw_sample(b"c", 1, 3), raw_sample(b"d", 3, 4)]
    taps._poll_taps()
    reader.samples = [raw_sample(b"e", 2, 5), raw_sample(b"f", 3, 6)]
    taps._poll_taps()
    (every,) = taps.take_every().values()
    assert [(s.data, s.writer) for s in every.samples] == [
        (b"a", WRITER_A.hex()), (b"b", WRITER_B.hex()), (b"c", WRITER_A.hex()), (b"d", None), (b"e", WRITER_B.hex()),
        (b"f", None)]
    assert sorted(reader.lookups) == [1, 2, 3]  # once per handle, a failed one too
    writers = WriterIds(SimpleNamespace(get_matched_publication_data=lambda handle: None))
    assert writers.of(7) is None
