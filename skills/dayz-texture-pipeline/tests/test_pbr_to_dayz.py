#!/usr/bin/env python3
"""Contract tests for scripts/pbr_to_dayz.py (numpy + Pillow).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_pbr_to_dayz.py -q
"""
import inspect
import os
import re
import subprocess
import sys
from pathlib import Path

import pytest

np = pytest.importorskip("numpy")
Image = pytest.importorskip("PIL.Image")

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
import pbr_to_dayz as pz  # noqa: E402

TOL = 2  # byte tolerance for float->uint8 rounding


def _save(img: Image.Image, path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def _uniform(mode, size, value):
    return Image.new(mode, size, value)


_HAS_CONVENTION = "normal_convention" in inspect.signature(pz.convert).parameters


def _convert(tmp_path, **kwargs):
    kwargs.setdefault("stem", "gun")
    kwargs.setdefault("surface", "METAL")
    # Round 2 replaces flip_green with the mandatory normal_convention.
    # Translate so unrelated round-1 tests keep their pixel assertions
    # against either signature; the f3 tests call pz.convert directly.
    convention = kwargs.pop("normal_convention", None)
    if convention is None:
        convention = "gl" if kwargs.pop("flip_green", True) else "dx"
    else:
        kwargs.pop("flip_green", None)
    if _HAS_CONVENTION:
        kwargs["normal_convention"] = convention
    else:
        kwargs["flip_green"] = convention == "gl"
    return pz.convert(**kwargs)


def _stage_texture(text, stage):
    match = re.search(rf"class {stage}\b.*?texture=\"([^\"]*)\"", text, re.S)
    assert match, text
    return match.group(1)


def _run_blocked(script, tmp_path, *args):
    blocker = tmp_path / "blockers"
    (blocker / "PIL").mkdir(parents=True, exist_ok=True)
    (blocker / "numpy.py").write_text(
        "raise ImportError('blocked numpy for test')\n", encoding="utf-8")
    (blocker / "PIL" / "__init__.py").write_text(
        "raise ImportError('blocked Pillow for test')\n", encoding="utf-8")
    env = dict(os.environ, PYTHONPATH=str(blocker))
    return subprocess.run(
        [sys.executable, "-B", str(script), *args],
        capture_output=True, text=True, env=env, timeout=30)


def _base_files(tmp_path, size=(8, 8)):
    color = _save(_uniform("RGBA", size, (200, 100, 50, 255)),
                  tmp_path / "gun_BaseColor.png")
    normal = _save(_uniform("RGB", size, (10, 200, 30)),
                   tmp_path / "gun_Normal.png")
    return color, normal


def test_metal_to_specular_formula_endpoints():
    metal = np.array([[0.0, 1.0]], dtype=np.float64)
    gloss = np.array([[1.0, 1.0]], dtype=np.float64)
    out = pz.metal_to_specular(metal, gloss, base=0.10, peak=0.32)
    assert out[0, 0] == pytest.approx(0.10)   # dielectric at full gloss
    assert out[0, 1] == pytest.approx(0.32)   # metal peak at full gloss
    rough = pz.metal_to_specular(metal, np.zeros_like(gloss),
                                 base=0.10, peak=0.32)
    assert rough[0, 1] == pytest.approx(0.32 * 0.35)  # gloss floor factor
    custom = pz.metal_to_specular(metal, gloss, base=0.0, peak=1.0)
    assert custom[0, 1] == pytest.approx(1.0)
    with pytest.raises(ValueError):
        pz.metal_to_specular(np.zeros((2, 2)), np.zeros((3, 3)))


def test_orm_pack_drives_smdi_and_as(tmp_path):
    color, normal = _base_files(tmp_path)
    # AO=100 (R), roughness=102/255=0.4 (G), metallic=255 (B)
    orm = _save(_uniform("RGB", (8, 8), (100, 102, 255)), tmp_path / "gun_ORM.png")
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"), orm=str(orm))
    smdi = np.asarray(Image.open(out["smdi"]).convert("RGB")).astype(int)
    # gloss = 0.6 -> B = 153; G = (0.10 + 0.22*1) * (0.35 + 0.65*0.6) = 0.2368 -> 60
    assert smdi[0, 0, 0] == 255
    assert smdi[0, 0, 1] == pytest.approx(60, abs=TOL)
    assert smdi[0, 0, 2] == pytest.approx(153, abs=TOL)
    as_img = np.asarray(Image.open(out["as"]).convert("RGB")).astype(int)
    assert as_img[0, 0, 0] == 255 and as_img[0, 0, 2] == 255
    assert as_img[0, 0, 1] == 100  # AO lives in G only


def test_mr_pack_and_separate_map_override(tmp_path):
    color, normal = _base_files(tmp_path)
    mr = _save(_uniform("RGB", (8, 8), (0, 255, 0)), tmp_path / "gun_MR.png")
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "o1"), mr=str(mr))
    smdi = np.asarray(Image.open(out["smdi"]).convert("RGB")).astype(int)
    assert smdi[0, 0, 2] == 0    # roughness 1 -> gloss 0
    assert smdi[0, 0, 1] == pytest.approx(int(0.10 * 0.35 * 255), abs=TOL)
    rough = _save(_uniform("L", (8, 8), 0), tmp_path / "gun_Roughness.png")
    out2 = _convert(tmp_path, base_color=str(color), normal=str(normal),
                    out_dir=str(tmp_path / "o2"), mr=str(mr),
                    roughness=str(rough))
    smdi2 = np.asarray(Image.open(out2["smdi"]).convert("RGB")).astype(int)
    assert smdi2[0, 0, 2] == 255  # separate roughness overrides the packed G


