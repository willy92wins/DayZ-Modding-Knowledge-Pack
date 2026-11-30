#!/usr/bin/env python3
"""Contract tests for scripts/pbr_to_dayz.py (numpy + Pillow).

Run: python -m pytest skills/dayz-texture-pipeline/tests/test_pbr_to_dayz.py -q
"""
import re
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


def _convert(tmp_path, **kwargs):
    kwargs.setdefault("stem", "gun")
    kwargs.setdefault("surface", "METAL")
    return pz.convert(**kwargs)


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


def test_cli_writes_all_outputs(tmp_path):
    color, normal = _base_files(tmp_path)
    out_dir = tmp_path / "cli_out"
    code = pz.main(["--base-color", str(color), "--normal", str(normal),
                    "--surface", "METAL", "--stem", "gun",
                    "--out", str(out_dir)])
    assert code == 0
    for name in ("gun_co.png", "gun_nohq.png", "gun_smdi.png", "gun_as.png",
                 "gun.rvmat", "gun_damage.rvmat", "gun_destruct.rvmat"):
        assert (out_dir / name).exists(), name
    assert pz.main(["--base-color", str(tmp_path / "nope.png"),
                    "--out", str(tmp_path / "x")]) == 1
