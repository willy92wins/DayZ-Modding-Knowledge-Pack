import copy
import json
import os
from pathlib import Path
import struct

import pytest

from dayz_odol_strict.__main__ import main
from dayz_odol_strict.errors import OdolStrictError
from dayz_odol_strict.lint import (
    _read_input,
    lint_facts,
    path_checker,
    read_models,
)


FIXTURES = Path(__file__).with_name("fixtures")
BACKEND_ROOT = os.environ.get("DAYZ_ODOL_BACKEND_ROOT")


def _lod(**changes):
    lod = {
        "bad_weight_records": 0,
        "materials": [{"empty": False, "name": "mod\\a.rvmat"}],
        "non_finite_vertices": 0,
        "proxies": ["\\mod\\wheel"],
        "resolution": 1.0,
        "stage_textures": ["mod\\a_nohq.paa", "#(argb,8,8,3)color(1,1,1,1)"],
        "surfaces": ["dz\\metal.bisurf"],
        "textures": ["mod\\a_co.paa", ""],
    }
    lod.update(changes)
    return lod


def _animation(**changes):
    value = {
        "filler_axis": False, "moves": True, "name": "Door", "source": "door",
    }
    value.update(changes)
    return value


def _facts(*lods, animations=(), lod_errors=None):
    return {
        "animations": list(animations),
        "lod_errors": lod_errors or {},
        "lods": list(lods),
        "version": 56,
    }


def _brief(findings):
    return [(f["severity"], f["code"], f["subject"]) for f in findings]


def test_sound_model_has_no_findings_and_input_is_untouched():
    facts = _facts(_lod(), None, animations=[_animation()])
    before = copy.deepcopy(facts)
    assert lint_facts(facts) == []
    assert lint_facts(facts, lambda path: True) == []
    assert facts == before


@pytest.mark.parametrize(
    ("facts", "expected"),
    [
        (_facts(_lod(non_finite_vertices=1)),
         ("error", "LINT_NON_FINITE_VERTEX", "vertices")),
        (_facts(_lod(bad_weight_records=2)),
         ("error", "LINT_BAD_SKIN_WEIGHTS", "weights")),
        (_facts(None, lod_errors={"0": "boom"}),
         ("error", "LINT_LOD_UNREADABLE", "lod 0")),
        (_facts(animations=[_animation(source="")]),
         ("error", "LINT_ANIMATION_NO_SOURCE", "Door")),
        (_facts(animations=[_animation(filler_axis=True)]),
         ("warning", "LINT_ANIMATION_FILLER_AXIS", "Door")),
        (_facts(animations=[_animation(moves=False)]),
         ("note", "LINT_ANIMATION_MOVES_NOTHING", "Door")),
        (_facts(_lod(textures=["mod\\a_co.TGA"])),
         ("warning", "LINT_SOURCE_TEXTURE", "mod\\a_co.TGA")),
        (_facts(_lod(proxies=["P:\\mod\\wheel"])),
         ("warning", "LINT_DRIVE_PATH", "P:\\mod\\wheel")),
        (_facts(_lod(materials=[{"empty": True, "name": "x.rvmat"}])),
         ("warning", "LINT_EMPTY_MATERIAL", "x.rvmat")),
    ],
)
def test_each_rule_reports_its_own_finding_only(facts, expected):
    assert _brief(lint_facts(facts)) == [expected]


def test_unnamed_empty_material_is_ignored():
    facts = _facts(_lod(materials=[{"empty": True, "name": ""}]))
    assert lint_facts(facts) == []


def test_missing_files_cover_every_reference_and_complete_proxies():
    missing = lint_facts(_facts(_lod()), lambda path: False)
    assert {f["code"] for f in missing} == {"LINT_MISSING_FILE"}
    assert [f["subject"] for f in missing] == [
        "\\mod\\wheel.p3d", "dz\\metal.bisurf", "mod\\a.rvmat",
        "mod\\a_co.paa", "mod\\a_nohq.paa",
    ]


def test_same_path_in_other_case_or_slash_is_one_finding_with_its_lods():
    facts = _facts(
        _lod(textures=["P:\\a.paa"]), None, _lod(textures=["p:/A.paa"])
    )
    (finding,) = lint_facts(facts)
    assert finding["subject"] == "P:\\a.paa"
    assert finding["lods"] == [0, 2]