def test_no_maps_uses_surface_defaults_and_flat_as(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"))
    as_img = np.asarray(Image.open(out["as"]).convert("RGB")).astype(int)
    assert (as_img == 255).all()
    smdi = np.asarray(Image.open(out["smdi"]).convert("RGB")).astype(int)
    # METAL preset: metal=1, gloss=0.5 -> G=(0.10+0.22)*(0.35+0.325)=0.216 -> 55
    assert smdi[0, 0, 1] == pytest.approx(55, abs=TOL)
    assert smdi[0, 0, 2] == pytest.approx(128, abs=TOL)


def test_normal_green_flip_and_opt_out(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "o1"))
    px = Image.open(out["nohq"]).convert("RGB").getpixel((0, 0))
    assert px == (10, 55, 30)  # 255 - 200
    out2 = _convert(tmp_path, base_color=str(color), normal=str(normal),
                    out_dir=str(tmp_path / "o2"), flip_green=False)
    assert Image.open(out2["nohq"]).convert("RGB").getpixel((0, 0)) == (10, 200, 30)


def _slopes(blue=None):
    """Four slopes of 30 degrees; blue is Z unless a number replaces it."""
    pixels = np.zeros((16, 16, 3), dtype=np.uint8)
    pixels[..., :2] = 128
    pixels[:8, :, 0], pixels[8:, :, 0] = 191, 64
    pixels[..., 2] = 238 if blue is None else blue
    return pixels


@pytest.mark.parametrize("blue", [0, 128, 255, "other"])
def test_blue_is_rebuilt_when_it_is_not_z(tmp_path, blue):
    # ImageToPAA would store X 90 degrees steep with a blue of 128.
    color, _ = _base_files(tmp_path)
    source = _slopes(0 if blue == "other" else blue)
    if blue == "other":                             # occlusion packed in blue
        source[..., 2] = np.arange(16) * 8
    Image.fromarray(source).save(tmp_path / "two.png")
    with pytest.warns(UserWarning, match="not Z"):
        out = _convert(tmp_path, base_color=str(color), flip_green=False,
                       normal=str(tmp_path / "two.png"),
                       out_dir=str(tmp_path / "out"))
    got = np.asarray(Image.open(out["nohq"]).convert("RGB")).astype(int)
    assert np.abs(got - _slopes().astype(int)).max() <= 1


def test_x_is_taken_from_alpha_when_red_is_empty(tmp_path):
    # DXT5nm of other games: red full, X in alpha. Converted as it comes,
    # every normal lies on its side.
    color, _ = _base_files(tmp_path)
    right = _slopes()
    source = np.dstack([np.full((16, 16), 255, np.uint8), right[..., 1],
                        np.full((16, 16), 128, np.uint8), right[..., 0]])
    Image.fromarray(source).save(tmp_path / "packed.png")
    with pytest.warns(UserWarning, match="X in its alpha"):
        out = _convert(tmp_path, base_color=str(color), flip_green=False,
                       normal=str(tmp_path / "packed.png"),
                       out_dir=str(tmp_path / "out"))
    got = np.asarray(Image.open(out["nohq"]).convert("RGB")).astype(int)
    assert np.abs(got - right.astype(int)).max() <= 1


def test_a_right_normal_map_is_left_alone(tmp_path, recwarn):
    color, _ = _base_files(tmp_path)
    Image.fromarray(_slopes()).save(tmp_path / "right.png")
    out = _convert(tmp_path, base_color=str(color), flip_green=False,
                   normal=str(tmp_path / "right.png"),
                   out_dir=str(tmp_path / "out"))
    assert (np.asarray(Image.open(out["nohq"]).convert("RGB"))
            == _slopes()).all()
    assert not [w for w in recwarn if "not Z" in str(w.message)]


def test_missing_normal_gives_flat_nohq(tmp_path):
    color, _ = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=None,
                   out_dir=str(tmp_path / "out"))
    assert Image.open(out["nohq"]).convert("RGB").getpixel((0, 0)) == (128, 128, 255)


def test_alpha_decides_co_vs_ca(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "o1"))
    assert Path(out["color"]).name == "gun_co.png"
    transparent = tmp_path / "gun_BaseColor.png"
    _uniform("RGBA", (8, 8), (200, 100, 50, 128)).save(transparent)
    out2 = _convert(tmp_path, base_color=str(transparent), normal=str(normal),
                    out_dir=str(tmp_path / "o2"))
    assert Path(out2["color"]).name == "gun_ca.png"
    assert Image.open(out2["color"]).convert("RGBA").getpixel((0, 0))[3] == 128


def test_output_size_comes_from_the_largest_map(tmp_path):
    color, normal = _base_files(tmp_path, size=(8, 8))
    big_rough = _save(_uniform("L", (16, 16), 128), tmp_path / "big_Roughness.png")
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"), roughness=str(big_rough))
    for key in ("color", "nohq", "smdi", "as"):
        assert Image.open(out[key]).size == (16, 16), key


def test_rvmat_outputs_and_damage_specular_scaling(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"),
                   prefix=r"myaddon\data\gun")
    base = Path(out["rvmat"]).read_text(encoding="utf-8")
    damage = Path(out["rvmat_damage"]).read_text(encoding="utf-8")
    destruct = Path(out["rvmat_destruct"]).read_text(encoding="utf-8")
    assert 'PixelShaderID="Super"' in base
    assert r"myaddon\data\gun_nohq.paa" in base
    assert r"myaddon\data\gun_smdi.paa" in base
    assert "specularPower=100" in base  # METAL preset

    def specular(text):
        nums = re.search(r"specular\[\]=\{([^}]*)\}", text).group(1)
        return [float(v) for v in nums.split(",")]

    assert specular(base)[:3] == pytest.approx([0.4, 0.4, 0.4])
    assert specular(damage)[:3] == pytest.approx([0.28, 0.28, 0.28], abs=1e-4)
    assert specular(destruct)[:3] == pytest.approx([0.14, 0.14, 0.14], abs=1e-4)
    assert specular(damage)[3] == pytest.approx(1.0)


def test_unknown_surface_and_missing_input_fail(tmp_path):
    color, normal = _base_files(tmp_path)
    with pytest.raises(ValueError):
        _convert(tmp_path, base_color=str(color), normal=str(normal),
                 out_dir=str(tmp_path / "o"), surface="unobtanium")
    with pytest.raises(OSError):
        _convert(tmp_path, base_color=str(tmp_path / "nope.png"),
                 normal=str(normal), out_dir=str(tmp_path / "o"))


