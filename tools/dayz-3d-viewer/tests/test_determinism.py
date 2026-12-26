import glob
import os
from pathlib import Path

import dayz_3d_viewer.pipeline as pipeline_module

from dayz_3d_viewer import (
    extract_geometry_for_viewer,
    generate_viewer_html,
    p3d_to_glb,
    run_pipeline,
)

from _support import make_memory_lod, make_triangle_lod, save_model


def test_glb_and_html_are_byte_identical_across_runs(tmp_path):
    model = save_model(
        tmp_path / "tri.p3d",
        [
            make_triangle_lod(selections={"Component01": {"points": [0], "faces": [0]}}),
            make_memory_lod(),
        ],
    )
    first_glb = tmp_path / "a.glb"
    second_glb = tmp_path / "b.glb"
    p3d_to_glb(str(model), str(first_glb))
    p3d_to_glb(str(model), str(second_glb))
    assert first_glb.read_bytes() == second_glb.read_bytes()

    geo = extract_geometry_for_viewer(str(model))
    first_html = generate_viewer_html(
        model_name="Synthetic", mode="embedded", geometry_data=geo
    )
    second_html = generate_viewer_html(
        model_name="Synthetic", mode="embedded", geometry_data=geo
    )
    assert first_html == second_html
    assert "timestamp" not in first_html.lower()


def test_pipeline_embedded_is_deterministic(tmp_path):
    model = save_model(tmp_path / "tri.p3d", [make_triangle_lod()])
    first = tmp_path / "out1"
    second = tmp_path / "out2"
    run_pipeline(str(model), output_dir=str(first), model_name="tri", mode="embedded")
    run_pipeline(str(model), output_dir=str(second), model_name="tri", mode="embedded")
    assert (first / "tri.glb").read_bytes() == (second / "tri.glb").read_bytes()
    assert (first / "tri_viewer.html").read_bytes() == (
        second / "tri_viewer.html"
    ).read_bytes()


def _norm_path(path):
    return os.path.normcase(os.path.abspath(str(path)))


def _pipeline_info(materials):
    def info(_p3d_path):
        return {
            "num_lods": 1,
            "lods": [{"textures": [], "materials": list(materials)}],
        }

    return info


def _stub_p3d_to_glb(**_kwargs):
    return None


def _record_rvmat_globs(monkeypatch):
    real_glob = pipeline_module.glob.glob
    rvmat_patterns = []

    def recording_glob(pattern, recursive=False):
        matches = real_glob(pattern, recursive=recursive)
        if pattern.endswith("*.rvmat"):
            rvmat_patterns.append(pattern)
            # Deterministic test-only order; the pipeline must preserve it.
            return sorted(matches, reverse=True)
        return matches

    monkeypatch.setattr(pipeline_module.glob, "glob", recording_glob)
    return rvmat_patterns


def _parsed_rvmat(filepath):
    return {
        "file": filepath,
        "stages": [{}],
        "textures": {},
        "is_emissive": False,
    }


