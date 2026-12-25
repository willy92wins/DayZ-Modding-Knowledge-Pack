from dayz_3d_viewer import PAAFile, convert_paa_to_png
from dayz_3d_viewer.paa_to_png import PAA_RGBA8888, decode_rgba8888

from _support import write_dxt1_paa, write_rgba8888_paa


def test_rgba8888_round_trip_pixels(tmp_path):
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
