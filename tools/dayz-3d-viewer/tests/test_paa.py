from dayz_3d_viewer import PAAFile, convert_paa_to_png
from dayz_3d_viewer.paa_to_png import (
    PAA_RGBA8888,
    decode_lumalpha,
    decode_rgba8888,
    lzss_decode,
)

from _support import lzss_literals, write_dxt1_paa, write_rgba8888_paa


def test_rgba8888_round_trip_pixels(tmp_path):
    from PIL import Image

    pixels = []
    for index in range(16):
        pixels.append((index * 16, 32, 64, 255))
    paa_path = write_rgba8888_paa(tmp_path / "flat.paa", pixels, 4, 4)
    paa = PAAFile(str(paa_path))
    assert paa.paa_type == PAA_RGBA8888
    image = paa.decode_mipmap(0)
    assert image.size == (4, 4)
    for index, expected in enumerate(pixels):
        x = index % 4
        y = index // 4
        assert image.getpixel((x, y)) == expected
    png = tmp_path / "flat.png"
    convert_paa_to_png(str(paa_path), str(png))
    assert png.is_file()
    assert png.stat().st_size > 0
    with Image.open(png) as decoded:
        assert decoded.mode == "RGBA"
        assert decoded.size == (4, 4)
        for index, expected in enumerate(pixels):
            assert decoded.getpixel((index % 4, index // 4)) == expected


def test_decode_rgba8888_exact_data_preserves_rows_and_alpha():
    pixels = [
        (0, 1, 2, 0),
        (10, 20, 30, 17),
        (40, 50, 60, 128),
        (70, 80, 90, 200),
        (100, 110, 120, 255),
        (130, 140, 150, 1),
    ]
    data = bytes(value for pixel in pixels for value in pixel)
    image = decode_rgba8888(data, 2, 3)
    assert image.mode == "RGBA"
    assert image.size == (2, 3)
    for index, expected in enumerate(pixels):
        assert image.getpixel((index % 2, index // 2)) == expected


def test_decode_rgba8888_short_data_keeps_transparent_pixels():
    image = decode_rgba8888(bytes((1, 2, 3, 4, 5, 6, 7)), 3, 2)
    assert image.size == (3, 2)
    assert image.getpixel((0, 0)) == (1, 2, 3, 4)
    for y in range(2):
        for x in range(3):
            if (x, y) != (0, 0):
                assert image.getpixel((x, y)) == (0, 0, 0, 0)


def test_decode_rgba8888_trailing_data_is_ignored():
    data = bytes((1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12))
    image = decode_rgba8888(data, 2, 1)
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (1, 2, 3, 4)
    assert image.getpixel((1, 0)) == (5, 6, 7, 8)


def test_decode_rgba8888_zero_sizes_keep_requested_shape():
    no_width = decode_rgba8888(b"", 0, 3)
    assert no_width.mode == "RGBA"
    assert no_width.size == (0, 3)
    no_height = decode_rgba8888(b"", 3, 0)
    assert no_height.mode == "RGBA"
    assert no_height.size == (3, 0)


def test_decode_rgba8888_bytes_subclass_uses_python_indexing():
    class ReversedBytes(bytes):
        def __getitem__(self, index):
            value = super().__getitem__(index)
            return 255 - value if isinstance(index, int) else value

    data = ReversedBytes(bytes((1, 2, 3, 4, 5, 6, 7, 8)))
    image = decode_rgba8888(data, 2, 1)
    assert image.getpixel((0, 0)) == (254, 253, 252, 251)
    assert image.getpixel((1, 0)) == (250, 249, 248, 247)


def test_decode_rgba8888_bulk_only_for_exact_complete_bytes(monkeypatch):
    from PIL import Image

    calls = []
    original = Image.Image.frombytes

    def counted(image, data, *args, **kwargs):
        calls.append((image.size, len(data)))
        return original(image, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "frombytes", counted)
    exact = bytes(range(8))
    assert decode_rgba8888(exact, 2, 1).tobytes() == exact
    assert decode_rgba8888(exact[:-1], 2, 1).tobytes() == exact[:4] + bytes(4)
    assert decode_rgba8888(exact + b"extra", 2, 1).tobytes() == exact
    assert decode_rgba8888(bytearray(exact), 2, 1).tobytes() == exact
    assert calls == [((2, 1), 8)]


def test_rgba8888_partial_alpha_work_path_to_png(tmp_path):
    from PIL import Image

    pixels = [
        (0, 1, 2, 0),
        (10, 20, 30, 64),
        (40, 50, 60, 128),
        (70, 80, 90, 255),
        (100, 110, 120, 1),
        (130, 140, 150, 200),
    ]
    paa_path = write_rgba8888_paa(tmp_path / "alpha.paa", pixels, 2, 3)
    png_path = tmp_path / "alpha.png"
    convert_paa_to_png(str(paa_path), str(png_path))
    with Image.open(png_path) as png:
        assert png.mode == "RGBA"
        assert png.size == (2, 3)
        for index, expected in enumerate(pixels):
            assert png.getpixel((index % 2, index // 2)) == expected


def test_decode_lumalpha_exact_data_preserves_luminance_alpha_and_order():
    pixels = [
        (0, 0),
        (1, 17),
        (64, 128),
        (127, 200),
        (128, 255),
        (255, 1),
    ]
    data = bytes(value for pixel in pixels for value in pixel)
    image = decode_lumalpha(data, 2, 3)
    assert image.mode == "RGBA"
    assert image.size == (2, 3)
    for index, (lum, alpha) in enumerate(pixels):
        assert image.getpixel((index % 2, index // 2)) == (lum, lum, lum, alpha)


def test_decode_lumalpha_short_data_keeps_transparent_pixels():
    image = decode_lumalpha(bytes((10, 0, 20, 17, 30)), 3, 2)
    assert image.mode == "RGBA"
    assert image.size == (3, 2)
    assert image.getpixel((0, 0)) == (10, 10, 10, 0)
    assert image.getpixel((1, 0)) == (20, 20, 20, 17)
    for y in range(2):
        for x in range(3):
            if (x, y) not in ((0, 0), (1, 0)):
                assert image.getpixel((x, y)) == (0, 0, 0, 0)


def test_decode_lumalpha_trailing_data_is_ignored():
    data = bytes((1, 2, 3, 4, 5, 6, 7, 8, 9, 10))
    image = decode_lumalpha(data, 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (1, 1, 1, 2)
    assert image.getpixel((1, 0)) == (3, 3, 3, 4)


def test_decode_lumalpha_zero_sizes_keep_requested_shape():
    no_width = decode_lumalpha(b"", 0, 3)
    assert no_width.mode == "RGBA"
    assert no_width.size == (0, 3)
    no_height = decode_lumalpha(b"", 3, 0)
    assert no_height.mode == "RGBA"
    assert no_height.size == (3, 0)


def test_decode_lumalpha_bytearray_uses_python_indexing():
    data = bytearray((1, 2, 3, 4))
    image = decode_lumalpha(data, 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (1, 1, 1, 2)
    assert image.getpixel((1, 0)) == (3, 3, 3, 4)


def test_decode_lumalpha_bytes_subclass_uses_python_indexing():
    class InvertedBytes(bytes):
        def __getitem__(self, index):
            value = super().__getitem__(index)
            return 255 - value if isinstance(index, int) else value

    data = InvertedBytes(bytes((1, 2, 3, 4, 5, 6, 7, 8)))
    image = decode_lumalpha(data, 2, 2)
    assert image.mode == "RGBA"
    assert image.size == (2, 2)
    assert image.getpixel((0, 0)) == (254, 254, 254, 253)
    assert image.getpixel((1, 0)) == (252, 252, 252, 251)
    assert image.getpixel((0, 1)) == (250, 250, 250, 249)
    assert image.getpixel((1, 1)) == (248, 248, 248, 247)


def test_decode_lumalpha_bulk_only_for_exact_complete_bytes(monkeypatch):
    from PIL import Image

    class PlainBytes(bytes):
        pass

    calls = []
    original = Image.Image.frombytes

    def counted(image, data, *args, **kwargs):
        if image.mode == "LA":
            calls.append((image.size, len(data)))
        return original(image, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "frombytes", counted)
    exact = bytes(range(4))
    expected = bytes((0, 0, 0, 1, 2, 2, 2, 3))
    truncated = bytes((0, 0, 0, 1, 0, 0, 0, 0))
    assert decode_lumalpha(exact, 2, 1).tobytes() == expected
    assert decode_lumalpha(exact[:-1], 2, 1).tobytes() == truncated
    assert decode_lumalpha(exact + b"extra", 2, 1).tobytes() == expected
    assert decode_lumalpha(bytearray(exact), 2, 1).tobytes() == expected
    assert decode_lumalpha(PlainBytes(exact), 2, 1).tobytes() == expected
    assert decode_lumalpha(b"", 0, 1).size == (0, 1)
    assert decode_lumalpha(b"", 1, 0).size == (1, 0)
    assert calls == [((2, 1), 4)]


def test_dxt1_synthetic_decodes_to_red_channel(tmp_path):
    paa_path = write_dxt1_paa(tmp_path / "dxt.paa")
    image = PAAFile(str(paa_path)).decode_mipmap(0)
    assert image.size == (4, 4)
    red, green, blue, alpha = image.getpixel((0, 0))
    assert red > 200
    assert green < 40
    assert blue < 40
    assert alpha == 255


def test_swiz_tag_is_recorded_and_not_applied(tmp_path):
    """SWIZ is stored on the file object and never read by decode_mipmap."""
    import inspect

    from dayz_3d_viewer import paa_to_png

    source = inspect.getsource(paa_to_png.PAAFile.decode_mipmap)
    assert "SWIZ" not in source
    assert "tags" not in source


def test_lzss_decode_mixed_literal_groups_and_backreferences():
    stream = b"\xFF" + b"abcdefgh" + b"\x0F" + b"ijkl" + bytes((8, 2))
    assert lzss_decode(stream, 17) == b"abcdefghijklefghi"


def test_lzss_decode_literal_group_wraps_ring_buffer():
    initial = bytes(index & 0xFF for index in range(4080))
    stream = (
        lzss_literals(initial)
        + b"\x7F"
        + b"abcdefg"
        + bytes((7, 0))
        + b"\xFF"
        + b"12345678"
        + b"\x00"
        + bytes((8, 5))
    )
    expected = initial + b"abcdefg" + b"abc" + b"12345678" + b"12345678"
    assert lzss_decode(stream, len(expected)) == expected


def test_lzss_decode_literal_group_output_and_input_limits():
    stream = b"\xFF" + b"abcdefgh"
    assert lzss_decode(stream, 0) == b""
    assert lzss_decode(stream, 5) == b"abcde"
    assert lzss_decode(stream, 8) == b"abcdefgh"
    assert lzss_decode(b"", 8) == b""
    assert lzss_decode(b"\xFF", 8) == b""
    assert lzss_decode(b"\xFF" + b"abc", 8) == b"abc"


def test_lzss_decode_bytes_subclass_falls_back_to_python_indexing():
    class ReversedBytes(bytes):
        def __getitem__(self, index):
            value = super().__getitem__(index)
            return 255 - value if isinstance(index, int) else value

    desired = b"abcdefgh"
    data = ReversedBytes(bytes((0,)) + bytes(255 - value for value in desired))
    assert lzss_decode(data, len(desired)) == desired


def test_lzss_decode_bulk_output_only_for_exact_full_literal_group(monkeypatch):
    from dayz_3d_viewer import paa_to_png

    calls = []

    class CountedBuffer(bytearray):
        def append(self, value):
            calls.append(("append", 1))
            return super().append(value)

        def extend(self, values):
            calls.append(("extend", len(values)))
            return super().extend(values)

    monkeypatch.setattr(paa_to_png, "bytearray", CountedBuffer, raising=False)
    packed = b"\xFFabcdefgh"
    assert lzss_decode(packed, 8) == b"abcdefgh"
    assert calls == [("extend", 8)]
    calls.clear()
    assert lzss_decode(bytearray(packed), 8) == b"abcdefgh"
    assert calls == [("append", 1)] * 8
