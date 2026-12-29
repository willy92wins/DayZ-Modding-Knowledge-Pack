#!/usr/bin/env python3
"""Contract tests for scripts/texture_relink.py (stdlib only).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_texture_relink.py -q
"""
import json
import os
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


def _record_walk(monkeypatch, root):
    visited = []
    original_walk = tr.os.walk

    def walk(top, *args, **kwargs):
        for current_dir, dirs, files in original_walk(top, *args, **kwargs):
            visited.append(Path(current_dir).relative_to(root).as_posix())
            yield current_dir, dirs, files

    monkeypatch.setattr(tr.os, "walk", walk)
    return visited


def test_build_index_prunes_exact_int_walk_at_boundary(tmp_path, monkeypatch):
    _touch(tmp_path / "root.png")
    _touch(tmp_path / "d1" / "boundary.png")
    _touch(tmp_path / "d1" / "d2" / "deep.png")
    visited = _record_walk(monkeypatch, tmp_path)
    index = tr.build_index(str(tmp_path), max_depth=1)
    assert visited == [".", "d1"]
    assert any(p.endswith("root.png") for p in index["by_name"]["root.png"])
    assert any(p.endswith("boundary.png") for p in index["by_name"]["boundary.png"])
    assert "deep.png" not in index["by_name"]
    visited.clear()
    deeper = tr.build_index(str(tmp_path), max_depth=2)
    assert visited == [".", "d1", "d1/d2"]
    assert "deep.png" in deeper["by_name"]


def test_build_index_depth_zero_and_negative_exact_int(tmp_path, monkeypatch):
    _touch(tmp_path / "root.png")
    _touch(tmp_path / "d1" / "boundary.png")
    _touch(tmp_path / "d1" / "d2" / "deep.png")
    visited = _record_walk(monkeypatch, tmp_path)
    zero = tr.build_index(str(tmp_path), max_depth=0)
    assert visited == ["."]
    assert any(p.endswith("root.png") for p in zero["by_name"]["root.png"])
    assert "boundary.png" not in zero["by_name"]
    visited.clear()
    negative = tr.build_index(str(tmp_path), max_depth=-1)
    assert visited == ["."]
    assert negative == {"by_name": {}, "by_stem": {}}


def test_build_index_custom_depth_caps_fall_back_and_match(tmp_path, monkeypatch):
    _touch(tmp_path / "root.png")
    _touch(tmp_path / "d1" / "boundary.png")
    _touch(tmp_path / "d1" / "d2" / "deep.png")
    _touch(tmp_path / "d1" / "d2" / "d3" / "too_deep.png")
    visited = _record_walk(monkeypatch, tmp_path)
    expected = tr.build_index(str(tmp_path), max_depth=1)
    visited.clear()

    class CustomInt(int):
        pass

    class CustomCap:
        def __init__(self, value):
            self.value = value
            self.calls = []
        def __lt__(self, other):
            self.calls.append("__lt__")
            return self.value < other
        def __le__(self, other):
            self.calls.append("__le__")
            return self.value <= other
        def __eq__(self, other):
            self.calls.append("__eq__")
            return self.value == other

    custom_cap = CustomCap(1)
    for cap in (True, CustomInt(1), custom_cap):
        visited.clear()
        index = tr.build_index(str(tmp_path), max_depth=cap)
        assert visited == [".", "d1", "d1/d2", "d1/d2/d3"]
        assert index == expected
    assert set(custom_cap.calls) == {"__lt__"}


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
    # Round 2 (REVIEW #8): a/dup and b/dup share only the basename with
    # author/dup, so the tie stays unresolved and candidates are returned.
    _touch(tmp_path / "a" / "dup.png")
    _touch(tmp_path / "b" / "dup.png")
    missing = str(tmp_path / "author" / "dup.png")
    first = tr.plan_relink(str(tmp_path), [{"filepath": missing, "name": "dup"}])
    second = tr.plan_relink(str(tmp_path), [{"filepath": missing, "name": "dup"}])
    assert first == second
    assert missing in first["unresolved"]
    assert missing not in first["resolved"]
    assert first["candidates"][missing] == sorted(
        [str(tmp_path / "a" / "dup.png"), str(tmp_path / "b" / "dup.png")])


