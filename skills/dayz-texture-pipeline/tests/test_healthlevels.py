#!/usr/bin/env python3
"""Contract tests for scripts/healthlevels.py (stdlib only).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_healthlevels.py -q
"""
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import healthlevels as hl  # noqa: E402

A = r"myaddon\data\body.rvmat"
B = r"myaddon\data\glass.rvmat"


def _levels(text: str):
    """[(threshold, [paths...]), ...] parsed from a healthLevels[] block."""
    out = []
    for match in re.finditer(r"\{\s*([0-9.]+)\s*,\s*\{([^}]*)\}\s*\}", text):
        paths = re.findall(r'"([^"]*)"', match.group(2))
        out.append((float(match.group(1)), paths))
    return out


def test_single_material_five_levels():
    levels = _levels(hl.health_levels([A]))
    assert [t for t, _ in levels] == pytest.approx([1.0, 0.7, 0.5, 0.3, 0.0])
    assert levels[0][1] == [A] and levels[1][1] == [A]
    assert levels[2][1] == [r"myaddon\data\body_damage.rvmat"]
    assert levels[3][1] == [r"myaddon\data\body_damage.rvmat"]
    assert levels[4][1] == [r"myaddon\data\body_destruct.rvmat"]


def test_every_level_lists_every_material_in_order():
    levels = _levels(hl.health_levels([A, B]))
    assert len(levels) == 5
    for _, paths in levels:
        assert len(paths) == 2
    assert levels[0][1] == [A, B]
    assert levels[2][1] == [r"myaddon\data\body_damage.rvmat",
                            r"myaddon\data\glass_damage.rvmat"]
    assert levels[4][1] == [r"myaddon\data\body_destruct.rvmat",
                            r"myaddon\data\glass_destruct.rvmat"]


def test_inputs_already_suffixed_are_idempotent():
    damaged = r"myaddon\data\body_damage.rvmat"
    assert _levels(hl.health_levels([damaged])) == _levels(hl.health_levels([A]))
    destructed = r"myaddon\data\body_destruct.rvmat"
    assert _levels(hl.health_levels([destructed])) == _levels(hl.health_levels([A]))


def test_duplicate_materials_are_deduplicated_in_order():
    levels = _levels(hl.health_levels([A, B, A]))
    assert levels[0][1] == [A, B]


def test_empty_material_list_raises():
    with pytest.raises(ValueError):
        hl.health_levels([])
    with pytest.raises(ValueError):
        hl.damage_system([], 100)


def test_damage_system_block_shape():
    text = hl.damage_system([A, B], 250)
    assert "class DamageSystem" in text
    assert "class GlobalHealth" in text
    assert "class Health" in text
    assert re.search(r"hitpoints\s*=\s*250\s*;", text)
    levels = _levels(text)
    assert [t for t, _ in levels] == pytest.approx([1.0, 0.7, 0.5, 0.3, 0.0])
    assert levels[4][1][0].endswith("_destruct.rvmat")


def test_damage_system_rejects_nonpositive_hitpoints():
    with pytest.raises(ValueError):
        hl.damage_system([A], 0)
    with pytest.raises(ValueError):
        hl.damage_system([A], -5)


def test_health_f9_nonfinite_or_nonpositive_hitpoints_raise():
    # REVIEW #9: nan/inf are not positive finite hitpoints.
    for bad in (float("nan"), float("inf"), float("-inf")):
        with pytest.raises(ValueError):
            hl.damage_system([A], bad)


def test_health_f9_blank_material_path_raises():
    # REVIEW #9: a path whose normalised name is empty is an error,
    # never a row containing just ".rvmat".
    for bad in (" ", "", "/", "myaddon/data/"):
        with pytest.raises(ValueError):
            hl.health_levels([bad])


def test_health_f9_cli_rejects_nan_hitpoints(capsys):
    assert hl.main(["--material", A, "--hitpoints", "nan"]) == 1
    assert "hitpoints" in capsys.readouterr().err.lower()


def test_health_mut_five_records_are_comma_separated():
    # Mutation killed: removing every comma between the five records.
    # The block parser above cannot see this, so assert the raw text.
    lines = [line for line in hl.health_levels([A, B]).splitlines()
             if line.startswith("    {")]
    assert len(lines) == 5
    for line in lines[:-1]:
        assert line.endswith("},"), line
    assert not lines[-1].endswith(","), lines[-1]


def test_health_p2_17_output_directory_is_an_error_not_traceback(tmp_path):
    # REVIEW #17: --output pointing at a directory returns 1.
    assert hl.main(["--material", A, "--hitpoints", "100",
                    "--output", str(tmp_path)]) == 1


def test_cli_prints_damage_system(tmp_path, capsys):
    assert hl.main(["--material", A, "--material", B,
                    "--hitpoints", "100"]) == 0
    out = capsys.readouterr().out
    assert "class DamageSystem" in out and "hitpoints" in out
    assert len(_levels(out)) == 5


def test_health_r3_04_only_packed_paths_are_accepted(capsys):
    # Row 04 (round 3): only packed game paths may enter healthLevels[];
    # a drive letter, a UNC path or any absolute path is an error in the
    # API (ValueError) and in the CLI (exit 1).
    assert _levels(hl.health_levels([r"dz\vehicles\data\panel.rvmat"]))
    for bad in (r"C:\tmp\panel.rvmat", "C:/tmp/panel.rvmat",
                r"\\server\share\panel.rvmat", "/tmp/panel.rvmat",
                r"\panel.rvmat"):
        with pytest.raises(ValueError):
            hl.health_levels([bad])
        with pytest.raises(ValueError):
            hl.damage_system([bad], 250)
    assert hl.main(["--material", r"C:\tmp\panel.rvmat",
                    "--hitpoints", "250"]) == 1
    assert capsys.readouterr().err.strip()


def test_cli_writes_output_file(tmp_path):
    target = tmp_path / "config_snippet.txt"
    assert hl.main(["--material", A, "--hitpoints", "80",
                    "--output", str(target)]) == 0
    assert "healthLevels" in target.read_text(encoding="utf-8")
