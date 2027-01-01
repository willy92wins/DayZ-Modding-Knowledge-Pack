"""End-to-end CLI tests: JSON shape, exit codes 0/1/2, --out, --summary."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

import pytest

_TESTS = Path(__file__).resolve().parent
_TOOL = _TESTS.parent
for _p in (str(_TOOL), str(_TESTS)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import test_helpers as h  # noqa: E402

MAP_QUERY = _TOOL / "map_query.py"

TOP_KEYS = ["schema_version", "mission", "world_data", "world_size", "points"]
POINT_KEYS = ["x", "z", "inside", "cell", "usages", "usage_mask", "tiers", "value_mask", "surface"]
SURFACE_KEYS = ["tile", "pixel", "mask_rgba", "slot", "pure", "layer", "texture", "reason"]
SUMMARY_KEYS = ["schema_version", "mission", "world_size", "cells", "cell_m", "usages", "tiers"]


def run(*args, cwd=None):
    return subprocess.run(
        [sys.executable, str(MAP_QUERY), *[str(a) for a in args]],
        capture_output=True, text=True, cwd=cwd,
    )


@pytest.fixture
def world(tmp_path):
    usage = [0] * 1024
    values = bytearray(1024)
    usage[0] = 0b101        # cell (0,0): Military + Village; values[0] = Tier2
    values[0] = 0b10
    usage[960] = 0b101      # cell (0,30): Military + Village; values[960] = Tier2
    values[960] = 0b10
    usage[992] = 0b1        # cell (0,31): Military; values[992] = Tier1
    values[992] = 0b1
    usage[1023] = 0b1000    # cell (31,31): unnamed usage bit 3; unnamed value bit 2
    values[1023] = 0b100
    mission = h.write_mission(
        tmp_path / "dayzOffline.test",
        cells_x=32, cells_z=32, world_x=15360, world_z=15360,
        usage=usage, values=bytes(values),
        usage_names=("Military", "Coast", "Village"), value_names=("Tier1", "Tier2"),
    )
    entries = []
    for col, row in ((0, 0), (1, 0), (0, 1), (1, 1)):
        entries += h.tile_entries(col, row, mask=h.solid_paa(64, 64, (0, 0, 0, 255)))
    pbo = tmp_path / "worlds_test_data.pbo"
    pbo.write_bytes(h.make_pbo(entries))
    return {"dir": tmp_path, "mission": mission, "pbo": pbo}


def _report(result):
    assert result.returncode == 0, result.stderr
    assert result.stderr == ""
    return json.loads(result.stdout)


def test_point_report_shape_and_values(world):
    result = run("--mission", world["mission"], "--world-data", world["pbo"], "--at", 464.5, 15120)
    report = _report(result)
    assert list(report) == TOP_KEYS
    assert report["schema_version"] == 1
    assert report["mission"] == str(world["mission"])
    assert report["world_data"] == str(world["pbo"])
    assert report["world_size"] == [15360, 15360]
    assert len(report["points"]) == 1
    point = report["points"][0]
    assert list(point) == POINT_KEYS
    assert point["x"] == 464.5 and point["z"] == 15120.0
    assert point["inside"] is True
    assert point["cell"] == [0, 31]
    assert point["usages"] == ["Military"]
    assert point["usage_mask"] == 1
    assert point["tiers"] == ["Tier1"]
    assert point["value_mask"] == 1
    surface = point["surface"]
    assert list(surface) == SURFACE_KEYS
    assert surface == {
        "tile": [0, 0],
        "pixel": [60, 32],
        "mask_rgba": [0, 0, 0, 255],
        "slot": 0,
        "pure": True,
        "layer": "L00",
        "texture": "dz\\surfaces\\layer0",
        "reason": None,
    }


def test_multiple_points_and_multi_bit_cell(world):
    result = run(
        "--mission", world["mission"], "--world-data", world["pbo"],
        "--at", 235, 14870, "--at", 495.5, 14870,
    )
    report = _report(result)
    assert len(report["points"]) == 2
    first, second = report["points"]
    assert first["cell"] == [0, 30]
    assert first["usages"] == ["Military", "Village"]
    assert first["usage_mask"] == 5
    assert first["tiers"] == ["Tier2"]
    assert first["value_mask"] == 2
    assert first["surface"]["tile"] == [0, 1]
    assert second["surface"]["tile"] == [1, 1]


def test_point_outside_the_map(world):
    result = run(
        "--mission", world["mission"], "--world-data", world["pbo"],
        "--at", 15360, 0, "--at", -0.5, 10, "--at", 10, 15360,
    )
    report = _report(result)
    for point in report["points"]:
        assert point["inside"] is False
        for key in ("cell", "usages", "usage_mask", "tiers", "value_mask", "surface"):
            assert point[key] is None
    assert report["points"][0]["x"] == 15360.0


def test_without_world_data_surface_is_null(world):
    report = _report(run("--mission", world["mission"], "--at", 464.5, 15120))
    assert report["world_data"] is None
    point = report["points"][0]
    assert point["inside"] is True
    assert point["cell"] == [0, 31]
    assert point["surface"] is None


def test_inside_mission_but_outside_tile_grid(world):
    # (1, 1) is cell (0, 0) of the map, but the tiles put row 0 at z >= 14864
    report = _report(run("--mission", world["mission"], "--world-data", world["pbo"], "--at", 1, 1))
    point = report["points"][0]
    assert point["inside"] is True
    assert point["cell"] == [0, 0]
    assert point["usages"] == ["Military", "Village"]
    assert point["surface"] is None


def test_without_mission_tile_grid_decides_inside(world):
    inside = _report(run("--world-data", world["pbo"], "--at", 464.5, 15120))
    assert inside["mission"] is None
    assert inside["world_size"] is None
    point = inside["points"][0]
    assert point["inside"] is True
    for key in ("cell", "usages", "usage_mask", "tiers", "value_mask"):
        assert point[key] is None
    assert point["surface"]["tile"] == [0, 0]
    assert point["surface"]["layer"] == "L00"

    outside = _report(run("--world-data", world["pbo"], "--at", 5, 5))
    point = outside["points"][0]
    assert point["inside"] is False
    assert point["surface"] is None
    for key in ("cell", "usages", "usage_mask", "tiers", "value_mask"):
        assert point[key] is None


def test_out_file_written_and_existing_out_refused(world):
    out = world["dir"] / "report.json"
    result = run("--mission", world["mission"], "--at", 464.5, 15120, "--out", out)
    assert result.returncode == 0, result.stderr
    assert out.read_text(encoding="utf-8") == result.stdout
    assert json.loads(out.read_text(encoding="utf-8")) == json.loads(result.stdout)

    before = out.read_bytes()
    again = run("--mission", world["mission"], "--at", 464.5, 15120, "--out", out)
    assert again.returncode == 1
    assert again.stdout == ""
    assert again.stderr.startswith("error: ")
    assert "--out already exists" in again.stderr
    assert "Traceback" not in again.stderr
    assert out.read_bytes() == before  # untouched


def test_ebo_world_data_is_rejected(world):
    ebo = world["dir"] / "worlds_test_data.ebo"
    ebo.write_bytes(b"junk")
    result = run("--world-data", ebo, "--at", 464.5, 15120)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "encrypted PBO (.ebo), not read" in result.stderr
    assert result.stderr.startswith("error: ")
    assert "Traceback" not in result.stderr


def test_summary(world):
    report = _report(run("--mission", world["mission"], "--summary"))
    assert list(report) == SUMMARY_KEYS
    assert report["schema_version"] == 1
    assert report["mission"] == str(world["mission"])
    assert report["world_size"] == [15360, 15360]
    assert report["cells"] == [32, 32]
    assert report["cell_m"] == [480.0, 480.0]
    assert report["usages"] == {"Military": 3, "Coast": 0, "Village": 2, "unnamed_bit_3": 1}
    assert report["tiers"] == {"Tier1": 1, "Tier2": 2, "unnamed_bit_2": 1}


def test_summary_out_file(world):
    out = world["dir"] / "summary.json"
    result = run("--mission", world["mission"], "--summary", "--out", out)
    assert result.returncode == 0, result.stderr
    assert json.loads(out.read_text(encoding="utf-8")) == json.loads(result.stdout)


def test_usage_errors_exit_2(world):
    cases = [
        ("--mission", world["mission"]),                                  # no --at / --summary
        ("--mission", world["mission"], "--at", 1, 2, "--summary"),       # both
        ("--summary",),                                                   # summary needs --mission
        ("--world-data", world["pbo"], "--summary"),                      # summary needs --mission
        ("--at", 1, 2),                                                   # neither mission nor world-data
        ("--mission", world["mission"], "--bogus"),                       # unknown option
        ("--mission", world["mission"], "--at", 1),                       # missing Z
        ("--mission", world["mission"], "--at", "abc", 2),                # not a number
    ]
    for args in cases:
        result = run(*args)
        assert result.returncode == 2, args
        assert result.stdout == ""
        assert "Traceback" not in result.stderr


@pytest.mark.parametrize("coords", [("nan", "1"), ("1", "nan"), ("inf", "0"), ("-inf", "1"), ("1e400", "0")])
def test_non_finite_coordinates_are_usage_errors(world, coords):
    result = run("--mission", world["mission"], "--at", coords[0], coords[1])
    assert result.returncode == 2
    assert result.stdout == ""
    assert "Traceback" not in result.stderr


def test_input_errors_exit_1(world):
    missing_map = world["dir"] / "empty_mission"
    missing_map.mkdir()
    # missing cfglimitsdefinition.xml / areaflags.map
    (missing_map / "areaflags.map").write_bytes(b"\x00" * 24)
    result = run("--mission", missing_map, "--at", 1, 2)
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("error: ")
    assert "Traceback" not in result.stderr
    # missing mission directory
    result = run("--mission", world["dir"] / "nope", "--at", 1, 2)
    assert result.returncode == 1
    assert result.stderr.startswith("error: ")
    # areaflags.map with a size that does not add up
    (missing_map / "cfglimitsdefinition.xml").write_text(h.limits_xml(["A"], ["T"]), encoding="utf-8")
    result = run("--mission", missing_map, "--at", 1, 2)
    assert result.returncode == 1
    assert "areaflags.map" in result.stderr
    # missing world data pbo
    result = run("--world-data", world["dir"] / "nope.pbo", "--at", 1, 2)
    assert result.returncode == 1
    assert result.stderr.startswith("error: ")
    # not a PBO at all
    junk = world["dir"] / "junk.pbo"
    junk.write_bytes(b"\x01\x02\x03")
    result = run("--world-data", junk, "--at", 1, 2)
    assert result.returncode == 1
    assert result.stderr.startswith("error: ")
    assert "Traceback" not in result.stderr


def test_variant_disagreement_exits_1(tmp_path):
    variants = [
        {"slots": ["L00", "L01"], "textures": {0: "dz\\a", 1: "dz\\b"}},
        {"slots": ["L00", "N"], "textures": {0: "dz\\OTHER"}},
    ]
    entries = []
    for col, row in ((1, 0), (0, 1)):
        entries += h.tile_entries(col, row, mask=h.solid_paa(64, 64, (0, 0, 0, 255)))
    entries += h.tile_entries(0, 0, variants=variants, mask=h.solid_paa(64, 64, (0, 0, 0, 255)))
    pbo = tmp_path / "worlds_bad_data.pbo"
    pbo.write_bytes(h.make_pbo(entries))
    result = run("--world-data", pbo, "--at", 464.5, 15120)
    assert result.returncode == 1
    assert result.stdout == ""
    assert "disagree on slot 0" in result.stderr
    assert "Traceback" not in result.stderr


def test_out_in_missing_directory_exits_1(world):
    result = run(
        "--mission", world["mission"], "--at", 464.5, 15120,
        "--out", world["dir"] / "no_such_dir" / "r.json",
    )
    assert result.returncode == 1
    assert result.stdout == ""
    assert result.stderr.startswith("error: ")


def test_output_is_pure_ascii_json_with_newline(world):
    result = run("--mission", world["mission"], "--summary")
    assert result.returncode == 0
    assert result.stdout.endswith("\n")
    assert json.loads(result.stdout)
