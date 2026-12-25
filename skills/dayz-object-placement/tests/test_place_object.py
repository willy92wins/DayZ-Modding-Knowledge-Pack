"""Tests of scripts/place_object.py. They need neither DayZ nor dayzmake.

GATE and CAR hold values that `dayzmake model info --json` (v3.3.1) gave for DayZ 1.30.
"""

from __future__ import annotations

import argparse
import copy
import json
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "place_object.py"
sys.path.insert(0, str(SCRIPT.parent))

import place_object as po  # noqa: E402


def vec(x, y, z):
    return {"x": x, "y": y, "z": z}


GATE = {
    "class": "CfgVehicles/Land_Wall_Gate_Wood1",
    "model": "DZ\\structures\\walls\\Wall_Gate_Wood1.p3d",
    "error": None,
    "box": {"min": vec(-0.60836196, -1.177855, -0.09278174), "max": vec(0.59548914, 1.177855, 0.11193727)},
    "center": vec(-0.09627113, 0.17785501, -0.011937264),
    "all_parts_hidden": False,
    "ground": {"follows_slope": True},
    "with_parts": None,
}
AT = (1000.0, 50.0, 2000.0)


def by_path(entry, model=None):
    entry = copy.deepcopy(entry)
    entry["class"] = None
    entry["model"] = model or entry["model"]
    return entry


def world(entry, result, point):
    """The rule of the engine, written out apart from the script."""
    c = entry["center"]
    shift = (0, 0, 0) if entry["class"] else (c["x"], c["y"], c["z"])
    turned = po.turn(point, result["yaw_degrees"])
    return [p + s + result["scale"] * t for p, s, t in zip(result["position"], shift, turned)]


def test_turn_is_clockwise_from_above():
    assert po.turn((1, 2, 3), 90) == pytest.approx((3, 2, -1))


def test_heights_without_turn_match_model_info():
    assert po.place(GATE, AT)["position"][1] == pytest.approx(50.1779, abs=1e-4)
    assert po.place(GATE, AT, on_ground="lowest-point")["position"][1] == pytest.approx(51.1779, abs=1e-4)
    assert po.place(by_path(GATE), AT)["position"] == pytest.approx(AT)
    assert po.place(by_path(GATE), AT, on_ground="lowest-point")["position"][1] == pytest.approx(51.0, abs=1e-4)


def test_positions_that_the_server_confirmed():
    assert po.place(GATE, AT, 90)["position"] == pytest.approx([999.9881, 50.1779, 2000.0963])
    assert po.place(by_path(GATE), AT, 90)["position"] == pytest.approx([1000.0843, 50.0, 2000.1082])


@pytest.mark.parametrize("entry", [GATE, by_path(GATE)], ids=["class", "path"])
@pytest.mark.parametrize("yaw,scale", [(0, 1), (90, 1), (200, 2), (-37.5, 0.5)])
def test_the_authors_zero_lands_on_the_target(entry, yaw, scale):
    c = entry["center"]
    result = po.place(entry, AT, yaw, scale)
    assert world(entry, result, (-c["x"], -c["y"], -c["z"])) == pytest.approx(AT, abs=1e-3)


@pytest.mark.parametrize("entry", [GATE, by_path(GATE)], ids=["class", "path"])
def test_middle_and_lowest_point(entry):
    box = po.place(entry, AT, 30, 2, "lowest-point", "middle")["world_box"]
    assert box["min"][1] == pytest.approx(50, abs=2e-3)
    assert (box["min"][0] + box["max"][0]) / 2 == pytest.approx(1000, abs=2e-3)
    assert (box["min"][2] + box["max"][2]) / 2 == pytest.approx(2000, abs=2e-3)


def test_units_follow_the_method():
    assert po.place(GATE, AT, 90)["orientation"][0] == 90
    result = po.place(by_path(GATE), AT, 90)
    assert (result["orientation"][0], result["orientation_unit"]) == (pytest.approx(1.570796), "radians")


def test_fixed_parts_win_over_the_own_mesh():
    entry = copy.deepcopy(GATE)
    entry["with_parts"] = {"box": {"min": vec(-3, -2, -3), "max": vec(3, 2, 3)}, "left_out": ["x.p3d"], "cut": False}
    result = po.place(entry, AT, on_ground="lowest-point")
    assert result["position"][1] == pytest.approx(52)
    assert any("not measured" in w for w in result["warnings"])


def test_parts_without_a_box_use_the_own_mesh():
    entry = copy.deepcopy(GATE)
    entry["with_parts"] = {"left_out": [], "cut": False}
    assert po.place(entry, AT, on_ground="lowest-point")["position"][1] == pytest.approx(51.1779, abs=1e-4)
    entry["box"] = None
    with pytest.raises(po.PlacementError, match="no visible mesh"):
        po.place(entry, AT, on_ground="lowest-point")


