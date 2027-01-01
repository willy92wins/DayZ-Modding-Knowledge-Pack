"""PAA (DXT5) parsing, block decoding and mask-to-slot tests."""

from __future__ import annotations

import struct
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


def test_solid_and_block_colours():
    colours = {
        (0, 0): (0, 0, 0, 255),
        (1, 0): (255, 0, 0, 255),
        (0, 1): (0, 255, 0, 255),
        (1, 1): (0, 0, 255, 255),
    }
    data = h.paa_dxt5(8, 8, lambda bx, by: colours[(bx, by)])
    paa = tl.parse_paa(data)
    assert (paa.width, paa.height) == (8, 8)
    for (bx, by), rgba in colours.items():
        for local_y in range(4):
            for local_x in range(4):
                assert paa.rgba_at(bx * 4 + local_x, by * 4 + local_y) == rgba


def test_one_block_of_a_large_mask():
    def colour(bx, by):
        return (255, 0, 0, 255) if (bx, by) == (9, 3) else (0, 0, 0, 255)

    paa = tl.parse_paa(h.paa_dxt5(64, 64, colour))
    assert paa.rgba_at(5, 6) == (0, 0, 0, 255)
    assert paa.rgba_at(9 * 4 + 2, 3 * 4 + 1) == (255, 0, 0, 255)
    assert paa.rgba_at(63, 63) == (0, 0, 0, 255)


def test_alpha_ramp_mask_is_not_mistaken_for_another_block_order():
    # Blocks of slots 4 and 5 only: on real masks like this a guessed block order read the wrong colour.
    def colour(bx, by):
        return (255, 0, 0, 128) if (bx + by) % 2 else (0, 0, 255, 0)

    paa = tl.parse_paa(h.paa_dxt5(64, 64, colour))
    assert paa.rgba_at(4, 0) == (255, 0, 0, 128)
    assert paa.rgba_at(0, 0) == (0, 0, 255, 0)
    assert paa.rgba_at(60, 56) == (255, 0, 0, 128)


def test_tags_palette_and_lzo_are_handled():
    colour = (0, 255, 0, 255)
    plain = h.paa_dxt5(4, 4, lambda bx, by: colour)
    decorated = h.paa_dxt5(
        4, 4, lambda bx, by: colour,
        tags=[(b"CGVA", b"\x01\x02\x03\x04"), (b"AVGC", b"")], palette=3,
    )
    compressed = h.paa_dxt5(4, 4, lambda bx, by: colour, compressed=True)
    for data in (plain, decorated, compressed):
        paa = tl.parse_paa(data)
        assert paa.rgba_at(0, 0) == colour
        assert paa.rgba_at(3, 3) == colour


def test_compressed_mipmap_flag_is_cleared():
    data = h.paa_dxt5(4, 4, lambda bx, by: (0, 0, 0, 255), compressed=True)
    # the mip width in the file has bit 15 set; the decoded width must not keep it
    assert struct.unpack_from("<H", data, 2 + 2)[0] == (4 | 0x8000)
    paa = tl.parse_paa(data)
    assert (paa.width, paa.height) == (4, 4)


def test_unsupported_format_and_truncation():
    good = h.paa_dxt5(4, 4, lambda bx, by: (0, 0, 0, 255))
    with pytest.raises(tl.PaaError):
        tl.parse_paa(h.paa_dxt5(4, 4, lambda bx, by: (0, 0, 0, 255), pixel_format=0x4444))
    for cut in range(len(good)):
        with pytest.raises((tl.PaaError, ValueError)):
            tl.parse_paa(good[:cut])
    # wrong uncompressed mipmap size (one byte short)
    with pytest.raises((tl.PaaError, ValueError)):
        tl.parse_paa(good[:-1])


