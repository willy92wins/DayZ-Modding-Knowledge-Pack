from __future__ import annotations

import importlib.util
from pathlib import Path

import pytest


_SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pbr_siblings.py"
_spec = importlib.util.spec_from_file_location("pbr_siblings_under_test", _SCRIPT)
assert _spec is not None and _spec.loader is not None
pbr = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pbr)


def baseline_resolve_siblings(color_path, *, max_rest=32):
    color_path = Path(color_path)
    folder = color_path.parent
    if not folder.is_dir():
        return {}

    stem = color_path.stem
    base_l = pbr._derive_base(stem.lower())

    claims = {}
    for candidate in folder.iterdir():
        if not candidate.is_file():
            continue
        if candidate.name == color_path.name:
            continue
        if candidate.suffix.lower() not in pbr.IMAGE_EXTENSIONS:
            continue

        candidate_l = candidate.stem.lower()
        if not candidate_l.startswith(base_l):
            continue
        rest_l = candidate_l[len(base_l):]
        if not (1 <= len(rest_l) <= max_rest):
            continue
        path = str(folder / candidate.name)

        if pbr.ORM_RE.match(rest_l):
            pbr._claim(claims, "ao", pbr.PRIORITY_PACKED_ORM, candidate.name, path, 0, False)
            pbr._claim(claims, "rough", pbr.PRIORITY_PACKED_ORM, candidate.name, path, 1, False)
            pbr._claim(claims, "metal", pbr.PRIORITY_PACKED_ORM, candidate.name, path, 2, False)
        elif pbr.MR_RE.match(rest_l):
            pbr._claim(claims, "rough", pbr.PRIORITY_PACKED_MR, candidate.name, path, 1, False)
            pbr._claim(claims, "metal", pbr.PRIORITY_PACKED_MR, candidate.name, path, 2, False)
        elif pbr.ROUGH_RE.match(rest_l) or pbr.ROUGH_LETTER_RE.match(rest_l):
            pbr._claim(claims, "rough", pbr.PRIORITY_SINGLE, candidate.name, path, -1, False)
        elif pbr.GLOSS_RE.match(rest_l) or pbr.GLOSS_LETTER_RE.match(rest_l):
            pbr._claim(claims, "gloss", pbr.PRIORITY_SINGLE, candidate.name, path, -1, True)
        elif pbr.METAL_RE.match(rest_l) or pbr.METAL_LETTER_RE.match(rest_l):
            pbr._claim(claims, "metal", pbr.PRIORITY_SINGLE, candidate.name, path, -1, False)
        elif pbr.AO_RE.match(rest_l):
            pbr._claim(claims, "ao", pbr.PRIORITY_SINGLE, candidate.name, path, -1, False)

    return {key: (rec[3], rec[4], rec[5]) for key, rec in claims.items()}


def write_files(folder: Path, *names: str) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    for name in names:
        (folder / name).write_bytes(b"x")


def test_synthetic_building_materials_packed_and_single_claims(tmp_path):
    write_files(
        tmp_path,
        "Wall_BaseColor.png",
        "Wall_ORM.png",
        "Wall_Roughness.png",
        "Wall_Metalness.png",
        "Wall_AO.png",
        "Wall_Gloss.png",
        "Other_Roughness.png",
    )
    result = pbr.resolve_siblings(tmp_path / "Wall_BaseColor.png")
    orm = str(tmp_path / "Wall_ORM.png")
    gloss = str(tmp_path / "Wall_Gloss.png")
    assert result == {
        "ao": (orm, 0, False),
        "rough": (orm, 1, False),
        "metal": (orm, 2, False),
        "gloss": (gloss, -1, True),
    }


def test_packed_claim_insertion_order(tmp_path):
    write_files(tmp_path, "Wall_BaseColor.png", "Wall_ORM.png")
    result = pbr.resolve_siblings(tmp_path / "Wall_BaseColor.png")
    assert list(result) == ["ao", "rough", "metal"]


def test_mr_precedence_and_single_channels(tmp_path):
    mr_dir = tmp_path / "mr"
    write_files(
        mr_dir,
        "Panel_BaseColor.png",
        "Panel_MR.png",
        "Panel_Roughness.png",
        "Panel_Metal.png",
        "Panel_AO.png",
    )
    mr = str(mr_dir / "Panel_MR.png")
    ao = str(mr_dir / "Panel_AO.png")
    assert pbr.resolve_siblings(mr_dir / "Panel_BaseColor.png") == {
        "rough": (mr, 1, False),
        "metal": (mr, 2, False),
        "ao": (ao, -1, False),
    }

    single_dir = tmp_path / "single"
    write_files(
        single_dir,
        "Trim_BaseColor.png",
        "Trim_Rough.png",
        "Trim_Glossiness.png",
        "Trim_M.png",
        "Trim_AO.png",
        "Trim_Roughness_extra.png",
    )
    assert pbr.resolve_siblings(single_dir / "Trim_BaseColor.png") == {
        "rough": (str(single_dir / "Trim_Rough.png"), -1, False),
        "gloss": (str(single_dir / "Trim_Glossiness.png"), -1, True),
        "metal": (str(single_dir / "Trim_M.png"), -1, False),
        "ao": (str(single_dir / "Trim_AO.png"), -1, False),
    }


