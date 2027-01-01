"""areaflags.map and cfglimitsdefinition.xml reading.

areaflags.map layout (little-endian):

    u32 cells_x, cells_z, world_x, world_z, usage_bits
    cells_x*cells_z usage masks of usage_bits each (32, or 0: no usage grid)
    u32 value_bits
    cells_x*cells_z value masks of value_bits each (8 or 4)

With 4 bits two cells share a byte and the first one is the low half.  Exact
file size: 24 + cells*(usage_bits + value_bits)/8.  Cell index = row*cells_x + col with
col = floor(x*cells_x/world_x) and row = floor(z*cells_z/world_z); row 0 is at
z = 0 (south).  A point is inside when 0 <= x < world_x and 0 <= z < world_z.

Flag names come from cfglimitsdefinition.xml: the children of <usageflags> and
<valueflags>, in document order; bit i is the i-th child.  A set bit without a
name is reported as unnamed_bit_<i>.
"""

from __future__ import annotations

import math
import struct
import sys
import xml.etree.ElementTree as ET
from array import array
from collections import Counter
from pathlib import Path


class AreaFlagsError(ValueError):
    """areaflags.map or cfglimitsdefinition.xml is malformed or unsupported."""


_HEADER = struct.Struct("<5I")
_CELL = struct.Struct("<I")
_USAGE_BITS = 32
_VALUE_BITS = 8
_KNOWN_USAGE_BITS = (0, 32)
_KNOWN_VALUE_BITS = (4, 8)
_CHUNK_CELLS = 1 << 21


def _local_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[1]
    return tag


def read_flag_names(xml_path: Path) -> tuple[list[str | None], list[str | None]]:
    """Return (usage names, value names); None marks a child without a name."""
    path = Path(xml_path)
    try:
        root = ET.parse(path).getroot()
    except FileNotFoundError as error:
        raise AreaFlagsError(f"missing cfglimitsdefinition.xml: {path}") from error
    except OSError as error:
        raise AreaFlagsError(f"cannot read cfglimitsdefinition.xml {path}: {error}") from error
    except ET.ParseError as error:
        raise AreaFlagsError(f"malformed cfglimitsdefinition.xml {path}: {error}") from error

    def children_of(tag_name: str) -> list[ET.Element]:
        for element in root.iter():
            if _local_name(element.tag).lower() == tag_name:
                return list(element)
        return []

    def names(elements: list[ET.Element], what: str, limit: int) -> list[str | None]:
        if len(elements) > limit:
            raise AreaFlagsError(
                f"cfglimitsdefinition.xml declares {len(elements)} {what}, more than {limit}"
            )
        out: list[str | None] = []
        for child in elements:
            raw = child.get("name")
            out.append(raw if raw else None)
        return out

    return (
        names(children_of("usageflags"), "usage flags", _USAGE_BITS),
        names(children_of("valueflags"), "value flags", _VALUE_BITS),
    )


def mask_names(mask: int, names: list[str | None]) -> list[str]:
    """Names of the set bits of mask, ascending bit index."""
    out: list[str] = []
    bit = 0
    while mask:
        if mask & 1:
            name = names[bit] if bit < len(names) else None
            out.append(name if name else f"unnamed_bit_{bit}")
        mask >>= 1
        bit += 1
    return out


