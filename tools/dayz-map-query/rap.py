"""Binary raP (rvmat) reader for DayZ terrain layer materials.

Layout (all little-endian):

    "\\0raP" | u32 0 | u32 8 | u32 enum offset
    root class body: ASCIIZ inherited class name, compressed entry count, entries

Entries: type 0 class (ASCIIZ name, u32 absolute body offset), type 1 value
(u8 subtype, ASCIIZ name, value: 0 ASCIIZ / 1 float32 / 2 int32), type 2 array
(ASCIIZ name, array), type 3 external class (ASCIIZ), type 4 deleted class
(ASCIIZ).  Arrays: compressed element count, then u8 element type (0 string,
1 float32, 2 int32, 3 nested array) per element.

Counts are compressed integers: 7 bits per byte, least significant first,
bit 7 set means another byte follows.

The reader fails closed: an offset outside the file, an unterminated string,
an unknown type or nesting deeper than 32 levels raises RapError.
"""

from __future__ import annotations

import struct


class RapError(ValueError):
    """The binary raP data is malformed or uses an unsupported construct."""


_MAGIC = b"\x00raP"
_HEADER = struct.Struct("<4sIII")
_MAX_DEPTH = 32


class RapClass:
    """One class body: inherited class name and its entries in file order."""

    __slots__ = ("name", "base", "entries", "_by_name")

    def __init__(self, name: str, base: str, entries: list[tuple[str, str, object]]):
        self.name = name
        self.base = base
        self.entries = entries
        self._by_name: dict[str, tuple[str, object]] = {}
        for entry_name, kind, value in entries:
            self._by_name.setdefault(entry_name.lower(), (kind, value))

    def entry(self, name: str) -> tuple[str, object] | None:
        """(kind, value) of the first entry with this name, case-insensitively."""
        return self._by_name.get(name.lower())

    def value(self, name: str):
        found = self.entry(name)
        if found is None or found[0] != "value":
            return None
        return found[1]

    def child_class(self, name: str) -> "RapClass | None":
        found = self.entry(name)
        if found is None or found[0] != "class":
            return None
        return found[1]  # type: ignore[return-value]

    def class_names(self) -> list[str]:
        return [entry_name for entry_name, kind, _ in self.entries if kind == "class"]


def _need(data: bytes, pos: int, size: int, what: str) -> None:
    if pos < 0 or pos + size > len(data):
        raise RapError(f"{what}: {size} byte(s) at offset {pos} are past the end of the file ({len(data)} bytes)")


def _read_u8(data: bytes, pos: int, what: str) -> tuple[int, int]:
    _need(data, pos, 1, what)
    return data[pos], pos + 1


def _read_u32(data: bytes, pos: int, what: str) -> tuple[int, int]:
    _need(data, pos, 4, what)
    return struct.unpack_from("<I", data, pos)[0], pos + 4


def _read_f32(data: bytes, pos: int, what: str) -> tuple[float, int]:
    _need(data, pos, 4, what)
    return struct.unpack_from("<f", data, pos)[0], pos + 4


def _read_i32(data: bytes, pos: int, what: str) -> tuple[int, int]:
    _need(data, pos, 4, what)
    return struct.unpack_from("<i", data, pos)[0], pos + 4


def _read_asciiz(data: bytes, pos: int, what: str) -> tuple[str, int]:
    if pos < 0 or pos >= len(data):
        raise RapError(f"unterminated string while reading {what} at offset {pos}")
    end = data.find(b"\x00", pos)
    if end < 0:
        raise RapError(f"unterminated string while reading {what} at offset {pos}")
    try:
        text = data[pos:end].decode("ascii")
    except UnicodeDecodeError as error:
        raise RapError(f"non-ASCII string while reading {what} at offset {pos}") from error
    return text, end + 1


def _read_count(data: bytes, pos: int, what: str) -> tuple[int, int]:
    value = 0
    shift = 0
    while True:
        raw, pos = _read_u8(data, pos, what)
        value |= (raw & 0x7F) << shift
        if not raw & 0x80:
            return value, pos
        shift += 7
        if shift > 28:
            raise RapError(f"compressed integer too long while reading {what}")


def _parse_array(data: bytes, pos: int, depth: int, memo: dict) -> tuple[list, int]:
    if depth > _MAX_DEPTH:
        raise RapError(f"arrays nested deeper than {_MAX_DEPTH} levels at offset {pos}")
    count, pos = _read_count(data, pos, "array element count")
    if count > len(data) - pos:
        raise RapError(
            f"array element count {count} at offset {pos} cannot fit in the remaining "
            f"{len(data) - pos} byte(s)"
        )
    items: list = []
    for _ in range(count):
        etype, pos = _read_u8(data, pos, "array element type")
        if etype == 0:
            value, pos = _read_asciiz(data, pos, "array string element")
        elif etype == 1:
            value, pos = _read_f32(data, pos, "array float element")
        elif etype == 2:
            value, pos = _read_i32(data, pos, "array int element")
        elif etype == 3:
            value, pos = _parse_array(data, pos, depth + 1, memo)
        else:
            raise RapError(f"unknown array element type {etype} at offset {pos - 1}")
        items.append(value)
    return items, pos


