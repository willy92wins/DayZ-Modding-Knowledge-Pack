import inspect
import pathlib
import warnings

import sys
import pytest

np = pytest.importorskip("numpy")
pytest.importorskip("PIL.Image")
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "scripts"))
import pbr_to_dayz

pbr_to_dayz._load_dependencies()
_with_blue = pbr_to_dayz._with_blue


class _SubArray(np.ndarray):
    pass


def _reference_with_blue(normal_rgb):
    slopes = normal_rgb[:, :, :2] / 127.5 - 1.0
    blue = np.rint((np.sqrt(np.clip(1.0 - (slopes ** 2).sum(-1), 0.0, 1.0))
                    + 1.0) * 127.5)
    off = np.abs(normal_rgb[:, :, 2] - blue)
    flat = max(np.ptp(normal_rgb[:, :, 0]), np.ptp(normal_rgb[:, :, 1])) <= 8
    constant = np.ptp(normal_rgb[:, :, 2]) <= 2 and off.max() > 2
    if flat or not (constant or off.mean() > 12):
        return normal_rgb
    warnings.warn("the blue channel of the normal map is not Z; rebuilt from "
                  "red and green", stacklevel=2)
    return np.dstack([normal_rgb[:, :, :2], blue.astype(np.uint8)])


def _reference_blue_table():
    red = np.arange(256, dtype=np.uint8)[np.newaxis, :]
    green = np.arange(256, dtype=np.uint8)[:, np.newaxis]
    rg = np.empty((256, 256, 2), dtype=np.uint8)
    rg[..., 0] = red
    rg[..., 1] = green
    slopes = rg / 127.5 - 1.0
    return np.rint(
        (np.sqrt(np.clip(1.0 - (slopes ** 2).sum(-1), 0.0, 1.0)) + 1.0)
        * 127.5
    ).astype(np.uint8)


def _pair_plane(blue):
    arr = np.empty((256, 256, 3), dtype=np.uint8)
    arr[..., 0] = np.arange(256, dtype=np.uint8)[None, :]
    arr[..., 1] = np.arange(256, dtype=np.uint8)[:, None]
    arr[..., 2] = blue
    return arr


def _large_pairs(blue):
    return np.tile(_pair_plane(blue), (2, 2, 1))


def _pattern_array(red_base, red_span, green_base, green_span, shape):
    h, w = shape
    x = np.arange(w, dtype=np.uint32)[None, :]
    y = np.arange(h, dtype=np.uint32)[:, None]
    arr = np.empty((h, w, 3), dtype=np.uint8)
    arr[..., 0] = (red_base + (x % red_span)).astype(np.uint8)
    arr[..., 1] = (green_base + (y % green_span)).astype(np.uint8)
    return arr


def _make_small_corrupt():
    arr = _pattern_array(123, 10, 127, 2, (32, 32))
    arr[..., 2] = 0
    return arr


def _make_small_valid():
    arr = _pattern_array(123, 10, 127, 2, (32, 32))
    arr[..., 2] = 255
    return arr


def _make_small_strided():
    base = _pattern_array(123, 10, 127, 2, (32, 64))
    base[..., 2] = 0
    return base[:, ::2, :]


def _make_large_corrupt():
    return _large_pairs(255)


def _make_large_valid():
    arr = _large_pairs(0)
    arr[..., 2] = np.tile(_reference_blue_table(), (2, 2))
    return arr


def _make_large_flat_8():
    arr = _pattern_array(120, 9, 127, 2, (512, 512))
    arr[..., 2] = 0
    return arr


def _make_large_flat_9():
    arr = _pattern_array(119, 10, 127, 2, (512, 512))
    arr[..., 2] = 0
    return arr


def _make_large_near_off(off):
    arr = _pattern_array(123, 10, 127, 2, (512, 512))
    arr[..., 2] = 255 - off
    return arr


def _make_large_off2():
    return _make_large_near_off(2)


def _make_large_off3():
    return _make_large_near_off(3)


def _make_large_channel_ptp(ptp):
    arr = _pattern_array(123, 10, 127, 2, (512, 512))
    x = np.arange(512, dtype=np.uint16)[None, :]
    c = np.where((x % 10) == 0, 254 - ptp, 254).astype(np.uint8)
    arr[..., 2] = c
    return arr


def _make_large_ptp2():
    return _make_large_channel_ptp(2)