def test_max_rest_and_unicode(tmp_path):
    long_dir = tmp_path / "long"
    write_files(long_dir, "Long_BaseColor.png", "Long_Rough_extra.png")
    target = long_dir / "Long_BaseColor.png"
    assert list(pbr.resolve_siblings(target)) == ["rough"]
    assert pbr.resolve_siblings(target, max_rest=6) == {}
    assert pbr.resolve_siblings(target, max_rest=0) == {}

    uni_dir = tmp_path / "uni"
    write_files(uni_dir, "Möbel_BaseColor.png", "MÖBEL_Roughness.png")
    assert pbr.resolve_siblings(uni_dir / "Möbel_BaseColor.png") == {
        "rough": (str(uni_dir / "MÖBEL_Roughness.png"), -1, False)
    }


REAL_PARITY_NAMES = (
    "Wall_BaseColor.png",
    "Wall_Roughness.png",
    "Wall_Rough.png",
    "Wall_R.PNG",
    "Wall_Glossiness.png",
    "Wall_Gloss.png",
    "Wall_G.PNG",
    "Wall_Metalness.png",
    "Wall_M.png",
    "Wall_AO.png",
    "Wall_Mixed_AO.png",
    "Wall_ORM.png",
    "Wall_ARM.png",
    "Wall_MR.png",
    "Wall_.png",
    "Wall_Roughness..png",
    "Wall_NoExt",
    "Other_Roughness.png",
)


def test_version_aware_parity_on_real_files(tmp_path):
    write_files(tmp_path, *REAL_PARITY_NAMES)
    for target_name in ("Wall_BaseColor.png", "Wall_Albedo.png", "Other_BaseColor.png"):
        target = tmp_path / target_name
        for max_rest in (0, 6, 32):
            new = pbr.resolve_siblings(target, max_rest=max_rest)
            baseline = baseline_resolve_siblings(target, max_rest=max_rest)
            assert new == baseline
            assert list(new) == list(baseline)


def test_version_aware_parity_on_edge_names(monkeypatch, tmp_path):
    names = (
        "Wall_BaseColor.png",
        "Wall_Roughness.",
        "Wall_Roughness ",
        "Wall_Roughness..",
        "Wall_Roughness..png",
        "Wall_Roughness.png.",
        "Wall_Rough.",
        "Wall_ORM.",
        "Wall_Gloss.",
        "Wall_M.",
        "Wall_AO.",
        "..png",
        "Wall_Rough..png",
    )
    folder = tmp_path
    candidates = [folder / name for name in names]
    calls = []

    def fake_iterdir(self):
        calls.append(self)
        return iter(candidates)

    monkeypatch.setattr(Path, "is_dir", lambda self: True)
    monkeypatch.setattr(Path, "is_file", lambda self: True)
    monkeypatch.setattr(Path, "iterdir", fake_iterdir)

    target = folder / "Wall_BaseColor.png"
    new = pbr.resolve_siblings(target)
    baseline = baseline_resolve_siblings(target)

    assert new == baseline
    assert list(new) == list(baseline)
    assert calls == [folder, folder]


def test_iterdir_error_propagates(monkeypatch, tmp_path):
    monkeypatch.setattr(Path, "is_dir", lambda self: True)

    def deny(self):
        raise PermissionError("denied")

    monkeypatch.setattr(Path, "iterdir", deny)
    with pytest.raises(PermissionError):
        pbr.resolve_siblings(tmp_path / "Wall_BaseColor.png")


def test_missing_folder_returns_empty(tmp_path):
    assert pbr.resolve_siblings(tmp_path / "missing" / "Wall_BaseColor.png") == {}


def test_symlink_parity_when_supported(tmp_path):
    write_files(tmp_path, "Wall_BaseColor.png")
    real = tmp_path / "payload.dat"
    real.write_bytes(b"x")
    link = tmp_path / "Wall_Roughness.png"
    try:
        link.symlink_to(real)
    except (OSError, NotImplementedError):
        pytest.skip("symlinks unavailable")

    target = tmp_path / "Wall_BaseColor.png"
    assert pbr.resolve_siblings(target) == baseline_resolve_siblings(target)
