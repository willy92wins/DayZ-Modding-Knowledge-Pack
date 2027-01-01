"""Synthetic builders shared by the tests (no game data is read anywhere)."""

from __future__ import annotations

import struct
import sys
from pathlib import Path

_TOOL = Path(__file__).resolve().parent.parent
if str(_TOOL) not in sys.path:
    sys.path.insert(0, str(_TOOL))


# ---------------------------------------------------------------------------
# cfglimitsdefinition.xml / areaflags.map
# ---------------------------------------------------------------------------


def limits_xml(usage_names, value_names) -> str:
    def children(names):
        return "\n".join(
            f'    <flag name="{name}"/>' if name is not None else "    <flag/>" for name in names
        )

    return (
        '<?xml version="1.0" encoding="UTF-8"?>\n'
        "<cfglimitsdefinition>\n"
        "  <usageflags>\n" + children(usage_names) + "\n  </usageflags>\n"
        "  <valueflags>\n" + children(value_names) + "\n  </valueflags>\n"
        "</cfglimitsdefinition>\n"
    )


def areaflags_bytes(cells_x, cells_z, world_x, world_z, usage, values, usage_bits=32, value_bits=8) -> bytes:
    out = bytearray(struct.pack("<5I", cells_x, cells_z, world_x, world_z, usage_bits))
    for mask in usage:
        out += struct.pack("<I", mask)
    out += struct.pack("<I", value_bits)
    if value_bits == 4:  # two cells per byte, the first one in the low half
        values = [low | high << 4 for low, high in zip(values[::2], values[1::2])]
    out += bytes(values)
    return bytes(out)


def write_mission(
    directory: Path,
    *,
    cells_x=32,
    cells_z=32,
    world_x=15360,
    world_z=15360,
    usage=None,
    values=None,
    usage_names=("Military", "Coast", "Village"),
    value_names=("Tier1", "Tier2"),
    xml=None,
    raw_map=None,
) -> Path:
    directory.mkdir(parents=True, exist_ok=True)
    if raw_map is None:
        count = cells_x * cells_z
        raw_map = areaflags_bytes(
            cells_x,
            cells_z,
            world_x,
            world_z,
            usage if usage is not None else [0] * count,
            values if values is not None else bytes(count),
        )
    (directory / "areaflags.map").write_bytes(raw_map)
    (directory / "cfglimitsdefinition.xml").write_text(
        xml if xml is not None else limits_xml(usage_names, value_names), encoding="utf-8", newline="\n"
    )
    return directory


# ---------------------------------------------------------------------------
# raP (rvmat) writer
# ---------------------------------------------------------------------------


def enc_int(value: int) -> bytes:
    out = bytearray()
    while True:
        low = value & 0x7F
        value >>= 7
        if value:
            out.append(low | 0x80)
        else:
            out.append(low)
            return bytes(out)


def enc_array(items) -> bytes:
    out = bytearray(enc_int(len(items)))
    for kind, value in items:
        if kind == "s":
            out += b"\x00" + value.encode("ascii") + b"\x00"
        elif kind == "f":
            out += b"\x01" + struct.pack("<f", value)
        elif kind == "i":
            out += b"\x02" + struct.pack("<i", value)
        elif kind == "a":
            out += b"\x03" + enc_array(value)
        else:
            raise ValueError(f"unknown array item kind {kind!r}")
    return bytes(out)


def _emit_class(base: str, entries, offset: int) -> bytes:
    buf = bytearray(base.encode("ascii") + b"\x00" + enc_int(len(entries)))
    pending = []
    for entry in entries:
        kind = entry[0]
        if kind == "class":
            _, name, children = entry
            buf += b"\x00" + name.encode("ascii") + b"\x00"
            pending.append((len(buf), name, children))
            buf += b"\x00\x00\x00\x00"
        elif kind == "value":
            _, name, subtype, value = entry
            buf += b"\x01" + bytes([subtype]) + name.encode("ascii") + b"\x00"
            if subtype == 0:
                buf += value.encode("ascii") + b"\x00"
            elif subtype == 1:
                buf += struct.pack("<f", value)
            elif subtype == 2:
                buf += struct.pack("<i", value)
            else:
                raise ValueError(f"unknown value subtype {subtype}")
        elif kind == "array":
            _, name, items = entry
            buf += b"\x02" + name.encode("ascii") + b"\x00" + enc_array(items)
        elif kind == "ext":
            buf += b"\x03" + entry[1].encode("ascii") + b"\x00"
        elif kind == "del":
            buf += b"\x04" + entry[1].encode("ascii") + b"\x00"
        else:
            raise ValueError(f"unknown entry kind {kind!r}")
    children = bytearray()
    for pos, name, child_entries in pending:
        child_offset = offset + len(buf) + len(children)
        struct.pack_into("<I", buf, pos, child_offset)
        children += _emit_class("", child_entries, child_offset)
    return bytes(buf + children)


def build_rap(entries, base: str = "TexGen") -> bytes:
    """Serialise root entries (the 16-byte header included)."""
    root = _emit_class(base, entries, 16)
    total = 16 + len(root)
    return struct.pack("<4sIII", b"\x00raP", 0, 8, total) + root


# Brief example geometry: tile 000-000 of a 15360 m map.
GEOM_ASIDE = (0.001953125, 0.0, 0.0)
GEOM_DIR = (0.0, -0.001953125, 0.0)
GEOM_POS00 = (0.03125, 30.03125, 0.0)
GEOM_STEP = -0.9375


def tile_pos(col: int, row: int):
    return (GEOM_POS00[0] + col * GEOM_STEP, GEOM_POS00[1] + row * GEOM_STEP, 0.0)