class AreaFlags:
    """Lazy reader of one areaflags.map file."""

    def __init__(
        self,
        path: Path,
        usage_names: list[str | None] | None = None,
        value_names: list[str | None] | None = None,
    ):
        self.path = Path(path)
        self.usage_names = list(usage_names or [])
        self.value_names = list(value_names or [])
        try:
            size = self.path.stat().st_size
            with self.path.open("rb") as handle:
                head = handle.read(_HEADER.size)
                if len(head) != _HEADER.size:
                    raise AreaFlagsError(f"areaflags.map header truncated: {len(head)} byte(s)")
                cells_x, cells_z, world_x, world_z, usage_bits = _HEADER.unpack(head)
                if cells_x == 0 or cells_z == 0 or world_x == 0 or world_z == 0:
                    raise AreaFlagsError(
                        "areaflags.map has a zero size: "
                        f"cells=({cells_x}, {cells_z}), world=({world_x}, {world_z})"
                    )
                if usage_bits not in _KNOWN_USAGE_BITS:
                    raise AreaFlagsError(
                        f"areaflags.map usage bit count is {usage_bits}, expected one of {_KNOWN_USAGE_BITS}"
                    )
                count = cells_x * cells_z
                value_start = 24 + count * usage_bits // 8
                handle.seek(value_start - 4)
                raw = handle.read(4)
                if len(raw) != 4:
                    raise AreaFlagsError("areaflags.map truncated before the value bit count")
                (value_bits,) = _CELL.unpack(raw)
                if value_bits not in _KNOWN_VALUE_BITS:
                    raise AreaFlagsError(
                        f"areaflags.map value bit count is {value_bits}, expected one of {_KNOWN_VALUE_BITS}"
                    )
                if count * value_bits % 8:
                    raise AreaFlagsError(
                        f"areaflags.map has an odd number of {value_bits}-bit value cells: {count}"
                    )
                expected = value_start + count * value_bits // 8
                if size != expected:
                    raise AreaFlagsError(
                        f"areaflags.map is {size} byte(s); {cells_x}x{cells_z} cells of {usage_bits} + "
                        f"{value_bits} bits need exactly {expected}"
                    )
        except OSError as error:
            raise AreaFlagsError(f"cannot read areaflags.map {self.path}: {error}") from error
        self.cells_x = cells_x
        self.cells_z = cells_z
        self.world_x = world_x
        self.world_z = world_z
        self.usage_bits = usage_bits
        self.value_bits = value_bits
        self._count = count
        self._value_start = value_start

    @property
    def world_size(self) -> list[int]:
        return [self.world_x, self.world_z]

    @property
    def cell_m(self) -> list[float]:
        return [self.world_x / self.cells_x, self.world_z / self.cells_z]

    def inside(self, x: float, z: float) -> bool:
        return 0 <= x < self.world_x and 0 <= z < self.world_z

    def cell_of(self, x: float, z: float) -> tuple[int, int]:
        """(col, row) of an inside point; clamps float rounding at the far edge."""
        col = int(math.floor(x * self.cells_x / self.world_x))
        row = int(math.floor(z * self.cells_z / self.world_z))
        col = min(col, self.cells_x - 1)
        row = min(row, self.cells_z - 1)
        if col < 0 or row < 0:
            raise AreaFlagsError(f"point ({x!r}, {z!r}) is outside the area flags grid")
        return col, row

    def lookup(self, x: float, z: float) -> tuple[int | None, int]:
        """(usage mask, value mask) of the cell holding an inside point, by seek.

        The usage mask is None when the map has no usage grid.
        """
        col, row = self.cell_of(x, z)
        index = row * self.cells_x + col
        try:
            with self.path.open("rb") as handle:
                usage = None
                if self.usage_bits:
                    handle.seek(20 + 4 * index)
                    raw = handle.read(4)
                    if len(raw) != 4:
                        raise AreaFlagsError("areaflags.map truncated while reading a usage cell")
                    (usage,) = _CELL.unpack(raw)
                handle.seek(self._value_start + index * self.value_bits // 8)
                raw = handle.read(1)
                if len(raw) != 1:
                    raise AreaFlagsError("areaflags.map truncated while reading a value cell")
        except OSError as error:
            raise AreaFlagsError(f"cannot read areaflags.map {self.path}: {error}") from error
        value = raw[0]
        if self.value_bits == 4:
            value = value >> 4 if index & 1 else value & 0x0F
        return usage, value

    def _counts(self) -> tuple[Counter, Counter]:
        usage_counts: Counter = Counter()
        value_counts: Counter = Counter()
        count = self._count
        try:
            with self.path.open("rb") as handle:
                handle.seek(20)
                remaining = count if self.usage_bits else 0
                while remaining:
                    take = min(remaining, _CHUNK_CELLS)
                    raw = handle.read(take * 4)
                    if len(raw) != take * 4:
                        raise AreaFlagsError("areaflags.map truncated while reading usage cells")
                    block = array("I")
                    block.frombytes(raw)
                    if sys.byteorder != "little":
                        block.byteswap()
                    usage_counts.update(block)
                    remaining -= take
                handle.seek(self._value_start)
                remaining = count * self.value_bits // 8
                while remaining:
                    take = min(remaining, _CHUNK_CELLS)
                    raw = handle.read(take)
                    if len(raw) != take:
                        raise AreaFlagsError("areaflags.map truncated while reading value cells")
                    value_counts.update(raw)
                    remaining -= take
        except OSError as error:
            raise AreaFlagsError(f"cannot read areaflags.map {self.path}: {error}") from error
        if self.value_bits == 4:
            halves: Counter = Counter()
            for byte, seen in value_counts.items():
                halves[byte & 0x0F] += seen
                halves[byte >> 4] += seen
            value_counts = halves
        return usage_counts, value_counts

    def summary(self) -> dict:
        usage_counts, value_counts = self._counts()
        return {
            "world_size": self.world_size,
            "cells": [self.cells_x, self.cells_z],
            "cell_m": self.cell_m,
            "usages": _summary_counts(usage_counts, self.usage_names) if self.usage_bits else None,
            "tiers": _summary_counts(value_counts, self.value_names),
        }


def _summary_counts(counts: Counter, names: list[str | None]) -> dict[str, int]:
    """Cells per name: every declared name (also 0) plus any unnamed bits seen."""
    result: dict[str, int] = {}
    for name in names:
        if name and name not in result:
            result[name] = 0
    unnamed: dict[int, int] = {}
    for mask, count in counts.items():
        bit = 0
        value = mask
        while value:
            if value & 1:
                name = names[bit] if bit < len(names) else None
                if name:
                    result[name] = result.get(name, 0) + count
                else:
                    unnamed[bit] = unnamed.get(bit, 0) + count
            value >>= 1
            bit += 1
    for bit in sorted(unnamed):
        result[f"unnamed_bit_{bit}"] = unnamed[bit]
    return result
