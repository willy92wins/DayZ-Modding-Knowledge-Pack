from dayz_3d_viewer import PAAFile, convert_paa_to_png
from dayz_3d_viewer.paa_to_png import (
    PAA_RGBA4444,
    PAA_RGBA8888,
    decode_lumalpha,
    decode_rgba4444,
    decode_rgba5551,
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


def test_decode_rgba4444_all_pixel_words_preserve_channel_order():
    data = b"".join(value.to_bytes(2, "little") for value in range(65536))
    expected = bytearray()
    for value in range(65536):
        expected.extend(
            (
                ((value >> 12) & 0xF) * 17,
                ((value >> 8) & 0xF) * 17,
                ((value >> 4) & 0xF) * 17,
                (value & 0xF) * 17,
            )
        )
    image = decode_rgba4444(data, 256, 256)
    assert image.mode == "RGBA"
    assert image.size == (256, 256)
    assert image.tobytes() == bytes(expected)


def test_decode_rgba4444_multiple_dimensions_and_channel_order():
    cases = [
        ((0x1234,), 1, 1),
        ((0x1234, 0xFEDC, 0x00FF, 0xFF00, 0x0F0F, 0xF0F0), 2, 3),
        ((0xABCD, 0x1357, 0x9BDF), 3, 1),
    ]
    for words, width, height in cases:
        data = b"".join(word.to_bytes(2, "little") for word in words)
        image = decode_rgba4444(data, width, height)
        assert image.mode == "RGBA"
        assert image.size == (width, height)
        for index, word in enumerate(words):
            expected = (
                ((word >> 12) & 0xF) * 17,
                ((word >> 8) & 0xF) * 17,
                ((word >> 4) & 0xF) * 17,
                (word & 0xF) * 17,
            )
            assert image.getpixel((index % width, index // width)) == expected
    assert decode_rgba4444(bytes((0x34, 0x12)), 1, 1).getpixel((0, 0)) == (
        17,
        34,
        51,
        68,
    )


def test_decode_rgba4444_short_odd_data_keeps_transparent_pixels():
    image = decode_rgba4444(bytes((0x34, 0x12, 0x78)), 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (17, 34, 51, 68)
    assert image.getpixel((1, 0)) == (0, 0, 0, 0)


def test_decode_rgba4444_trailing_data_is_ignored():
    data = bytes((0x34, 0x12, 0xDC, 0xFE, 1, 2, 3))
    image = decode_rgba4444(data, 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (17, 34, 51, 68)
    assert image.getpixel((1, 0)) == (255, 238, 221, 204)


def test_decode_rgba4444_zero_sizes_keep_requested_shape():
    no_width = decode_rgba4444(b"", 0, 3)
    assert no_width.mode == "RGBA"
    assert no_width.size == (0, 3)
    no_height = decode_rgba4444(b"", 3, 0)
    assert no_height.mode == "RGBA"
    assert no_height.size == (3, 0)


def test_decode_rgba4444_bulk_only_for_exact_complete_bytes(monkeypatch):
    from PIL import Image

    class PlainBytes(bytes):
        pass

    calls = []
    original = Image.Image.frombytes

    def counted(image, data, *args, **kwargs):
        if type(data) is not bytes:
            raise TypeError("frombytes requires immutable bytes")
        calls.append((image.mode, image.size, len(data)))
        return original(image, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "frombytes", counted)
    exact = bytes((0x34, 0x12, 0xDC, 0xFE))
    expected = bytes((17, 34, 51, 68, 255, 238, 221, 204))
    assert decode_rgba4444(exact, 2, 1).tobytes() == expected
    assert decode_rgba4444(exact[:-1], 2, 1).tobytes() == expected[:4] + bytes(4)
    assert decode_rgba4444(exact + b"extra", 2, 1).tobytes() == expected
    assert decode_rgba4444(bytearray(exact), 2, 1).tobytes() == expected
    assert decode_rgba4444(memoryview(exact), 2, 1).tobytes() == expected
    assert decode_rgba4444(PlainBytes(exact), 2, 1).tobytes() == expected
    assert decode_rgba4444(b"", 0, 1).size == (0, 1)
    assert decode_rgba4444(b"", 1, 0).size == (1, 0)
    assert calls == [("RGBA", (2, 1), 8)]


def test_rgba4444_synthetic_whole_conversion_to_png(tmp_path):
    from PIL import Image

    width, height = 2, 2
    words = (0x1234, 0xFEDC, 0x00FF, 0xFF00)
    raw = b"".join(word.to_bytes(2, "little") for word in words)
    compressed = lzss_literals(raw)
    paa_data = (
        PAA_RGBA4444.to_bytes(2, "little")
        + b"\x00\x00"
        + width.to_bytes(2, "little")
        + height.to_bytes(2, "little")
        + len(compressed).to_bytes(3, "little")
        + compressed
    )
    paa_path = tmp_path / "rgba4444.paa"
    paa_path.write_bytes(paa_data)
    png_path = tmp_path / "rgba4444.png"
    convert_paa_to_png(str(paa_path), str(png_path))
    expected = [
        (17, 34, 51, 68),
        (255, 238, 221, 204),
        (0, 0, 255, 255),
        (255, 255, 0, 0),
    ]
    with Image.open(png_path) as png:
        assert png.mode == "RGBA"
        assert png.size == (width, height)
        for index, pixel in enumerate(expected):
            assert png.getpixel((index % width, index // width)) == pixel


def test_decode_rgba5551_all_pixel_words_preserve_channel_order():
    data = b"".join(value.to_bytes(2, "little") for value in range(65536))
    expected = bytearray()
    for value in range(65536):
        expected.extend(
            (
                ((value >> 10) & 0x1F) << 3,
                ((value >> 5) & 0x1F) << 3,
                (value & 0x1F) << 3,
                255 if value & 0x8000 else 0,
            )
        )
    image = decode_rgba5551(data, 256, 256)
    assert image.mode == "RGBA"
    assert image.size == (256, 256)
    assert image.tobytes() == bytes(expected)


def test_decode_rgba5551_multiple_dimensions_and_channel_order():
    cases = [
        ((0x0000,), 1, 1),
        ((0x7C00, 0x83E0, 0x001F, 0xFFFF, 0x03FF, 0xFC00), 2, 3),
        ((0x1234, 0xABCD, 0x8001), 3, 1),
    ]
    for words, width, height in cases:
        data = b"".join(word.to_bytes(2, "little") for word in words)
        image = decode_rgba5551(data, width, height)
        assert image.mode == "RGBA"
        assert image.size == (width, height)
        for index, word in enumerate(words):
            expected = (
                ((word >> 10) & 0x1F) << 3,
                ((word >> 5) & 0x1F) << 3,
                (word & 0x1F) << 3,
                255 if word & 0x8000 else 0,
            )
            assert image.getpixel((index % width, index // width)) == expected
    assert decode_rgba5551(bytes((0xFF, 0x7F)), 1, 1).getpixel((0, 0)) == (
        248,
        248,
        248,
        0,
    )


def test_decode_rgba5551_short_odd_data_keeps_transparent_pixels():
    image = decode_rgba5551(bytes((0x00, 0x7C, 0xFF)), 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (248, 0, 0, 0)
    assert image.getpixel((1, 0)) == (0, 0, 0, 0)


def test_decode_rgba5551_trailing_data_is_ignored():
    data = bytes((0x00, 0x7C, 0xE0, 0x83, 1, 2, 3))
    image = decode_rgba5551(data, 2, 1)
    assert image.mode == "RGBA"
    assert image.size == (2, 1)
    assert image.getpixel((0, 0)) == (248, 0, 0, 0)
    assert image.getpixel((1, 0)) == (0, 248, 0, 255)


def test_decode_rgba5551_zero_sizes_keep_requested_shape():
    no_width = decode_rgba5551(b"", 0, 3)
    assert no_width.mode == "RGBA"
    assert no_width.size == (0, 3)
    no_height = decode_rgba5551(b"", 3, 0)
    assert no_height.mode == "RGBA"
    assert no_height.size == (3, 0)


def test_decode_rgba5551_bytes_subclass_uses_buffer_not_slicing():
    class InvertedBytes(bytes):
        def __getitem__(self, index):
            if isinstance(index, slice):
                raise AssertionError("scalar path should use struct buffer")
            return 255 - super().__getitem__(index)

    raw = bytes((255, 131, 31, 124))
    image = decode_rgba5551(InvertedBytes(raw), 2, 1)
    assert image.tobytes() == decode_rgba5551(raw, 2, 1).tobytes()
    assert image.getpixel((0, 0)) == (0, 248, 248, 255)
    assert image.getpixel((1, 0)) == (248, 0, 248, 0)


def test_decode_rgba5551_bulk_only_for_exact_complete_bytes(monkeypatch):
    from PIL import Image

    class PlainBytes(bytes):
        pass

    calls = []
    original = Image.Image.frombytes

    def counted(image, data, *args, **kwargs):
        if type(data) is not bytes:
            raise TypeError("frombytes requires immutable bytes")
        calls.append((image.mode, image.size, len(data)))
        return original(image, data, *args, **kwargs)

    monkeypatch.setattr(Image.Image, "frombytes", counted)
    exact = bytes((0x00, 0x7C, 0xE0, 0x83))
    expected = bytes((248, 0, 0, 0, 0, 248, 0, 255))
    assert decode_rgba5551(exact, 2, 1).tobytes() == expected
    assert decode_rgba5551(exact[:-1], 2, 1).tobytes() == expected[:4] + bytes(4)
    assert decode_rgba5551(exact + b"extra", 2, 1).tobytes() == expected
    assert decode_rgba5551(bytearray(exact), 2, 1).tobytes() == expected
    assert decode_rgba5551(memoryview(exact), 2, 1).tobytes() == expected
    assert decode_rgba5551(PlainBytes(exact), 2, 1).tobytes() == expected
    assert decode_rgba5551(b"", 0, 1).size == (0, 1)
    assert decode_rgba5551(b"", 1, 0).size == (1, 0)
    assert calls == [("RGBA", (2, 1), 8)]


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


def test_lzss_decode_non_overlapping_backreference_bulk_copy_and_output_limit():
    stream = b"\xFF" + b"abcdefgh" + b"\x00" + bytes((8, 1))
    assert lzss_decode(stream, 12) == b"abcdefghabcd"
    assert lzss_decode(stream, 10) == b"abcdefghab"
    assert lzss_decode(stream, 11) == b"abcdefghabc"


def test_lzss_decode_overlapping_backreference_falls_back_to_per_byte():
    stream = b"\x07" + b"abc" + bytes((3, 6))
    assert lzss_decode(stream, 12) == b"abcabcabcabc"


def test_lzss_decode_backreference_ring_boundary_and_wrap_fall_back():
    initial = bytes(index & 0xFF for index in range(4088))
    stream = (
        lzss_literals(initial)
        + b"\x3F"
        + b"abcdef"
        + bytes((10, 0))
        + bytes((1, 0))
    )
    expected = (
        initial
        + b"abcdef"
        + bytes((initial[4084], initial[4085], initial[4086]))
        + bytes((initial[4086],) * 3)
    )
    assert lzss_decode(stream, len(expected)) == expected

    initial = bytes(index & 0xFF for index in range(4096))
    stream = lzss_literals(initial) + b"\x00" + bytes((1, 0))
    expected = initial + bytes((initial[4095],) * 3)
    assert lzss_decode(stream, len(expected)) == expected


def test_lzss_decode_mixed_literals_and_backreferences():
    stream = (
        b"\xFF"
        + b"abcdefgh"
        + b"\x0F"
        + b"ijkl"
        + bytes((8, 0))
        + bytes((3, 6))
    )
    assert lzss_decode(stream, 24) == b"abcdefghijkl" + b"efg" * 4


def test_lzss_bulk_match_only_when_exact_nonoverlapping(monkeypatch):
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
    packed = b"\xFFabcdefgh\x00" + bytes((8, 1))
    assert lzss_decode(packed, 12) == b"abcdefghabcd"
    assert calls == [("extend", 8), ("extend", 4)]
    calls.clear()
    assert lzss_decode(bytearray(packed), 12) == b"abcdefghabcd"
    assert calls == [("append", 1)] * 12
    calls.clear()

    class ExpectedSize(int):
        pass

    assert lzss_decode(packed, ExpectedSize(12)) == b"abcdefghabcd"
    assert calls == [("append", 1)] * 12
    calls.clear()
    overlapping = b"\xFFabcdefgh\x00" + bytes((1, 1))
    assert lzss_decode(overlapping, 12) == b"abcdefghhhhh"
    assert calls == [("extend", 8)] + [("append", 1)] * 4
