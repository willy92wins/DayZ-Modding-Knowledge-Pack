#!/usr/bin/env python3
"""Contract tests for scripts/pbr_siblings.py (stdlib only).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_pbr_siblings.py -q
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pbr_siblings as ps  # noqa: E402


def _touch(folder: Path, *names: str) -> None:
    for name in names:
        (folder / name).write_bytes(b"x")


def _entry(result, key):
    assert key in result, result
    path, channel, invert = result[key]
    return Path(path), channel, invert


def test_orm_pack_channels(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_ORM.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    for key, channel in (("ao", 0), ("rough", 1), ("metal", 2)):
        path, ch, invert = _entry(result, key)
        assert path.name == "Gun_ORM.png" and ch == channel and invert is False


def test_arm_is_orm_alias(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_ARM.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "ao")[1] == 0
    assert _entry(result, "rough")[1] == 1
    assert _entry(result, "metal")[1] == 2


@pytest.mark.parametrize("name", ["Gun_MR.png", "Gun_Metallic_Roughness.png",
                                  "Gun_MetalRoughness.png"])
def test_mr_pack_has_rough_and_metal_but_no_ao(tmp_path, name):
    _touch(tmp_path, "Gun_BaseColor.png", name)
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "rough")[1] == 1
    assert _entry(result, "metal")[1] == 2
    assert "ao" not in result


def test_occlusion_roughness_metal_long_form(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Occlusion_Roughness_Metallic.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "ao")[1] == 0
    assert _entry(result, "metal")[1] == 2


@pytest.mark.parametrize("name,key", [
    ("Gun_Roughness.png", "rough"), ("Gun_Rough.png", "rough"),
    ("Gun_Metallic.png", "metal"), ("Gun_Metal.png", "metal"),
    ("Gun_AO.png", "ao"), ("Gun_Ambient_Occlusion.png", "ao"),
    ("Gun_Occlusion.png", "ao"),
])
def test_single_maps_are_greyscale(tmp_path, name, key):
    _touch(tmp_path, "Gun_BaseColor.png", name)
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    path, channel, invert = _entry(result, key)
    assert path.name == name and channel == -1 and invert is False


def test_gloss_is_greyscale_and_inverted(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Gloss.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    path, channel, invert = _entry(result, "gloss")
    assert path.name == "Gun_Gloss.png" and channel == -1 and invert is True
    assert "rough" not in result  # gloss is not auto-converted to roughness


def test_rough_and_gloss_can_coexist(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Roughness.png", "Gun_Glossiness.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "rough")[0].name == "Gun_Roughness.png"
    assert _entry(result, "gloss")[2] is True


def test_single_letter_suffixes_need_a_whole_word(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_R.png", "Gun_Red.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "rough")[0].name == "Gun_R.png"


def test_non_data_maps_and_other_prefixes_are_ignored(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Normal.png", "Gun_nohq.png",
           "Gun_co.png", "Other_Roughness.png", "Gun_Roughness.txt")
    assert ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png")) == {}


def test_long_remainder_and_subfolders_are_ignored(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png",
           "Gun_SomeVeryLongDescriptivePrefix_Roughness.png")
    (tmp_path / "sub").mkdir()
    _touch(tmp_path / "sub", "Gun_Roughness.png")
    assert ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png")) == {}


def test_max_rest_is_respected(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Roughness.png")
    color = str(tmp_path / "Gun_BaseColor.png")
    assert ps.resolve_siblings(color, max_rest=4) == {}
    assert "rough" in ps.resolve_siblings(color, max_rest=32)


def test_missing_folder_and_lonely_colour_return_empty(tmp_path):
    assert ps.resolve_siblings(str(tmp_path / "nope" / "Gun_BaseColor.png")) == {}
    _touch(tmp_path, "Gun_BaseColor.png")
    assert ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png")) == {}


def test_extension_matching_is_case_insensitive(tmp_path):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_Roughness.JPG")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    assert _entry(result, "rough")[0].name == "Gun_Roughness.JPG"


def test_siblings_mut_priority_packed_beats_single_on_collision(tmp_path):
    # Mutation killed: equal priorities would let the lexicographically
    # smaller single AO map (Gun_AO.png) beat the packed ORM/ARM claim.
    _touch(tmp_path, "Gun_BaseColor.png",
           "Gun_OcclusionRoughnessMetallic.png", "Gun_AO.png")
    result = ps.resolve_siblings(str(tmp_path / "Gun_BaseColor.png"))
    path, channel, invert = _entry(result, "ao")
    assert path.name == "Gun_OcclusionRoughnessMetallic.png"
    assert channel == 0 and invert is False


def test_siblings_p2_16_turkish_dotted_capital_i_prefix(tmp_path):
    # REVIEW #16: prefixes are equal after lower() (İ -> i + combining dot),
    # so prefix and rest must be cut in the same normalised representation.
    _touch(tmp_path, "İz_BaseColor.PNG", "i̇z_Roughness.PNG")
    result = ps.resolve_siblings(str(tmp_path / "İz_BaseColor.PNG"))
    path, channel, invert = _entry(result, "rough")
    assert path.name == "i̇z_Roughness.PNG"
    assert channel == -1 and invert is False


def test_cli_prints_json(tmp_path, capsys):
    _touch(tmp_path, "Gun_BaseColor.png", "Gun_ORM.png")
    assert ps.main([str(tmp_path / "Gun_BaseColor.png")]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["rough"][0].endswith("Gun_ORM.png")
    assert out["rough"][1] == 1 and out["rough"][2] is False
