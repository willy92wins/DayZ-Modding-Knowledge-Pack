"""areaflags.map / cfglimitsdefinition.xml tests."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_TOOL = _TESTS.parent
for _p in (str(_TOOL), str(_TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import areaflags  # noqa: E402
import test_helpers as h  # noqa: E402


def _flags(tmp_path, **kwargs):
    directory = h.write_mission(tmp_path / "m", **kwargs)
    usage, values = areaflags.read_flag_names(directory / "cfglimitsdefinition.xml")
    return areaflags.AreaFlags(directory / "areaflags.map", usage, values)


def test_cells_corners_and_row_zero_is_south(tmp_path):
    # 4 columns x 3 rows, 400 x 300 m -> 100 m cells
    usage = list(range(12))
    values = bytes(range(12))
    flags = _flags(tmp_path, cells_x=4, cells_z=3, world_x=400, world_z=300, usage=usage, values=values)

    assert flags.world_size == [400, 300]
    assert flags.cell_m == [100.0, 100.0]

    # south-west corner: row 0 is z = 0
    assert flags.cell_of(0.0, 0.0) == (0, 0)
    assert flags.cell_of(99.999, 99.999) == (0, 0)
    assert flags.cell_of(100.0, 0.0) == (1, 0)
    assert flags.cell_of(0.0, 100.0) == (0, 1)
    # north-east corner
    assert flags.cell_of(399.999, 299.999) == (3, 2)
    assert flags.cell_of(399.999, 0.0) == (3, 0)
    assert flags.cell_of(0.0, 299.999) == (0, 2)
    # index = row*cells_x + col: row 0 (south) holds the first cells
    assert flags.lookup(0.0, 0.0) == (0, 0)
    assert flags.lookup(399.999, 299.999) == (11, 11)  # index 2*4+3
    assert flags.lookup(350.0, 250.0) == (11, 11)
    assert flags.lookup(150.0, 50.0) == (1, 1)  # col 1, row 0 -> index 1


def test_inside_bounds(tmp_path):
    flags = _flags(tmp_path, cells_x=4, cells_z=3, world_x=400, world_z=300, usage=[0] * 12, values=bytes(12))
    assert flags.inside(0.0, 0.0)
    assert flags.inside(399.9999, 299.9999)
    assert not flags.inside(400.0, 0.0)
    assert not flags.inside(0.0, 300.0)
    assert not flags.inside(-0.001, 10.0)
    assert not flags.inside(10.0, -0.001)
    assert not flags.inside(400.0, 300.0)


def test_bit_order_follows_xml_document_order(tmp_path):
    usage = [0b1, 0b10, 0b11, 0b1000] + [0] * 8
    values = bytes([1, 2, 3, 0] + [0] * 8)
    plain = _flags(
        tmp_path / "a", cells_x=4, cells_z=3, world_x=400, world_z=300,
        usage=usage, values=values, usage_names=("Military", "Coast", "Village"),
        value_names=("Tier1", "Tier2"),
    )
    assert areaflags.mask_names(plain.lookup(0.5, 0.5)[0], plain.usage_names) == ["Military"]
    assert areaflags.mask_names(plain.lookup(150.5, 0.5)[0], plain.usage_names) == ["Coast"]
    assert areaflags.mask_names(plain.lookup(250.5, 0.5)[0], plain.usage_names) == ["Military", "Coast"]
    assert areaflags.mask_names(plain.lookup(350.5, 0.5)[0], plain.usage_names) == ["unnamed_bit_3"]
    assert areaflags.mask_names(plain.lookup(0.5, 0.5)[1], plain.value_names) == ["Tier1"]
    assert areaflags.mask_names(plain.lookup(150.5, 0.5)[1], plain.value_names) == ["Tier2"]
    assert areaflags.mask_names(plain.lookup(250.5, 0.5)[1], plain.value_names) == ["Tier1", "Tier2"]

    # Swap the first two <usageflags> children: bit 0 is now Coast, bit 1 is Military.
    reordered_xml = h.limits_xml(("Coast", "Military", "Village"), ("Tier1", "Tier2"))
    swapped = _flags(
        tmp_path / "b", cells_x=4, cells_z=3, world_x=400, world_z=300,
        usage=usage, values=values, xml=reordered_xml,
    )
    assert areaflags.mask_names(swapped.lookup(0.5, 0.5)[0], swapped.usage_names) == ["Coast"]
    assert areaflags.mask_names(swapped.lookup(150.5, 0.5)[0], swapped.usage_names) == ["Military"]
    # swapping <valueflags> changes tiers the same way
    swapped_values = _flags(
        tmp_path / "c", cells_x=4, cells_z=3, world_x=400, world_z=300,
        usage=usage, values=values, xml=h.limits_xml(("Military", "Coast", "Village"), ("Tier2", "Tier1")),
    )
    assert areaflags.mask_names(swapped_values.lookup(0.0, 0.0)[1], swapped_values.value_names) == ["Tier2"]


def test_unnamed_bits(tmp_path):
    usage = [0b111, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0, 0]
    values = bytes([0b1000] + [0] * 11)
    flags = _flags(
        tmp_path, cells_x=4, cells_z=3, world_x=400, world_z=300, usage=usage, values=values,
        xml=h.limits_xml(("Military", None, "Village"), ("Tier1",)),
    )
    mask, value = flags.lookup(0.0, 0.0)
    assert areaflags.mask_names(mask, flags.usage_names) == ["Military", "unnamed_bit_1", "Village"]
    assert areaflags.mask_names(value, flags.value_names) == ["unnamed_bit_3"]
    # a bit beyond the declared children is unnamed too
    assert areaflags.mask_names(1 << 5, flags.usage_names) == ["unnamed_bit_5"]


def test_summary_counts_names_zeros_and_unnamed(tmp_path):
    # 4x3 = 12 cells: row 0 = indices 0..3 (south)
    usage = [1, 1, 5, 0, 8, 2, 0, 0, 0, 0, 0, 3]
    values = bytes([1, 1, 2, 0, 0, 4, 0, 0, 0, 0, 0, 1])
    flags = _flags(
        tmp_path, cells_x=4, cells_z=3, world_x=400, world_z=300, usage=usage, values=values,
        usage_names=("Military", "Coast", "Village"), value_names=("Tier1", "Tier2"),
    )
    summary = flags.summary()
    assert summary["world_size"] == [400, 300]
    assert summary["cells"] == [4, 3]
    assert summary["cell_m"] == [100.0, 100.0]
    assert summary["usages"] == {
        "Military": 4,  # cells 0, 1, 2 (mask 5) and 11 (mask 3)
        "Coast": 2,  # cells 5 (mask 2) and 11 (mask 3)
        "Village": 1,  # cell 2 (mask 5)
        "unnamed_bit_3": 1,  # cell 4 (mask 8)
    }
    assert list(summary["usages"]) == ["Military", "Coast", "Village", "unnamed_bit_3"]
    assert summary["tiers"] == {
        "Tier1": 3,  # cell 0, 1, 11
        "Tier2": 1,  # cell 2
        "unnamed_bit_2": 1,  # cell 5
    }
    assert list(summary["tiers"]) == ["Tier1", "Tier2", "unnamed_bit_2"]


def test_summary_zero_counts_for_declared_names(tmp_path):
    flags = _flags(
        tmp_path, cells_x=2, cells_z=2, world_x=20, world_z=20, usage=[0, 0, 0, 0], values=bytes(4),
        usage_names=("Military", "Coast"), value_names=("Tier1", "Tier2"),
    )
    summary = flags.summary()
    assert summary["usages"] == {"Military": 0, "Coast": 0}
    assert summary["tiers"] == {"Tier1": 0, "Tier2": 0}


def _flags_from_raw(tmp_path, name, raw_map, **kwargs):
    directory = h.write_mission(tmp_path / name, raw_map=raw_map, **kwargs)
    usage, values = areaflags.read_flag_names(directory / "cfglimitsdefinition.xml")
    return areaflags.AreaFlags(directory / "areaflags.map", usage, values)


def test_size_mismatch_is_an_error(tmp_path):
    good = h.areaflags_bytes(4, 3, 400, 300, [0] * 12, bytes(12))
    assert len(good) == 24 + 5 * 12
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "a", good + b"\x00")
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "b", good[:-1])


def test_four_bit_values_put_the_first_cell_in_the_low_half(tmp_path):
    # Livonia: 32 usage bits and 4 value bits
    values = [1, 2, 4, 8, 3, 0, 0, 0, 0, 0, 0, 5]
    raw = h.areaflags_bytes(4, 3, 400, 300, [7] + [0] * 11, values, value_bits=4)
    assert len(raw) == 24 + 4 * 12 + 6
    assert raw[24 + 4 * 12] == 0x21
    flags = _flags_from_raw(tmp_path, "a", raw, value_names=("Tier1", "Tier2", "Tier3", "Unique"))
    got = [flags.lookup(50.0 + 100 * col, 50.0 + 100 * row)[1] for row in range(3) for col in range(4)]
    assert got == values
    assert flags.lookup(50.0, 50.0) == (7, 1)
    assert flags.summary()["tiers"] == {"Tier1": 3, "Tier2": 2, "Tier3": 2, "Unique": 1}
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "b", raw + b"\x00")
    with pytest.raises(areaflags.AreaFlagsError):  # 9 cells do not fill whole bytes
        _flags_from_raw(tmp_path, "c", h.areaflags_bytes(3, 3, 300, 300, [0] * 9, [0] * 9, value_bits=4) + b"\x00")


def test_map_without_a_usage_grid(tmp_path):
    raw = h.areaflags_bytes(4, 3, 400, 300, [], [1, 2] + [0] * 10, usage_bits=0, value_bits=4)
    flags = _flags_from_raw(tmp_path, "a", raw)
    assert flags.lookup(50.0, 50.0) == (None, 1)
    assert flags.lookup(150.0, 50.0) == (None, 2)
    summary = flags.summary()
    assert summary["usages"] is None
    assert summary["tiers"] == {"Tier1": 1, "Tier2": 1}


def test_bad_bit_counts_and_zero_sizes(tmp_path):
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "a", h.areaflags_bytes(4, 3, 400, 300, [0] * 12, bytes(12), usage_bits=16))
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "b", h.areaflags_bytes(4, 3, 400, 300, [0] * 12, bytes(12), value_bits=16))
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "c", h.areaflags_bytes(0, 3, 400, 300, [], bytes(0)))
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "d", h.areaflags_bytes(4, 3, 0, 300, [0] * 12, bytes(12)))
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "e", h.areaflags_bytes(4, 3, 400, 300, [0] * 11, bytes(12)))
    with pytest.raises(areaflags.AreaFlagsError):
        _flags_from_raw(tmp_path, "f", b"\x00" * 10)


def test_too_many_flags_is_an_error(tmp_path):
    with pytest.raises(areaflags.AreaFlagsError):
        areaflags.read_flag_names(_write_xml(tmp_path / "u.xml", [f"U{i}" for i in range(33)], ["Tier1"]))
    areaflags.read_flag_names(_write_xml(tmp_path / "ok.xml", [f"U{i}" for i in range(32)], [f"T{i}" for i in range(8)]))
    with pytest.raises(areaflags.AreaFlagsError):
        areaflags.read_flag_names(_write_xml(tmp_path / "v.xml", ["Military"], [f"T{i}" for i in range(9)]))


def _write_xml(path: Path, usage_names, value_names) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(h.limits_xml(usage_names, value_names), encoding="utf-8")
    return path


def test_missing_or_malformed_xml(tmp_path):
    with pytest.raises(areaflags.AreaFlagsError):
        areaflags.read_flag_names(tmp_path / "nope.xml")
    bad = tmp_path / "bad.xml"
    bad.write_text("<cfglimitsdefinition><usageflags>", encoding="utf-8")
    with pytest.raises(areaflags.AreaFlagsError):
        areaflags.read_flag_names(bad)
    # elements are matched by local name, whatever their tag
    other = tmp_path / "other.xml"
    other.write_text(
        '<cfglimitsdefinition><usageflags><usage name="A"/><usage name="B"/></usageflags>'
        '<valueflags><value name="T"/></valueflags></cfglimitsdefinition>',
        encoding="utf-8",
    )
    assert areaflags.read_flag_names(other) == (["A", "B"], ["T"])
