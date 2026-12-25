import os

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
