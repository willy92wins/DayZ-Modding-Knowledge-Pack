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
    # checkerboard with |xy| ~= 0.098 < threshold (0.2) on every texel
    for y in range(16):
        for x in range(16):
            arr[y, x] = (140, 128, 255) if (x + y) % 2 else (116, 128, 255)
    out = _px(cn.calm_normals(_img(arr)))
    assert (out == _px(_img(arr))).all()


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


def test_cli_roundtrip(tmp_path):
    src = tmp_path / "n.png"
    dst = tmp_path / "n_calm.png"
    _img(np.tile(np.array(FLAT, dtype=np.uint8), (16, 16, 1))).save(src)
    assert cn.main(["--input", str(src), "--output", str(dst)]) == 0
    assert _px(Image.open(dst)).shape == (16, 16, 3)
    assert cn.main(["--input", str(tmp_path / "nope.png"),
                    "--output", str(dst)]) == 1