def test_order_is_errors_then_warnings_then_notes():
    facts = _facts(
        _lod(textures=["P:\\a.paa"], bad_weight_records=1),
        animations=[_animation(moves=False)],
    )
    assert [f["severity"] for f in lint_facts(facts)] == [
        "error", "warning", "note",
    ]


def test_path_checker_looks_in_every_root(tmp_path):
    (tmp_path / "one" / "mod").mkdir(parents=True)
    (tmp_path / "two").mkdir()
    (tmp_path / "one" / "mod" / "a.paa").write_bytes(b"x")
    exists = path_checker([tmp_path / "two", tmp_path / "one"])
    assert exists("\\mod\\a.paa")
    assert not exists("mod\\b.paa")
    with pytest.raises(OdolStrictError):
        path_checker([tmp_path / "nowhere"])


def _pbo(entries, method=b"\0\0\0\0"):
    head = b"\0" + b"sreV" + b"\0" * 16 + b"prefix\0mod\0\0"
    for name, data in entries:
        head += name + b"\0" + method
        head += struct.pack("<4I", len(data), 0, 0, len(data))
    return head + b"\0" * 21 + b"".join(data for _, data in entries)


def test_files_packed_in_the_same_pbo_are_not_missing(tmp_path):
    path = tmp_path / "a.pbo"
    path.write_bytes(_pbo([(b"data\\A_co.paa", b"x"), (b"m.p3d", b"y")]))
    exists = path_checker([tmp_path], _read_input(path)[1])
    assert exists("MOD\\data\\a_co.paa")
    assert not exists("data\\a_co.paa")


def test_models_are_read_from_a_pbo(tmp_path):
    path = tmp_path / "a.pbo"
    path.write_bytes(
        _pbo([(b"config.cpp", b"abc"), (b"data\\m.p3d", b"ODOLxyz")])
    )
    assert read_models(path) == [("data/m.p3d", b"ODOLxyz")]


@pytest.mark.parametrize("data", [
    b"\0", _pbo([(b"m.p3d", b"12345")])[:-2],
    _pbo([(b"m.p3d", b"12345")], method=b"srpC"),
])
def test_truncated_or_compressed_pbo_is_refused(tmp_path, data):
    path = tmp_path / "a.pbo"
    path.write_bytes(data)
    with pytest.raises(OdolStrictError):
        read_models(path)


needs_backend = pytest.mark.skipif(
    not BACKEND_ROOT, reason="DAYZ_ODOL_BACKEND_ROOT is not configured"
)


@needs_backend
@pytest.mark.parametrize(("name", "expected", "exit_code"), [
    ("sound", [], 0),
    ("empty-material",
     [("warning", "LINT_EMPTY_MATERIAL", "ctl\\data\\no_existe.rvmat")], 0),
    ("filler-axis",
     [("warning", "LINT_ANIMATION_FILLER_AXIS", "Puerta")], 0),
    ("moves-nothing",
     [("note", "LINT_ANIMATION_MOVES_NOTHING", "Puerta")], 0),
    ("no-source", [("error", "LINT_ANIMATION_NO_SOURCE", "Puerta")], 1),
])
def test_models_broken_on_purpose(capsys, name, expected, exit_code):
    path = FIXTURES / ("odol-v56-lint-%s.p3d" % name)
    assert main(["lint", str(path), "--backend-root", BACKEND_ROOT]) \
        == exit_code
    report = json.loads(capsys.readouterr().out)
    assert _brief(report["models"][0]["findings"]) == expected


@needs_backend
def test_mlod_and_damaged_models_are_told_apart(tmp_path, capsys):
    (tmp_path / "a.p3d").write_bytes(b"MLOD" + b"\0" * 40)
    sound = (FIXTURES / "odol-v56-lint-sound.p3d").read_bytes()
    (tmp_path / "b.p3d").write_bytes(sound[:300])
    (tmp_path / "c.p3d").write_bytes(sound)
    assert main(["lint", str(tmp_path), "--backend-root", BACKEND_ROOT]) == 1
    report = json.loads(capsys.readouterr().out)
    first, second, third = report["models"]
    assert _brief(first["findings"]) == [
        ("warning", "LINT_NOT_BINARIZED", "model")
    ]
    assert second["error"] == "ODOL_BACKEND_FAILURE"
    assert third["findings"] == [] and "error" not in third
    assert report["unreadable"] == 1
