#!/usr/bin/env python3
"""Contract tests for scripts/calm_normals.py (numpy + Pillow).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_calm_normals.py -q
"""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import calm_normals as cn  # noqa: E402

FLAT = (128, 128, 255)


def _img(array) -> Image.Image:
    return Image.fromarray(np.asarray(array, dtype=np.uint8), "RGB")


def _px(img: Image.Image):
    return np.asarray(img.convert("RGB")).astype(int)


def test_flat_map_is_unchanged():
    img = _img(np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1)))
    out = cn.calm_normals(img)
    assert (_px(out) == _px(img)).all()


def test_strong_spike_is_reduced_but_not_erased():
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))
    arr[8, 8] = (255, 128, 255)  # decoded xy = (1, ~0)
    out = _px(cn.calm_normals(_img(arr)))
    assert 140 < out[8, 8, 0] < 200       # smoothed, clamped, scaled
    assert out[0, 0, 0] == 128            # far field untouched


def test_detail_below_threshold_is_not_flattened():
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))
    # checkerboard with |xy| ~= 0.098 < threshold (0.2) on every texel.
    # Round 2 (REVIEW #6): X/Y survive exactly, but Z is always rebuilt
    # from X/Y, so B is 254 for these texels, not the copied 255.
    for y in range(16):
        for x in range(16):
            arr[y, x] = (140, 128, 255) if (x + y) % 2 else (116, 128, 255)
    out = _px(cn.calm_normals(_img(arr)))
    expected = _px(_img(arr))
    assert (out[:, :, 0] == expected[:, :, 0]).all()
    assert (out[:, :, 1] == expected[:, :, 1]).all()
    assert (out[:, :, 2] == 254).all()


def test_borders_do_not_wrap():
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))
    arr[:, 15] = (255, 128, 255)  # strong right edge; wrap would hit column 0
    out = _px(cn.calm_normals(_img(arr)))
    assert (out[:, 0] == np.array(FLAT)).all()
    assert (out[:, 15, 0] < 255).all()  # the strong edge itself is calmed


def test_output_normals_stay_unit_length_with_positive_z():
    rng = np.random.default_rng(7)
    arr = rng.integers(0, 256, size=(24, 24, 3), dtype=np.uint8)
    arr[:, :, 2] = 255
    out = _px(cn.calm_normals(_img(arr))).astype(np.float64)
    decoded = (out / 255.0) * 2.0 - 1.0
    lengths = np.sqrt((decoded ** 2).sum(axis=2))
    assert lengths.max() <= 1.0 + 2.0 / 255.0
    assert out[:, :, 2].min() >= 127  # rebuilt Z is never negative


def test_invalid_parameters_raise():
    img = _img(np.tile(np.array(FLAT, dtype=np.uint8), (8, 8, 1)))
    with pytest.raises(ValueError):
        cn.calm_normals(img, strength=1.5)
    with pytest.raises(ValueError):
        cn.calm_normals(img, limit=-0.1)
    with pytest.raises(ValueError):
        cn.calm_normals(img, threshold=-0.1)


def test_calm_f6_quiet_texels_always_rebuild_positive_z():
    # REVIEW #6: (128,127,128), (128,128,0) and (128,128,255) all have
    # quiet X/Y, so every B must be the rebuilt positive Z (255).
    img = _img(np.array([[(128, 127, 128), (128, 128, 0),
                          (128, 128, 255)]], dtype=np.uint8))
    out = _px(cn.calm_normals(img))
    assert list(out[0, 0]) == pytest.approx([128, 127, 255], abs=1)
    assert list(out[0, 1]) == pytest.approx([128, 128, 255], abs=1)
    assert list(out[0, 2]) == pytest.approx([128, 128, 255], abs=1)


def test_calm_mut_borders_use_reflect_not_wrap():
    # Mutation killed: with wrap, the strong column 0 leaks into the
    # smoothing of column 15 and its R rises from 153 to about 159.
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))
    arr[:, 0] = (255, 128, 255)
    arr[:, 15] = (200, 128, 255)
    out = _px(cn.calm_normals(_img(arr)))
    assert out[0, 15, 0] == pytest.approx(153, abs=2)


def test_calm_r3_11_nonfinite_threshold_and_limit_are_rejected():
    # Row 11 (round 3): NaN/inf are outside `threshold >= 0` / `limit >= 0`
    # (NaN comparisons are all false, so an explicit finiteness check is
    # required); rejection happens before any texel is written.
    img = _img(np.tile(np.array(FLAT, dtype=np.uint8), (4, 4, 1)))
    for kwargs in ({"threshold": float("nan")}, {"threshold": float("inf")},
                   {"limit": float("nan")}, {"limit": float("inf")}):
        with pytest.raises(ValueError):
            cn.calm_normals(img, **kwargs)


def test_calm_r3_11_cli_nan_threshold_fails_before_writing(tmp_path):
    # Row 11 (round 3), CLI: --threshold nan exits 1 and the pre-existing
    # output file keeps its bytes.
    src = tmp_path / "quiet.png"
    _img(np.array([[(115, 127, 254), (140, 127, 254)],
                   [(140, 127, 254), (115, 127, 254)]],
                  dtype=np.uint8)).save(src)
    dst = tmp_path / "result.png"
    dst.write_bytes(b"sentinel")
    assert cn.main(["--input", str(src), "--output", str(dst),
                    "--threshold", "nan"]) == 1
    assert dst.read_bytes() == b"sentinel"


def test_calm_f19_help_and_clear_error_without_dependencies(tmp_path):
    # REVIEW #19: same dependency contract as test_pbr_to_dayz.
    import os
    import subprocess
    blocker = tmp_path / "blockers"
    (blocker / "PIL").mkdir(parents=True)
    (blocker / "numpy.py").write_text(
        "raise ImportError('blocked numpy for test')\n", encoding="utf-8")
    (blocker / "PIL" / "__init__.py").write_text(
        "raise ImportError('blocked Pillow for test')\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(blocker))
    script = str(Path(__file__).resolve().parents[1]
                 / "scripts" / "calm_normals.py")
    help_run = subprocess.run([sys.executable, "-B", script, "--help"],
                              capture_output=True, text=True, env=env,
                              timeout=30)
    assert help_run.returncode == 0
    assert "usage" in help_run.stdout.lower()
    assert "Traceback" not in help_run.stderr
    work = subprocess.run([sys.executable, "-B", script, "--input", "x.png",
                           "--output", "y.png"],
                          capture_output=True, text=True, env=env, timeout=30)
    assert work.returncode == 1
    assert "Traceback" not in work.stderr
    assert "numpy" in work.stderr.lower() or "pillow" in work.stderr.lower()


def test_cli_roundtrip(tmp_path):
    src = tmp_path / "n.png"
    dst = tmp_path / "n_calm.png"
    _img(np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))).save(src)
    assert cn.main(["--input", str(src), "--output", str(dst)]) == 0
    assert _px(Image.open(dst)).shape == (16, 16, 3)
    assert cn.main(["--input", str(tmp_path / "nope.png"),
                    "--output", str(dst)]) == 1
