"""Open DDS readers and writers that announce no XTypes type, so they match by topic name and type name alone.

A Cyclone reader that announces a type matches a writer that announces one only after Cyclone has
fetched the writer's type and found the two assignable. The Fast DDS writers of ROS 2 Kilted announce
a type that Cyclone refuses as invalid whenever it holds a sequence, so such a reader never matches
them. A reader with no announced type skips that check, as the readers of `rmw_cyclonedds_cpp` do up
to Kilted.

A writer made for a service call needs the same, to match a reader that announces such a type.

The Python binding always announces a type. `name_matched` hides it for the time the reader or writer
is created: it sets to zero the two sizes that tell Cyclone how long the binding's type information
is, then puts them back. It finds the sizes by the bytes around them and checks them against the
type's own, so a binding with another layout gets a plain reader and one log line.
"""

import ctypes
import logging
import threading

from cyclonedds.internal import load_cyclonedds
from cyclonedds.pub import DataWriter
from cyclonedds.sub import DataReader

log = logging.getLogger(__name__)

# 8-byte words of the binding's sertype searched for the Python type's address; it is word 10 in cyclonedds 11.1.0.
_SEARCH_WORDS = 16
_lock = threading.Lock()  # One reader is created at a time, so no other reader sees the sizes at zero.
_warned = False


def _size_addresses(topic) -> tuple[int, int] | None:
    """Find where the binding's sertype of `topic` keeps the sizes of its type information and type mapping.

    The binding's struct holds, in this order, the address of the Python type, three flags in one
    word, then a pointer and a 4-byte size for the type information and the same pair for the type
    mapping. The sizes and the bytes behind both pointers must equal the Python type's own.
    """
    information, mapping = topic.data_type.__idl__._xt_bytedata
    if ctypes.sizeof(ctypes.c_void_p) != 8 or not information or not mapping:
        return None
    library = load_cyclonedds()
    sertype = ctypes.c_void_p()
    get_sertype = library.dds_get_entity_sertype
    get_sertype.argtypes = [ctypes.c_int32, ctypes.POINTER(ctypes.c_void_p)]
    get_sertype.restype = ctypes.c_int32
    if get_sertype(topic._ref, ctypes.byref(sertype)) != 0 or not sertype.value:
        return None
    words = (ctypes.c_uint64 * (_SEARCH_WORDS + 6)).from_address(sertype.value)
    for at in range(_SEARCH_WORDS):
        if words[at] != id(topic.data_type):
            continue
        sizes = sertype.value + 8 * (at + 3), sertype.value + 8 * (at + 5)
        if (ctypes.c_uint32.from_address(sizes[0]).value != len(information)
                or ctypes.c_uint32.from_address(sizes[1]).value != len(mapping)):
            continue
        if (ctypes.string_at(words[at + 2], len(information)) == information
                and ctypes.string_at(words[at + 4], len(mapping)) == mapping):
            return sizes
    return None


def name_matched_reader(participant, topic, qos) -> DataReader:
    """Create a reader on `topic` that announces no XTypes type, or a plain reader when the type cannot be hidden."""
    return name_matched(DataReader, participant, topic, qos)


def name_matched(entity: type[DataReader] | type[DataWriter], participant, topic, qos):
    """Create a reader or a writer on `topic` that announces no XTypes type, or a plain one when it cannot be hidden."""
    global _warned
    with _lock:
        sizes = _size_addresses(topic)
        if sizes is None:
            if not _warned:
                _warned = True
                log.warning("this cyclonedds keeps its type information elsewhere; readers announce their type, and "
                            "do not match a writer whose announced type Cyclone refuses")
            return entity(participant, topic, qos=qos)
        fields = [ctypes.c_uint32.from_address(address) for address in sizes]
        kept = [field.value for field in fields]
        for field in fields:
            field.value = 0
        try:
            return entity(participant, topic, qos=qos)
        finally:
            for field, value in zip(fields, kept):
                field.value = value
