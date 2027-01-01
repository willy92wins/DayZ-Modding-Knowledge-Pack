"""Terrain surface under a map point, from the world data PBO.

The world data PBO (worlds_X_data.pbo) holds, under layers\\:

    P_<ccc>-<rrr>_<slots>.rvmat   binary raP material, one per tile variant
    M_<ccc>_<rrr>_lca.paa         DXT5 PAA mask of the tile

<slots> is a "_"-separated list of L<nn> (layer used by that surface slot) or
N (slot unused in this variant); position i is slot i (0..5).  A tile has
several variants; slot i means the same surface in all of them, and two
variants that disagree on a slot are an error.

Surface slot textures come from Stage4+2i.texture of the rvmat; the uv transform
comes from Stage1.texGen -> TexGen<n>.uvTransform (aside, dir, pos):

    u = aside[0]*x + dir[0]*z + pos[0]
    v = aside[1]*x + dir[1]*z + pos[1]

u = 0..1 spans the tile along x, v = 0..1 spans it from the highest z (row 0)
downwards.  Tiles overlap; the tile whose centre is nearest
(min max(|u-0.5|, |v-0.5|)) wins.  Tile positions are linear in the tile
indices, with the step and overlap taken from tiles 000-000, 001-000 and
000-001, so only the rvmats a query needs are read.

The mask pixel gives the slot: black/red/green/blue at alpha 255 are slots
0..3, alpha 128 is slot 4 and alpha 0 is slot 5, whatever the colour.
"""

from __future__ import annotations

import math
import os
import re
import struct
import sys
from dataclasses import dataclass
from pathlib import Path

_READER_ROOT = Path(__file__).resolve().parent.parent / "dayz-vehicle-proxy-contract" / "scripts"
if str(_READER_ROOT) not in sys.path:
    sys.path.insert(0, str(_READER_ROOT))

from vehicle_proxy.pbo import PboEntry, PboFormatError, parse_pbo  # noqa: E402

import lzo1x  # noqa: E402
import rap  # noqa: E402


class TerrainError(ValueError):
    """The world data PBO does not describe a usable terrain layer grid."""


class PaaError(ValueError):
    """The PAA image is malformed or uses an unsupported pixel format."""


_RVMAT_NAME = re.compile(r"^layers\\p_(\d+)-(\d+)_(.+)\.rvmat$", re.IGNORECASE)
_MASK_NAME = re.compile(r"^layers\\m_(\d+)_(\d+)_lca\.paa$", re.IGNORECASE)
_SLOT_TOKEN = re.compile(r"^l(\d+)$", re.IGNORECASE)

_DXT5 = 0xFF05
_TAG_MAGIC = b"GGAT"

# ---------------------------------------------------------------------------
# PAA (DXT5 only)
# ---------------------------------------------------------------------------


def _rgb565(value: int) -> tuple[int, int, int]:
    r = (value >> 11) & 0x1F
    g = (value >> 5) & 0x3F
    b = value & 0x1F
    return ((r << 3) | (r >> 2), (g << 2) | (g >> 4), (b << 3) | (b >> 2))


