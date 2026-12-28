from pathlib import Path
import importlib.util
import warnings

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
from numpy.testing import assert_array_equal

_MOD_PATH = Path(__file__).resolve().parents[1] / "scripts" / "pbr_to_dayz.py"
_spec = importlib.util.spec_from_file_location("pbr_to_dayz_under_test", _MOD_PATH)
m = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(m)
m._load_dependencies()


def reference_normal(image, size):
    work = np.asarray(m._resized(image, size, "RGBA"), dtype=np.uint8).copy()
    if np.ptp(work[:, :, 0]) <= 2 and np.ptp(work[:, :, 3]) > 8:
        warnings.warn("the normal map keeps X in its alpha channel and nothing "
                      "in red; X taken from alpha", stacklevel=2)
        work[:, :, 0] = work[:, :, 3]
    return work[:, :, :3].copy()


def reference_packed(image, size):
    if m._is_wide(image):
        grey = m._grey(image, size)
        return np.repeat(grey[:, :, None], 3, axis=2)
    return np.asarray(m._resized(image, size, "RGB"), dtype=np.float64) / 255.0


def run(fn, image, size):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            out = fn(image, size)
        except Exception as exc:
            return "raise", (type(exc), str(exc)), [(w.category, str(w.message)) for w in caught]
        return "ok", out, [(w.category, str(w.message)) for w in caught]


def assert_parity(fn, ref, image, size, *, expected_warnings=0, dtype=None, contiguous=True):
    before = image.tobytes()
    a = run(fn, image, size)
    b = run(ref, image, size)
    assert a[0] == b[0] == "ok"
    assert a[2] == b[2]
    if expected_warnings is not None:
        assert len(a[2]) == expected_warnings
    out, exp = a[1], b[1]
    assert out.dtype == exp.dtype
    assert out.shape == exp.shape
    assert_array_equal(out, exp)
    assert out.flags.writeable
    if contiguous is None:
        assert out.flags.c_contiguous == exp.flags.c_contiguous
    else:
        assert out.flags.c_contiguous == contiguous
    if dtype is not None:
        assert out.dtype == dtype
    assert image.tobytes() == before
    return out


def assert_outcome_equal(fn, ref, image, size):
    a = run(fn, image, size)
    b = run(ref, image, size)
    assert a[0] == b[0]
    assert a[2] == b[2]
    if a[0] == "ok":
        assert a[1].dtype == b[1].dtype
        assert a[1].shape == b[1].shape
        assert_array_equal(a[1], b[1])
    else:
        assert a[1] == b[1]


def test_normal_natural():
    y, x = np.mgrid[0:6, 0:5]
    arr = np.dstack([
        ((x * 67 + y * 23) % 256).astype(np.uint8),
        ((x * 13 + y * 71) % 256).astype(np.uint8),
        ((x * 41 + y * 7) % 256).astype(np.uint8),
        ((x * 17 + y * 31) % 256).astype(np.uint8),
    ])
    img = Image.fromarray(arr, "RGBA")
    for size in [img.size, (1, 1), (9, 4), (4, 9)]:
        assert_parity(m._normal_rgb, reference_normal, img, size,
                      expected_warnings=0, dtype=np.uint8)


def test_normal_exact_thresholds():
    w, h = 32, 4
    for red_span, alpha_span, rescues in [
        (0, 0, False), (0, 8, False), (0, 9, True),
        (2, 8, False), (2, 9, True), (3, 9, False),
    ]:
        red = np.tile((10 + np.linspace(0, red_span, w, dtype=np.uint8))[None, :], (h, 1))
        alpha = np.tile((20 + np.linspace(0, alpha_span, w, dtype=np.uint8))[None, :], (h, 1))
        g = np.tile(np.arange(w, dtype=np.uint8) * 3, (h, 1))
        b = np.tile((np.arange(h, dtype=np.uint8) * 7)[:, None], (1, w))
        arr = np.dstack([red, g, b, alpha]).astype(np.uint8)
        img = Image.fromarray(arr, "RGBA")
        out = assert_parity(m._normal_rgb, reference_normal, img, img.size,
                            expected_warnings=1 if rescues else 0,
                            dtype=np.uint8)
        if rescues:
            assert_array_equal(out[:, :, 0], alpha)