@pytest.mark.parametrize("entry", [GATE, by_path(GATE)], ids=["class", "path"])
def test_middle_without_lowest_point(entry):
    box = po.place(entry, AT, 30, 2, over="middle")["world_box"]
    assert (box["min"][0] + box["max"][0]) / 2 == pytest.approx(1000, abs=2e-3)
    assert (box["min"][2] + box["max"][2]) / 2 == pytest.approx(2000, abs=2e-3)


@pytest.mark.parametrize("entry", [GATE, by_path(GATE)], ids=["class", "path"])
def test_middle_without_a_box_is_refused(entry):
    with pytest.raises(po.PlacementError, match="no visible mesh"):
        po.place({**entry, "box": None}, AT, over="middle")


def test_spawner_entry_and_its_path_rule():
    rock = by_path(GATE, "DZ\\rocks\\snow_rocks\\snow_stone1.p3d")
    item = po.spawner_item(po.place(rock, AT, 45))
    assert item["ypr"] == pytest.approx([0.785398, 0, 0])
    assert po.spawner_item(po.place(GATE, AT, 45))["name"] == "Land_Wall_Gate_Wood1"
    with pytest.raises(po.PlacementError, match="plants and rocks"):
        po.spawner_item(po.place(by_path(GATE), AT))


@pytest.mark.parametrize(
    "change,message",
    [({"center": None}, "MLOD"), ({"error": "damaged"}, "unreadable"), ({"box": None}, "no visible mesh")],
)
def test_refuses_what_it_cannot_place(change, message):
    with pytest.raises(po.PlacementError, match=message):
        po.place({**GATE, **change}, AT, on_ground="lowest-point")


@pytest.mark.parametrize("scale", [0, -1, float("nan")])
def test_refuses_a_bad_scale(scale):
    with pytest.raises(po.PlacementError, match="scale"):
        po.place(GATE, AT, scale=scale)


def run(text, *args):
    command = [sys.executable, str(SCRIPT), "--json", "-", "--at", "1000", "50", "2000", *args]
    return subprocess.run(command, input=text.encode("utf-8"), capture_output=True, check=False)


def test_command_line():
    done = run(json.dumps({"schema": 1, "entries": [GATE]}), "--yaw", "90", "--spawner")
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["ypr"] == [90.0, 0.0, 0.0]
    assert run('{"entries": []}').returncode == 1
    assert run("not json").returncode == 1


ODD = "Land_Łódź_Żółć"  # letters outside cp1252


def test_a_name_outside_cp1252_through_standard_input():
    entry = {**GATE, "class": "CfgVehicles/" + ODD}
    done = run(json.dumps({"schema": 1, "entries": [entry]}, ensure_ascii=False))
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["name"] == ODD


def test_a_byte_order_mark_is_accepted(tmp_path):
    text = json.dumps({"schema": 1, "entries": [GATE]})
    done = run("\ufeff" + text)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["position"][1] == pytest.approx(50.1779, abs=1e-4)
    path = tmp_path / "rock.json"
    path.write_bytes(b"\xef\xbb\xbf" + text.encode("utf-8"))
    command = [sys.executable, str(SCRIPT), "--json", str(path), "--at", "1000", "50", "2000"]
    done = subprocess.run(command, capture_output=True, check=False)
    assert done.returncode == 0, done.stderr
    assert json.loads(done.stdout)["position"][1] == pytest.approx(50.1779, abs=1e-4)


def test_a_utf16_file_ends_with_one_error_line(tmp_path):
    path = tmp_path / "rock.json"
    path.write_text(json.dumps({"schema": 1, "entries": [GATE]}), encoding="utf-16")
    command = [sys.executable, str(SCRIPT), "--json", str(path), "--at", "1000", "50", "2000"]
    done = subprocess.run(command, capture_output=True, check=False)
    assert done.returncode == 1
    lines = done.stderr.decode("utf-8").splitlines()
    assert len(lines) == 1 and lines[0].startswith("error: ")


def test_dayzmake_output_is_read_as_utf8(monkeypatch):
    seen = {}
    payload = json.dumps({"schema": 1, "entries": [{**GATE, "class": "CfgVehicles/" + ODD}]}, ensure_ascii=False)

    def fake_run(command, **kwargs):
        seen["command"], seen["kwargs"] = command, kwargs
        return subprocess.CompletedProcess(command, 0, stdout=payload, stderr="")

    monkeypatch.setattr(po.subprocess, "run", fake_run)
    entry = po.load(argparse.Namespace(json=None, mods=None, name=ODD))
    assert seen["kwargs"]["encoding"] == "utf-8"
    assert seen["command"][-1] == ODD
    assert entry["class"] == "CfgVehicles/" + ODD
