#!/usr/bin/env python3
"""Contract tests for scripts/texture_relink.py (stdlib only).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_texture_relink.py -q
"""
import json
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import texture_relink as tr  # noqa: E402


def _touch(path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"x")
    return path


def test_index_by_basename_and_stem_case_insensitive(tmp_path):
    _touch(tmp_path / "textures" / "Foo.PNG")
    index = tr.build_index(str(tmp_path))
    assert any(p.endswith("Foo.PNG") for p in index["by_name"]["foo.png"])
    assert any(p.endswith("Foo.PNG") for p in index["by_stem"]["foo"])


def test_index_respects_extensions_and_depth(tmp_path):
    _touch(tmp_path / "a.png")
    _touch(tmp_path / "b.txt")
    _touch(tmp_path / "d1" / "d2" / "d3" / "d4" / "deep.png")
    index = tr.build_index(str(tmp_path))
    assert "a.png" in index["by_name"] and "b.txt" not in index["by_name"]
    assert "deep.png" not in index["by_name"]  # deeper than default depth 3
    deep = tr.build_index(str(tmp_path), max_depth=6)
    assert "deep.png" in deep["by_name"]
    png_only = tr.build_index(str(tmp_path), extensions=[".png"])
    assert "b.txt" not in png_only["by_name"]


def test_plan_resolves_by_basename_and_by_stem(tmp_path):
    _touch(tmp_path / "textures" / "foo.png")
    _touch(tmp_path / "textures" / "bar.tga")
    missing_foo = str(tmp_path / "author" / "foo.jpg")  # same stem, other ext
    missing_bar = str(tmp_path / "author" / "bar.tga")
    plan = tr.plan_relink(str(tmp_path), [
        {"filepath": missing_bar, "name": "bar"},
        {"filepath": missing_foo, "name": "foo"},
    ])
    assert plan["resolved"][missing_bar].endswith("bar.tga")
    assert plan["resolved"][missing_foo].endswith("foo.png")
    assert plan["unresolved"] == []


def test_plan_searches_parent_textures_for_source_layout(tmp_path):
    model = tmp_path / "source"
    _touch(model / "model.fbx")
    _touch(tmp_path / "textures" / "skin.png")
    missing = str(tmp_path / "elsewhere" / "skin.png")
    plan = tr.plan_relink(str(model), [{"filepath": missing, "name": "skin"}])
    assert plan["resolved"][missing].endswith("skin.png")


def test_plan_reports_unresolved_and_keeps_existing(tmp_path):
    real = _touch(tmp_path / "here.png")
    missing = str(tmp_path / "author" / "ghost.png")
    plan = tr.plan_relink(str(tmp_path), [
        {"filepath": str(real), "name": "here"},
        {"filepath": missing, "name": "ghost"},
    ])
    assert plan["resolved"][str(real)] == str(real)
    assert plan["unresolved"] == [missing]


def test_plan_uses_name_when_filepath_is_empty(tmp_path):
    _touch(tmp_path / "tex.png")
    plan = tr.plan_relink(str(tmp_path), [{"filepath": "", "name": "tex.png"}])
    assert plan["resolved"].get("tex.png", "").endswith("tex.png")


def test_plan_is_deterministic_with_duplicate_basenames(tmp_path):
    _touch(tmp_path / "a" / "dup.png")
    _touch(tmp_path / "b" / "dup.png")
    missing = str(tmp_path / "author" / "dup.png")
    first = tr.plan_relink(str(tmp_path), [{"filepath": missing, "name": "dup"}])
    second = tr.plan_relink(str(tmp_path), [{"filepath": missing, "name": "dup"}])
    assert first == second
    assert first["resolved"][missing] == sorted(
        [str(tmp_path / "a" / "dup.png"), str(tmp_path / "b" / "dup.png")])[0]


def test_missing_folder_raises(tmp_path):
    with pytest.raises((FileNotFoundError, ValueError)):
        tr.plan_relink(str(tmp_path / "nope"),
                       [{"filepath": "x.png", "name": "x"}])


def test_cli_reads_images_json(tmp_path, capsys):
    _touch(tmp_path / "textures" / "foo.png")
    images = tmp_path / "images.json"
    missing = str(tmp_path / "author" / "foo.png")
    images.write_text(json.dumps([{"filepath": missing, "name": "foo"}]),
                      encoding="utf-8")
    assert tr.main(["--model-folder", str(tmp_path),
                    "--images", str(images)]) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["resolved"][missing].endswith("foo.png")
    assert out["unresolved"] == []