def test_relink_f8_longest_path_suffix_wins(tmp_path):
    # REVIEW #8: textures/albedo is the broken path's own suffix; an AO
    # map with the same basename must not win by lexicographic order.
    _touch(tmp_path / "archive" / "ao" / "Panel Ñ.PNG")
    _touch(tmp_path / "textures" / "albedo" / "Panel Ñ.PNG")
    broken = r"X:\archive_export\textures\albedo\Panel Ñ.PNG"
    plan = tr.plan_relink(str(tmp_path),
                          [{"filepath": broken, "name": "Panel Ñ.PNG"}])
    assert plan["resolved"][broken] == \
        str(tmp_path / "textures" / "albedo" / "Panel Ñ.PNG")
    assert plan["unresolved"] == []


def test_relink_f8_equal_suffix_tie_stays_unresolved_with_candidates(
        tmp_path):
    # REVIEW #8: both candidates share the same trailing suffix (b/).
    _touch(tmp_path / "x" / "b" / "Panel.png")
    _touch(tmp_path / "y" / "b" / "Panel.png")
    broken = r"X:\export\a\b\Panel.png"
    plan = tr.plan_relink(str(tmp_path),
                          [{"filepath": broken, "name": "Panel.png"}])
    assert plan["unresolved"] == [broken]
    assert broken not in plan["resolved"]
    assert plan["candidates"][broken] == sorted([
        str(tmp_path / "x" / "b" / "Panel.png"),
        str(tmp_path / "y" / "b" / "Panel.png")])


def test_relink_mut_extension_filter_is_respected(tmp_path):
    # Mutation killed: ignoring `extensions` would find the .tga through
    # the default list even when the caller restricted to .png.
    _touch(tmp_path / "textures" / "foo.tga")
    missing = str(tmp_path / "author" / "foo.tga")
    plan = tr.plan_relink(str(tmp_path),
                          [{"filepath": missing, "name": "foo"}],
                          extensions=[".png"])
    assert plan["resolved"] == {}
    assert plan["unresolved"] == [missing]


def test_relink_p2_17_non_object_images_are_an_error(tmp_path, capsys):
    # REVIEW #17: [42] is invalid input (CLI 1, API ValueError), never
    # a traceback.
    with pytest.raises(ValueError):
        tr.plan_relink(str(tmp_path), [42])
    images = tmp_path / "images.json"
    images.write_text(json.dumps([42]), encoding="utf-8")
    assert tr.main(["--model-folder", str(tmp_path),
                    "--images", str(images)]) == 1
    capsys.readouterr()


def test_relink_p2_17_root_that_is_a_file_is_an_error(tmp_path, capsys):
    # REVIEW #17: a regular file is not a model folder.
    a_file = _touch(tmp_path / "not_a_dir.png")
    with pytest.raises((FileNotFoundError, ValueError)):
        tr.plan_relink(str(a_file), [{"filepath": "x.png", "name": "x"}])
    images = tmp_path / "images.json"
    images.write_text(json.dumps([{"filepath": "x.png", "name": "x"}]),
                      encoding="utf-8")
    assert tr.main(["--model-folder", str(a_file),
                    "--images", str(images)]) == 1
    capsys.readouterr()


def test_relink_r3_10_non_string_filepath_or_name_is_a_clean_error(
        tmp_path, capsys):
    # Row 10 (round 3): a non-string filepath/name is bounded input error
    # (API ValueError, CLI exit 1), never a TypeError traceback.
    with pytest.raises(ValueError):
        tr.plan_relink(str(tmp_path),
                       [{"filepath": 42, "name": "Panel Ñ.PNG"}])
    with pytest.raises(ValueError):
        tr.plan_relink(str(tmp_path),
                       [{"filepath": "x/Panel.png", "name": 42}])
    images = tmp_path / "images.json"
    images.write_text(json.dumps([{"filepath": 42, "name": "Panel Ñ.PNG"}]),
                      encoding="utf-8")
    assert tr.main(["--model-folder", str(tmp_path),
                    "--images", str(images)]) == 1
    err = capsys.readouterr().err
    assert err.strip() and "Traceback" not in err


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


