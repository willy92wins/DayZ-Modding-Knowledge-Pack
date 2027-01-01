"""Terrain layer grid tests: tile choice, slots, variants, lazy reading."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_TOOL = _TESTS.parent
for _p in (str(_TOOL), str(_TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import terrain_layers as tl  # noqa: E402
import test_helpers as h  # noqa: E402


BLACK = (0, 0, 0, 255)


def _terrain(tmp_path, entries, name="worlds_test_data.pbo") -> tl.Terrain:
    path = tmp_path / name
    path.write_bytes(h.make_pbo(entries))
    return tl.Terrain(path)


def _mask(colours, width=64, height=64, **kwargs):
    return h.paa_dxt5(width, height, lambda bx, by: colours.get((bx, by), BLACK), **kwargs)


def _four_tiles(mask00=None, **tile_kwargs):
    entries = []
    for col, row in ((0, 0), (1, 0), (0, 1), (1, 1)):
        mask = mask00 if (col, row) == (0, 0) and mask00 is not None else h.solid_paa(64, 64, BLACK)
        kwargs = tile_kwargs.get((col, row), {})
        entries += h.tile_entries(col, row, mask=mask, **kwargs)
    return entries


def test_pbo_changed_after_opening_is_an_error(tmp_path):
    terrain = _terrain(tmp_path, _four_tiles())
    with terrain.path.open("ab") as handle:
        handle.write(b"x")
    with pytest.raises(tl.TerrainError, match="changed while reading"):
        terrain.surface(464.5, 15120.0)


def test_tile_chosen_in_the_overlap(tmp_path):
    terrain = _terrain(tmp_path, _four_tiles())
    cases = [
        ((464.5, 15120.0), [0, 0]),  # x overlap of 000 and 001, nearer the 000 centre
        ((495.5, 15120.0), [1, 0]),  # same overlap, nearer the 001 centre
        ((495.5, 14870.0), [1, 1]),  # overlap of four tiles, nearest centre is 001-001
        ((235.0, 14870.0), [0, 1]),  # z overlap of row 0 and row 1, nearer the row 1 centre
        ((235.0, 14890.0), [0, 0]),  # same z overlap, nearer the row 0 centre
    ]
    for (x, z), expected_tile in cases:
        surface = terrain.surface(x, z)
        assert surface is not None
        assert surface["tile"] == expected_tile, (x, z)


def test_pixel_and_pure_colour_on_the_000_tile(tmp_path):
    terrain = _terrain(tmp_path, _four_tiles())
    x, z = 464.5, 15120.0
    surface = terrain.surface(x, z)
    u = h.GEOM_ASIDE[0] * x + h.GEOM_DIR[0] * z + h.GEOM_POS00[0]
    v = h.GEOM_ASIDE[1] * x + h.GEOM_DIR[1] * z + h.GEOM_POS00[1]
    assert surface["pixel"] == [int(u * 64), int(v * 64)]
    assert surface["pixel"] == [60, 32]
    assert surface["mask_rgba"] == [0, 0, 0, 255]
    assert surface["slot"] == 0
    assert surface["pure"] is True
    assert surface["layer"] == "L00"
    assert surface["texture"] == "dz\\surfaces\\layer0"
    assert surface["reason"] is None


def test_point_outside_the_tile_grid_has_no_surface(tmp_path):
    terrain = _terrain(tmp_path, _four_tiles())
    assert terrain.surface(5.0, 5.0) is None  # v = 30.02..., no row covers z = 5
    assert terrain.surface(5000.0, 15120.0) is None  # no column 10 tile exists
    assert terrain.surface(-100.0, 15120.0) is None


SLOT_BLOCKS = {
    (1, 1): (0, 0, 0, 255),      # black, alpha 255 -> slot 0
    (3, 1): (255, 0, 0, 255),    # red   -> slot 1
    (5, 1): (0, 255, 0, 255),    # green -> slot 2
    (7, 1): (0, 0, 255, 255),    # blue  -> slot 3
    (9, 1): (0, 0, 0, 128),      # alpha 128 -> slot 4
    (11, 1): (0, 0, 0, 0),       # alpha 0   -> slot 5
}


def test_each_of_the_six_slots(tmp_path):
    mask = _mask(SLOT_BLOCKS)
    terrain = _terrain(tmp_path, _four_tiles(mask00=mask))
    for (bx, by), (slot, pure, rgba) in {
        (1, 1): (0, True, [0, 0, 0, 255]),
        (3, 1): (1, True, [255, 0, 0, 255]),
        (5, 1): (2, True, [0, 255, 0, 255]),
        (7, 1): (3, True, [0, 0, 255, 255]),
        (9, 1): (4, True, [0, 0, 0, 128]),
        (11, 1): (5, True, [0, 0, 0, 0]),
    }.items():
        px, py = bx * 4 + 1, by * 4 + 2
        x, z = h.pixel_to_world(px, py, 64, 64, 0, 0)
        surface = terrain.surface(x, z)
        assert surface["tile"] == [0, 0]
        assert surface["pixel"] == [px, py]
        assert surface["mask_rgba"] == rgba
        assert surface["slot"] == slot
        assert surface["pure"] is pure
        assert surface["layer"] == f"L0{slot}"
        assert surface["texture"] == f"dz\\surfaces\\layer{slot}"
        assert surface["reason"] is None


def test_impure_pixel_keeps_its_slot(tmp_path):
    colours = {(1, 3): (206, 8, 8, 250)}
    terrain = _terrain(tmp_path, _four_tiles(mask00=_mask(colours)))
    x, z = h.pixel_to_world(5, 14, 64, 64, 0, 0)
    surface = terrain.surface(x, z)
    assert surface["mask_rgba"] == [206, 8, 8, 250]
    assert surface["slot"] == 1
    assert surface["pure"] is False
    assert surface["layer"] == "L01"
    assert surface["reason"] is None


def test_slot_unused_in_this_tile(tmp_path):
    slots = ["L00", "N", "L02", "N", "N", "L05"]
    entries = _four_tiles(mask00=_mask(SLOT_BLOCKS))
    entries = [e for e in entries if not (e[0].startswith("layers\\P_000-000_") or e[0].startswith("layers\\M_000_000_"))]
    entries += h.tile_entries(0, 0, slots=slots, mask=_mask(SLOT_BLOCKS))
    terrain = _terrain(tmp_path, entries)

    # slot 1 (red) is N in this tile
    x, z = h.pixel_to_world(3 * 4 + 1, 1 * 4 + 2, 64, 64, 0, 0)
    surface = terrain.surface(x, z)
    assert surface["slot"] == 1
    assert surface["layer"] is None
    assert surface["texture"] is None
    assert surface["reason"] == "slot not used in this tile"
    # slot 4 (alpha 128) is N as well
    x, z = h.pixel_to_world(9 * 4 + 1, 1 * 4 + 2, 64, 64, 0, 0)
    surface = terrain.surface(x, z)
    assert surface["slot"] == 4
    assert surface["layer"] is None
    assert surface["texture"] is None
    assert surface["reason"] == "slot not used in this tile"
    # slot 2 is used
    x, z = h.pixel_to_world(5 * 4 + 1, 1 * 4 + 2, 64, 64, 0, 0)
    surface = terrain.surface(x, z)
    assert surface["slot"] == 2
    assert surface["layer"] == "L02"
    assert surface["texture"] == "dz\\surfaces\\layer2"
    assert surface["reason"] is None


def test_variants_of_a_tile_are_united(tmp_path):
    variants = [
        {"slots": ["L00", "N", "L02"], "textures": {0: "dz\\t0", 2: "dz\\t2"}},
        {"slots": ["N", "L01", "L02"], "textures": {1: "dz\\t1", 2: "dz\\t2"}},
    ]
    entries = []
    for col, row in ((1, 0), (0, 1), (1, 1)):
        entries += h.tile_entries(col, row, mask=h.solid_paa(64, 64, BLACK))
    entries += h.tile_entries(0, 0, variants=variants, mask=_mask(SLOT_BLOCKS))
    terrain = _terrain(tmp_path, entries)

    expected = {
        0: ("L00", "dz\\t0"),
        1: ("L01", "dz\\t1"),
        2: ("L02", "dz\\t2"),
    }
    for slot, colour in expected.items():
        bx = (1, 3, 5)[slot]
        x, z = h.pixel_to_world(bx * 4 + 1, 1 * 4 + 2, 64, 64, 0, 0)
        surface = terrain.surface(x, z)
        assert surface["slot"] == slot
        assert (surface["layer"], surface["texture"]) == colour
        assert surface["reason"] is None


def test_variants_disagreeing_on_a_slot_are_an_error(tmp_path):
    variants = [
        {"slots": ["L00", "L01"], "textures": {0: "dz\\a", 1: "dz\\b"}},
        {"slots": ["L00", "N"], "textures": {0: "dz\\OTHER"}},
    ]
    entries = []
    for col, row in ((1, 0), (0, 1)):
        entries += h.tile_entries(col, row, mask=h.solid_paa(64, 64, BLACK))
    entries += h.tile_entries(0, 0, variants=variants, mask=_mask(SLOT_BLOCKS))
    terrain = _terrain(tmp_path, entries)
    x, z = h.pixel_to_world(5, 6, 64, 64, 0, 0)
    with pytest.raises(tl.TerrainError, match="disagree on slot 0"):
        terrain.surface(x, z)


def test_variants_disagreeing_on_the_layer_are_an_error(tmp_path):
    variants = [
        {"slots": ["L00"], "textures": {0: "dz\\x"}},
        {"slots": ["L01"], "textures": {0: "dz\\x"}},
    ]
    entries = []
    for col, row in ((1, 0), (0, 1)):
        entries += h.tile_entries(col, row, mask=h.solid_paa(64, 64, BLACK))
    entries += h.tile_entries(0, 0, variants=variants, mask=_mask(SLOT_BLOCKS))
    terrain = _terrain(tmp_path, entries)
    x, z = h.pixel_to_world(5, 6, 64, 64, 0, 0)
    with pytest.raises(tl.TerrainError, match="disagree on slot 0"):
        terrain.surface(x, z)


def test_missing_mask_entry_is_an_error(tmp_path):
    entries = []
    for col, row in ((0, 0), (1, 0), (0, 1)):
        entries += h.tile_entries(col, row, mask=None if (col, row) == (0, 0) else h.solid_paa(64, 64, BLACK))
    terrain = _terrain(tmp_path, entries)
    with pytest.raises(tl.TerrainError, match="missing mask entry"):
        terrain.surface(464.5, 15120.0)


def test_only_the_tiles_a_query_needs_are_read(tmp_path):
    # Tiles beyond the calibration three are never touched unless they contain the point:
    # give them garbage payloads, which would fail to parse if they were read.
    entries = _four_tiles()
    entries.append(("layers\\P_002-000_L00_L01_L02_L03_L04_L05.rvmat", b"not a raP file"))
    entries.append(("layers\\P_000-002_L00_L01_L02_L03_L04_L05.rvmat", b"not a raP file"))
    entries.append(("layers\\P_002-002_L00_L01_L02_L03_L04_L05.rvmat", b"not a raP file"))
    terrain = _terrain(tmp_path, entries)
    surface = terrain.surface(464.5, 15120.0)
    assert surface["tile"] == [0, 0]
    surface = terrain.surface(495.5, 14870.0)  # tile 001-001 inside the four-tile overlap
    assert surface["tile"] == [1, 1]


def test_malformed_rvmat_in_a_needed_tile_is_an_error(tmp_path):
    entries = _four_tiles()
    entries = [e for e in entries if not e[0].startswith("layers\\P_000-000_")]
    entries.append(("layers\\P_000-000_L00_L01_L02_L03_L04_L05.rvmat", b"\x00raP\x00\x00\x00\x00\x00\x00\x00\x08\x00\x00\x00\x14trunc"))
    terrain = _terrain(tmp_path, entries)
    with pytest.raises(tl.TerrainError):
        terrain.surface(464.5, 15120.0)


def test_tile_grid_needs_calibration_tiles_or_falls_back(tmp_path):
    # Without tiles 001-000 and 000-001 the grid falls back to the explicit transforms.
    entries = h.tile_entries(0, 0, mask=h.solid_paa(64, 64, BLACK))
    terrain = _terrain(tmp_path, entries)
    surface = terrain.surface(27.984375, 15324.0)
    assert surface is not None
    assert surface["tile"] == [0, 0]
    assert terrain.surface(5000.0, 15120.0) is None