def test_rvmat_index_lazy_first_success_and_glob_call_counts(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")

    rv0 = tmp_path / "rv0"
    rv1 = tmp_path / "rv1"
    (rv0 / "z").mkdir(parents=True)
    (rv0 / "a").mkdir(parents=True)
    (rv0 / "m").mkdir(parents=True)
    (rv0 / "bad").mkdir(parents=True)
    rv1.mkdir()

    z_dup = rv0 / "z" / "dup.rvmat"
    a_dup = rv0 / "a" / "dup.rvmat"
    m_other = rv0 / "m" / "other.rvmat"
    rv0_fallback = rv0 / "bad" / "fallback.rvmat"
    rv1_dup = rv1 / "dup.rvmat"
    only_late = rv1 / "only_late.rvmat"
    rv1_fallback = rv1 / "fallback.rvmat"
    for path in (
        z_dup,
        a_dup,
        m_other,
        rv0_fallback,
        rv1_dup,
        only_late,
        rv1_fallback,
    ):
        path.write_text("controlled", encoding="utf-8")

    rvmat_globs = _record_rvmat_globs(monkeypatch)
    parse_calls = []

    def controlled_parse(filepath):
        parse_calls.append(filepath)
        if os.path.basename(os.path.dirname(filepath)).lower() in {"z", "bad"}:
            raise ValueError("controlled failure")
        return _parsed_rvmat(filepath)

    monkeypatch.setattr(pipeline_module, "parse_rvmat", controlled_parse)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module,
        "p3d_info",
        _pipeline_info(
            [
                "dup.rvmat",
                "other.rvmat",
                "fallback.rvmat",
                "only_late.rvmat",
                "missing.rvmat",
            ]
        ),
    )

    result = run_pipeline(
        str(model),
        rvmat_dirs=[str(rv0), str(rv0), str(rv1)],
        output_dir=str(tmp_path / "out"),
        model_name="model",
        generate_viewer=False,
    )

    rv0_pattern = os.path.join(str(rv0), "**", "*.rvmat")
    rv1_pattern = os.path.join(str(rv1), "**", "*.rvmat")
    model_pattern = os.path.join(str(model_dir), "**", "*.rvmat")
    assert rvmat_globs == [
        rv0_pattern,
        rv0_pattern,
        rv1_pattern,
        model_pattern,
    ]

    normalized_parse_calls = [_norm_path(p) for p in parse_calls]
    dup_calls = [
        _norm_path(p)
        for p in parse_calls
        if os.path.basename(p).lower() == "dup.rvmat"
    ]
    assert dup_calls == [_norm_path(z_dup), _norm_path(a_dup)]
    fallback_calls = [
        _norm_path(p)
        for p in parse_calls
        if os.path.basename(p).lower() == "fallback.rvmat"
    ]
    assert fallback_calls == [
        _norm_path(rv0_fallback),
        _norm_path(rv0_fallback),
        _norm_path(rv1_fallback),
    ]
    assert _norm_path(rv1_dup) not in normalized_parse_calls
    assert _norm_path(only_late) in normalized_parse_calls
    assert _norm_path(m_other) in normalized_parse_calls

    parsed_stems = {
        os.path.splitext(os.path.basename(parsed["file"]))[0].lower()
        for parsed in result["parsed_rvmats"]
    }
    assert parsed_stems == {"dup", "other", "fallback", "only_late"}
    assert result["errors"].count(
        "RVMAT parse failed: dup.rvmat: controlled failure"
    ) == 1
    assert result["errors"].count(
        "RVMAT parse failed: fallback.rvmat: controlled failure"
    ) == 2
    assert len(result["errors"]) == 3