def _parse_class(data: bytes, offset: int, name: str, depth: int, memo: dict) -> RapClass:
    if depth > _MAX_DEPTH:
        raise RapError(f"classes nested deeper than {_MAX_DEPTH} levels at offset {offset}")
    if offset < 0 or offset >= len(data):
        raise RapError(f"class body offset {offset} is outside the file ({len(data)} bytes)")
    cached = memo.get(offset)
    if cached is not None:
        return cached
    base, pos = _read_asciiz(data, offset, "inherited class name")
    count, pos = _read_count(data, pos, "entry count")
    if count > len(data) - pos:
        raise RapError(
            f"entry count {count} at offset {offset} cannot fit in the remaining "
            f"{len(data) - pos} byte(s)"
        )
    entries: list[tuple[str, str, object]] = []
    for _ in range(count):
        etype, pos = _read_u8(data, pos, "entry type")
        if etype == 0:
            child_name, pos = _read_asciiz(data, pos, "class entry name")
            child_offset, pos = _read_u32(data, pos, "class body offset")
            child = _parse_class(data, child_offset, child_name, depth + 1, memo)
            entries.append((child_name, "class", child))
        elif etype == 1:
            subtype, pos = _read_u8(data, pos, "value subtype")
            entry_name, pos = _read_asciiz(data, pos, "value entry name")
            if subtype == 0:
                value, pos = _read_asciiz(data, pos, f"string value {entry_name!r}")
            elif subtype == 1:
                value, pos = _read_f32(data, pos, f"float value {entry_name!r}")
            elif subtype == 2:
                value, pos = _read_i32(data, pos, f"int value {entry_name!r}")
            else:
                raise RapError(f"unknown value subtype {subtype} for entry {entry_name!r}")
            entries.append((entry_name, "value", value))
        elif etype == 2:
            entry_name, pos = _read_asciiz(data, pos, "array entry name")
            items, pos = _parse_array(data, pos, depth + 1, memo)
            entries.append((entry_name, "array", items))
        elif etype == 3:
            entry_name, pos = _read_asciiz(data, pos, "external class name")
            entries.append((entry_name, "external", None))
        elif etype == 4:
            entry_name, pos = _read_asciiz(data, pos, "deleted class name")
            entries.append((entry_name, "deleted", None))
        else:
            raise RapError(f"unknown entry type {etype} at offset {pos - 1}")
    result = RapClass(name, base, entries)
    memo[offset] = result
    return result


def parse_rvmat(data: bytes) -> RapClass:
    """Parse a binary raP file and return its root class."""
    if len(data) < _HEADER.size:
        raise RapError(f"raP header truncated: {len(data)} byte(s)")
    magic, zero, version, enum_offset = _HEADER.unpack_from(data, 0)
    if magic != _MAGIC:
        raise RapError("not a binary raP file (bad magic)")
    if zero != 0 or version != 8:
        raise RapError(f"unexpected raP header fields: {zero}, {version} (expected 0, 8)")
    if enum_offset > len(data):
        raise RapError(f"raP enum table offset {enum_offset} is outside the file ({len(data)} bytes)")
    return _parse_class(data, _HEADER.size, "<root>", 0, {})


def _triple(value, what: str) -> tuple[float, float, float]:
    if not isinstance(value, list) or len(value) != 3:
        raise RapError(f"{what} must be an array of 3 numbers")
    out = []
    for item in value:
        if isinstance(item, bool) or not isinstance(item, (int, float)):
            raise RapError(f"{what} must contain only numbers")
        out.append(float(item))
    return out[0], out[1], out[2]


def _texgen_class(root: RapClass, stage1: RapClass) -> RapClass:
    texgen = stage1.value("texGen")
    if texgen is None:
        raise RapError("Stage1 has no texGen entry")
    names: list[str] = []
    if isinstance(texgen, str):
        text = texgen.strip()
        if text.isdigit():
            names.append(f"TexGen{int(text)}")
        names.append(text)
    elif isinstance(texgen, (int, float)) and not isinstance(texgen, bool):
        if isinstance(texgen, float):
            if not texgen.is_integer():
                raise RapError(f"Stage1.texGen is not an integer: {texgen!r}")
            number = int(texgen)
        else:
            number = texgen
        names.append(f"TexGen{number}")
    else:
        raise RapError(f"Stage1.texGen has an unsupported value: {texgen!r}")
    for name in names:
        found = root.child_class(name)
        if found is None:
            found = stage1.child_class(name)
        if found is not None:
            return found
    raise RapError(f"rvmat has no TexGen class for Stage1.texGen {texgen!r}")


def uv_transform(root: RapClass) -> tuple[
    tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]
]:
    """Return (aside, dir, pos) of the uv transform Stage1.texGen points at."""
    stage1 = root.child_class("Stage1")
    if stage1 is None:
        raise RapError("rvmat has no Stage1 class")
    texgen = _texgen_class(root, stage1)
    holder = texgen.child_class("uvTransform")
    if holder is None:
        holder = texgen
    vectors = []
    for key in ("aside", "dir", "pos"):
        found = holder.entry(key)
        if found is None or found[0] != "array":
            raise RapError(f"{texgen.name} has no uvTransform {key} array")
        vectors.append(_triple(found[1], f"uvTransform.{key}"))
    return vectors[0], vectors[1], vectors[2]


def stage_texture(root: RapClass, stage: int) -> str | None:
    """texture string of the Stage<stage> class, or None when absent."""
    cls = root.child_class(f"Stage{stage}")
    if cls is None:
        return None
    value = cls.value("texture")
    if isinstance(value, str):
        return value
    return None