def test_pick_candidate_all_ties_mixed_separators_and_case():
    broken = tr._path_components(r"ref\Sac.DDS")
    candidates = [r"z\SAC.DDS", "a/sac.dds", r"m\Sac.dds"]

    assert tr._pick_candidate(candidates, broken) == (
        None,
        ["a/sac.dds", r"m\Sac.dds", r"z\SAC.DDS"],
    )


def test_pick_candidate_late_unique_winner_replaces_current_ties():
    broken = tr._path_components(r"a\b\foo.dds")
    candidates = ["x/foo.dds", "y/foo.dds", r"a\b\FOO.DDS", "z/foo.dds"]

    assert tr._pick_candidate(candidates, broken) == (
        candidates[2],
        [],
    )


def test_pick_candidate_duplicate_best_entries_are_preserved():
    broken = tr._path_components("z/dup.dds")
    candidates = ["z/dup.dds", "a/dup.dds", "z/dup.dds"]

    assert tr._pick_candidate(candidates, broken) == (
        None,
        ["z/dup.dds", "z/dup.dds"],
    )


def test_pick_candidate_empty_matches_builtin_max_error():
    try:
        max(())
    except Exception as exc:
        expected_type = type(exc)
        expected_message = str(exc)
    else:
        pytest.fail("max(()) did not raise")

    with pytest.raises(expected_type) as actual:
        tr._pick_candidate([], ["foo.dds"])

    assert str(actual.value) == expected_message


def test_pick_candidate_single_candidate_bypasses_scoring(monkeypatch):
    candidate = "Only/Path.DDS"
    calls = []

    def fail_if_scored(*args, **kwargs):
        calls.append((args, kwargs))
        raise AssertionError("single candidate must not be scored")

    monkeypatch.setattr(tr, "_trailing_suffix_len", fail_if_scored)

    winner, tied = tr._pick_candidate([candidate], ["ignored"])

    assert winner is candidate
    assert tied == []
    assert calls == []


def test_pick_candidate_scores_each_entry_once_in_original_order(monkeypatch):
    candidates = ["a/foo.dds", "b/foo.dds", "c/foo.dds", "a/foo.dds"]
    scores = {"a/foo.dds": 1, "b/foo.dds": 3, "c/foo.dds": 3}
    broken = ["x", "foo.dds"]
    calls = []

    def fake_score(candidate, broken_components):
        calls.append((candidate, tuple(broken_components)))
        return scores[candidate]

    monkeypatch.setattr(tr, "_trailing_suffix_len", fake_score)

    winner, tied = tr._pick_candidate(candidates, broken)

    assert calls == [(candidate, ("x", "foo.dds")) for candidate in candidates]
    assert winner is None
    assert tied == ["b/foo.dds", "c/foo.dds"]


def test_pick_candidate_malformed_entry_raises_and_stops_scoring(monkeypatch):
    candidates = ["a/foo.dds", "bad/foo.dds", "c/foo.dds"]
    calls = []

    def fake_score(candidate, broken_components):
        calls.append(candidate)
        if candidate == "bad/foo.dds":
            raise RuntimeError("malformed candidate")
        return 1

    monkeypatch.setattr(tr, "_trailing_suffix_len", fake_score)

    with pytest.raises(RuntimeError, match="malformed candidate"):
        tr._pick_candidate(candidates, ["foo.dds"])

    assert calls == ["a/foo.dds", "bad/foo.dds"]


def test_pick_candidate_mixed_separators_case_and_unicode():
    broken = tr._path_components(
        r"Textures\Characters/Équipement\Sac.DDS"
    )
    candidates = [
        "OTHER/ÉQUIPEMENT/SAC.DDS",
        r"textures\CHARACTERS\ÉQUIPEMENT\SAC.DDS",
    ]

    assert tr._pick_candidate(candidates, broken) == (
        candidates[1],
        [],
    )