def test_no_material_refs_does_not_scan_rvmat_dirs(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")
    rv = tmp_path / "rv"
    rv.mkdir()
    (rv / "unused.rvmat").write_text("controlled", encoding="utf-8")

    rvmat_globs = _record_rvmat_globs(monkeypatch)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(pipeline_module, "p3d_info", _pipeline_info([]))

    result = run_pipeline(
        str(model),
        rvmat_dirs=[str(rv)],
        output_dir=str(tmp_path / "out"),
        model_name="model",
        generate_viewer=False,
    )

    assert rvmat_globs == []
    assert result["parsed_rvmats"] == []
    assert result["errors"] == []


def test_rvmat_index_is_per_invocation_not_global(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")
    rv = tmp_path / "rv"
    rv.mkdir()
    a_rvmat = rv / "a.rvmat"
    a_rvmat.write_text("controlled", encoding="utf-8")

    rvmat_globs = _record_rvmat_globs(monkeypatch)
    monkeypatch.setattr(pipeline_module, "parse_rvmat", _parsed_rvmat)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(pipeline_module, "p3d_info", _pipeline_info(["a.rvmat"]))

    first = run_pipeline(
        str(model),
        rvmat_dirs=[str(rv)],
        output_dir=str(tmp_path / "out1"),
        model_name="model",
        generate_viewer=False,
    )
    rv_pattern = os.path.join(str(rv), "**", "*.rvmat")
    assert rvmat_globs == [rv_pattern]

    b_rvmat = rv / "b.rvmat"
    b_rvmat.write_text("controlled", encoding="utf-8")
    monkeypatch.setattr(
        pipeline_module, "p3d_info", _pipeline_info(["a.rvmat", "b.rvmat"])
    )
    second = run_pipeline(
        str(model),
        rvmat_dirs=[str(rv)],
        output_dir=str(tmp_path / "out2"),
        model_name="model",
        generate_viewer=False,
    )

    assert rvmat_globs == [rv_pattern, rv_pattern]
    assert {
        os.path.splitext(os.path.basename(parsed["file"]))[0].lower()
        for parsed in first["parsed_rvmats"]
    } == {"a"}
    assert {
        os.path.splitext(os.path.basename(parsed["file"]))[0].lower()
        for parsed in second["parsed_rvmats"]
    } == {"a", "b"}
    model_pattern = os.path.join(str(model_dir), "**", "*.rvmat")
    assert model_pattern not in rvmat_globs

def test_single_material_reference_uses_short_circuit_scan(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")

    rv0 = tmp_path / "rv0"
    rv1 = tmp_path / "rv1"
    (rv0 / "z").mkdir(parents=True)
    (rv0 / "a").mkdir(parents=True)
    (rv0 / "0").mkdir(parents=True)
    rv1.mkdir()

    early_fail = rv0 / "z" / "target.rvmat"
    fallback = rv0 / "a" / "target.rvmat"
    unseen_same_dir = rv0 / "0" / "unseen.rvmat"
    unseen_other_dir = rv1 / "target.rvmat"
    for path in (early_fail, fallback, unseen_same_dir, unseen_other_dir):
        path.write_text("controlled", encoding="utf-8")

    rvmat_globs = _record_rvmat_globs(monkeypatch)
    parse_calls = []

    def controlled_parse(filepath):
        parse_calls.append(filepath)
        if _norm_path(filepath) == _norm_path(early_fail):
            raise ValueError("controlled early failure")
        return _parsed_rvmat(filepath)

    monkeypatch.setattr(pipeline_module, "parse_rvmat", controlled_parse)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module, "p3d_info", _pipeline_info(["target.rvmat"])
    )

    real_path = pipeline_module.Path
    stem_paths = []

    class RecordingPath:
        def __init__(self, *args, **kwargs):
            self._path = real_path(*args, **kwargs)

        @property
        def stem(self):
            if str(self._path).lower().endswith(".rvmat"):
                stem_paths.append(_norm_path(self._path))
            return self._path.stem

        @property
        def name(self):
            return self._path.name

    monkeypatch.setattr(pipeline_module, "Path", RecordingPath)

    result = run_pipeline(
        str(model),
        rvmat_dirs=[str(rv0), str(rv1)],
        output_dir=str(tmp_path / "out"),
        model_name="model",
        generate_viewer=False,
    )

    rv0_pattern = os.path.join(str(rv0), "**", "*.rvmat")
    assert rvmat_globs == [rv0_pattern]
    assert [_norm_path(p) for p in parse_calls] == [
        _norm_path(early_fail),
        _norm_path(fallback),
    ]
    assert stem_paths == [_norm_path(early_fail), _norm_path(fallback)]
    assert len(result["parsed_rvmats"]) == 1
    assert _norm_path(result["parsed_rvmats"][0]["file"]) == _norm_path(fallback)
    assert result["errors"] == [
        "RVMAT parse failed: target.rvmat: controlled early failure"
    ]


def _touch_texture(path, payload=b""):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(payload)


def _baseline_texture_map(texture_dirs):
    available_files = {}
    for tex_dir in texture_dirs:
        for ext in ("*.paa", "*.pac", "*.png", "*.jpg", "*.tga"):
            for filepath in glob.glob(os.path.join(tex_dir, "**", ext), recursive=True):
                available_files[Path(filepath).stem.lower()] = filepath
    return available_files


def _fast_texture_map(texture_dirs):
    available_files = {}
    for tex_dir in texture_dirs:
        buckets = pipeline_module._collect_texture_files(tex_dir)
        assert buckets is not None
        for matches in buckets:
            for filepath in matches:
                available_files[Path(filepath).stem.lower()] = filepath
    return available_files


def _pipeline_texture_info(textures):
    def info(_p3d_path):
        return {
            "num_lods": 1,
            "lods": [{"textures": list(textures), "materials": []}],
        }

    return info


def _make_supported_texture_tree(tmp_path):
    root0 = tmp_path / "root0"
    root1 = tmp_path / "root1"
    (root0 / "nested" / "deeper").mkdir(parents=True)
    (root0 / "empty_dir").mkdir()
    root1.mkdir()
    _touch_texture(root0 / "foo.paa", b"foo-paa")
    _touch_texture(root0 / "foo.pac", b"foo-pac")
    _touch_texture(root0 / "foo.png", b"foo-png")
    _touch_texture(root0 / "foo.jpg", b"foo-jpg")
    _touch_texture(root0 / "foo.tga", b"foo-tga")
    _touch_texture(root0 / "same.paa", b"same-root-paa")
    _touch_texture(root0 / "same.tga", b"same-root-tga")
    _touch_texture(root0 / "nested" / "deeper" / "same.paa", b"same-deep-paa")
    _touch_texture(root0 / "deep.paa", b"deep-root")
    _touch_texture(root0 / "nested" / "deeper" / "deep.paa", b"deep-deep")
    _touch_texture(root0 / "rootwin.tga", b"rootwin-root0")
    _touch_texture(root1 / "rootwin.paa", b"rootwin-root1")
    _touch_texture(root0 / "cross.tga", b"cross-root0-tga")
    _touch_texture(root0 / "cross.paa", b"cross-root0-paa")
    _touch_texture(root1 / "cross.paa", b"cross-root1-paa")
    _touch_texture(root1 / "cross.tga", b"cross-root1-tga")
    _touch_texture(root0 / ".hidden.paa", b"hidden")
    _touch_texture(root0 / ".hidden_dir" / "secret.paa", b"secret")
    _touch_texture(root0 / "extdir.paa" / "inside.paa", b"inside")
    _touch_texture(root0 / "CaseUnique.PAA", b"case")
    _touch_texture(root0 / "jpg_only.jpg", b"jpg")
    _touch_texture(root0 / "tga_only.tga", b"tga")
    _touch_texture(root1 / "png_only.png", b"png")
    _touch_texture(root1 / "paa_only.paa", b"paa")
    return root0, root1


def test_texture_inventory_single_pass_matches_glob_map_and_work_count(tmp_path, monkeypatch):
    root0, root1 = _make_supported_texture_tree(tmp_path)
    dirs = [str(root0), str(root0), str(root1)]
    baseline = _baseline_texture_map(dirs)

    real_scandir = os.scandir
    calls = []

    def counting_scandir(path, *args, **kwargs):
        calls.append(os.fspath(path))
        return real_scandir(path, *args, **kwargs)

    monkeypatch.setattr(pipeline_module.os, "scandir", counting_scandir)
    fast = _fast_texture_map(dirs)
    assert fast == baseline
    assert len(calls) == 11  # root0 twice (5 dirs each) + root1 (1 dir)
    assert sorted(calls) == sorted(
        [
            str(root0),
            str(root0 / "nested"),
            str(root0 / "nested" / "deeper"),
            str(root0 / "empty_dir"),
            str(root0 / "extdir.paa"),
            str(root0),
            str(root0 / "nested"),
            str(root0 / "nested" / "deeper"),
            str(root0 / "empty_dir"),
            str(root0 / "extdir.paa"),
            str(root1),
        ]
    )
    assert fast["foo"] == str(root0 / "foo.tga")
    assert fast["same"] == str(root0 / "same.tga")
    assert fast["deep"] == str(root0 / "nested" / "deeper" / "deep.paa")
    assert fast["rootwin"] == str(root1 / "rootwin.paa")
    assert fast["cross"] == str(root1 / "cross.tga")
    assert fast["extdir"] == str(root0 / "extdir.paa")
    assert fast["inside"] == str(root0 / "extdir.paa" / "inside.paa")
    assert "hidden" not in fast and "secret" not in fast
    if os.path.normcase("A") == "a":
        assert fast["caseunique"] == str(root0 / "CaseUnique.PAA")
    else:
        assert "caseunique" not in fast


def test_texture_inventory_selected_sources_and_jpg_tga_behavior(tmp_path, monkeypatch):
    root0, root1 = _make_supported_texture_tree(tmp_path)
    model = root0 / "model.p3d"
    model.write_bytes(b"")
    refs = [
        "textures\\foo.paa",
        "same.paa",
        "deep.paa",
        "cross.paa",
        "rootwin.tga",
        "jpg_only.jpg",
        "tga_only.tga",
        "png_only.png",
        "paa_only.paa",
        "inside.paa",
        "CaseUnique.PAA",
        "missing.paa",
    ]
    dirs = [str(root0), str(root0), str(root1)]
    baseline = _baseline_texture_map(dirs)
    out_dir = tmp_path / "out"
    converted = []
    copied = []
    captured = {}

    def fake_convert(src, png_out, verbose=False):
        converted.append((_norm_path(src), _norm_path(png_out)))
        Path(png_out).write_bytes(b"converted")

    real_copyfile = pipeline_module.shutil.copyfile

    def recording_copyfile(src, dst, *args, **kwargs):
        copied.append((_norm_path(src), _norm_path(dst)))
        return real_copyfile(src, dst, *args, **kwargs)

    def capture_glb(**kwargs):
        captured["texture_map"] = dict(kwargs["texture_map"])

    monkeypatch.setattr(pipeline_module, "convert_paa_to_png", fake_convert)
    monkeypatch.setattr(pipeline_module.shutil, "copyfile", recording_copyfile)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", capture_glb)
    monkeypatch.setattr(pipeline_module, "p3d_info", _pipeline_texture_info(refs))

    result = run_pipeline(
        str(model),
        texture_dirs=dirs,
        output_dir=str(out_dir),
        model_name="model",
        generate_viewer=False,
    )

    expected_converted = set()
    expected_copied = set()
    expected_map = {}
    for ref in refs:
        stem = os.path.splitext(os.path.basename(ref.replace("\\", "/")))[0].lower()
        if stem not in baseline:
            continue
        src = baseline[stem]
        png_out = _norm_path(out_dir / "textures" / (stem + ".png"))
        if src.lower().endswith((".paa", ".pac")):
            expected_converted.add((_norm_path(src), png_out))
            expected_map[stem] = png_out
        elif src.lower().endswith(".png"):
            expected_copied.add((_norm_path(src), png_out))
            expected_map[stem] = png_out

    assert set(converted) == expected_converted
    assert set(copied) == expected_copied
    assert {k: _norm_path(v) for k, v in captured["texture_map"].items()} == expected_map
    assert len(result["converted_textures"]) == len(expected_map)
    assert result["errors"] == []
    assert baseline["foo"] == str(root0 / "foo.tga")
    assert "foo" not in expected_map
    assert baseline["same"] == str(root0 / "same.tga")
    assert "same" not in expected_map
    assert baseline["cross"] == str(root1 / "cross.tga")
    assert "cross" not in expected_map
    assert baseline["rootwin"] == str(root1 / "rootwin.paa")
    assert _norm_path(root1 / "rootwin.paa") in {src for src, _dst in expected_converted}
    assert baseline["deep"] == str(root0 / "nested" / "deeper" / "deep.paa")
    assert _norm_path(root0 / "nested" / "deeper" / "deep.paa") in {
        src for src, _dst in expected_converted
    }
    assert _norm_path(root1 / "png_only.png") in {src for src, _dst in expected_copied}
    assert (out_dir / "textures" / "png_only.png").read_bytes() == (
        root1 / "png_only.png"
    ).read_bytes()


def test_texture_inventory_fallback_preserves_meta_missing_and_symlink_roots(
    tmp_path, monkeypatch
):
    meta_root = tmp_path / "tex[1]"
    expanded_root = tmp_path / "tex1"
    meta_root.mkdir()
    expanded_root.mkdir()
    _touch_texture(meta_root / "literal.paa", b"literal")
    _touch_texture(expanded_root / "expanded.paa", b"expanded")

    assert pipeline_module._collect_texture_files(str(meta_root)) is None
    baseline = _baseline_texture_map([str(meta_root)])
    assert set(baseline) == {"expanded"}
    assert baseline["expanded"] == str(expanded_root / "expanded.paa")

    missing_root = tmp_path / "missing"
    assert pipeline_module._collect_texture_files(str(missing_root)) is None
    assert _baseline_texture_map([str(missing_root)]) == {}

    real_root = tmp_path / "real_root"
    linked_root = tmp_path / "linked_root"
    real_root.mkdir()
    _touch_texture(real_root / "linked.paa", b"linked")
    try:
        linked_root.symlink_to(real_root, target_is_directory=True)
    except (OSError, NotImplementedError):
        linked_root = None
    if linked_root is not None:
        assert pipeline_module._collect_texture_files(str(linked_root)) is None

    model = meta_root / "model.p3d"
    model.write_bytes(b"")
    converted = []

    def fake_convert(src, png_out, verbose=False):
        converted.append(_norm_path(src))
        Path(png_out).write_bytes(b"converted")

    monkeypatch.setattr(pipeline_module, "convert_paa_to_png", fake_convert)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module,
        "p3d_info",
        _pipeline_texture_info(["literal.paa", "expanded.paa"]),
    )
    result = run_pipeline(
        str(model),
        texture_dirs=[str(meta_root)],
        output_dir=str(tmp_path / "out_meta"),
        model_name="model",
        generate_viewer=False,
    )
    assert converted == [_norm_path(expanded_root / "expanded.paa")]
    assert result["errors"] == []


def test_texture_inventory_is_per_invocation_not_cached(tmp_path, monkeypatch):
    root = tmp_path / "textures"
    root.mkdir()
    _touch_texture(root / "first.paa", b"first")
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")
    converted = []

    def fake_convert(src, png_out, verbose=False):
        converted.append(_norm_path(src))
        Path(png_out).write_bytes(b"converted")

    monkeypatch.setattr(pipeline_module, "convert_paa_to_png", fake_convert)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module,
        "p3d_info",
        _pipeline_texture_info(["first.paa", "second.paa"]),
    )

    run_pipeline(
        str(model),
        texture_dirs=[str(root)],
        output_dir=str(tmp_path / "out1"),
        model_name="model",
        generate_viewer=False,
    )
    assert set(converted) == {_norm_path(root / "first.paa")}

    _touch_texture(root / "second.paa", b"second")
    converted.clear()
    run_pipeline(
        str(model),
        texture_dirs=[str(root)],
        output_dir=str(tmp_path / "out2"),
        model_name="model",
        generate_viewer=False,
    )
    assert set(converted) == {
        _norm_path(root / "first.paa"),
        _norm_path(root / "second.paa"),
    }