def test_multi_colour_block_within_one_dxt5_block():
    # Two-colour block: c0 red, c1 blue, c0 > c1 -> 4-colour mode on every pixel row.
    def block(c0, c1, colour_indices, alpha0, alpha1, alpha_indices):
        cb = struct.pack("<HH", c0, c1)
        bits = 0
        for pixel, index in enumerate(colour_indices):
            bits |= index << (2 * pixel)
        abits = 0
        for pixel, index in enumerate(alpha_indices):
            abits |= index << (3 * pixel)
        ab = bytes([alpha0, alpha1]) + abits.to_bytes(6, "little")
        return ab + cb + bits.to_bytes(4, "little")

    red = 31 << 11
    blue = 31
    colour_indices = [0, 1, 2, 3] * 4
    alpha_indices = [0, 1, 2, 0, 3, 4, 5, 6, 7, 0, 1, 2, 0, 1, 2, 0]
    mip = block(red, blue, colour_indices, 255, 0, alpha_indices)
    data = struct.pack("<H", 0xFF05) + struct.pack("<H", 0) + struct.pack("<HH", 4, 4) + len(mip).to_bytes(3, "little") + mip
    paa = tl.parse_paa(data)
    assert paa.rgba_at(0, 0) == (255, 0, 0, 255)
    assert paa.rgba_at(1, 0) == (0, 0, 255, 0)
    assert paa.rgba_at(2, 0) == ((2 * 255) // 3, 0, 255 // 3, (6 * 255) // 7)
    assert paa.rgba_at(3, 0) == (255 // 3, 0, (2 * 255) // 3, 255)
    assert paa.rgba_at(0, 1) == (255, 0, 0, (5 * 255) // 7)
    # c0 <= c1 is the three-colour mode in DXT1 only: DXT5 keeps interpolating four colours.
    mip = block(blue, red, colour_indices, 255, 0, alpha_indices)
    paa = tl.parse_paa(data[:-16] + mip)
    assert paa.rgba_at(2, 0)[:3] == (255 // 3, 0, (2 * 255) // 3)
    assert paa.rgba_at(3, 0)[:3] == ((2 * 255) // 3, 0, 255 // 3)


def _slot(rgba):
    return tl.mask_to_slot(rgba)


def test_mask_to_slot_colours_and_alpha_buckets():
    assert _slot((0, 0, 0, 255)) == (0, True)
    assert _slot((255, 0, 0, 255)) == (1, True)
    assert _slot((0, 255, 0, 255)) == (2, True)
    assert _slot((0, 0, 255, 255)) == (3, True)
    # alpha 128 -> slot 4, whatever the colour
    assert _slot((10, 200, 30, 128)) == (4, True)
    assert _slot((255, 255, 255, 128)) == (4, True)
    # alpha 0 -> slot 5, whatever the colour
    assert _slot((10, 200, 30, 0)) == (5, True)
    assert _slot((255, 0, 0, 0)) == (5, True)


def test_mask_to_slot_alpha_quantisation_edges():
    assert _slot((0, 0, 0, 192))[0] == 0
    assert _slot((0, 0, 0, 191))[0] == 4
    assert _slot((0, 0, 0, 64))[0] == 4
    assert _slot((0, 0, 0, 63))[0] == 5
    assert _slot((0, 0, 0, 200)) == (0, False)  # |200-255| = 55 > 16
    assert _slot((0, 0, 0, 192)) == (0, False)  # 192 -> 255, |192-255| = 63 -> impure
    assert _slot((0, 0, 0, 191))[1] is False  # 191 -> 128, far from 128
    assert _slot((0, 0, 0, 144)) == (4, True)
    assert _slot((0, 0, 0, 16)) == (5, True)


def test_mask_to_slot_nearest_colour_and_purity():
    assert _slot((206, 8, 8, 250)) == (1, False)  # reddish, alpha 250: pure alpha, impure channels
    assert _slot((250, 0, 0, 255)) == (1, True)
    assert _slot((250, 10, 0, 255)) == (1, True)  # within 16 of red on every channel
    assert _slot((0, 0, 255, 200)) == (3, False)  # alpha 200 quantises to 255 but is 55 away
    assert _slot((10, 245, 12, 255)) == (2, True)
    assert _slot((255, 255, 0, 255)) == (1, False)  # tie red/green: first ideal wins, impure
    assert _slot((255, 255, 255, 255)) == (1, False)  # nearest ideal is a tie among r/g/b
