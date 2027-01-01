"""Binary raP (rvmat) reader tests."""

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

import rap  # noqa: E402
import test_helpers as h  # noqa: E402


def _full_rvmat(**kwargs) -> bytes:
    return h.rvmat_bytes(textures=h.default_textures(), **kwargs)


def test_parse_stage1_texgen_and_stage_textures():
    data = _full_rvmat(pos=(0.03125, 30.03125, 0.0))
    root = rap.parse_rvmat(data)
    assert root.child_class("Stage1").value("texture") == "dz\\mask.paa"
    assert root.child_class("Stage1").value("texGen") == 0
    assert rap.stage_texture(root, 4) == "dz\\surfaces\\layer0"
    assert rap.stage_texture(root, 14) == "dz\\surfaces\\layer5"
    assert rap.stage_texture(root, 15) is None
    aside, direction, pos = rap.uv_transform(root)
    assert aside == (0.001953125, 0.0, 0.0)
    assert direction == (0.0, -0.001953125, 0.0)
    assert pos == (0.03125, 30.03125, 0.0)


@pytest.mark.parametrize(
    "texgen, class_name",
    [
        (2, "TexGen2"),  # integer
        ("TexGen3", "TexGen3"),  # string class name
        ("4", "TexGen4"),  # string number
    ],
)
def test_texgen_string_or_integer(texgen, class_name):
    root = rap.parse_rvmat(h.rvmat_bytes(texgen=texgen))
    aside, direction, pos = rap.uv_transform(root)
    assert pos == h.GEOM_POS00
    assert root.child_class(class_name) is not None


def test_array_elements_mix_int_and_float():
    root = rap.parse_rvmat(
        h.build_rap([("array", "mixed", [("i", 1), ("f", 0.5), ("s", "x"), ("a", [("i", -3)])])])
    )
    kind, value = root.entry("mixed")
    assert kind == "array"
    assert value == [1, 0.5, "x", [-3]]


def test_external_and_deleted_class_entries():
    root = rap.parse_rvmat(h.build_rap([("ext", "FromAddon"), ("del", "Gone")]))
    assert root.entry("FromAddon") == ("external", None)
    assert root.entry("Gone") == ("deleted", None)


def test_uv_transform_rejects_missing_pieces():
    with pytest.raises(rap.RapError):
        rap.uv_transform(rap.parse_rvmat(h.build_rap([("value", "x", 2, 1)])))
    no_texgen = h.build_rap([("class", "Stage1", [("value", "texture", 0, "m.paa")])])
    with pytest.raises(rap.RapError):
        rap.uv_transform(rap.parse_rvmat(no_texgen))
    dangling = h.build_rap([
        ("class", "Stage1", [("value", "texGen", 2, 7)]),
    ])
    with pytest.raises(rap.RapError):
        rap.uv_transform(rap.parse_rvmat(dangling))
    short_array = h.build_rap([
        ("class", "Stage1", [("value", "texGen", 2, 0)]),
        ("class", "TexGen0", [("class", "uvTransform", [
            ("array", "aside", [("f", 1.0), ("f", 0.0)]),
            ("array", "dir", [("f", 0.0), ("f", 1.0), ("f", 0.0)]),
            ("array", "pos", [("f", 0.0), ("f", 0.0), ("f", 0.0)]),
        ])]),
    ])
    with pytest.raises(rap.RapError):
        rap.uv_transform(rap.parse_rvmat(short_array))


def test_truncated_at_every_prefix_raises_only_rap_error():
    full = _full_rvmat()
    assert len(full) > 100
    for cut in range(len(full)):
        with pytest.raises(rap.RapError):
            rap.parse_rvmat(full[:cut])


def test_truncated_array_and_deep_prefixes_raise_rap_error():
    full = h.build_rap([("array", "a", [("a", [("s", "deep"), ("a", [("i", 1)])])]), ("ext", "E")])
    for cut in range(len(full)):
        with pytest.raises(rap.RapError):
            rap.parse_rvmat(full[:cut])


def test_bad_magic_and_header():
    full = _full_rvmat()
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(b"XXXX" + full[4:])
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(struct.pack("<4sIII", b"\x00raP", 0, 7, 20) + full[20:])
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(struct.pack("<4sIII", b"\x00raP", 0, 8, 10 ** 6) + full[20:])
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(b"")


def test_unknown_types_are_rejected():
    header = struct.pack("<4sIII", b"\x00raP", 0, 8, 0)
    # unknown entry type 9
    body = b"\x00" + b"\x01" + b"\x09"
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + body)
    # unknown value subtype 3
    body = b"\x00" + b"\x01" + b"\x01" + b"\x03" + b"v\x00"
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + body)
    # unknown array element type 4
    body = b"\x00" + b"\x01" + b"\x02" + b"arr\x00" + b"\x01" + b"\x04"
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + body)
    # class body offset outside the file
    body = b"\x00" + b"\x01" + b"\x00" + b"Sub\x00" + struct.pack("<I", 9999)
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + body)
    # unterminated string
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + b"BaseNameWithoutNul")
    # huge entry count
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + b"\x00" + h.enc_int(10 ** 6))


def test_self_referencing_class_hits_the_depth_limit():
    header = struct.pack("<4sIII", b"\x00raP", 0, 8, 0)
    # root body at 16: base "", one class entry "Loop" pointing back at 16
    body = b"\x00" + b"\x01" + b"\x00" + b"Loop\x00" + struct.pack("<I", 16)
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(header + body)


def _chain(depth: int):
    entries = [("value", "leaf", 0, "x")]
    for level in range(depth):
        entries = [("class", f"C{level}", entries)]
    return entries


def test_nesting_limit_is_32_levels():
    rap.parse_rvmat(h.build_rap(_chain(32)))
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(h.build_rap(_chain(33)))
    # root array is level 1, each nested array adds one level: 31 wrappers reach level 32
    deep_arrays = [("i", 1)]
    for _ in range(31):
        deep_arrays = [("a", deep_arrays)]
    rap.parse_rvmat(h.build_rap([("array", "deep", deep_arrays)]))
    deeper = [("a", deep_arrays)]
    with pytest.raises(rap.RapError):
        rap.parse_rvmat(h.build_rap([("array", "deep", deeper)]))
