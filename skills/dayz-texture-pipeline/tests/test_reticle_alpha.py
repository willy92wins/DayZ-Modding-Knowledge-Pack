#!/usr/bin/env python3
"""Contract tests for scripts/reticle_alpha.py (numpy + Pillow).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_reticle_alpha.py -q
"""
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import reticle_alpha as ra  # noqa: E402

SIZE = 64


def _flat_light() -> Image.Image:
    img = Image.new("RGB", (40, 40), (255, 255, 255))
    px = img.load()
    for x in range(40):
        px[x, 20] = (0, 0, 0)  # dark horizontal line
    return img


def _flat_dark() -> Image.Image:
    img = Image.new("RGB", (40, 40), (0, 0, 0))
    px = img.load()
    for x in range(40):
        px[x, 20] = (255, 255, 255)  # bright line on dark ground
    return img


def _rgba(img: Image.Image):
    return np.asarray(img.convert("RGBA")).astype(int)


def test_dark_lines_on_light_ground_become_opaque():
    out = _rgba(ra.derive_reticle(_flat_light(), size=SIZE))
    centre = out[SIZE // 2, SIZE // 2]
    assert centre[3] >= 200 and centre[0] <= 16  # the line: opaque, near black
    clear = out[SIZE // 2 - 10, SIZE // 2]
    assert clear[3] == 0  # inside the circle, off the line: transparent


def test_bright_lines_on_dark_ground_become_opaque():
    out = _rgba(ra.derive_reticle(_flat_dark(), size=SIZE))
    centre = out[SIZE // 2, SIZE // 2]
    assert centre[3] >= 200 and centre[0] >= 200
    clear = out[SIZE // 2 - 10, SIZE // 2]
    assert clear[3] == 0


def test_outside_the_circle_is_black_and_opaque():
    out = _rgba(ra.derive_reticle(_flat_light(), size=SIZE))
    for corner in (out[0, 0], out[0, -1], out[-1, 0], out[-1, -1]):
        assert list(corner) == [0, 0, 0, 255]


def test_saturated_dot_keeps_its_colour_on_light_ground():
    img = Image.new("RGB", (40, 40), (255, 255, 255))
    px = img.load()
    for y in range(18, 23):
        for x in range(18, 23):
            px[x, y] = (255, 0, 0)
    out = _rgba(ra.derive_reticle(img, size=SIZE))
    centre = out[SIZE // 2, SIZE // 2]
    assert centre[3] >= 100
    assert centre[0] >= 200 and centre[1] <= 60  # still red, not forced grey


def test_real_alpha_is_used_as_is():
    img = Image.new("RGBA", (40, 40), (10, 20, 30, 0))
    px = img.load()
    for x in range(40):
        px[x, 20] = (10, 20, 30, 255)
    out = _rgba(ra.derive_reticle(img, size=SIZE))
    assert out[SIZE // 2, SIZE // 2][3] == 255
    assert out[SIZE // 2 - 10, SIZE // 2][3] == 0


def test_invalid_geometry_raises():
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=0)
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=SIZE, fill_fraction=0.0)
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=SIZE, fill_fraction=1.5)


def test_cli_roundtrip(tmp_path):
    src = tmp_path / "reticle.png"
    dst = tmp_path / "reticle_rgba.png"
    _flat_light().save(src)
    assert ra.main(["--input", str(src), "--output", str(dst),
                    "--size", "64"]) == 0
    assert Image.open(dst).size == (64, 64)
    assert ra.main(["--input", str(tmp_path / "nope.png"),
                    "--output", str(dst)]) == 1
