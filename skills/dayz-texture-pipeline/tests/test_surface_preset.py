#!/usr/bin/env python3
"""Contract tests for scripts/surface_preset.py (stdlib only).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_surface_preset.py -q
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import surface_preset as sp  # noqa: E402


@pytest.mark.parametrize("name,expected", [
    ("glass_window", "GLASS"), ("windscreen_glass", "GLASS"),
    ("rubber_grip", "RUBBER"), ("oak_wood", "WOOD"),
    ("leather_boots", "LEATHER"), ("cloth_jacket", "CLOTH"),
    ("painted_metal_panel", "PAINT"),  # paint is scanned before metal
    ("stone_wall", "STONE"), ("steel_plate", "METAL"),
    ("plastic_crate", "PLASTIC"),
])
def test_keyword_classification(name, expected):
    assert sp.classify(name) == expected


def test_glass_veto_words_defeat_the_glass_keyword():
    assert sp.classify("glass_frame") != "GLASS"
    assert sp.classify("glass_mirror") != "GLASS"
    assert sp.classify("opaque_glass") != "GLASS"


def test_surface_mut_glass_veto_ram_word():
    # Mutation killed: dropping _ram from the veto lets this hit GLASS;
    # vetoed, scanning falls through to the item default.
    assert sp.classify("glass_ram_panel") == "PLASTIC"
    assert sp.classify("glass_ram_panel") != "GLASS"


def test_image_name_participates_in_classification():
    assert sp.classify("body", image_name="wooden_door_co.png") == "WOOD"


def test_transmission_marks_glass_only_above_half():
    assert sp.classify("pane", transmission=0.9) == "GLASS"
    assert sp.classify("pane", transmission=0.5) != "GLASS"


@pytest.mark.parametrize("kind,expected", [
    ("weapon", "METAL"), ("clothing", "CLOTH"), ("item", "PLASTIC"),
    ("vehicle", "PAINT"), ("building", "STONE"),
])
def test_kind_defaults(kind, expected):
    assert sp.classify("widget", kind=kind) == expected


def test_metal_hint_adjusts_only_the_kind_default():
    assert sp.classify("grip", kind="weapon", metal_hint=0.1) == "PLASTIC"
    assert sp.classify("grip", kind="vehicle", metal_hint=0.9) == "METAL"
    assert sp.classify("grip", kind="weapon", metal_hint=0.5) == "METAL"
    # a keyword match is not overridden by the hint
    assert sp.classify("wood_stock", kind="weapon", metal_hint=0.9) == "WOOD"


def test_explicit_override_wins_and_must_be_known():
    assert sp.classify("glass_window", explicit="stone") == "STONE"
    with pytest.raises(ValueError):
        sp.classify("thing", explicit="unobtanium")


def test_unknown_kind_raises():
    with pytest.raises(ValueError):
        sp.classify("widget", kind="spaceship")


def test_preset_table_metal_and_glass():
    metal = sp.preset("METAL")
    assert metal["surface"] == "METAL"
    assert metal["specular_power"] == 100
    assert metal["fresnel"] == "#(ai,64,64,1)fresnel(1.82,0.71)"
    assert metal["base"] == pytest.approx(0.10)
    assert metal["gloss"] == pytest.approx(0.50)
    assert metal["metal"] == pytest.approx(1.0)
    glass = sp.preset("glass")  # case-insensitive
    assert glass["specular_power"] == 2500
    assert glass["fresnel"] == "#(ai,32,128,1)fresnel(2.86,0.1)"
    assert glass["gloss"] == pytest.approx(1.0)


@pytest.mark.parametrize("surface,power", [
    ("PAINT", 150), ("PLASTIC", 80), ("RUBBER", 30), ("WOOD", 50),
    ("LEATHER", 70), ("CLOTH", 60), ("STONE", 20),
])
def test_preset_table_remaining_powers(surface, power):
    assert sp.preset(surface)["specular_power"] == power


def test_preset_unknown_raises_and_result_is_a_copy():
    with pytest.raises(ValueError):
        sp.preset("unobtanium")
    preset = sp.preset("METAL")
    preset["specular_power"] = -1
    assert sp.preset("METAL")["specular_power"] == 100


def test_cli_json(tmp_path, capsys):
    assert sp.main(["--name", "steel_plate", "--kind", "weapon",
                    "--json"]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["surface"] == "METAL" and out["specular_power"] == 100
