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
    # Round 2 (REVIEW #7): real alpha is resampled with BILINEAR like
    # every other input, so the upscaled 1px line centre is ~210, not
    # the nearest-neighbour 255.
    assert out[SIZE // 2, SIZE // 2][3] == pytest.approx(210, abs=5)
    assert out[SIZE // 2 - 10, SIZE // 2][3] == 0


def test_invalid_geometry_raises():
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=0)
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=SIZE, fill_fraction=0.0)
    with pytest.raises(ValueError):
        ra.derive_reticle(_flat_light(), size=SIZE, fill_fraction=1.5)


def test_reticle_f7_one_pixel_line_survives_2048_to_1024():
    # REVIEW #7: a 1px red stroke must survive the production downscale;
    # bilinear gives alpha up to ~96 in the centre crop, nearest gives 0.
    img = Image.new("RGBA", (2048, 2048), (0, 0, 0, 0))
    px = img.load()
    for y in range(1000, 1048):
        px[1024, y] = (255, 0, 0, 255)
    out = ra.derive_reticle(img, size=1024, fill_fraction=1)
    alpha = _rgba(out)[:, :, 3]
    centre = alpha[496:528, 496:528]
    assert 30 <= int(centre.max()) <= 200


def test_reticle_f7_small_dot_uses_bilinear_not_nearest():
    # REVIEW #7 / contract probe: 8x8 one-dot to 4x4 keeps A~36 at the
    # centre under bilinear; nearest loses the dot entirely.
    img = Image.new("RGBA", (8, 8), (0, 0, 0, 0))
    img.putpixel((4, 4), (255, 0, 0, 255))
    out = _rgba(ra.derive_reticle(img, size=4, fill_fraction=1))
    assert out[2, 2][3] == pytest.approx(36, abs=6)


def test_reticle_f4_sixteen_bit_grey_is_scaled_not_saturated():
    # REVIEW #4: paper 65535 and mark 8192 (0.125) over the full 16-bit
    # range give the mark alpha ~222, never a saturated 0.
    img = Image.new("I;16", (5, 3), 65535)
    img.putpixel((2, 1), 8192)
    out = _rgba(ra.derive_reticle(img, size=5, fill_fraction=1))
    centre = out[2, 2]
    assert centre[3] == pytest.approx(222, abs=5)
    assert list(centre[:3]) == [0, 0, 0]  # neutral mark forced black


def test_reticle_mut_non_square_source_is_not_squashed():
    # Mutation killed: resizing to (new_width, new_width) stretches this
    # 40x20 layer over 64 rows instead of 32, moving its opaque middle
    # row from y=32 to y=48 and covering y=48 at all.
    img = Image.new("RGBA", (40, 20), (0, 0, 0, 0))
    px = img.load()
    for x in range(40):
        px[x, 10] = (255, 0, 0, 255)
    out = _rgba(ra.derive_reticle(img, size=64, fill_fraction=1))
    assert out[32, 32][3] >= 100
    assert out[48, 32][3] == 0


def test_reticle_f19_help_and_clear_error_without_dependencies(tmp_path):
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
                 / "scripts" / "reticle_alpha.py")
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


def _save_16bit_trns(tmp_path):
    # Safe on a second call: plain overwrite, no directory creation.
    src = tmp_path / "wide16.png"
    img = Image.new("I;16", (8, 8), 0)
    img.putpixel((4, 4), 8192)
    img.save(src, transparency=0)
    return src


def test_reticle_r3_02_16bit_trns_transparency_is_respected(tmp_path):
    # Row 02 (round 3): tRNS=0 is resolved against the original 16-bit
    # values before the 8-bit reduction: background 0 is transparent, the
    # 8192 mark is opaque grey 32. Helper called twice must not fail.
    src = _save_16bit_trns(tmp_path)
    src = _save_16bit_trns(tmp_path)
    with Image.open(src) as opened:
        assert opened.info.get("transparency") == 0
        out = _rgba(ra.derive_reticle(opened, size=8, fill_fraction=1))
    assert [int(v) for v in out[4, 4]] == pytest.approx(
        [32, 32, 32, 255], abs=2)
    assert out[3, 4][3] == 0  # neighbouring background stays transparent


def test_reticle_r3_02_16bit_trns_via_cli(tmp_path):
    # Row 02 (round 3), CLI surface of the same behaviour.
    src = _save_16bit_trns(tmp_path)
    dst = tmp_path / "reticle.png"
    assert ra.main(["--input", str(src), "--output", str(dst),
                    "--size", "8", "--fill-fraction", "1"]) == 0
    with Image.open(dst) as opened:
        assert list(opened.convert("RGBA").getpixel((4, 4))) == (
            pytest.approx([32, 32, 32, 255], abs=2))


def test_cli_roundtrip(tmp_path):
    src = tmp_path / "reticle.png"
    dst = tmp_path / "reticle_rgba.png"
    _flat_light().save(src)
    assert ra.main(["--input", str(src), "--output", str(dst),
                    "--size", "64"]) == 0
    assert Image.open(dst).size == (64, 64)
    assert ra.main(["--input", str(tmp_path / "nope.png"),
                    "--output", str(dst)]) == 1