def _make_large_ptp3():
    return _make_large_channel_ptp(3)


def _make_large_mean(extra):
    arr = _large_pairs(0)
    blue = np.tile(_reference_blue_table(), (2, 2))
    b = blue.astype(np.int16)
    c = np.where(b <= 243, b + 12, b - 12).astype(np.uint8)
    if extra:
        ys, xs = np.nonzero(blue <= 242)
        y, x = int(ys[0]), int(xs[0])
        c[y, x] = np.uint8(int(blue[y, x]) + 13)
    arr[..., 2] = c
    return arr


def _make_large_mean_12():
    return _make_large_mean(False)


def _make_large_mean_gt12():
    return _make_large_mean(True)


def _make_large_strided():
    base = np.zeros((512, 1024, 3), dtype=np.uint8)
    arr = base[:, ::2, :]
    arr[...] = _large_pairs(255)
    assert not arr.flags.c_contiguous
    return arr


def _make_large_negative_strided():
    base = _large_pairs(255)
    arr = base[::-1, ::-1, :]
    assert not arr.flags.c_contiguous
    return arr


def _make_large_readonly():
    arr = _large_pairs(255)
    arr.flags.writeable = False
    return arr


def _make_large_1xn_corrupt():
    arr = _pattern_array(0, 256, 0, 1, (1, 262144))
    arr[..., 2] = 255
    return arr


def _make_large_subclass():
    return _large_pairs(255).view(_SubArray)


def _make_empty():
    return np.empty((0, 0, 3), dtype=np.uint8)


def _make_zero_width():
    return np.empty((4, 0, 3), dtype=np.uint8)


def _make_2d():
    return _pattern_array(123, 10, 127, 2, (8, 8))[..., 0]


def _make_2_channels():
    return _pattern_array(123, 10, 127, 2, (8, 8))[..., :2]


def _make_4_channels():
    base = _pattern_array(123, 10, 127, 2, (16, 16))
    base[..., 2] = 0
    extra = np.full((16, 16, 1), 7, dtype=np.uint8)
    return np.concatenate([base, extra], axis=2)


def _make_float64():
    arr = _pattern_array(123, 10, 127, 2, (16, 16)).astype(np.float64)
    arr[..., 2] = 0.0
    return arr


def _make_uint16():
    arr = _pattern_array(123, 10, 127, 2, (16, 16)).astype(np.uint16)
    arr[..., 2] = 0
    return arr


def _make_int16():
    arr = _pattern_array(123, 10, 127, 2, (16, 16)).astype(np.int16)
    arr[..., 2] = -5
    return arr


def _run(fn, arr):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            out = fn(arr)
            exc = None
        except Exception as error:
            out = None
            exc = error
    recorded = [
        (item.category, str(item.message), item.filename, item.lineno)
        for item in caught
    ]
    return out, exc, recorded


def _assert_same_behavior(builder):
    arr = builder()
    before = arr.copy()
    metadata = lambda a: (a.dtype, a.shape, a.strides, a.flags.writeable,
                          a.flags.c_contiguous, a.flags.f_contiguous,
                          a.flags.owndata)
    original_metadata = metadata(arr)
    actual_out, actual_exc, actual_warn = _run(_with_blue, arr)
    if isinstance(arr, _ObservedArray):
        assert _ObservedArray.ptp_calls > 0
    assert np.array_equal(arr, before)
    assert metadata(arr) == original_metadata
    reference_out, reference_exc, reference_warn = _run(
        _reference_with_blue, arr
    )
    assert np.array_equal(arr, before)
    assert metadata(arr) == original_metadata
    assert actual_warn == reference_warn

    if reference_exc is not None:
        assert actual_exc is not None
        assert type(actual_exc) is type(reference_exc)
        assert str(actual_exc) == str(reference_exc)
        assert actual_out is None
        assert reference_out is None
        return

    assert actual_exc is None

    if reference_out is arr:
        assert actual_out is arr
        return

    assert actual_out is not arr
    assert type(actual_out) is type(reference_out)
    assert actual_out.shape == reference_out.shape
    assert actual_out.dtype == reference_out.dtype
    assert np.array_equal(actual_out, reference_out)
    assert actual_out.flags.c_contiguous == reference_out.flags.c_contiguous
    assert actual_out.flags.f_contiguous == reference_out.flags.f_contiguous
    assert actual_out.flags.owndata == reference_out.flags.owndata
    assert actual_out.flags.writeable == reference_out.flags.writeable
    assert actual_out.strides == reference_out.strides
    assert np.shares_memory(actual_out, arr) == np.shares_memory(
        reference_out, arr
    )


