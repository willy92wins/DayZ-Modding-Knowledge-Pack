import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pbr_to_dayz

pbr_to_dayz._load_dependencies()


def _is_wide_reference(image):
    mode = image.mode
    return mode.startswith("I;16") or mode == "I"


def _grey_reference(image, size):
    if _is_wide_reference(image):
        work = image.convert("I")
        if work.size != size:
            work = work.resize(size, pbr_to_dayz._bilinear())
        return np.asarray(work, dtype=np.float64) / 65535.0
    converted = image.convert("RGB")
    if converted.size != size:
        converted = converted.resize(size, pbr_to_dayz._bilinear())
    rgb = np.asarray(converted, dtype=np.float64)
    return rgb.mean(axis=2) / 255.0


def _raw(mode, arr):
    arr = np.ascontiguousarray(arr)
    return Image.frombytes(mode, (arr.shape[1], arr.shape[0]), arr.tobytes())


def _assert_grey_parity(image, size):
    before = image.tobytes()
    expected = _grey_reference(image, size)
    actual = pbr_to_dayz._grey(image, size)
    assert image.tobytes() == before
    assert actual.dtype == np.float64
    assert actual.shape == expected.shape
    assert actual.tobytes() == expected.tobytes()


def _all_byte_sums_image():
    sums = np.arange(766, dtype=np.int32)
    r = np.minimum(sums, 255)
    g = np.minimum(np.maximum(sums - 255, 0), 255)
    b = np.maximum(sums - 510, 0)
    rgb = np.stack((r, g, b), axis=1).astype(np.uint8)[None, :, :]
    return _raw("RGB", rgb)


def _make_image(mode, size=(32, 24)):
    w, h = size
    y, x = np.indices((h, w))
    if mode == "L":
        return _raw("L", ((x * 19 + y * 23 + 5) % 256).astype(np.uint8))
    if mode == "LA":
        grey = ((x * 19 + y * 23 + 5) % 256).astype(np.uint8)
        alpha = ((x * 7 + y * 31 + 101) % 256).astype(np.uint8)
        return _raw("LA", np.dstack((grey, alpha)))
    if mode == "RGB":
        rgb = np.empty((h, w, 3), dtype=np.uint8)
        rgb[..., 0] = (x * 13 + y * 7) % 256
        rgb[..., 1] = (x * 29 + y * 3 + 17) % 256
        rgb[..., 2] = (x * 5 + y * 41 + 91) % 256
        return _raw("RGB", rgb)
    if mode == "RGBA":
        rgb = np.empty((h, w, 4), dtype=np.uint8)
        rgb[..., 0] = (x * 13 + y * 7) % 256
        rgb[..., 1] = (x * 29 + y * 3 + 17) % 256
        rgb[..., 2] = (x * 5 + y * 41 + 91) % 256
        rgb[..., 3] = (x * 17 + y * 11 + 23) % 256
        return _raw("RGBA", rgb)
    if mode == "P":
        indices = ((x * 11 + y * 37 + 3) % 256).astype(np.uint8)
        image = _raw("P", indices)
        palette = []
        for i in range(256):
            palette.extend((
                (i * 37 + 11) % 256,
                (i * 91 + 23) % 256,
                (i * 143 + 47) % 256,
            ))
        image.putpalette(palette)
        return image
    if mode == "I;16":
        values = ((x * 257 + y * 1021 + 13) % 65536).astype(np.uint16)
        return Image.fromarray(values)
    if mode == "I":
        values = (x * 4099 + y * 7919 + 17).astype(np.int32)
        return Image.fromarray(values)
    raise AssertionError(mode)


def test_grey_all_byte_sums_match_original_reference():
    image = _all_byte_sums_image()
    assert image.size == (766, 1)
    _assert_grey_parity(image, image.size)


@pytest.mark.parametrize("mode", ["L", "LA", "RGB", "RGBA", "P", "I;16", "I"])
@pytest.mark.parametrize("size_kind", ["native", "down", "up"])
def test_grey_modes_and_resizes_match_original_reference(mode, size_kind):
    image = _make_image(mode)
    size = {
        "native": image.size,
        "down": (17, 13),
        "up": (45, 33),
    }[size_kind]
    _assert_grey_parity(image, size)
