#!/usr/bin/env python3
"""Contract tests for scripts/super_preview.py (numpy + Pillow, no game data).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_super_preview.py -q
"""
import struct
import subprocess
import sys
import warnings
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts"
sys.path.insert(0, str(SCRIPTS))
import pbr_to_dayz as pz  # noqa: E402
import super_preview as sp  # noqa: E402

sp._load_dependencies()
NOON = sp.LIGHTS["midday"]
FRONT = np.array([[0.0, 0.0, -1.0]])


def _png(path: Path, pixels) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(np.asarray(pixels, dtype=np.uint8)).save(path)
    return path


def _flat(path: Path, rgb, size=16) -> Path:
    return _png(path, np.tile(np.array(rgb, dtype=np.uint8), (size, size, 1)))


def _sky(path: Path) -> Path:
    """Stage7 image: bright upper half, dark lower half."""
    pixels = np.full((64, 64, 3), 40)
    pixels[:32] = (150, 175, 200)
    return _png(path, pixels)


def _rvmat(folder: Path, *, shader="Super", power=50, specular=1.0, stage2=None,
           stage3=None, stage7="env.paa", extra="") -> Path:
    stages = {
        1: "#(argb,8,8,3)color(0.5,0.5,1,1,NOHQ)",
        2: stage2 or "#(argb,8,8,3)color(0.5,0.5,0.5,1,DT)",
        3: stage3 or "#(argb,8,8,3)color(0,0,0,0,MC)",
        4: "#(argb,8,8,3)color(1,1,1,1,AS)",
        5: "#(argb,8,8,3)color(1,0.5,1,1,SMDI)",
        6: "#(ai,64,64,1)fresnel(0.9,1.8)",
        7: stage7,
    }
    text = (f'ambient[]={{1,1,1,1}};\ndiffuse[]={{1,1,1,1}};\n{extra}'
            f'specular[]={{{specular},{specular},{specular},1}};\n'
            f'specularPower={power};\nPixelShaderID="{shader}";\n'
            f'VertexShaderID="{shader}";\n')
    for number, texture in stages.items():
        text += (f'class Stage{number}\n{{\n\ttexture="{texture}";\n'
                 '\tuvSource="tex";\n};\n')
    path = folder / "thing.rvmat"
    path.write_text(text, encoding="utf-8")
    return path


def _material(**change) -> dict:
    values = dict(curve=(0.9, 1.8, False), power=50.0, specular=np.ones(3),
                  diffuse=np.ones(3), emissive=np.zeros(4),
                  env=[np.zeros((4, 4, 3))])
    values.update(change)
    return values


def _texels(co=0.2, g=0.5, b=1.0, shade=1.0, count=1) -> dict:
    one = np.ones((count, 1))
    return {"co": np.full((count, 3), co), "g": g * one, "b": b * one,
            "as": shade * one}


def _facing_highlight(light=NOON):
    """The normal half way between the camera and the sun."""
    half = np.array(light["sun"]) + np.array([0.0, 0.0, -1.0])
    return (half / np.linalg.norm(half))[None]


# --- shader ------------------------------------------------------------------

def test_without_gloss_level_only_the_diffuse_is_left():
    got = sp.super_light(NOON, FRONT, _texels(g=0.0), _material(
        env=[np.ones((4, 4, 3))]))
    lambert = (np.array(NOON["ground"]) + np.array(NOON["direct"])
               * -NOON["sun"][2])
    assert got[0] == pytest.approx(0.2 * lambert, rel=1e-6)


def test_occlusion_never_reaches_the_reflection():
    material = _material(env=[np.ones((4, 4, 3))])
    black = _texels(co=0.0, shade=1.0), _texels(co=0.0, shade=0.2)
    a, b = (sp.super_light(NOON, FRONT, t, material) for t in black)
    assert np.allclose(a, b) and a.min() > 0
    lit, shaded = (sp.super_light(NOON, FRONT, _texels(g=0.0, shade=s), material)
                   for s in (1.0, 0.2))
    assert shaded[0] == pytest.approx(0.2 * lit[0], rel=1e-6)