def _baseline_texture_buckets(texture_dir):
    return [
        glob.glob(os.path.join(texture_dir, "**", ext), recursive=True)
        for ext in ("*.paa", "*.pac", "*.png", "*.jpg", "*.tga")
    ]


def test_texture_inventory_fast_buckets_match_glob_order_with_sibling_collision(tmp_path):
    root = tmp_path / "textures"
    _touch_texture(root / "a" / "shared.paa", b"a-paa")
    _touch_texture(root / "b" / "shared.paa", b"b-paa")
    _touch_texture(root / "a" / "shared.tga", b"a-tga")
    _touch_texture(root / "b" / "shared.tga", b"b-tga")

    buckets = pipeline_module._collect_texture_files(str(root))

    assert buckets is not None
    assert buckets == _baseline_texture_buckets(str(root))
    assert len(buckets[0]) == 2
    assert len(buckets[4]) == 2
    assert {Path(path).parent.name for path in buckets[0]} == {"a", "b"}
    assert {Path(path).parent.name for path in buckets[4]} == {"a", "b"}


def test_texture_inventory_raw_paths_match_legacy_glob_for_trailing_separators(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")
    root = tmp_path / "textures"
    _touch_texture(root / "direct.paa", b"direct")
    _touch_texture(root / "nested" / "deep.paa", b"deep")

    suffix_forms = [os.sep * 2]
    if os.altsep is not None:
        suffix_forms.append(os.altsep)
        suffix_forms.append(os.altsep + os.sep)

    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module,
        "p3d_info",
        _pipeline_texture_info(["direct.paa", "deep.paa"]),
    )

    for index, suffix in enumerate(suffix_forms):
        raw_root = str(root) + suffix
        baseline = _baseline_texture_map([raw_root])
        captured = []

        def fake_convert(src, png_out, verbose=False):
            captured.append(src)
            Path(png_out).write_bytes(b"converted")

        monkeypatch.setattr(pipeline_module, "convert_paa_to_png", fake_convert)
        result = run_pipeline(
            str(model),
            texture_dirs=[raw_root],
            output_dir=str(tmp_path / f"out{index}"),
            model_name="model",
            generate_viewer=False,
        )

        assert set(captured) == {baseline["direct"], baseline["deep"]}
        assert result["errors"] == []