def test_normal_all_256_bytes():
    vals = np.arange(256, dtype=np.uint8).reshape(16, 16)
    arr = np.stack([vals, np.roll(vals, 1, 0), np.roll(vals, 1, 1),
                    np.full_like(vals, 255)], axis=-1)
    img = Image.fromarray(arr, "RGBA")
    out = assert_parity(m._normal_rgb, reference_normal, img, img.size,
                        expected_warnings=0, dtype=np.uint8)
    assert_array_equal(out[..., 0], vals)


def test_packed_all_256_bytes():
    vals = np.arange(256, dtype=np.uint8).reshape(16, 16)
    arr = np.stack([vals, np.roll(vals, 1, 0), np.roll(vals, 1, 1)], axis=-1)
    img = Image.fromarray(arr, "RGB")
    out = assert_parity(m._packed, reference_packed, img, img.size,
                        expected_warnings=0, dtype=np.float64)
    assert_array_equal(out, arr.astype(np.float64) / 255.0)


def test_modes_and_resizes():
    y, x = np.mgrid[0:6, 0:5]
    base = Image.fromarray(np.dstack([
        ((x * 37 + y * 11) % 256).astype(np.uint8),
        ((x * 19 + y * 53) % 256).astype(np.uint8),
        ((x * 7 + y * 29) % 256).astype(np.uint8),
    ]), "RGB")
    for mode in ["1", "L", "LA", "RGB", "RGBA", "P", "CMYK", "F"]:
        img = base.convert(mode)
        for size in [img.size, (5, 7), (1, 1)]:
            assert_parity(m._normal_rgb, reference_normal, img, size,
                          expected_warnings=0, dtype=np.uint8)
            assert_parity(m._packed, reference_packed, img, size,
                          expected_warnings=0, dtype=np.float64)


@pytest.mark.parametrize("mode", ["I;16", "I"])
def test_packed_wide_unchanged(mode):
    img = Image.new(mode, (5, 2))
    img.putdata([0, 1, 255, 256, 65535, 10, 20, 300, 400, 5000])
    for size in [img.size, (3, 4)]:
        assert_parity(m._packed, reference_packed, img, size,
                      expected_warnings=0, contiguous=None)


def test_normal_rescue_warning_and_error_mode():
    arr = np.zeros((4, 8, 4), dtype=np.uint8)
    arr[..., 0] = 64
    arr[..., 1] = 128
    arr[..., 2] = 192
    arr[..., 3] = np.linspace(0, 255, 8, dtype=np.uint8)[None, :]
    img = Image.fromarray(arr, "RGBA")
    before = img.tobytes()
    with pytest.warns(UserWarning, match="X taken from alpha"):
        out = m._normal_rgb(img, img.size)
    assert_array_equal(out[..., 0], arr[..., 3])
    assert img.tobytes() == before
    with warnings.catch_warnings():
        warnings.simplefilter("error")
        with pytest.raises(UserWarning, match="X taken from alpha"):
            m._normal_rgb(img, img.size)
    assert img.tobytes() == before
    # RGBA resizing may change the red span through alpha-aware interpolation.
    assert_parity(m._normal_rgb, reference_normal, img, (5, 3),
                  expected_warnings=None, dtype=np.uint8)


def test_output_contract_and_input_immutability():
    y, x = np.mgrid[0:8, 0:8]
    arr = np.dstack([
        ((x * 23 + y * 5) % 256).astype(np.uint8),
        ((x * 7 + y * 31) % 256).astype(np.uint8),
        ((x * 19 + y * 13) % 256).astype(np.uint8),
    ])
    img = Image.fromarray(arr, "RGB")
    before = img.tobytes()

    n = m._normal_rgb(img, img.size)
    assert n.dtype == np.uint8
    assert n.flags.c_contiguous and n.flags.writeable
    assert not np.shares_memory(n, np.asarray(img))
    n[...] = 0
    assert img.tobytes() == before

    p = m._packed(img, img.size)
    assert p.dtype == np.float64
    assert p.flags.c_contiguous and p.flags.writeable
    assert not np.shares_memory(p, np.asarray(img))
    p[...] = 0
    assert img.tobytes() == before


def test_zero_size_and_error_parity():
    rgb = Image.new("RGB", (4, 4), (1, 2, 3))
    rgba = Image.new("RGBA", (4, 4), (1, 2, 3, 4))
    for size in [(0, 0), (0, 4), (4, 0), (-1, 4)]:
        assert_outcome_equal(m._normal_rgb, reference_normal, rgba, size)
        assert_outcome_equal(m._packed, reference_packed, rgb, size)