def test_emissive_follows_the_measured_law():
    """By day the light is _co x RGB x the fourth number, and 0 turns it off."""
    texels = _texels(co=0.2, g=0.0)
    dark = dict(specular=np.zeros(3))

    def light(emissive):
        return sp.super_light(
            NOON, FRONT, texels,
            _material(emissive=np.array(emissive, dtype=float), **dark))[0]

    plain = light([0.0, 0.0, 0.0, 1.0])
    assert np.allclose(light([1.0, 1.0, 1.0, 0.0]), plain)
    strong = light([0.03, 0.03, 0.03, 10.0])
    equal = light([0.3, 0.3, 0.3, 1.0])
    assert np.allclose(strong, equal, atol=1e-6)
    assert equal[0] - plain[0] == pytest.approx(0.2 * 0.3, rel=1e-6)


@pytest.mark.parametrize("light, cap", [("midday", 137), ("overcast", 31)])
def test_highlight_grows_with_specular_power_up_to_the_cap(light, cap):
    where = _facing_highlight(sp.LIGHTS[light])

    def peak(power, b=1.0):
        return sp.super_light(sp.LIGHTS[light], where, _texels(co=0.0, b=b),
                              _material(power=float(power)))[0, 1]

    assert peak(cap / 2) == pytest.approx(peak(cap) / 2, rel=1e-6)
    assert peak(cap * 2) == pytest.approx(peak(cap), rel=1e-6)
    assert peak(cap, b=0.3) == pytest.approx(peak(cap), rel=1e-6)


def test_b_only_widens_the_highlight():
    aside = _facing_highlight() + np.array([[0.2, 0.0, 0.0]])
    aside /= np.linalg.norm(aside)
    narrow, wide = (sp.super_light(NOON, aside, _texels(co=0.0, b=b), _material())
                    for b in (1.0, 0.3))
    assert wide[0, 1] > narrow[0, 1] > 0


def test_fresnel_head_on_matches_the_converter():
    assert float(sp.fresnel(0.9, 1.8, np.array(1.0))) == pytest.approx(
        pz.fresnel_f0(0.9, 1.8), rel=1e-9)


def test_fresnel_is_exact_for_glass():
    # At Brewster's angle one polarisation vanishes and the other is
    # ((n2 - 1) / (n2 + 1)) ** 2.
    brewster = np.array(1.0 / np.sqrt(1.0 + 1.5 ** 2))
    assert float(sp.fresnel(1.5, 0.0, brewster)) == pytest.approx(
        (1.25 / 3.25) ** 2 / 2, rel=1e-6)


@pytest.mark.parametrize("texture, n", [
    ("#(ai,64,64,1)fresnelGlass(1.5)", 1.5), ("#(ai,64,64,1)fresnelglass()", 1.7)])
def test_fresnel_glass_counts_both_faces(texture, n):
    one = ((n - 1) / (n + 1)) ** 2
    assert float(sp.reflectance(sp._curve(texture), np.array(1.0))) == (
        pytest.approx(2 * one / (1 + one), rel=1e-9))


@pytest.mark.parametrize("texture", [
    "", "#(ai,64,64,1)fresnelGlass(0.9,0.9)", "#(ai,16,64,1)irradiance(8)"])
def test_other_curves_are_not_guessed(texture):
    assert sp._curve(texture) is None


@pytest.mark.parametrize("light", list(sp.LIGHTS))
def test_tone_curve_rises_and_ends_in_white(light):
    curve = sp.LIGHTS[light]["curve"]
    assert len(curve) == len(sp._SCREEN) and list(curve) == sorted(curve)
    levels = sp.to_screen(sp.LIGHTS[light], np.array([0.0, 0.05, 0.5, 100.0]))
    assert levels[0] == 0 and levels[-1] == 255 and (np.diff(levels) > 0).all()