def test_pbr_f2_ao_links_generated_as_in_all_three_rvmats(tmp_path):
    # REVIEW #2: with AO present (here from ORM), Stage4 of every variant
    # references the generated _as, never the procedural white.
    color, normal = _base_files(tmp_path)
    orm = _save(_uniform("RGB", (8, 8), (100, 102, 255)), tmp_path / "gun_ORM.png")
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"), orm=str(orm),
                   prefix=r"kit\data\panel")
    for key in ("rvmat", "rvmat_damage", "rvmat_destruct"):
        text = Path(out[key]).read_text(encoding="utf-8")
        assert _stage_texture(text, "Stage4") == r"kit\data\panel_as.paa", key


def test_pbr_f2_without_ao_stage4_stays_procedural_white(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"))
    for key in ("rvmat", "rvmat_damage", "rvmat_destruct"):
        text = Path(out[key]).read_text(encoding="utf-8")
        assert _stage_texture(text, "Stage4") == \
            "#(argb,8,8,3)color(1,1,1,1,AS)", key


def test_pbr_mut_explicit_ao_overrides_orm_ao(tmp_path):
    # Mutation killed: ignoring an explicit --ao keeps the ORM/white AO.
    color, normal = _base_files(tmp_path)
    orm = _save(_uniform("RGB", (8, 8), (100, 102, 255)), tmp_path / "gun_ORM.png")
    ao = _save(_uniform("L", (8, 8), 200), tmp_path / "gun_AO.png")
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"), orm=str(orm), ao=str(ao))
    as_img = np.asarray(Image.open(out["as"]).convert("RGB")).astype(int)
    assert as_img[0, 0, 1] == 200


def test_pbr_f3_convert_without_normal_convention_is_an_error(tmp_path):
    # REVIEW #3: the API parameter has no default; omitting it while a
    # normal is given must not silently choose a convention.
    color, normal = _base_files(tmp_path)
    with pytest.raises(TypeError):
        pz.convert(base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"), stem="gun")


def test_pbr_f3_gl_inverts_green_and_dx_keeps_it(tmp_path):
    color, normal = _base_files(tmp_path)  # normal green = 200
    gl = pz.convert(base_color=str(color), normal=str(normal),
                    out_dir=str(tmp_path / "gl"), stem="gun",
                    normal_convention="gl")
    assert Image.open(gl["nohq"]).convert("RGB").getpixel((0, 0)) == (10, 55, 30)
    dx = pz.convert(base_color=str(color), normal=str(normal),
                    out_dir=str(tmp_path / "dx"), stem="gun",
                    normal_convention="dx")
    assert Image.open(dx["nohq"]).convert("RGB").getpixel((0, 0)) == (10, 200, 30)


def test_pbr_f3_cli_normal_convention_is_mandatory_and_selectable(
        tmp_path, capsys):
    color, normal = _base_files(tmp_path)
    with pytest.raises(SystemExit) as missing:
        pz.main(["--base-color", str(color), "--normal", str(normal),
                 "--stem", "gun", "--out", str(tmp_path / "o1")])
    assert missing.value.code == 2
    code = pz.main(["--base-color", str(color), "--normal", str(normal),
                    "--normal-convention", "dx", "--stem", "gun",
                    "--out", str(tmp_path / "o2")])
    assert code == 0
    assert Image.open(tmp_path / "o2" / "gun_nohq.png").convert(
        "RGB").getpixel((0, 0)) == (10, 200, 30)
    capsys.readouterr()


def test_pbr_f4_sixteen_bit_maps_are_scaled_not_saturated(tmp_path):
    # REVIEW #4: I;16 values 16384/32768 are 0.25/0.5 of the real range.
    color = _save(_uniform("RGB", (2, 1), (20, 100, 200)), tmp_path / "c.png")
    ao16 = Image.new("I;16", (2, 1))
    ao16.putpixel((0, 0), 16384)
    ao16.putpixel((1, 0), 32768)
    ao_path = _save(ao16, tmp_path / "ao16.png")
    rough_path = _save(ao16.copy(), tmp_path / "rough16.png")
    out = _convert(tmp_path, base_color=str(color),
                   out_dir=str(tmp_path / "out"), ao=str(ao_path),
                   roughness=str(rough_path))
    as_img = np.asarray(Image.open(out["as"]).convert("RGB")).astype(int)
    assert as_img[0, 0, 1] == pytest.approx(64, abs=TOL)
    assert as_img[0, 1, 1] == pytest.approx(128, abs=TOL)
    smdi = np.asarray(Image.open(out["smdi"]).convert("RGB")).astype(int)
    assert smdi[0, 0, 2] == pytest.approx(191, abs=TOL)  # gloss 0.75
    assert smdi[0, 1, 2] == pytest.approx(128, abs=TOL)  # gloss 0.5


def test_pbr_f5_glass_surface_is_rejected_and_points_to_glass_template(
        tmp_path, capsys):
    color, normal = _base_files(tmp_path)
    with pytest.raises(ValueError) as exc:
        _convert(tmp_path, base_color=str(color), normal=str(normal),
                 out_dir=str(tmp_path / "o1"), surface="glass")
    assert "rvmat_template.py glass" in str(exc.value)
    with pytest.raises(SystemExit) as usage:
        pz.main(["--base-color", str(color), "--normal", str(normal),
                 "--normal-convention", "dx", "--surface", "glass",
                 "--stem", "gun", "--out", str(tmp_path / "o2")])
    assert usage.value.code == 2
    assert "rvmat_template.py glass" in capsys.readouterr().err


def test_pbr_f5_alpha_colour_on_non_glass_gets_nozwrite(tmp_path):
    # REVIEW #5 (round 2): Super alone ignores _ca alpha; the measured
    # vanilla remedy is renderFlags[]={"nozwrite"} on every variant.
    transparent = _save(_uniform("RGBA", (8, 8), (200, 100, 50, 70)),
                        tmp_path / "gun_BaseColor.png")
    normal = _save(_uniform("RGB", (8, 8), (10, 200, 30)),
                   tmp_path / "gun_Normal.png")
    out = _convert(tmp_path, base_color=str(transparent), normal=str(normal),
                   out_dir=str(tmp_path / "out"))
    assert Path(out["color"]).name == "gun_ca.png"
    for key in ("rvmat", "rvmat_damage", "rvmat_destruct"):
        text = Path(out[key]).read_text(encoding="utf-8")
        flags = re.search(r"renderFlags\[\]=\s*\{([^}]*)\}", text)
        assert flags and "nozwrite" in flags.group(1).lower(), key


def test_pbr_f5_opaque_colour_has_no_nozwrite(tmp_path):
    color, normal = _base_files(tmp_path)
    out = _convert(tmp_path, base_color=str(color), normal=str(normal),
                   out_dir=str(tmp_path / "out"))
    assert Path(out["color"]).name == "gun_co.png"
    text = Path(out["rvmat"]).read_text(encoding="utf-8")
    assert "nozwrite" not in text.lower()


def test_pbr_p2_15_rerun_with_other_alpha_mode_removes_stale_colour(
        tmp_path):
    # REVIEW #15 (round 2): switching alpha mode in the same out_dir must
    # not leave the previous run's _ca/_co next to the current one.
    out_dir = tmp_path / "out"
    alpha = _save(_uniform("RGBA", (8, 8), (200, 100, 50, 70)),
                  tmp_path / "alpha.png")
    first = _convert(tmp_path, base_color=str(alpha),
                     out_dir=str(out_dir))
    assert Path(first["color"]).name == "gun_ca.png"
    opaque = _save(_uniform("RGBA", (8, 8), (200, 100, 50, 255)),
                   tmp_path / "opaque.png")
    second = _convert(tmp_path, base_color=str(opaque),
                      out_dir=str(out_dir))
    assert Path(second["color"]).name == "gun_co.png"
    assert (out_dir / "gun_co.png").exists()
    assert not (out_dir / "gun_ca.png").exists()


def test_pbr_p2_20_damage_overlay_slashes_are_normalised(tmp_path):
    # REVIEW #20: the library path (which pbr_to_dayz feeds) must emit
    # packed backslash paths just like the CLI does.
    color, normal = _base_files(tmp_path)
    out = _convert(
        tmp_path, base_color=str(color), normal=str(normal),
        out_dir=str(tmp_path / "out"),
        damage_overlay="dz/characters/data/generic_damage_mc.paa")
    text = Path(out["rvmat_damage"]).read_text(encoding="utf-8")
    assert _stage_texture(text, "Stage3") == \
        r"dz\characters\data\generic_damage_mc.paa"


def test_pbr_f19_help_and_clear_error_without_dependencies(tmp_path):
    # REVIEW #19: --help must work, and real work must fail with a clear
    # dependency message (no traceback) when numpy/Pillow are absent.
    script = Path(__file__).resolve().parents[1] / "scripts" / "pbr_to_dayz.py"
    help_run = _run_blocked(script, tmp_path, "--help")
    assert help_run.returncode == 0
    assert "usage" in help_run.stdout.lower()
    assert "Traceback" not in help_run.stderr
    work = _run_blocked(script, tmp_path, "--base-color", "x.png",
                        "--out", "y")
    assert work.returncode == 1
    assert "Traceback" not in work.stderr
    assert "numpy" in work.stderr.lower() or "pillow" in work.stderr.lower()


def test_cli_writes_all_outputs(tmp_path):
    color, normal = _base_files(tmp_path)
    out_dir = tmp_path / "cli_out"
    cli_args = ["--base-color", str(color), "--normal", str(normal),
                "--surface", "METAL", "--stem", "gun",
                "--out", str(out_dir)]
    if _HAS_CONVENTION:
        cli_args += ["--normal-convention", "gl"]
    code = pz.main(cli_args)
    assert code == 0
    for name in ("gun_co.png", "gun_nohq.png", "gun_smdi.png", "gun_as.png",
                 "gun.rvmat", "gun_damage.rvmat", "gun_destruct.rvmat"):
        assert (out_dir / name).exists(), name
    assert pz.main(["--base-color", str(tmp_path / "nope.png"),
                    "--out", str(tmp_path / "x")]) == 1


# --- Round 3: REVIEW 01 / 07 (second review) ----------------------------

def _r3_save(img, path):
    # Safe on a second call: parent creation tolerates existing dirs.
    path.parent.mkdir(parents=True, exist_ok=True)
    img.save(path)
    return path


def test_pbr_r3_01_base_color_i16_is_scaled_to_its_range(tmp_path):
    # Row 01 (round 3): I;16 base colour 16384/32768 is grey 64/128, not
    # saturated white. Helper is exercised twice in this test.
    def _make():
        img = Image.new("I;16", (2, 1))
        img.putpixel((0, 0), 16384)
        img.putpixel((1, 0), 32768)
        return img

    color = _r3_save(_make(), tmp_path / "paper16.png")
    color = _r3_save(_make(), tmp_path / "paper16.png")
    out = _convert(tmp_path, base_color=str(color),
                   out_dir=str(tmp_path / "out"))
    px = Image.open(out["color"]).convert("RGB")
    assert px.getpixel((0, 0)) == pytest.approx((64, 64, 64), abs=TOL)
    assert px.getpixel((1, 0)) == pytest.approx((128, 128, 128), abs=TOL)


def test_pbr_r3_01_admitted_modes_are_accepted(tmp_path):
    # Row 01 (round 3): L, LA, RGB, RGBA, P and I;16 are the admitted modes.
    cases = []
    cases.append(_r3_save(Image.new("L", (2, 1), 100), tmp_path / "m_l.png"))
    cases.append(_r3_save(Image.new("LA", (2, 1), (100, 255)),
                          tmp_path / "m_la.png"))
    cases.append(_r3_save(Image.new("RGB", (2, 1), (10, 20, 30)),
                          tmp_path / "m_rgb.png"))
    cases.append(_r3_save(Image.new("RGBA", (2, 1), (10, 20, 30, 255)),
                          tmp_path / "m_rgba.png"))
    pal = Image.new("P", (2, 1), 1)
    pal.putpalette([0, 0, 0, 10, 20, 30] + [0, 0, 0] * 254)
    cases.append(_r3_save(pal, tmp_path / "m_p.png"))
    wide = Image.new("I;16", (2, 1), 32768)
    cases.append(_r3_save(wide, tmp_path / "m_i16.png"))
    for index, path in enumerate(cases):
        out = _convert(tmp_path, base_color=str(path),
                       out_dir=str(tmp_path / f"o{index}"), stem=f"s{index}")
        assert Path(out["color"]).exists(), path
    # The I;16 case must also carry its scaled value, not a saturation.
    px = Image.open(tmp_path / "o5" / "s5_co.png").convert("RGB")
    assert px.getpixel((0, 0)) == pytest.approx((128, 128, 128), abs=TOL)


def test_pbr_r3_01_float_mode_is_rejected_before_any_output(tmp_path):
    # Row 01 (round 3): TIFF float (mode F) is outside the contract and is
    # rejected with a clear message before anything is written, whether it
    # arrives as a derived map or as the base colour.
    rgb = _r3_save(Image.new("RGB", (3, 2), (5, 10, 20)), tmp_path / "c.png")
    floating = Image.new("F", (3, 2), 0.5)
    floating.putpixel((0, 0), 0.25)
    float_path = _r3_save(floating, tmp_path / "float.tiff")
    out_dir = tmp_path / "float-out"
    with pytest.raises(ValueError) as exc:
        _convert(tmp_path, base_color=str(rgb), out_dir=str(out_dir),
                 ao=str(float_path), roughness=str(float_path))
    assert "F" in str(exc.value) and (
        "mode" in str(exc.value).lower()
        or "unsupported" in str(exc.value).lower())
    assert not out_dir.exists() or not any(out_dir.iterdir())
    out2 = tmp_path / "float-base-out"
    with pytest.raises(ValueError):
        _convert(tmp_path, base_color=str(float_path), out_dir=str(out2))
    assert not out2.exists() or not any(out2.iterdir())


def test_pbr_r3_07_no_normal_needs_no_convention_api(tmp_path):
    # Row 07 (round 3): --normal-convention is only mandatory with a
    # normal. Without a normal the API succeeds and emits the flat NOHQ.
    color = _r3_save(Image.new("RGB", (4, 4), (20, 100, 200)),
                     tmp_path / "c.png")
    out = pz.convert(base_color=str(color), out_dir=str(tmp_path / "out"),
                     stem="gun", surface="METAL")
    assert set(out) == {"color", "nohq", "smdi", "as", "rvmat",
                        "rvmat_damage", "rvmat_destruct"}
    assert Image.open(out["nohq"]).convert("RGB").getpixel((0, 0)) == (
        128, 128, 255)
    for path in out.values():
        assert Path(path).exists()


def test_pbr_r3_07_no_normal_needs_no_convention_cli(tmp_path):
    # Row 07 (round 3): the documented minimum (base colour + out only)
    # exits 0 via the CLI and writes all seven outputs.
    color = _r3_save(Image.new("RGB", (4, 4), (20, 100, 200)),
                     tmp_path / "c.png")
    out_dir = tmp_path / "cli-out"
    assert pz.main(["--base-color", str(color), "--out", str(out_dir)]) == 0
    stem = Path(color).stem
    for name in (f"{stem}_co.png", f"{stem}_nohq.png", f"{stem}_smdi.png",
                 f"{stem}_as.png", f"{stem}.rvmat", f"{stem}_damage.rvmat",
                 f"{stem}_destruct.rvmat"):
        assert (out_dir / name).exists(), name
    assert Image.open(out_dir / f"{stem}_nohq.png").convert(
        "RGB").getpixel((0, 0)) == (128, 128, 255)


def _half_metal(tmp_path):
    """8x4 set: left half dielectric, right half metal; roughness 0.2."""
    metal = np.zeros((4, 8), np.uint8)
    metal[:, 4:] = 255
    return dict(
        base_color=_save(_uniform("RGB", (8, 4), (150, 100, 50)), tmp_path / "b.png"),
        metallic=_save(Image.fromarray(metal, "L"), tmp_path / "m.png"),
        roughness=_save(_uniform("L", (8, 4), 51), tmp_path / "r.png"),
        out_dir=tmp_path / "out",
    )


@pytest.mark.parametrize("name", ["weapon", "tool"])
def test_profile_darkens_only_metal_and_raises_specular(tmp_path, name):
    prof = pz.PROFILES[name]
    paths = _convert(tmp_path, profile=name, **_half_metal(tmp_path))
    co = np.asarray(Image.open(paths["color"]).convert("RGB")).astype(int)
    smdi = np.asarray(Image.open(paths["smdi"]).convert("RGB")).astype(int)
    assert tuple(co[0, 0]) == (150, 100, 50)
    assert np.allclose(co[0, 7], np.array([150, 100, 50]) * prof["diffuse"], atol=1)
    scale = 0.35 + 0.65 * 0.8
    assert abs(smdi[0, 0, 1] - 255 * prof["base"] * scale) <= TOL
    assert abs(smdi[0, 7, 1] - 255 * prof["peak"] * scale) <= TOL
    assert abs(smdi[0, 7, 2] - 204) <= TOL  # gloss is untouched
    text = paths["rvmat"].read_text(encoding="utf-8")
    assert "specular[]={0.8,0.8,0.8,1};" in text
    assert "specularPower=150;" in text and "fresnel(0.7,0.8)" in text


def test_profile_is_opt_in(tmp_path):
    paths = _convert(tmp_path, **_half_metal(tmp_path))
    co = np.asarray(Image.open(paths["color"]).convert("RGB"))
    assert (co == (150, 100, 50)).all()
    assert "specular[]={0.4,0.4,0.4,1};" in paths["rvmat"].read_text(encoding="utf-8")


def test_profile_rejects_missing_metallic_and_unknown_name(tmp_path):
    kwargs = _half_metal(tmp_path)
    with pytest.raises(ValueError, match="profile must be"):
        _convert(tmp_path, profile="chrome", **kwargs)
    kwargs.pop("metallic")
    with pytest.raises(ValueError, match="metallic source"):
        _convert(tmp_path, profile="weapon", **kwargs)
    assert not kwargs["out_dir"].exists()


def test_physical_profile_without_metallic_needs_a_non_metal_surface(tmp_path):
    """Wood, plastic or cloth sets often come without a metallic map."""
    k = _half_metal(tmp_path)
    k.pop("metallic")
    with pytest.raises(ValueError, match="not metal"):
        _convert(tmp_path, profile="physical", **k)          # surface METAL: all of it would be metal
    assert not k["out_dir"].exists()
    paths = _convert(tmp_path, profile="physical", surface="WOOD", **k)
    prof = pz.PROFILES["physical"]
    peak = prof["specular"] * pz.fresnel_f0(*prof["nk"])
    smdi = np.asarray(Image.open(paths["smdi"]).convert("RGB")) / 255.0
    source = np.asarray(Image.open(k["base_color"]).convert("RGB")).astype(int)
    colour = np.asarray(Image.open(paths["color"]).convert("RGB")).astype(int)
    assert np.allclose(peak * smdi[:, :, 1], 0.04 * (1 - 0.2 ** 4), atol=0.5 / 255 * peak + 1e-6)
    assert abs(colour - source).max() <= 1
    text = paths["rvmat"].read_text(encoding="utf-8")
    assert "specularPower=125;" in text and prof["fresnel"] in text   # 5 / 0.2**2


def test_profile_cli(tmp_path):
    k = _half_metal(tmp_path)
    rc = pz.main(["--base-color", str(k["base_color"]), "--metallic", str(k["metallic"]),
                  "--roughness", str(k["roughness"]), "--profile", "weapon",
                  "--stem", "gun", "--out", str(k["out_dir"])])
    assert rc == 0
    co = np.asarray(Image.open(k["out_dir"] / "gun_co.png").convert("RGB"))
    assert abs(int(co[0, 7, 0]) - 57) <= 1


@pytest.mark.parametrize("n,k,expected", [(0.7, 0.8, 0.207), (3.31, 4.4, 0.651)])
def test_fresnel_f0(n, k, expected):
    assert pz.fresnel_f0(n, k) == pytest.approx(expected, abs=1e-3)


def test_physical_profile_reflects_the_source(tmp_path):
    """specular[] x G x F0 has to give 4 % on paint and the metal's own reflectance."""
    prof = pz.PROFILES["physical"]
    f0 = pz.fresnel_f0(*prof["nk"])
    k = _half_metal(tmp_path)
    _save(_uniform("RGB", (8, 4), (120, 120, 120)), tmp_path / "b.png")
    paths = _convert(tmp_path, profile="physical", **k)
    co = np.asarray(Image.open(paths["color"]).convert("RGB")).astype(int)
    smdi = np.asarray(Image.open(paths["smdi"]).convert("RGB")) / 255.0
    metal = float(pz._to_linear(np.float64(120 / 255)))
    step = 0.5 / 255 * prof["specular"] * f0 + 1e-6
    assert prof["specular"] * f0 * smdi[0, 0, 1] == pytest.approx(0.04 * (1 - 0.2 ** 4), abs=step)
    assert prof["specular"] * f0 * smdi[0, 7, 1] == pytest.approx(
        metal * 1.05 * (1 - 0.75 * 0.2 ** 2), abs=step)
    assert abs(co[0, 0] - 120).max() <= 1      # paint keeps its colour
    assert co[0, 7].max() < 40                 # metal has almost no diffuse
    text = paths["rvmat"].read_text(encoding="utf-8")
    assert "specularPower=125;" in text and prof["fresnel"] in text   # 5 / 0.2**2


def test_measured_maps_occlusion_and_lobe():
    one = np.ones((1, 4), np.float32)
    rough = np.array([[0.1, 0.35, 0.6, 1.0]], np.float32)
    grey = np.full((1, 4, 3), 0.5, np.float32)
    args = dict(specular=1.0, power=150.0, f0=0.65)
    co, g, b, occ = pz.measured_super_maps(grey, one, rough, one, **args)
    co_dark, g_dark, b_dark, occ_dark = pz.measured_super_maps(
        grey, one, rough, one * 0.5, **args)
    assert np.allclose(g_dark, g * 0.5)        # _as does not reach the reflection
    assert np.allclose(co_dark, co) and np.allclose(b_dark, b)
    assert np.allclose(occ, 1.0) and np.allclose(occ_dark, 0.5 ** 0.5)
    assert np.allclose(b[0] * 150.0, [150.0, 8 / 0.35 ** 2, 30.0, 30.0], atol=1e-3)
    assert (np.diff(co[0, 1:, 0]) >= 0).all() and co[0, 0, 0] < co[0, 1, 0]
    assert (np.diff(g[0]) < 0).all()           # rough metal: less mirror, more matte
    # a matte material keeps B at 1: its low specularPower does the work
    _, _, b, _ = pz.measured_super_maps(grey, one, rough, one, specular=1.0, power=20.0, f0=0.65)
    assert np.allclose(b, 1.0)


def test_metal_tint_keeps_hue_out_of_the_grey_channel():
    brass = np.array([0.91, 0.78, 0.42])
    colour = np.tile(pz._to_srgb(brass), (2, 2, 1))
    metal = np.array([[1.0, 1.0], [0.0, 0.0]])
    colour[1] = (0.0, 0.0, 1.0)                # paint does not count
    tint = np.array(pz.metal_tint(colour, metal))
    assert float(tint @ np.array(pz._LUMA)) == pytest.approx(1.0, abs=1e-4)
    assert np.allclose(tint / tint.max(), brass / brass.max(), atol=1e-3)
    one = np.ones((2, 2), np.float32)
    level = pz.specular_level(colour, metal, f0=0.65, least=1.0, tint=tint)
    assert level > 1.0                         # brass reflects more than G = 1 allows
    _, g, _, _ = pz.measured_super_maps(
        colour, metal, one * 0.2, one, specular=level, power=150.0, f0=0.65, tint=tint)
    assert np.allclose(level * g[0, 0] * tint * 0.65, brass * 1.05 * 0.97, atol=5e-3)
    # without a tint the hue that G cannot carry goes to the colour map
    co, _, _, _ = pz.measured_super_maps(
        colour, metal, one * 0.2, one, specular=1.0, power=150.0, f0=0.65)
    assert co[0, 0, 0] > co[0, 0, 1] > co[0, 0, 2]
    assert pz.metal_tint(np.full((2, 2, 3), 0.5), one) == (1.0, 1.0, 1.0)
    assert pz.metal_tint(colour, metal * 0) == (1.0, 1.0, 1.0)


def test_tint_with_a_zero_channel_stays_finite():
    """Saturated metals with a channel at zero: no 0 / 0 in the tint."""
    gold = np.tile(np.array([255, 204, 0], np.float32) / 255.0, (2, 2, 1))
    one = np.ones((2, 2), np.float32)
    tint = np.array(pz.metal_tint(gold, one), dtype=np.float32)
    assert tint[2] == 0 and tint[0] > tint[1] > 0
    level = pz.specular_level(gold, one, f0=0.65, least=1.0, tint=tint)
    assert np.isfinite(level) and level > 1.0
    co, g, b, occ = pz.measured_super_maps(
        gold, one, one * 0.4, one, specular=level, power=150.0, f0=0.65,
        tint=tint)
    assert all(np.isfinite(a).all() for a in (co, g, b, occ))
    assert co[0, 0].max() > 0 and g[0, 0] > 0


def test_specular_level_only_grows_when_metal_needs_it():
    steel = np.full((4, 4, 3), float(pz._to_srgb(np.float64(0.56))), np.float32)
    one = np.ones((4, 4), np.float32)
    assert pz.specular_level(steel, one, f0=0.651, least=1.0) == 1.0
    level = pz.specular_level(steel, one, f0=0.207, least=1.5)
    assert level == pytest.approx(1.05 * 0.56 / 0.207, abs=0.02)
    # paint is never a reason to raise it
    assert pz.specular_level(steel, one * 0, f0=0.207, least=1.5) == 1.5


def test_physical_profile_does_not_clip_bright_metal(tmp_path):
    k = _half_metal(tmp_path)
    _save(_uniform("RGB", (8, 4), (244, 244, 244)), tmp_path / "b.png")  # aluminium
    paths = _convert(tmp_path, profile="physical", **k)
    smdi = np.asarray(Image.open(paths["smdi"]).convert("RGB"))
    text = paths["rvmat"].read_text(encoding="utf-8")
    level = float(re.search(r"specular\[\]=\{([\d.]+),", text)[1])
    prof = pz.PROFILES["physical"]
    assert level > prof["specular"] and smdi[0, 7, 1] < 255
    shown = level * pz.fresnel_f0(*prof["nk"]) * smdi[0, 7, 1] / 255
    metal = float(pz._to_linear(np.float64(244 / 255)))
    assert shown == pytest.approx(1.05 * 0.97 * metal, abs=0.01)


@pytest.mark.parametrize("rough,power,gloss", [
    (0.05, 300, 255),   # polished: as high as it goes
    (0.35, 41, 255),    # 5 / 0.35**2
    (0.50, 20, 255),
    (0.90, 10, 255),    # as low as it goes
])
def test_physical_profile_power_follows_the_roughness(tmp_path, rough, power, gloss):
    size = (8, 8)
    base = _save(_uniform("RGB", size, (90, 60, 40)), tmp_path / "c_co.png")
    ro = _save(_uniform("L", size, round(rough * 255)), tmp_path / "c_r.png")
    out = tmp_path / "out"
    assert pz.main(["--base-color", str(base), "--roughness", str(ro), "--surface", "WOOD",
                    "--profile", "physical", "--stem", "c", "--out", str(out)]) == 0
    text = (out / "c.rvmat").read_text(encoding="utf-8")
    assert float(re.search(r"specularPower=([\d.]+);", text)[1]) == pytest.approx(power, abs=1)
    smdi = np.asarray(Image.open(out / "c_smdi.png"))
    assert abs(int(smdi[0, 0, 2]) - gloss) <= 6
    # the damage materials keep the same power
    assert f"specularPower={re.search(r'specularPower=([^;]+);', text)[1]};" in (
        out / "c_damage.rvmat").read_text(encoding="utf-8")


def test_fitted_power_uses_the_glossier_quarter():
    rough = np.full((10, 10), 0.9)
    rough[:3] = 0.4
    assert pz.fitted_power(rough) == pytest.approx(np.rint(5 / 0.4 ** 2))
    rough[2:] = 0.9
    assert pz.fitted_power(rough) == 10.0


def test_physical_profile_options(tmp_path):
    k = _half_metal(tmp_path)
    argv = ["--base-color", str(k["base_color"]), "--metallic", str(k["metallic"]),
            "--roughness", str(k["roughness"]), "--stem", "gun",
            "--out", str(k["out_dir"])]
    for extra in (["--tint-specular"], ["--specular-power", "300"],
                  ["--profile", "weapon", "--specular-power", "300"],
                  ["--profile", "weapon", "--specular-power", "auto"],
                  ["--profile", "physical", "--specular-power", "4"],
                  ["--profile", "physical", "--specular-power", "sharp"]):
        assert pz.main(argv + extra) == 1, extra
        assert not k["out_dir"].exists()
    assert pz.main(argv + ["--profile", "physical", "--tint-specular",
                           "--specular-power", "1000"]) == 0
    text = (k["out_dir"] / "gun.rvmat").read_text(encoding="utf-8")
    assert "specularPower=1000;" in text
    red, green, blue = (float(v) for v in re.search(
        r"specular\[\]=\{([^}]*)\}", text)[1].split(",")[:3])
    assert red > 1.0 > blue and red > green > blue


def test_physical_profile_softens_the_occlusion_map(tmp_path):
    """_as also darkens the direct sun, so it carries the square root."""
    size = (4, 4)
    base = _save(_uniform("RGB", size, (90, 60, 40)), tmp_path / "o_co.png")
    rough = _save(_uniform("L", size, 128), tmp_path / "o_r.png")
    ao = _save(_uniform("L", size, 64), tmp_path / "o_ao.png")
    argv = ["--base-color", str(base), "--roughness", str(rough), "--ao", str(ao),
            "--surface", "WOOD", "--stem", "o"]
    assert pz.main(argv + ["--profile", "physical", "--out", str(tmp_path / "p")]) == 0
    assert pz.main(argv + ["--out", str(tmp_path / "d")]) == 0
    soft, plain = (np.asarray(Image.open(tmp_path / d / "o_as.png"))[0, 0] for d in "pd")
    assert abs(int(soft[1]) - 128) <= 1 and plain[1] == 64
    assert soft[0] == soft[2] == 255
    explicit = tmp_path / "e"
    assert pz.main(argv + ["--profile", "physical", "--specular-power", "auto",
                           "--out", str(explicit)]) == 0
    assert (explicit / "o.rvmat").read_text(encoding="utf-8") == (
        tmp_path / "p" / "o.rvmat").read_text(encoding="utf-8")


def _tinted_grey_legacy(base, hue):
    allowed = hue > 0
    if not allowed.any():
        return np.min(base, axis=-1)
    safe = np.where(allowed, hue, np.float32(1.0))
    return np.where(allowed, base / safe, np.float32(np.inf)).min(axis=-1)


class _TintedGreyArray(np.ndarray):
    pass


def _tinted_grey_outcome(fn, base, hue, policy):
    import warnings

    with warnings.catch_warnings(record=True) as caught, np.errstate(all=policy):
        warnings.simplefilter("always")
        try:
            result = fn(base, hue)
            array = np.asarray(result)
            outcome = (type(result), array.shape, array.dtype, array.strides,
                       array.flags.writeable, array.tobytes())
        except (ValueError, FloatingPointError, TypeError) as exc:
            outcome = (type(exc), str(exc))
    return outcome, [(w.category, str(w.message)) for w in caught]


@pytest.mark.parametrize("policy", ["warn", "raise"])
@pytest.mark.parametrize("hue", [
    (1., 1., 1.), (.25, .5, .875), (0., .5, 1.), (-0., .5, 1.),
    (-.25, .5, 1.), (np.nan, .5, 1.), (0., -1., np.nan),
    (np.inf, .5, 2.), (np.inf, 0., .5), (1e-40, .5, np.inf),
])
def test_tinted_grey_positive_hue_and_fallbacks_match_legacy(hue, policy):
    rows = np.array([[0., -0., 1.], [2., .5, np.inf],
                     [np.nan, 3., 4.], [-np.inf, np.finfo(np.float32).max, 1e-40]],
                    dtype=np.float32)
    h = np.array(hue, dtype=np.float32)
    for base in (rows, np.asfortranarray(rows), rows[::-1],
                 np.repeat(rows, 2, axis=-1)[:, ::2], rows.astype(np.float64),
                 rows.view(_TintedGreyArray), rows[:0], rows[0],
                 np.array(.75, dtype=np.float32)):
        before = base.tobytes(), h.tobytes()
        assert _tinted_grey_outcome(pz._tinted_grey, base, h, policy) == (
            _tinted_grey_outcome(_tinted_grey_legacy, base, h, policy))
        assert (base.tobytes(), h.tobytes()) == before


def test_tinted_grey_unusual_hue_shape_dtype_and_subclass():
    base = np.arange(24, dtype=np.float32).reshape(8, 3)
    hue = np.array([.25, .5, .9], dtype=np.float32)
    for h in (hue.astype(np.float64), hue.astype(np.float16),
              hue.view(_TintedGreyArray), hue.reshape(1, 3), hue[:2],
              np.repeat(hue, 2)[::2]):
        assert _tinted_grey_outcome(pz._tinted_grey, base, h, "warn") == (
            _tinted_grey_outcome(_tinted_grey_legacy, base, h, "warn"))


def test_tinted_grey_measured_maps_match_legacy(monkeypatch):
    rng = np.random.default_rng(99)
    base = rng.random((32, 32, 3), dtype=np.float32)
    metal, rough, ao = (rng.random((32, 32), dtype=np.float32) for _ in range(3))
    args = (base, metal, rough, ao)
    kw = dict(specular=2., power=150., f0=.65, tint=(.7, 1.1, 1.2))
    got = pz.measured_super_maps(*args, **kw)
    with monkeypatch.context() as patch:
        patch.setattr(pz, "_tinted_grey", _tinted_grey_legacy)
        expected = pz.measured_super_maps(*args, **kw)
    assert len(got) == len(expected)
    for left, right in zip(got, expected):
        assert left.dtype == right.dtype and left.shape == right.shape
        assert left.tobytes() == right.tobytes()


def test_tinted_grey_default_filter_deduplicates_division_warning():
    import warnings

    base = np.array([np.finfo(np.float32).max, 0, 0], dtype=np.float32)
    hues = [np.array(h, dtype=np.float32)
            for h in ((.5, 1., 1.), (.5, 0., 1.), (.5, 1., 1.))]
    seen = []
    for fn in (pz._tinted_grey, _tinted_grey_legacy):
        results = []
        with warnings.catch_warnings(record=True) as caught, np.errstate(over="warn"):
            warnings.simplefilter("default")
            for hue in hues:
                results.append(np.asarray(fn(base, hue)).tobytes())
        seen.append((results, [(w.category, str(w.message)) for w in caught]))
    assert seen[0] == seen[1]
    assert seen[0][1] == [(RuntimeWarning, "overflow encountered in divide")]
