#!/usr/bin/env python3
"""Contract tests for scripts/calm_normals.py (numpy + Pillow).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_calm_normals.py -q
"""
import math
import sys
from decimal import Decimal
from fractions import Fraction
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


def _scalar_reference(array, *, limit=0.35, strength=0.7, threshold=0.2):
    rgb = np.asarray(array, dtype=np.uint8)
    height, width = rgb.shape[:2]

    def reflect(index, size):
        if size == 1:
            return 0
        period = 2 * (size - 1)
        index %= period
        return index if index < size else period - index

    def encode(value):
        scaled = (value + 1.0) * 127.5
        if scaled < 0.0:
            scaled = 0.0
        elif scaled > 255.0:
            scaled = 255.0
        return int(round(scaled))

    out = np.empty((height, width, 3), dtype=np.uint8)
    for y in range(height):
        for x in range(width):
            x_orig = (2.0 * float(rgb[y, x, 0]) - 255.0) / 255.0
            y_orig = (2.0 * float(rgb[y, x, 1]) - 255.0) / 255.0
            quiet = math.sqrt(x_orig * x_orig + y_orig * y_orig) <= threshold
            if quiet:
                x_value = x_orig
                y_value = y_orig
            else:
                x_smooth = 0.0
                y_smooth = 0.0
                for row in (-1, 0, 1):
                    for col in (-1, 0, 1):
                        weight = 4.0 if row == 0 and col == 0 else 1.0
                        sy = reflect(y + row, height)
                        sx = reflect(x + col, width)
                        x_smooth += weight * (
                            (2.0 * float(rgb[sy, sx, 0]) - 255.0) / 255.0)
                        y_smooth += weight * (
                            (2.0 * float(rgb[sy, sx, 1]) - 255.0) / 255.0)
                x_smooth /= 12.0
                y_smooth /= 12.0
                length = math.sqrt(x_smooth * x_smooth + y_smooth * y_smooth)
                rescale = limit / length if length > limit else 1.0
                x_value = x_smooth * rescale * strength
                y_value = y_smooth * rescale * strength
            z_value = math.sqrt(
                max(1.0 - x_value * x_value - y_value * y_value, 0.0))
            out[y, x] = (encode(x_value), encode(y_value), encode(z_value))
    return out


def test_calm_quiet_image_skips_smoothing_and_rebuilds_z(monkeypatch):
    arr = np.tile(np.array((128, 128, 0), dtype=np.uint8), (8, 8, 1))
    source = arr.copy()

    def fail_smooth(*args, **kwargs):
        raise AssertionError("_smooth must not run for an all-quiet image")

    monkeypatch.setattr(cn, "_smooth", fail_smooth)
    out = _px(cn.calm_normals(_img(arr)))
    assert (arr == source).all()
    assert (out[:, :, 0] == 128).all()
    assert (out[:, :, 1] == 128).all()
    assert (out[:, :, 2] == 255).all()


def test_calm_mixed_image_smooths_and_matches_scalar_reference(monkeypatch):
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (8, 8, 1))
    arr[3, 3] = (255, 128, 255)
    arr[4, 4] = (0, 128, 255)

    calls = []
    real_smooth = cn._smooth

    def spy_smooth(np_module, channel):
        calls.append(channel.shape)
        return real_smooth(np_module, channel)

    monkeypatch.setattr(cn, "_smooth", spy_smooth)
    out = _px(cn.calm_normals(_img(arr), limit=0.1, strength=0.6))
    assert calls == [(8, 8), (8, 8)]
    assert (out == _scalar_reference(arr, limit=0.1, strength=0.6)).all()


def test_calm_empty_image_still_raises_smoothing_error():
    with pytest.raises(ValueError, match="empty axis"):
        cn.calm_normals(Image.new("RGB", (0, 0)))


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


def _original_calm_normals(image, *, limit=0.35, strength=0.7,
                           threshold=0.2):
    if not math.isfinite(limit) or limit < 0:
        raise ValueError("limit must be finite and >= 0")
    if not math.isfinite(strength) or not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be finite and in [0, 1]")
    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError("threshold must be finite and >= 0")
    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    red = rgb[:, :, 0]
    green = rgb[:, :, 1]
    x_orig = (2.0 * red - 255.0) / 255.0
    y_orig = (2.0 * green - 255.0) / 255.0
    length_orig = np.sqrt(x_orig * x_orig + y_orig * y_orig)
    quiet = length_orig <= threshold
    x_smooth = cn._smooth(np, x_orig)
    y_smooth = cn._smooth(np, y_orig)
    length_smooth = np.sqrt(x_smooth * x_smooth + y_smooth * y_smooth)
    rescale = np.ones_like(length_smooth)
    over = length_smooth > limit
    rescale[over] = limit / length_smooth[over]
    x_processed = x_smooth * rescale * strength
    y_processed = y_smooth * rescale * strength
    x_out = np.where(quiet, x_orig, x_processed)
    y_out = np.where(quiet, y_orig, y_processed)
    z_out = np.sqrt(np.clip(1.0 - x_out * x_out - y_out * y_out, 0.0, None))
    result = np.stack([cn._encode(np, x_out), cn._encode(np, y_out),
                       cn._encode(np, z_out)], axis=2)
    return Image.fromarray(result, "RGB")


def _outcome(func, image, **kwargs):
    try:
        return ("ok", _px(func(image, **kwargs)))
    except Exception as exc:  # noqa: BLE001
        return ("err", type(exc), str(exc))


def _assert_matches_original(image, **kwargs):
    expected = _outcome(_original_calm_normals, image, **kwargs)
    actual = _outcome(cn.calm_normals, image, **kwargs)
    assert actual[0] == expected[0]
    if expected[0] == "err":
        assert actual == expected
    else:
        assert (actual[1] == expected[1]).all()
    return expected


