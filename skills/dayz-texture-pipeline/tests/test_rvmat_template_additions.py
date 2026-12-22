#!/usr/bin/env python3
"""Contract tests for the NEW rvmat_template kinds/options (stdlib only).

Kinds under test: glass, glass_damage, and damage --level damage|destruct.

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_rvmat_template_additions.py -q
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import rvmat_template as rt  # noqa: E402

PREFIX = r"myaddon\data\asset"


def _floats(text, key):
    match = re.search(rf"{key}\[\]=\{{([^}}]*)\}}", text)
    assert match, text
    return [float(v) for v in match.group(1).split(",")]


def _stage_texture(text, stage):
    match = re.search(rf"class {stage}\b.*?texture=\"([^\"]*)\"", text, re.S)
    assert match, text
    return match.group(1)


def test_glass_preset_values():
    text = rt.render_glass(PREFIX)
    assert _floats(text, "ambient") == pytest.approx([0.75, 0.75, 0.75, 0.125])
    assert _floats(text, "diffuse") == pytest.approx([0.3, 0.3, 0.3, 0.5])
    assert _floats(text, "forcedDiffuse") == pytest.approx([1.4, 1.4, 1.4, 0.24],
                                                          abs=0.01)
    assert _floats(text, "specular") == pytest.approx([0.172, 0.172, 0.172, 1],
                                                     abs=0.01)
    assert re.search(r"specularPower\s*=\s*2500\s*;", text)
    assert 'PixelShaderID="Super"' in text and 'VertexShaderID="Super"' in text
    flags = re.search(r"renderFlags\[\]=\s*\{([^}]*)\}", text, re.S)
    assert flags and "nozwrite" in flags.group(1).lower()


def test_glass_stages():
    text = rt.render_glass(PREFIX)
    assert _stage_texture(text, "Stage1") == PREFIX + "_nohq.paa"
    assert "color(0.5,0.5,0.5,1,DT)" in _stage_texture(text, "Stage2")
    assert "color(0,0,0,0,MC)" in _stage_texture(text, "Stage3")
    assert "color(1,1,1,1,AS)" in _stage_texture(text, "Stage4")
    assert _stage_texture(text, "Stage5") == PREFIX + "_smdi.paa"
    assert _stage_texture(text, "Stage6") == "#(ai,32,128,1)fresnel(2.86,0.1)"
    assert _stage_texture(text, "Stage7") == r"dz\data\data\env_land_co.paa"
    assert "$prefix" not in text and "$surface" not in text


def test_glass_damage_swaps_normal_and_smdi_only():
    damage = rt.render_glass_damage(PREFIX)
    assert _stage_texture(damage, "Stage1") == \
        r"dz\vehicles\data\glass_ruined_nohq.paa"
    assert _stage_texture(damage, "Stage5") == \
        r"dz\vehicles\data\glass_damaged_smdi.paa"
    # no weapon/character macro is added to glass damage
    assert "color(0,0,0,0,MC)" in _stage_texture(damage, "Stage3")
    assert "_mc.paa" not in damage
    assert re.search(r"specularPower\s*=\s*2500\s*;", damage)


def test_glass_destruct_uses_ruined_smdi():
    destruct = rt.render_glass_damage(PREFIX, level="destruct")
    assert _stage_texture(destruct, "Stage1") == \
        r"dz\vehicles\data\glass_ruined_nohq.paa"
    assert _stage_texture(destruct, "Stage5") == \
        r"dz\vehicles\data\glass_ruined_smdi.paa"


def test_glass_damage_rejects_bad_level():
    with pytest.raises(ValueError):
        rt.render_glass_damage(PREFIX, level="scratched")


def test_damage_level_scales_specular():
    overlay = r"dz\weapons\data\weapons_damage_generic_mc.paa"
    damage = rt.render_damage(PREFIX, overlay, level="damage")
    destruct = rt.render_damage(PREFIX, overlay, level="destruct")
    assert _floats(damage, "specular") == pytest.approx([0.28, 0.28, 0.28, 1],
                                                        abs=1e-4)
    assert _floats(destruct, "specular") == pytest.approx([0.14, 0.14, 0.14, 1],
                                                          abs=1e-4)
    assert _stage_texture(damage, "Stage3") == overlay
    assert _stage_texture(destruct, "Stage3") == overlay


def test_damage_default_level_matches_damage_and_bad_level_raises():
    overlay = r"dz\weapons\data\weapons_damage_generic_mc.paa"
    assert rt.render_damage(PREFIX, overlay) == \
        rt.render_damage(PREFIX, overlay, level="damage")
    with pytest.raises(ValueError):
        rt.render_damage(PREFIX, overlay, level="scratched")


def test_cli_new_kinds_and_levels(tmp_path, capsys):
    glass_out = tmp_path / "glass.rvmat"
    assert rt.main(["glass", "--prefix", PREFIX,
                    "--output", str(glass_out)]) == 0
    assert "fresnel(2.86,0.1)" in glass_out.read_text(encoding="utf-8")

    gd_out = tmp_path / "glass_damage.rvmat"
    assert rt.main(["glass_damage", "--prefix", PREFIX, "--level", "destruct",
                    "--output", str(gd_out)]) == 0
    assert "glass_ruined_smdi.paa" in gd_out.read_text(encoding="utf-8")

    dmg_out = tmp_path / "destruct.rvmat"
    assert rt.main(["damage", "--prefix", PREFIX, "--level", "destruct",
                    "--output", str(dmg_out)]) == 0
    assert _floats(dmg_out.read_text(encoding="utf-8"), "specular") == \
        pytest.approx([0.14, 0.14, 0.14, 1], abs=1e-4)
    capsys.readouterr()


def _stage_block(text, stage):
    match = re.search(rf"class {stage}\b(.*?)(?=class Stage|\Z)", text, re.S)
    assert match, text
    return match.group(1)


def test_template_mut_damage_stage3_uv_is_tiled_4x():
    # Mutation killed: Stage3 of damage/destruct tiles the macro 4x;
    # flattening it to 1x must be visible to the oracle.
    overlay = r"dz\weapons\data\weapons_damage_generic_mc.paa"
    for level in ("damage", "destruct"):
        block = _stage_block(rt.render_damage(PREFIX, overlay, level=level),
                             "Stage3")
        assert "aside[]={4,0,0}" in block, level
        assert "up[]={0,4,0}" in block, level


def test_template_p2_20_overlay_slashes_are_normalised_by_api():
    # REVIEW #20: render_damage (the library entry pbr_to_dayz feeds)
    # normalises / to \ in the Stage3 overlay, like the CLI does.
    text = rt.render_damage(PREFIX, "dz/characters/data/generic_damage_mc.paa")
    assert _stage_texture(text, "Stage3") == \
        r"dz\characters\data\generic_damage_mc.paa"
    assert "/" not in _stage_texture(text, "Stage3")


def test_template_r3_03_default_overlay_depends_on_level_and_override_wins(
        tmp_path):
    # Row 03 (round 3): without --overlay the Stage3 default follows the
    # level (damage -> weapons_damage_generic_mc, destruct ->
    # weapons_destruct_generic_mc); an explicit --overlay always wins.
    dmg = tmp_path / "panel_damage.rvmat"
    assert rt.main(["damage", "--level", "damage", "--prefix",
                    "kit/data/panel", "--output", str(dmg)]) == 0
    assert _stage_texture(dmg.read_text(encoding="utf-8"), "Stage3") == (
        r"dz\weapons\data\weapons_damage_generic_mc.paa")
    dst = tmp_path / "panel_destruct.rvmat"
    assert rt.main(["damage", "--level", "destruct", "--prefix",
                    "kit/data/panel", "--output", str(dst)]) == 0
    assert _stage_texture(dst.read_text(encoding="utf-8"), "Stage3") == (
        r"dz\weapons\data\weapons_destruct_generic_mc.paa")
    custom = tmp_path / "panel_custom.rvmat"
    assert rt.main(["damage", "--level", "destruct", "--prefix",
                    "kit/data/panel",
                    "--overlay", r"kit\data\custom_mc.paa",
                    "--output", str(custom)]) == 0
    assert _stage_texture(custom.read_text(encoding="utf-8"), "Stage3") == (
        r"kit\data\custom_mc.paa")


def test_self_test_still_passes(capsys):
    assert rt.main(["--self-test"]) == 0
    assert "passed" in capsys.readouterr().out