def test_plan_relink_exact_output(tmp_path, monkeypatch):
    root = tmp_path / "root"
    root.mkdir()
    existing = tmp_path / "AlreadyThere.DDS"
    existing.write_text("")

    existing_path = str(existing)
    tie_path = str(tmp_path / "not-there" / "tie.dds")
    late_path = str(tmp_path / "not-there" / "a" / "b" / "late.dds")
    dup_path = str(tmp_path / "not-there" / "dup.dds")

    combined = {
        "by_name": {
            "tie.dds": ["z/tie.dds", "a/tie.dds"],
            "late.dds": ["x/late.dds", "y/late.dds", "a/b/late.dds"],
            "dup.dds": ["z/dup.dds", "z/dup.dds"],
        },
        "by_stem": {
            "stemonly": ["fallback/stemonly.dds"],
        },
    }

    monkeypatch.setattr(
        tr, "_search_roots", lambda root_path: [root_path]
    )
    monkeypatch.setattr(
        tr, "build_index", lambda *args, **kwargs: {}
    )
    monkeypatch.setattr(
        tr, "_merge_indexes", lambda indexes: combined
    )

    images = [
        {"filepath": existing_path, "name": "direct"},
        {"filepath": tie_path, "name": "tie"},
        {"filepath": late_path, "name": "late"},
        {"filepath": dup_path, "name": "dup"},
        {"filepath": "", "name": "some/stemonly.dds"},
        {"filepath": "", "name": "missing/nope.dds"},
    ]

    assert tr.plan_relink(root, images) == {
        "resolved": {
            existing_path: existing_path,
            late_path: "a/b/late.dds",
            "some/stemonly.dds": "fallback/stemonly.dds",
        },
        "unresolved": [tie_path, dup_path, "missing/nope.dds"],
        "candidates": {
            tie_path: ["a/tie.dds", "z/tie.dds"],
            dup_path: ["z/dup.dds", "z/dup.dds"],
        },
    }


@pytest.mark.parametrize("filename", [
    "photo.png", "PHOTO.PNG", "a.b.png", "photo..png", ".hidden",
    "photo.", "photo.png.", "sub/photo.png", "Panel Ñ.PNG", ".png",
])
def test_build_index_matches_runtime_pathlib_names(tmp_path, monkeypatch, filename):
    nested = tmp_path / "nested"
    monkeypatch.setattr(tr.os, "walk", lambda root: iter([(str(nested), [], [filename])]))
    file_path = Path(filename)
    expected_path = str(tmp_path / os.path.relpath(os.path.join(nested, filename), tmp_path))
    ext = file_path.suffix.lower()
    result = tr.build_index(tmp_path, extensions=[ext])
    assert result == {"by_name": {filename.lower(): [expected_path]},
                      "by_stem": {file_path.stem.lower(): [expected_path]}}


@pytest.mark.skipif(os.name != "nt", reason="Windows drive-relative paths")
def test_build_index_drive_relative_walk_name_keeps_nested_dir(tmp_path, monkeypatch):
    nested = tmp_path / "nested"
    drive = os.path.splitdrive(str(tmp_path))[0]
    filename = f"{drive}foo.png"
    monkeypatch.setattr(tr.os, "walk", lambda root: iter([(str(nested), [], [filename])]))
    expected_path = str(tmp_path / os.path.relpath(os.path.join(nested, filename), tmp_path))
    result = tr.build_index(tmp_path, extensions=[".png"])
    assert result == {"by_name": {filename.lower(): [expected_path]},
                      "by_stem": {Path(filename).stem.lower(): [expected_path]}}
    assert Path(expected_path).parent == nested