def _decode_block(mip: bytes, index: int) -> list[tuple[int, int, int, int]]:
    """Decode the 16 pixels (row major) of one 4x4 DXT5 block: 8 alpha bytes, then 8 colour bytes."""
    alpha_bytes = mip[index * 16:index * 16 + 8]
    colour_bytes = mip[index * 16 + 8:index * 16 + 16]
    if len(alpha_bytes) != 8 or len(colour_bytes) != 8:
        raise PaaError("PAA DXT5 block data is truncated")

    a0, a1 = alpha_bytes[0], alpha_bytes[1]
    if a0 > a1:
        alphas = [a0, a1] + [((7 - i) * a0 + i * a1) // 7 for i in range(1, 7)]
    else:
        alphas = [a0, a1] + [((5 - i) * a0 + i * a1) // 5 for i in range(1, 5)] + [0, 255]

    c0, c1 = struct.unpack_from("<HH", colour_bytes, 0)
    r0, g0, b0 = _rgb565(c0)
    r1, g1, b1 = _rgb565(c1)
    # DXT5 always interpolates four colours; the three-colour mode of DXT1 (c0 <= c1) does not apply.
    colours = [
        (r0, g0, b0),
        (r1, g1, b1),
        ((2 * r0 + r1) // 3, (2 * g0 + g1) // 3, (2 * b0 + b1) // 3),
        ((r0 + 2 * r1) // 3, (g0 + 2 * g1) // 3, (b0 + 2 * b1) // 3),
    ]
    colour_bits = int.from_bytes(colour_bytes[4:8], "little")
    alpha_bits = int.from_bytes(alpha_bytes[2:8], "little")
    pixels = []
    for pixel in range(16):
        colour = colours[(colour_bits >> (2 * pixel)) & 3]
        alpha = alphas[(alpha_bits >> (3 * pixel)) & 7]
        pixels.append((colour[0], colour[1], colour[2], alpha))
    return pixels


def _quantized_alpha(alpha: int) -> int:
    if alpha >= 192:
        return 255
    if alpha >= 64:
        return 128
    return 0


_COLOUR_IDEALS = ((0, 0, 0), (255, 0, 0), (0, 255, 0), (0, 0, 255))


class Paa:
    """First mipmap of a DXT5 PAA, decoded one 4x4 block at a time."""

    def __init__(self, width: int, height: int, mip: bytes):
        self.width = width
        self.height = height
        self.mip = mip
        self.blocks_x = max(1, width // 4)
        self._cached_index = -1
        self._cached_pixels: list[tuple[int, int, int, int]] = []

    def rgba_at(self, px: int, py: int) -> tuple[int, int, int, int]:
        if not (0 <= px < self.width and 0 <= py < self.height):
            raise PaaError(f"pixel ({px}, {py}) is outside the {self.width}x{self.height} PAA")
        bx, by = px // 4, py // 4
        index = by * self.blocks_x + bx
        if index != self._cached_index:
            self._cached_pixels = _decode_block(self.mip, index)
            self._cached_index = index
        return self._cached_pixels[(py % 4) * 4 + (px % 4)]


def parse_paa(data: bytes) -> Paa:
    """Parse the header and the first mipmap of a DXT5 PAA."""
    pos = 0
    size = len(data)
    if size < 2:
        raise PaaError("PAA truncated: no pixel format")
    (pixel_format,) = struct.unpack_from("<H", data, 0)
    pos = 2
    if pixel_format != _DXT5:
        raise PaaError(f"unsupported PAA pixel format 0x{pixel_format:04X} (only 0xFF05 DXT5 is read)")
    while data[pos:pos + 4] == _TAG_MAGIC:
        if pos + 12 > size:
            raise PaaError("PAA truncated inside a tag header")
        (tag_length,) = struct.unpack_from("<I", data, pos + 8)
        pos += 12 + tag_length
        if pos > size:
            raise PaaError("PAA tag data runs past the end of the file")
    if pos + 2 > size:
        raise PaaError("PAA truncated before the palette count")
    (palette_colours,) = struct.unpack_from("<H", data, pos)
    pos += 2 + 3 * palette_colours
    if pos > size:
        raise PaaError("PAA palette runs past the end of the file")
    if pos + 7 > size:
        raise PaaError("PAA truncated before the first mipmap header")
    width_raw, height = struct.unpack_from("<HH", data, pos)
    mip_size = data[pos + 4] | (data[pos + 5] << 8) | (data[pos + 6] << 16)
    pos += 7
    compressed = bool(width_raw & 0x8000)
    width = width_raw & 0x7FFF
    if width == 0 or height == 0:
        raise PaaError(f"PAA first mipmap has a zero size: {width}x{height}")
    if pos + mip_size > size:
        raise PaaError("PAA first mipmap data runs past the end of the file")
    mip = data[pos:pos + mip_size]
    blocks = max(1, width // 4) * max(1, height // 4)
    expected = blocks * 16
    if compressed:
        mip = lzo1x.decompress(mip, expected)
    elif len(mip) != expected:
        raise PaaError(f"PAA DXT5 first mipmap is {len(mip)} byte(s), expected {expected} for {width}x{height}")
    return Paa(width, height, mip)


# ---------------------------------------------------------------------------
# Mask pixel -> surface slot
# ---------------------------------------------------------------------------

MASK_IDEALS: dict[int, tuple[int, int, int, int]] = {
    0: (0, 0, 0, 255),
    1: (255, 0, 0, 255),
    2: (0, 255, 0, 255),
    3: (0, 0, 255, 255),
    4: (0, 0, 0, 128),
    5: (0, 0, 0, 0),
}


def mask_to_slot(rgba: tuple[int, int, int, int]) -> tuple[int, bool]:
    """(slot, pure) of a decoded mask pixel."""
    r, g, b, a = rgba
    qa = _quantized_alpha(a)
    if qa == 128:
        slot = 4
    elif qa == 0:
        slot = 5
    else:
        best_distance = None
        slot = 0
        for candidate, (ir, ig, ib) in enumerate(_COLOUR_IDEALS):
            distance = (r - ir) ** 2 + (g - ig) ** 2 + (b - ib) ** 2
            if best_distance is None or distance < best_distance:
                best_distance = distance
                slot = candidate
    ideal = MASK_IDEALS[slot]
    pure = abs(a - ideal[3]) <= 16
    if slot < 4:
        pure = pure and all(abs(channel - wanted) <= 16 for channel, wanted in zip((r, g, b), ideal[:3]))
    return slot, pure


# ---------------------------------------------------------------------------
# Terrain index
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Tile:
    col: int
    row: int
    # slot -> (layer token such as "L10", Stage4+2*slot texture)
    slots: dict[int, tuple[str, str]]
    # (aside, dir, pos), each a 3-tuple of floats
    transform: tuple[
        tuple[float, float, float], tuple[float, float, float], tuple[float, float, float]
    ]


def _parse_slots(text: str, entry_name: str) -> list[str | None]:
    tokens = text.split("_")
    if len(tokens) > 6:
        raise TerrainError(f"rvmat entry {entry_name!r} lists {len(tokens)} surface slots (at most 6)")
    out: list[str | None] = []
    for token in tokens:
        if token.upper() == "N":
            out.append(None)
        elif _SLOT_TOKEN.match(token):
            out.append(token.upper())
        else:
            raise TerrainError(f"rvmat entry {entry_name!r} has an unknown slot token {token!r}")
    return out


def _triples_close(a, b, tolerance: float) -> bool:
    return all(abs(x - y) <= tolerance for x, y in zip(a, b))


def _transforms_close(first, second, tolerance: float = 1e-6) -> bool:
    return all(_triples_close(x, y, tolerance) for x, y in zip(first, second))


class Terrain:
    """Tiles of a world data PBO; reads rvmats and masks lazily."""

    def __init__(self, pbo_path: Path):
        self.path = Path(pbo_path)
        self._stamp = self._file_stamp(os.stat(self.path))
        self.entries = parse_pbo(self.path)
        self._variants: dict[tuple[int, int], list[tuple[list[str | None], PboEntry]]] = {}
        self._masks: dict[tuple[int, int], PboEntry] = {}
        for entry in self.entries:
            name = entry.name.replace("/", "\\")
            match = _RVMAT_NAME.match(name)
            if match:
                key = (int(match.group(1)), int(match.group(2)))
                self._variants.setdefault(key, []).append((_parse_slots(match.group(3), name), entry))
                continue
            match = _MASK_NAME.match(name)
            if match:
                self._masks[(int(match.group(1)), int(match.group(2)))] = entry
        self._tiles: dict[tuple[int, int], Tile] = {}
        self._paas: dict[tuple[int, int], Paa] = {}
        self._grid = None

    # -- reading ----------------------------------------------------------

    @staticmethod
    def _file_stamp(stat: os.stat_result) -> tuple[int, int]:
        return stat.st_size, stat.st_mtime_ns

    def _read_payload(self, entry: PboEntry) -> bytes:
        """Payload of an entry of self.entries.

        vehicle_proxy.pbo.read_entry parses the whole header again on every call,
        which takes seconds for a query on a PBO with many thousand entries.
        """
        if entry.packing != 0:
            raise PboFormatError(f"compressed PBO entry is unsupported: {entry.name!r}")
        with self.path.open("rb") as handle:
            if self._file_stamp(os.fstat(handle.fileno())) != self._stamp:
                raise PboFormatError(f"PBO changed while reading: {self.path}")
            handle.seek(entry.data_offset)
            data = handle.read(entry.data_size)
        if len(data) != entry.data_size:
            raise PboFormatError(f"truncated PBO entry data: {entry.name!r}")
        return data

    # -- tiles ------------------------------------------------------------

    def _tile(self, col: int, row: int) -> Tile:
        key = (col, row)
        tile = self._tiles.get(key)
        if tile is not None:
            return tile
        variants = self._variants.get(key)
        if not variants:
            raise TerrainError(f"no rvmat layer variant for tile {col:03d}-{row:03d}")
        slots: dict[int, tuple[str, str]] = {}
        transform = None
        label = f"tile {col:03d}-{row:03d}"
        for slot_tokens, entry in variants:
            try:
                data = self._read_payload(entry)
                rvmat = rap.parse_rvmat(data)
                current = rap.uv_transform(rvmat)
            except (PboFormatError, rap.RapError) as error:
                raise TerrainError(f"{label}: rvmat entry {entry.name!r}: {error}") from error
            if transform is None:
                transform = current
            elif not _transforms_close(transform, current):
                raise TerrainError(f"{label}: variants disagree on the uv transform of the tile")
            for index, layer in enumerate(slot_tokens):
                if layer is None:
                    continue
                stage = 4 + 2 * index
                texture = rap.stage_texture(rvmat, stage)
                if texture is None:
                    raise TerrainError(
                        f"{label}: variant {entry.name!r} uses slot {index} but has no Stage{stage}.texture"
                    )
                previous = slots.get(index)
                if previous is None:
                    slots[index] = (layer, texture)
                elif previous[0] != layer or previous[1].casefold() != texture.casefold():
                    raise TerrainError(
                        f"{label}: variants disagree on slot {index}: {previous[0]} {previous[1]!r}"
                        f" vs {layer} {texture!r}"
                    )
        tile = Tile(col, row, slots, transform)
        self._tiles[key] = tile
        return tile

    def _paa(self, col: int, row: int, entry: PboEntry) -> Paa:
        key = (col, row)
        paa = self._paas.get(key)
        if paa is not None:
            return paa
        try:
            data = self._read_payload(entry)
        except PboFormatError as error:
            raise TerrainError(f"tile {col:03d}-{row:03d}: mask entry {entry.name!r}: {error}") from error
        try:
            paa = parse_paa(data)
        except (PaaError, lzo1x.LzoError) as error:
            raise TerrainError(f"tile {col:03d}-{row:03d}: mask entry {entry.name!r}: {error}") from error
        self._paas[key] = paa
        return paa

    # -- grid -------------------------------------------------------------

    def _grid_info(self):
        if self._grid is not None:
            return self._grid
        tiles = set(self._variants)
        linear = None
        explicit = None
        if (0, 0) in tiles and (1, 0) in tiles and (0, 1) in tiles:
            t00 = self._tile(0, 0).transform
            t10 = self._tile(1, 0).transform
            t01 = self._tile(0, 1).transform
            for other, name in ((t10, "001-000"), (t01, "000-001")):
                if not (
                    _triples_close(t00[0], other[0], 1e-6) and _triples_close(t00[1], other[1], 1e-6)
                ):
                    raise TerrainError(
                        f"tiles 000-000 and {name} disagree on the uv transform (aside/dir)"
                    )
            aside, direction, pos00 = t00
            du = tuple(b - a for a, b in zip(pos00, t10[2]))
            dv = tuple(b - a for a, b in zip(pos00, t01[2]))
            det = du[0] * dv[1] - dv[0] * du[1]
            if abs(det) > 1e-12:
                linear = (aside, direction, pos00, du, dv, det)
        if linear is None:
            explicit = {key: self._tile(*key).transform for key in sorted(tiles)}
        self._grid = (tiles, linear, explicit)
        return self._grid

    def _containing(self, x: float, z: float) -> list[tuple[float, int, int, float, float]]:
        """(score, col, row, u, v) of every existing tile that contains the point."""
        tiles, linear, explicit = self._grid_info()
        found: list[tuple[float, int, int, float, float]] = []
        if linear is not None:
            aside, direction, pos00, du, dv, det = linear
            u_base = aside[0] * x + direction[0] * z + pos00[0]
            v_base = aside[1] * x + direction[1] * z + pos00[1]
            cu = 0.5 - u_base
            cv = 0.5 - v_base
            col_f = (cu * dv[1] - dv[0] * cv) / det
            row_f = (du[0] * cv - cu * du[1]) / det
            col0 = math.floor(col_f)
            row0 = math.floor(row_f)
            for col in range(col0 - 3, col0 + 4):
                for row in range(row0 - 3, row0 + 4):
                    if (col, row) not in tiles:
                        continue
                    u = u_base + col * du[0] + row * dv[0]
                    v = v_base + col * du[1] + row * dv[1]
                    if 0.0 <= u < 1.0 and 0.0 <= v < 1.0:
                        found.append((max(abs(u - 0.5), abs(v - 0.5)), col, row, u, v))
        else:
            for (col, row), (aside, direction, pos) in explicit.items():
                u = aside[0] * x + direction[0] * z + pos[0]
                v = aside[1] * x + direction[1] * z + pos[1]
                if 0.0 <= u < 1.0 and 0.0 <= v < 1.0:
                    found.append((max(abs(u - 0.5), abs(v - 0.5)), col, row, u, v))
        return found

    def _check_tile_transform(self, tile: Tile, x: float, z: float, u: float, v: float) -> None:
        aside, direction, pos = tile.transform
        own_u = aside[0] * x + direction[0] * z + pos[0]
        own_v = aside[1] * x + direction[1] * z + pos[1]
        if abs(own_u - u) > 1e-3 or abs(own_v - v) > 1e-3 or not (
            0.0 <= own_u < 1.0 and 0.0 <= own_v < 1.0
        ):
            raise TerrainError(
                f"tile {tile.col:03d}-{tile.row:03d}: uvTransform ({own_u!r}, {own_v!r}) disagrees "
                f"with the tile grid ({u!r}, {v!r})"
            )

    # -- query ------------------------------------------------------------

    def surface(self, x: float, z: float) -> dict | None:
        """Surface report for a point, or None when no tile covers it."""
        found = self._containing(x, z)
        if not found:
            return None
        _, col, row, u, v = min(found)
        tile = self._tile(col, row)
        self._check_tile_transform(tile, x, z, u, v)
        mask_entry = self._masks.get((col, row))
        if mask_entry is None:
            raise TerrainError(
                f"tile {col:03d}-{row:03d}: missing mask entry layers\\M_{col:03d}_{row:03d}_lca.paa"
            )
        paa = self._paa(col, row, mask_entry)
        px = int(math.floor(u * paa.width))
        py = int(math.floor(v * paa.height))
        rgba = paa.rgba_at(px, py)
        slot, pure = mask_to_slot(rgba)
        used = tile.slots.get(slot)
        if used is None:
            layer = None
            texture = None
            reason = "slot not used in this tile"
        else:
            layer, texture = used
            reason = None
        return {
            "tile": [col, row],
            "pixel": [px, py],
            "mask_rgba": [rgba[0], rgba[1], rgba[2], rgba[3]],
            "slot": slot,
            "pure": pure,
            "layer": layer,
            "texture": texture,
            "reason": reason,
        }