def test_texture_inventory_partial_scan_error_falls_back_to_glob(tmp_path, monkeypatch):
    model_dir = tmp_path / "model"
    model_dir.mkdir()
    model = model_dir / "model.p3d"
    model.write_bytes(b"")
    root = tmp_path / "textures"
    _touch_texture(root / "direct.paa", b"direct")
    _touch_texture(root / "nested" / "deep.paa", b"deep")
    baseline = _baseline_texture_map([str(root)])

    real_scandir = os.scandir
    blocked = _norm_path(root / "nested")
    failures = []

    def failing_scandir(path, *args, **kwargs):
        if not failures and _norm_path(path) == blocked:
            failures.append(os.fspath(path))
            raise PermissionError("controlled partial scan failure")
        return real_scandir(path, *args, **kwargs)

    monkeypatch.setattr(pipeline_module.os, "scandir", failing_scandir)
    captured = []

    def fake_convert(src, png_out, verbose=False):
        captured.append(src)
        Path(png_out).write_bytes(b"converted")

    monkeypatch.setattr(pipeline_module, "convert_paa_to_png", fake_convert)
    monkeypatch.setattr(pipeline_module, "p3d_to_glb", _stub_p3d_to_glb)
    monkeypatch.setattr(
        pipeline_module,
        "p3d_info",
        _pipeline_texture_info(["direct.paa", "deep.paa"]),
    )

    result = run_pipeline(
        str(model),
        texture_dirs=[str(root)],
        output_dir=str(tmp_path / "out"),
        model_name="model",
        generate_viewer=False,
    )

    assert len(failures) == 1
    assert set(captured) == {baseline["direct"], baseline["deep"]}
    assert result["errors"] == []