@pytest.mark.parametrize("extensions", [[".png"], [".png", "", "."]])
def test_build_index_preserves_order_for_mixed_names(tmp_path, monkeypatch, extensions):
    names = ["Z.PNG", "a.png", "z.png", "note.txt", ".hidden", "trail."]
    monkeypatch.setattr(tr.os, "walk", lambda root: iter([(str(tmp_path), [], names)]))
    expected_name = {}
    expected_stem = {}
    for name in names:
        if Path(name).suffix.lower() not in extensions:
            continue
        path = str(tmp_path / os.path.relpath(os.path.join(tmp_path, name), tmp_path))
        expected_name.setdefault(name.lower(), []).append(path)
        expected_stem.setdefault(Path(name).stem.lower(), []).append(path)
    result = tr.build_index(tmp_path, extensions=extensions)
    for got, expected in [(result["by_name"], expected_name), (result["by_stem"], expected_stem)]:
        assert list(got) == list(expected)
        assert got == {key: sorted(values) for key, values in expected.items()}

@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("", []),
        ("/", []),
        ("\\", []),
        ("/\\/", []),
        ("Decor/Lamp", ["decor", "lamp"]),
        ("Decor\\Lamp", ["decor", "lamp"]),
        ("Decor//Lamp\\\\Shade.png", ["decor", "lamp", "shade.png"]),
        ("\\Decor\\Lamp\\", ["decor", "lamp"]),
        ("./Decor/Lamp.png", [".", "decor", "lamp.png"]),
        ("..\\Decor\\Lamp.png", ["..", "decor", "lamp.png"]),
        ("\\\\server\\share\\Decor\\Lamp.png", ["server", "share", "decor", "lamp.png"]),
        ("//server/share/Decor/Lamp.png", ["server", "share", "decor", "lamp.png"]),
        ("D:Decor\\Lamp.PNG", ["d:decor", "lamp.png"]),
        ("M\u00d6BEL/\u00c9TAG\u00c8RE/Stra\u00dfe", ["m\u00f6bel", "\u00e9tag\u00e8re", "stra\u00dfe"]),
        ("\u0130/\u03a3/\u1e9e", ["i\u0307", "\u03c3", "\u00df"]),
        ("Lamp\uff0fShade\uff3cCord", ["lamp\uff0fshade\uff3ccord"]),
        (" Decor / Lamp ", [" decor ", " lamp "]),
    ],
)
def test_path_components_stock(raw, expected):
    assert tr._path_components(raw) == expected


class _RelinkHostileLowerResult(str):
    def lower(self):
        raise AssertionError("lower called twice")

    def replace(self, *args, **kwargs):
        raise AssertionError("replace called on a str subclass")

    def split(self, *args, **kwargs):
        raise AssertionError("split called on a str subclass")


def _relink_path_with_lower_result(result, calls):
    class LoweringStr(str):
        def lower(self):
            calls.append("lower")
            if isinstance(result, Exception):
                raise result
            return result

    class PathValue:
        def __str__(self):
            calls.append("str")
            return LoweringStr("ignored")

    return PathValue()


@pytest.mark.parametrize(
    "lowered, expected",
    [
        ("A/B\\C", ["A", "B", "C"]),
        (_RelinkHostileLowerResult("Planter\\Lamp/Shade"), ["Planter", "Lamp", "Shade"]),
    ],
)
def test_path_components_custom_str_and_lower_once(lowered, expected):
    calls = []
    assert tr._path_components(_relink_path_with_lower_result(lowered, calls)) == expected
    assert calls == ["str", "lower"]


@pytest.mark.parametrize("lowered", [b"A/B", ["A", "B"]], ids=["bytes", "list"])
def test_path_components_custom_lower_retains_regex_error(lowered):
    import re

    calls = []
    with pytest.raises(TypeError) as got:
        tr._path_components(_relink_path_with_lower_result(lowered, calls))
    assert calls == ["str", "lower"]
    with pytest.raises(TypeError) as want:
        re.split(r"[\\/]", lowered)
    assert got.value.args == want.value.args


def test_path_components_custom_lower_exception():
    calls = []
    with pytest.raises(RuntimeError, match="lower boom"):
        tr._path_components(_relink_path_with_lower_result(RuntimeError("lower boom"), calls))
    assert calls == ["str", "lower"]


def test_path_components_custom_str_exception():
    calls = []

    class PathValue:
        def __str__(self):
            calls.append("str")
            raise ValueError("str boom")

    with pytest.raises(ValueError, match="str boom"):
        tr._path_components(PathValue())
    assert calls == ["str"]
