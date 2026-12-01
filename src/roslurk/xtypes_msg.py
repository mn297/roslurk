"""Spell an XTypes struct type, as `cyclonedds.dynamic` rebuilds it from a writer's announcement, as `.msg` texts."""

import typing

from cyclonedds.idl import IdlStruct
from cyclonedds.idl.types import array, bounded_str, sequence, typedef

from roslurk.definitions import PRIMITIVES
from roslurk.names import ros_type


_PLAIN = {bool: "bool", str: "string", float: "float64", int: "int64"}


class _NoMsgSpelling(Exception):
    """A part of an XTypes type that a `.msg` text cannot spell: an enum, a union, an optional or a mutable struct."""


def msg_texts(struct: type) -> tuple[tuple[str, str], ...] | None:
    """Write a struct type and every struct it nests as ROS `.msg` texts, or None when one has no `.msg` spelling.

    The input is a type as `cyclonedds.dynamic` rebuilds it from what a writer announces. Every
    struct must be final or appendable, which XCDR1 lays out field after field as a `.msg` decoder
    reads, and named `pkg::msg::dds_::Name_` or `pkg.msg.dds_.Name_`. A nested type is written
    `pkg/Name`. Constants do not travel in an XTypes type, so the texts have none.
    """
    texts: dict[str, str] = {}
    queue = [struct]
    try:
        while queue:
            current = queue.pop(0)
            name = _ros_name(current)
            if name in texts:
                continue
            if current.__idl_annotations__.get("extensibility", "final") not in ("final", "appendable"):
                raise _NoMsgSpelling(name)
            fields = typing.get_type_hints(current, include_extras=True)
            texts[name] = "".join(f"{_field_type(kind, queue)} {field}\n" for field, kind in fields.items())
    except _NoMsgSpelling:
        return None
    return tuple(sorted(texts.items()))


def _ros_name(struct: type) -> str:
    name = ros_type(getattr(struct, "__idl_typename__", "").replace(".", "::"))
    parts = name.split("/")
    if len(parts) != 3 or parts[1] != "msg" or not all(parts):
        raise _NoMsgSpelling(name)
    return name


def _field_type(kind, queue: list[type]) -> str:
    if typing.get_origin(kind) is typing.Annotated:
        meta = typing.get_args(kind)[1]
        if isinstance(meta, str) and meta in PRIMITIVES:
            return meta
        if isinstance(meta, typedef):
            return _field_type(meta.subtype, queue)
        if isinstance(meta, bounded_str):
            return f"string<={meta.max_length}"
        if isinstance(meta, (array, sequence)):
            element = _field_type(meta.subtype, queue)
            if "[" in element:
                raise _NoMsgSpelling("an array of arrays")
            if isinstance(meta, array):
                return f"{element}[{meta.length}]"
            return f"{element}[<={meta.max_length}]" if meta.max_length else f"{element}[]"
        raise _NoMsgSpelling(repr(meta))
    if kind in _PLAIN:
        return _PLAIN[kind]
    if isinstance(kind, type) and issubclass(kind, IdlStruct):
        queue.append(kind)
        return _ros_name(kind).replace("/msg/", "/")
    raise _NoMsgSpelling(repr(kind))