def test_blurred_env_keeps_a_uniform_image():
    env = [np.full((n, n, 3), 0.4) for n in (64, 32, 16, 8, 4)]
    got = sp.blurred_env(env, FRONT.repeat(3, 0), np.array([0.1, 0.5, 1.0]))
    assert got == pytest.approx(np.full((3, 3), 0.4), rel=1e-6)


# --- ball --------------------------------------------------------------------

def test_ball_shows_the_texture_upright_and_not_mirrored(tmp_path):
    pixels = np.zeros((16, 16, 3))
    pixels[:, :8, 0] = pixels[:8, 8:, 1] = pixels[8:, 8:, 2] = 220
    _png(tmp_path / "thing_co.png", pixels)
    material = sp.read_material(_rvmat(tmp_path, specular=0),
                                env=_sky(tmp_path / "env.png"))
    sheet, _ = sp.preview(material, size=96)
    tile = np.asarray(sheet)[22 + 8:22 + 8 + 96, 8:8 + 96].astype(int)
    assert tile[48, 20].argmax() == 0       # red on the left
    assert tile[24, 66].argmax() == 1       # green up on the right
    assert tile[60, 70].argmax() == 2       # blue down on the right


def test_normal_map_is_directx():
    shape = sp.ball(64)
    middle = np.argmin(np.abs(shape["normal"][:, :2]).sum(1))
    right = sp.bumped(shape, np.array([[[1.0, 0.5, 0.75]]]))[middle]
    down = sp.bumped(shape, np.array([[[0.5, 1.0, 0.75]]]))[middle]
    assert right[0] > 0.5 and abs(right[1]) < 0.1
    assert down[1] < -0.5 and abs(down[0]) < 0.1


# --- files -------------------------------------------------------------------

