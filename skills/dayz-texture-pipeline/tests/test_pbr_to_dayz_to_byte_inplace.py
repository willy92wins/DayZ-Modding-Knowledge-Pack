"""Parity for generic float-to-byte channel conversion."""
import sys
import warnings
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pbr_to_dayz as pz

pz._load_dependencies()


def reference(values):
    return np.rint(np.clip(np.asarray(values, dtype=np.float64), 0.0, 1.0) * 255.0).astype(np.uint8)


def record(fn, value, error_mode="warn"):
    with warnings.catch_warnings(record=True) as caught, np.errstate(invalid=error_mode, over=error_mode):
        warnings.simplefilter("always")
        try:
            result = fn(value)
        except Exception as exc:
            outcome = ("error", type(exc), str(exc))
        else:
            array = np.asarray(result)
            outcome = ("ok", type(result), array.shape, array.dtype, array.strides,
                       array.flags.c_contiguous, array.flags.f_contiguous,
                       array.flags.writeable, array.tobytes())
    return outcome, [(w.category, str(w.message)) for w in caught]


def assert_parity(value):
    before = value.tobytes(order="A") if isinstance(value, np.ndarray) else None
    for mode in ("warn", "raise"):
        assert record(pz._to_byte, value, mode) == record(reference, value, mode)
    if before is not None:
        assert value.tobytes(order="A") == before
        with np.errstate(invalid="ignore"):
            assert not np.shares_memory(pz._to_byte(value), value)


def test_half_steps_and_neighbours():
    x = (np.arange(256, dtype=np.float64) + .5) / 255.0
    values = np.concatenate((x, np.nextafter(x, 0), np.nextafter(x, np.inf),
                             [-np.inf, -1, -0.0, 0.0, 1.0, 1.1, np.inf, np.nan]))
    assert_parity(values)


@pytest.mark.parametrize("value", [0, .5, np.float16(.5), np.float32(.5), np.float64(.5),
    np.array(.5), np.array(np.nan), np.nan, [], [1, .5, 0], None, "0.5", "bad", [[.5]],
    np.empty((0, 3)), np.empty((3, 0)), np.empty((0, 0)), [[1], [1, 2]], {"not": "numeric"}])
def test_scalar_list_malformed_empty(value):
    assert_parity(value)


@pytest.mark.parametrize("dtype", [np.float16, np.float32, np.float64, np.int8, np.int32,
    np.uint8, np.uint16, np.bool_])
def test_dtype_and_views(dtype):
    rng = np.random.default_rng(20261228)
    a = rng.uniform(-0.5, 1.5, (31, 37)).astype(dtype)
    readonly = a.copy(); readonly.flags.writeable = False
    for values in (a, a.T, a[:, ::-1], a[::2, ::2], np.asfortranarray(a), readonly,
                   a[:1, :1], a[0, 0], np.broadcast_to(a[:1, :1], (3, 4))):
        assert_parity(values)


@pytest.mark.parametrize("shape", [(1,), (2, 3), (4, 5, 3), (1, 3, 1, 4), (0,), (2, 0, 3)])
@pytest.mark.parametrize("order", ["C", "F"])
def test_shapes_and_order(shape, order):
    rng = np.random.default_rng(1)
    values = np.array(rng.uniform(-0.2, 1.2, shape), order=order)
    assert_parity(values)


def test_generic_channel_pack():
    rng = np.random.default_rng(1128)
    values = rng.uniform(0, 1, (37, 29, 4))
    before = values.tobytes()
    actual = np.stack([pz._to_byte(values[..., i]) for i in range(4)], axis=-1)
    expected = np.stack([reference(values[..., i]) for i in range(4)], axis=-1)
    assert values.tobytes() == before
    assert actual.tobytes() == expected.tobytes()
    assert Image.fromarray(actual).tobytes() == Image.fromarray(expected).tobytes()


@pytest.mark.parametrize("kind", ["same", "view", "readonly"])
def test_unusual_clip_output_does_not_mutate(monkeypatch, kind):
    values = np.array([[.25, .5], [.75, 1.]])
    before = values.tobytes()
    expected = reference(values)
    def clip(a, lo, hi):
        if kind == "same":
            return a
        if kind == "view":
            return a.view()
        out = a.copy(); out.flags.writeable = False
        return out
    monkeypatch.setattr(pz.np, "clip", clip)
    actual = pz._to_byte(values)
    assert values.tobytes() == before
    assert actual.tobytes() == expected.tobytes()