def uv_to_world(u: float, v: float, col: int = 0, row: int = 0):
    """World (x, z) whose uv inside tile (col, row) is exactly (u, v)."""
    pos = tile_pos(col, row)
    return (u - pos[0]) / GEOM_ASIDE[0], (v - pos[1]) / GEOM_DIR[1]


def pixel_to_world(px: int, py: int, width: int, height: int, col: int = 0, row: int = 0):
    """World point that lands in pixel (px, py) of the mask of tile (col, row)."""
    return uv_to_world((px + 0.5) / width, (py + 0.5) / height, col, row)


def rvmat_bytes(
    *,
    pos=None,
    aside=GEOM_ASIDE,
    direction=GEOM_DIR,
    texgen=0,
    stage1_texture="dz\\mask.paa",
    textures=None,
    texgen_class=None,
    base="TexGen",
) -> bytes:
    if pos is None:
        pos = GEOM_POS00
    if isinstance(texgen, str):
        digits = texgen[6:] if texgen.lower().startswith("texgen") else texgen
        class_name = texgen_class or f"TexGen{digits}"
        subtype = 0
    else:
        class_name = texgen_class or f"TexGen{texgen}"
        subtype = 2
    stage1 = [
        ("value", "texture", 0, stage1_texture),
        ("value", "texGen", subtype, texgen),
        ("value", "uvSource", 0, "tex"),
    ]
    texgen_entries = [
        ("class", "uvTransform", [
            ("array", "aside", [("f", float(v)) for v in aside]),
            ("array", "up", [("f", 0.0), ("f", 0.0), ("f", 1.0)]),
            ("array", "dir", [("f", float(v)) for v in direction]),
            ("array", "pos", [("f", float(v)) for v in pos]),
        ]),
    ]
    entries = [
        ("class", "Stage1", stage1),
        ("class", class_name, texgen_entries),
    ]
    for slot, texture in sorted((textures or {}).items()):
        entries.append(("class", f"Stage{3 + 2 * slot}", [("value", "texture", 0, texture + ".nohq")]))
        entries.append(("class", f"Stage{4 + 2 * slot}", [("value", "texture", 0, texture)]))
    return build_rap(entries, base=base)


# ---------------------------------------------------------------------------
# PAA / PBO writers
# ---------------------------------------------------------------------------


def dxt5_solid_block(rgba) -> bytes:
    r, g, b, a = rgba
    colour = ((int(r) >> 3) << 11) | ((int(g) >> 2) << 5) | (int(b) >> 3)
    return bytes([int(a), int(a), 0, 0, 0, 0, 0, 0]) + struct.pack("<HH", colour, colour) + b"\x00" * 4


def literal_lzo(data: bytes) -> bytes:
    """LZO1X stream made of one initial literal run (4..238 bytes) and the end marker."""
    if not 4 <= len(data) <= 238:
        raise ValueError("literal_lzo handles 4..238 bytes")
    return bytes([17 + len(data)]) + data + b"\x11\x00\x00"


def paa_dxt5(
    width: int,
    height: int,
    colour_of_block,
    *,
    tags=(),
    palette: int = 0,
    compressed: bool = False,
    pixel_format: int = 0xFF05,
) -> bytes:
    """PAA whose first mipmap has one solid colour per 4x4 block (colour_of_block(bx, by))."""
    blocks_x = max(1, width // 4)
    blocks_y = max(1, height // 4)
    blocks = []
    for by in range(blocks_y):
        for bx in range(blocks_x):
            blocks.append(dxt5_solid_block(colour_of_block(bx, by)))
    mip = b"".join(blocks)
    width_raw = width
    if compressed:
        mip = literal_lzo(mip)
        width_raw |= 0x8000
    out = bytearray(struct.pack("<H", pixel_format))
    for name, payload in tags:
        out += b"GGAT" + name + struct.pack("<I", len(payload)) + payload
    out += struct.pack("<H", palette) + b"\x00" * (3 * palette)
    out += struct.pack("<HH", width_raw, height)
    out += len(mip).to_bytes(3, "little")
    out += mip
    return bytes(out)


def make_pbo(entries) -> bytes:
    """Uncompressed PBO from (name, payload) pairs in order."""
    header = bytearray()
    payload = bytearray()
    for name, data in entries:
        header += name.encode("ascii") + b"\x00" + struct.pack("<5I", 0, len(data), 0, 0, len(data))
        payload += data
    header += b"\x00" + struct.pack("<5I", 0, 0, 0, 0, 0)
    return bytes(header + payload)


DEFAULT_SLOTS = ["L00", "L01", "L02", "L03", "L04", "L05"]


def default_textures(prefix="dz\\surfaces\\layer"):
    return {slot: f"{prefix}{slot}" for slot in range(6)}


def tile_entries(col, row, *, variants=None, slots=None, textures=None, mask=None, pos=None) -> list:
    """PBO entries for one tile: variants of (slots, textures), plus its mask PAA."""
    if pos is None:
        pos = tile_pos(col, row)
    if variants is None:
        variants = [{"slots": slots or DEFAULT_SLOTS, "textures": textures if textures is not None else default_textures()}]
    entries = []
    for variant in variants:
        slot_list = variant["slots"]
        data = rvmat_bytes(pos=variant.get("pos", pos), textures=variant.get("textures", {}), **variant.get("rvmat", {}))
        entries.append((f"layers\\P_{col:03d}-{row:03d}_{'_'.join(slot_list)}.rvmat", data))
    if mask is not None:
        entries.append((f"layers\\M_{col:03d}_{row:03d}_lca.paa", mask))
    return entries


def solid_paa(width, height, rgba, **kwargs) -> bytes:
    return paa_dxt5(width, height, lambda bx, by: rgba, **kwargs)