class _FloatSubclass(float):
    pass


@pytest.mark.parametrize("strength", [Decimal("0.7"), Fraction(7, 10)])
@pytest.mark.parametrize("mixed", [False, True])
def test_calm_quiet_mixed_decimal_fraction_errors_match_original(
        mixed, strength):
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (4, 4, 1))
    if mixed:
        arr[1, 1] = (255, 128, 255)
    outcome = _assert_matches_original(_img(arr), strength=strength)
    assert outcome[0] == "err"
    assert issubclass(outcome[1], TypeError)


@pytest.mark.parametrize("kwargs", [
    {"limit": np.float64(0.35), "strength": np.float64(0.7),
     "threshold": np.float64(0.2)},
    {"limit": np.float32(0.35), "strength": np.float32(0.7),
     "threshold": np.float32(0.2)},
    {"limit": 1, "strength": 1, "threshold": 0},
    {"limit": np.int64(1), "strength": np.int64(1),
     "threshold": np.int64(0)},
    {"limit": np.longdouble("0.350000000000000000001"),
     "strength": np.longdouble("0.699999999999999999999"),
     "threshold": np.longdouble("0.200000000000000000001")},
    {"strength": _FloatSubclass(0.7)},
])
@pytest.mark.parametrize("mixed", [False, True])
def test_calm_numpy_scalar_integer_and_float_subclass_match_original(
        mixed, kwargs):
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (4, 4, 1))
    if mixed:
        arr[1, 1] = (255, 128, 255)
    _assert_matches_original(_img(arr), **kwargs)


def _outcome_with_warning_policy(func, image, **kwargs):
    import warnings
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        with np.errstate(under="warn"):
            outcome = _outcome(func, image, **kwargs)
    return ([(item.category, str(item.message)) for item in caught],
            outcome)


class _ThresholdComparator:
    def __init__(self, value):
        self.value = value

    def __float__(self):
        return self.value

    def __lt__(self, other):
        return self.value < other

    def __ge__(self, other):
        return other <= self.value


@pytest.mark.parametrize("kwargs", [{"strength": 5e-324},
                                    {"limit": 5e-324}])
def test_calm_underflow_default_policy_matches_original(kwargs):
    arr = np.tile(np.array((128, 128, 0), dtype=np.uint8), (2, 2, 1))
    _assert_matches_original(_img(arr), **kwargs)
    out = _px(cn.calm_normals(_img(arr), **kwargs))
    expected = np.tile(np.array((128, 128, 255), dtype=int), (2, 2, 1))
    assert (out == expected).all()


@pytest.mark.parametrize("kwargs, message", [
    ({"strength": 5e-324}, "underflow encountered in multiply"),
    ({"limit": 5e-324}, "underflow encountered in divide"),
])
def test_calm_underflow_raise_policy_matches_original(kwargs, message):
    img = _img(np.tile(np.array((128, 128, 0), dtype=np.uint8), (2, 2, 1)))
    with np.errstate(under="raise"):
        for func in (_original_calm_normals, cn.calm_normals):
            with pytest.raises(FloatingPointError) as excinfo:
                func(img, **kwargs)
            assert str(excinfo.value) == message


@pytest.mark.parametrize("kwargs", [{"strength": 5e-324},
                                    {"limit": 5e-324}])
def test_calm_underflow_warn_policy_matches_original(kwargs):
    img = _img(np.tile(np.array((128, 128, 0), dtype=np.uint8), (2, 2, 1)))
    expected_warnings, expected = _outcome_with_warning_policy(
        _original_calm_normals, img, **kwargs)
    actual_warnings, actual = _outcome_with_warning_policy(
        cn.calm_normals, img, **kwargs)
    assert actual_warnings == expected_warnings
    assert actual[0] == expected[0] == "ok"
    assert (actual[1] == expected[1]).all()


def test_calm_quiet_extreme_z_clipping_with_threshold_two():
    arr = np.tile(np.array((255, 255, 0), dtype=np.uint8), (4, 4, 1))
    _assert_matches_original(_img(arr), threshold=2.0)
    out = _px(cn.calm_normals(_img(arr), threshold=2.0))
    expected = np.tile(np.array((255, 255, 128), dtype=int), (4, 4, 1))
    assert (out == expected).all()


def test_calm_input_pillow_bytes_unchanged_even_modifying_result():
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (4, 4, 1))
    arr[1, 1] = (255, 128, 255)
    img = _img(arr)
    before = img.tobytes()
    out = cn.calm_normals(img)
    assert img.tobytes() == before
    out.putpixel((0, 0), (1, 2, 3))
    assert img.tobytes() == before


@pytest.mark.parametrize("size", [(0, 4), (4, 0), (1, 8), (8, 1), (1, 1),
                                  (2, 1), (1, 2)])
def test_calm_empty_rectangular_and_thin_shapes_match_original(size):
    width, height = size
    if width and height:
        arr = np.tile(np.array(FLAT, dtype=np.uint8), (height, width, 1))
        arr[0, 0] = (255, 128, 255)
        arr[height - 1, width - 1] = (0, 128, 255)
        image = _img(arr)
    else:
        image = Image.new("RGB", size)
    expected = _assert_matches_original(image)
    if not (width and height):
        assert expected[0] == "err"


@pytest.mark.parametrize("mixed", [False, True])
def test_calm_custom_threshold_comparator_matches_original(mixed):
    arr = np.tile(np.array(FLAT, dtype=np.uint8), (4, 4, 1))
    if mixed:
        arr[1, 1] = (255, 128, 255)
    _assert_matches_original(_img(arr), threshold=_ThresholdComparator(0.2),
                             limit=0.1, strength=0.6)