def _paa(path: Path, kind=0xFF01) -> Path:
    """Three levels of one colour: 16 px marked as packed, then 8 and 4 px."""
    data = struct.pack("<H", kind) + b"GGATCGVA" + struct.pack("<I", 4) + b"\0" * 4
    data += struct.pack("<H", 0)
    for size, colour in ((16 | 0x8000, None), (8, 0xF800), (4, 0x001F)):
        blocks = max(1, (size & 0x7FFF) // 4) ** 2
        body = b"junk" if colour is None else struct.pack(
            "<HHI", colour, 0, 0) * blocks
        data += struct.pack("<HH", size, size & 0x7FFF)
        data += struct.pack("<I", len(body))[:3] + body
    path.write_bytes(data + b"\0" * 6)
    return path


def test_env_levels_of_a_paa_are_read_as_stored(tmp_path):
    levels = sp.read_env(_paa(tmp_path / "env.paa"))
    assert [a.shape[0] for a in levels] == [16, 8, 4]
    assert np.allclose(levels[0], [1, 0, 0]) and np.allclose(levels[1], [1, 0, 0])
    assert np.allclose(levels[2], [0, 0, 1])


def test_env_refuses_what_it_cannot_read(tmp_path):
    with pytest.raises(ValueError, match="DXT1"):
        sp.read_env(_paa(tmp_path / "env.paa", kind=0xFF05))
    with pytest.raises(ValueError, match="not square"):
        sp.read_env(_png(tmp_path / "wide.png", np.zeros((8, 16, 3))))


def test_other_shaders_are_refused(tmp_path):
    _flat(tmp_path / "thing_co.png", (90, 90, 90))
    with pytest.raises(ValueError, match="only Super"):
        sp.read_material(_rvmat(tmp_path, shader="Glass"))


def test_missing_texture_names_the_places_searched(tmp_path):
    _flat(tmp_path / "thing_co.png", (90, 90, 90))
    with pytest.raises(FileNotFoundError, match=r"env\.paa.*no --root"):
        sp.read_material(_rvmat(tmp_path))
    (tmp_path / "root" / "dz").mkdir(parents=True)
    _sky(tmp_path / "root" / "dz" / "sky.png")
    found = sp.read_material(_rvmat(tmp_path, stage7="dz\\sky.paa"),
                             root=tmp_path / "root")
    assert found["env"][0].shape == (64, 64, 3)


def test_detail_and_macro(tmp_path):
    _flat(tmp_path / "thing_co.png", (128, 128, 128))
    env = _sky(tmp_path / "env.png")
    plain = sp.read_material(_rvmat(tmp_path), env=env)
    halved = sp.read_material(_rvmat(
        tmp_path, stage2="#(argb,8,8,3)color(0.25,0.25,0.25,1,DT)"), env=env)
    black = sp.read_material(_rvmat(
        tmp_path, stage3="#(argb,8,8,3)color(0,0,0,0.75,MC)"), env=env)
    noted = sp.read_material(_rvmat(tmp_path, stage3="dz\\dirt_mc.paa"), env=env)
    assert np.allclose(halved["co"], plain["co"] / 2)
    assert np.allclose(black["co"], plain["co"] / 4)
    assert np.allclose(noted["co"], plain["co"]) and "Stage3" in noted["notes"][0]


def test_read_material_keeps_the_fourth_emissive_number(tmp_path):
    _flat(tmp_path / "thing_co.png", (10, 10, 10))
    env = _sky(tmp_path / "env.png")
    off = sp.read_material(_rvmat(tmp_path, extra="emmisive[]={1,1,1,0};\n"),
                           env=env)
    assert list(off["emissive"]) == [1.0, 1.0, 1.0, 0.0]
    lit = sp.read_material(
        _rvmat(tmp_path, extra="emmisive[]={0.03,0.03,0.03,10};\n"), env=env)
    assert list(lit["emissive"]) == [0.03, 0.03, 0.03, 10.0]
    plain = sp.read_material(_rvmat(tmp_path), env=env)
    assert list(plain["emissive"]) == [0.0, 0.0, 0.0, 0.0]


def test_switched_off_emissive_does_not_light_a_dark_colour(tmp_path):
    _flat(tmp_path / "thing_co.png", (10, 10, 10))
    env = _sky(tmp_path / "env.png")
    material = sp.read_material(
        _rvmat(tmp_path, specular=0, extra="emmisive[]={1,1,1,0};\n"), env=env)
    shape = sp.ball(64)
    normal = sp.bumped(shape, material["nohq"])
    texels = {k: sp._tap(material[k], shape["u"], shape["v"])
              for k in ("co", "g", "b", "as")}
    levels = sp.to_screen(NOON, sp.super_light(NOON, normal, texels, material))
    assert float(np.median(levels)) < 40


def test_paa_maps_go_through_the_converter(tmp_path):
    paa = tmp_path / "thing_co.paa"
    paa.write_bytes(b"stand-in")
    env = _sky(tmp_path / "env.png")
    with pytest.raises(ValueError, match="--tool"):
        sp.read_material(_rvmat(tmp_path), env=env)
    tool = tmp_path / "converter.py"
    tool.write_text("import sys\nfrom PIL import Image\n"
                    "Image.new('RGB', (8, 8), (255, 0, 0)).save(sys.argv[2])\n",
                    encoding="utf-8")
    assert np.allclose(sp.read_material(_rvmat(tmp_path), env=env, tool=tool)
                       ["co"], [1, 0, 0])
    tool.write_text("import sys\nsys.exit(3)\n", encoding="utf-8")
    with pytest.raises(ValueError, match="could not read"):
        sp.read_material(_rvmat(tmp_path), env=env, tool=tool)


# --- the point of it ---------------------------------------------------------

def _score(folder: Path, base, metal, rough, profile) -> float:
    maps = {k: _flat(folder / f"{k}.png", (v, v, v)) for k, v in
            (("base", base), ("metal", metal), ("rough", rough))}
    out = folder / str(profile)
    pz.convert(base_color=maps["base"], metallic=maps["metal"],
               roughness=maps["rough"], out_dir=out, stem="x", surface="METAL",
               profile=profile)
    material = sp.read_material(out / "x.rvmat", env=_sky(folder / "env.png"))
    source = sp.read_source(maps["base"], metallic=maps["metal"],
                            roughness=maps["rough"])
    errors = sp.preview(material, source, size=48)[1]
    assert set(errors) == set(sp.LIGHTS)
    return sum(e for e, _ in errors.values()) / len(errors)


@pytest.mark.parametrize("base, metal, rough", [(198, 255, 90), (198, 255, 170),
                                                (90, 0, 90), (90, 0, 230)])
def test_physical_profile_is_closer_to_the_source(tmp_path, base, metal, rough):
    physical = _score(tmp_path, base, metal, rough, "physical")
    assert physical < _score(tmp_path, base, metal, rough, None)


def test_command_line(tmp_path):
    _flat(tmp_path / "thing_co.png", (90, 90, 90))
    rvmat, env = _rvmat(tmp_path), _sky(tmp_path / "env.png")
    grey = _flat(tmp_path / "grey.png", (128, 128, 128))
    out = tmp_path / "new" / "sheet.png"
    command = [sys.executable, str(SCRIPTS / "super_preview.py"), str(rvmat),
               "--env", str(env), "--out", str(out), "--size", "64"]
    alone = subprocess.run(command, capture_output=True, text=True)
    assert alone.returncode == 0 and "error" not in alone.stdout, alone.stderr
    assert Image.open(out).size == (3 * 72 + 8, 64 + 40 + 8)
    pair = subprocess.run(command + ["--base-color", str(grey), "--roughness",
                                     str(grey)], capture_output=True, text=True)
    assert pair.returncode == 0 and pair.stdout.count("mean error") == 3
    assert Image.open(out).size == (3 * 72 + 8, 2 * (64 + 40) + 8)
    broken = subprocess.run(command + ["--base-color", str(grey)],
                            capture_output=True, text=True)
    assert broken.returncode == 1 and "roughness" in broken.stderr


def test_help_needs_no_numpy():
    run = subprocess.run(
        [sys.executable, "-c",
         "import sys; sys.modules['numpy'] = None; sys.modules['PIL'] = None; "
         f"sys.path.insert(0, {str(SCRIPTS)!r}); import super_preview; "
         "super_preview.main(['--help'])"], capture_output=True, text=True)
    assert run.returncode == 0 and "--base-color" in run.stdout, run.stderr


def _ball_meshgrid_reference(size):
    grid = (np.arange(size) + 0.5) / size * 2.04 - 1.02
    x, down = np.meshgrid(grid, grid)
    mask = x * x + down * down < 0.998
    x, y = x[mask], -down[mask]
    normal = np.stack([x, y, -np.sqrt(np.clip(1 - x * x - y * y, 0, 1))], -1)
    ring = np.maximum(np.sqrt(1 - y * y), 1e-6)
    longitude = np.arcsin(np.clip(x / ring, -1, 1))
    along = np.stack([np.cos(longitude), 0 * y, np.sin(longitude)], -1)
    downwards = np.cross(normal, along)
    return {"mask": mask, "normal": normal, "along": along, "down": downwards,
            "u": 0.5 + longitude / np.pi, "v": 0.5 - np.arcsin(y) / np.pi}


def _assert_ball_exact(actual, expected):
    assert list(actual) == list(expected)
    for key in expected:
        got = actual[key]
        want = expected[key]
        assert got.shape == want.shape, key
        assert got.dtype == want.dtype, key
        assert got.tobytes() == want.tobytes(), key


BALL_SIZES = [
    0, -1, -7, 1, 2, 3, 5, 16, 17, 18, 31, 64,
    np.int8(9), np.int32(17), np.uint8(7),
    3.5, 17.5, -2.5, np.float32(17), np.float64(17),
]


@pytest.mark.parametrize("size", BALL_SIZES)
def test_ball_matches_meshgrid_reference_bit_for_bit(size):
    _assert_ball_exact(sp.ball(size), _ball_meshgrid_reference(size))


def _captured_warning_records(caught):
    return [(w.category, str(w.message)) for w in caught]


def _call_capturing_warnings(func, *args):
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        try:
            value = func(*args)
        except Exception as exc:
            return ("error", exc), _captured_warning_records(caught)
        return ("ok", value), _captured_warning_records(caught)


def test_ball_matches_reference_for_nonzero_dimensional_size_array():
    size = np.array([[3.0]])
    (got_kind, got), got_warnings = _call_capturing_warnings(sp.ball, size)
    (expected_kind, expected), expected_warnings = _call_capturing_warnings(
        _ball_meshgrid_reference, size)

    assert got_warnings == expected_warnings
    assert got_kind == expected_kind
    if got_kind == "ok":
        _assert_ball_exact(got, expected)
    else:
        assert type(got) is type(expected)
        assert str(got) == str(expected)


@pytest.mark.parametrize("rows", [1, 2])
def test_ball_falls_back_for_simulated_multidimensional_grid(monkeypatch, rows):
    width = 3
    simulated = np.arange(rows * width, dtype=np.float64).reshape(rows, width)

    def fake_arange(size):
        assert size == width
        return simulated

    monkeypatch.setattr(np, "arange", fake_arange)
    got = sp.ball(width)
    expected = _ball_meshgrid_reference(width)
    _assert_ball_exact(got, expected)
    assert got["mask"].shape == (rows * width, rows * width)


def test_ball_fallback_on_overflow_prone_float_grid():
    size = 1e-200
    with np.errstate(over="warn", invalid="warn"):
        (got_kind, got), got_warnings = _call_capturing_warnings(
            sp.ball, size)
        (expected_kind, expected), expected_warnings = (
            _call_capturing_warnings(_ball_meshgrid_reference, size))

    assert got_kind == expected_kind == "ok"
    _assert_ball_exact(got, expected)
    assert got["mask"].shape == (1, 1)
    assert not got["mask"].any()
    assert got["normal"].shape == (0, 3)
    assert got_warnings == expected_warnings
    assert got_warnings


def test_ball_overflow_raises_like_reference():
    size = 1e-200
    with np.errstate(over="raise", invalid="ignore"):
        with pytest.raises(FloatingPointError) as got_error:
            sp.ball(size)
        with pytest.raises(FloatingPointError) as expected_error:
            _ball_meshgrid_reference(size)

    assert type(got_error.value) is type(expected_error.value)
    assert str(got_error.value) == str(expected_error.value)


class _GridProvider:
    def __init__(self, grid):
        self.grid = grid

    def __add__(self, value):
        return self

    def __truediv__(self, value):
        return self

    def __mul__(self, value):
        return self

    def __sub__(self, value):
        return self.grid


@pytest.mark.parametrize("grid", [
    pytest.param(np.array([1e-200, 0.5], np.float64), id="underflow-repro"),
    pytest.param(np.array([0.0, 0.5], np.float64), id="zero-safe"),
    pytest.param(np.array([2.0 ** -511, 0.5], np.float64), id="safe-boundary"),
    pytest.param(np.array([np.nextafter(2.0 ** -511, 0.0), 0.5], np.float64),
                 id="underflow-boundary"),
    pytest.param(np.array([-np.nextafter(2.0 ** -511, 0.0), 0.5], np.float64),
                 id="negative-underflow-boundary"),
])
def test_ball_grid_provider_warning_sequence_matches_dense(
        monkeypatch, grid):
    width = grid.size

    def fake_arange(size):
        assert size == width
        return _GridProvider(grid)

    monkeypatch.setattr(np, "arange", fake_arange)
    with np.errstate(under="warn"):
        (got_kind, got), got_warnings = _call_capturing_warnings(
            sp.ball, width)
        (want_kind, want), want_warnings = _call_capturing_warnings(
            _ball_meshgrid_reference, width)

    assert got_kind == want_kind == "ok"
    _assert_ball_exact(got, want)
    assert got_warnings == want_warnings



def _reference_to_screen(light, radiance):
    return np.interp(np.log(np.maximum(radiance, 1e-7)), light["curve"], sp._SCREEN)


@pytest.mark.parametrize("mode", ["warn", "raise"])
def test_to_screen_exact_stock_and_fallback_bits(mode):
    special = np.array([0x7ff8000000000034, 0xfff8000000000042,
                        0x7ff0000000000001, 0xfff0000000000123], dtype=np.uint64).view(np.float64)
    arr = np.concatenate([np.array([0., -0., -1., 1e-7,
                          np.nextafter(1e-7, 0.), np.nextafter(1e-7, 1.),
                          np.nextafter(0., 1.), np.finfo(float).max, np.inf, -np.inf]), special])
    rng = np.random.default_rng(42)
    stock = rng.choice(arr, (32, 3))
    readonly = stock.copy()
    readonly.setflags(write=False)
    cases = [arr, arr[::2], arr[::-1], arr[:0], stock, stock.T, stock[:, ::-1],
             np.asfortranarray(stock), np.broadcast_to(stock[:1], stock.shape),
             readonly, np.array(1.), np.float64(3), 1.0, [], [1, 2], (1, 2),
             np.array([1., 2.], dtype=np.float32), np.array([1., 2.], dtype=">f8"),
             np.array([0, 2]), np.array([True, False]), np.array([1+1j]),
             np.array([1., 2.], dtype=object)]
    def outcome(fn, v):
        with warnings.catch_warnings(record=True) as caught, np.errstate(all=mode):
            warnings.simplefilter("always")
            try:
                x = np.asarray(fn(NOON, v))
                result = (x.shape, x.dtype.str, x.strides, x.tobytes())
            except Exception as exc:
                result = (type(exc), exc.args)
            return result, [(w.category, str(w.message)) for w in caught]
    for value in cases:
        before = value.tobytes() if isinstance(value, np.ndarray) else None
        assert outcome(sp.to_screen, value) == outcome(_reference_to_screen, value)
        if before is not None:
            assert value.tobytes() == before


@pytest.mark.parametrize("fail", [False, True])
def test_to_screen_subclass_retained_array_and_light_lookup(fail):
    def run(fn):
        trace = []
        class Custom(np.ndarray):
            def __array_ufunc__(self, ufunc, method, *inputs, **kw):
                assert ufunc is np.maximum and method == "__call__"
                trace.append("maximum")
                return self.retained
        class Light:
            def __getitem__(self, key):
                trace.append(key)
                if fail:
                    raise RuntimeError("curve")
                return NOON[key]
        v = np.ones(3).view(Custom)
        v.retained = np.array([1., 2., 3.])
        before = v.retained.tobytes()
        try:
            out = fn(Light(), v).tobytes()
        except RuntimeError as exc:
            out = exc.args
        assert v.retained.tobytes() == before
        return out, trace
    assert run(sp.to_screen) == run(_reference_to_screen)


@pytest.mark.parametrize("size, with_source", [(64, False), (128, False), (64, True)])
def test_to_screen_preview_png_matches_original(monkeypatch, size, with_source):
    import io
    rng = np.random.default_rng(42)
    n = 16
    material = _material(env=[rng.uniform(.1, .8, (4, 4, 3))])
    material.update({"co": rng.uniform(.08, .6, (n, n, 3)),
                     "g": rng.uniform(.05, .35, (n, n, 1)),
                     "b": rng.uniform(.3, .9, (n, n, 1)),
                     "as": rng.uniform(.6, 1, (n, n, 1)),
                     "nohq": np.broadcast_to(np.array([.5, .5, 1.]), (n, n, 3)).copy()})
    source = ({"base": material["co"], "metal": np.full((n, n, 1), .2),
               "rough": np.full((n, n, 1), .6), "ao": material["as"]}
              if with_source else None)
    def png():
        im, errors = sp.preview(material, source=source, size=size)
        stream = io.BytesIO()
        im.save(stream, format="PNG")
        return im.tobytes(), stream.getvalue(), errors
    got = png()
    monkeypatch.setattr(sp, "to_screen", _reference_to_screen)
    assert png() == got