@pytest.mark.parametrize(
    "builder",
    [
        _make_large_corrupt,
        _make_large_valid,
        _make_large_flat_8,
        _make_large_flat_9,
        _make_large_off2,
        _make_large_off3,
        _make_large_ptp2,
        _make_large_ptp3,
        _make_large_mean_12,
        _make_large_mean_gt12,
        _make_large_strided,
        _make_large_negative_strided,
        _make_large_readonly,
        _make_large_1xn_corrupt,
        _make_small_corrupt,
        _make_small_valid,
        _make_small_strided,
        _make_empty,
        _make_zero_width,
        _make_2d,
        _make_2_channels,
        _make_4_channels,
        _make_float64,
        _make_uint16,
        _make_int16,
        _make_large_subclass,
    ],
    ids=lambda fn: fn.__name__,
)
def test_matches_original_reference_without_mutation(builder):
    _assert_same_behavior(builder)


def test_lut_matches_every_256x256_pair():
    arr = _large_pairs(255)
    expected_blue = np.tile(_reference_blue_table(), (2, 2))
    before = arr.copy()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        out = _with_blue(arr)

    assert len(caught) == 1
    assert out is not arr
    assert out.dtype == np.uint8
    assert out.shape == arr.shape
    assert np.array_equal(out[..., :2], arr[..., :2])
    assert np.array_equal(out[..., 2], expected_blue)
    assert np.array_equal(arr, before)


@pytest.mark.parametrize(
    "builder",
    [_make_small_corrupt, _make_large_corrupt],
    ids=["small_fallback", "large_fast_path"],
)
def test_warning_category_text_and_stacklevel(builder):
    arr = builder()

    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        expected_line = inspect.currentframe().f_lineno + 1
        out = _with_blue(arr)

    assert out is not arr
    assert len(caught) == 1
    warning = caught[0]
    assert warning.category is UserWarning
    assert str(warning.message) == (
        "the blue channel of the normal map is not Z; rebuilt from red and green"
    )
    assert pathlib.Path(warning.filename).resolve() == pathlib.Path(
        __file__
    ).resolve()
    assert warning.lineno == expected_line


@pytest.mark.parametrize("builder", [
    lambda: np.asfortranarray(_large_pairs(255)),
    lambda: _large_pairs(255).transpose(1, 0, 2),
    lambda: np.concatenate([_large_pairs(255),
                            _large_pairs(255)[..., :1]], axis=2),
    lambda: _large_pairs(255).astype(np.float64),
    lambda: _large_pairs(255).astype(np.uint16),
])
def test_large_fallback_and_nonstandard_layout_parity(builder):
    _assert_same_behavior(builder)


class _ObservedArray(np.ndarray):
    ptp_calls = 0

    def __array_function__(self, func, types, args, kwargs):
        if func is np.ptp:
            type(self).ptp_calls += 1
        return super().__array_function__(func, types, args, kwargs)


@pytest.mark.parametrize("kind,uses_lookup", [
    ("below", False), ("at", True), ("above", True),
    ("four_channels", False), ("float64", False),
    ("uint16", False), ("subclass", False),
])
def test_lookup_gate_and_fallback(monkeypatch, kind, uses_lookup):
    n = {"below": 262143, "at": 262144}.get(kind, 262145)
    a = _pattern_array(0, 256, 127, 1, (1, n))
    a[..., 2] = 0
    if kind == "four_channels":
        a = np.concatenate([a, a[..., :1]], axis=2)
    elif kind == "float64":
        a = a.astype(np.float64)
    elif kind == "uint16":
        a = a.astype(np.uint16)
    elif kind == "subclass":
        a = a.view(_ObservedArray)
        _ObservedArray.ptp_calls = 0
    calls = []
    original_arange = np.arange

    def tracked_arange(*args, **kwargs):
        calls.append((args, kwargs))
        return original_arange(*args, **kwargs)

    monkeypatch.setattr(np, "arange", tracked_arange)
    _assert_same_behavior(lambda: a)
    assert bool(calls) is uses_lookup
    if uses_lookup:
        assert calls == [((256,), {"dtype": np.uint8})]
