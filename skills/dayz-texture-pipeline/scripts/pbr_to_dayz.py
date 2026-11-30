#!/usr/bin/env python3
"""Build DayZ PNG intermediates and starter .rvmat files from a PBR set.

The input is a base-colour image plus optional normal, packed ORM/MR and
single-channel roughness/metallic/AO maps. The output is the set of PNGs the
engine consumes (``_co``/``_ca``, ``_nohq``, ``_smdi``, ``_as``) and three
Super/Super ``.rvmat`` files (base, damage, destruct). No Blender and no PAA
conversion happen here; feeding the PNGs to ImageToPAA is ``paa_convert.py``.

Usage as a library::

    from pbr_to_dayz import convert
    paths = convert(base_color="gun_BaseColor.png",
                    normal="gun_Normal.png",
                    orm="gun_ORM.png",
                    out_dir="out", stem="gun", surface="METAL")

Usage from the command line::

    python pbr_to_dayz.py --base-color gun_BaseColor.png \\
        --normal gun_Normal.png --orm gun_ORM.png \\
        --surface METAL --stem gun --out out

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import numpy as np
from PIL import Image

import rvmat_template
import surface_preset

_DEFAULT_FRESNEL_LINE = 'texture="#(ai,32,1,1)fresnel(1.12,0.78)";'
_DEFAULT_POWER_LINE = "specularPower=80;"


def metal_to_specular(metal, gloss, *, base: float = 0.10, peak: float = 0.32,
                      gloss_min: float = 0.35, gloss_max: float = 1.0):
    """Blend metallic and glossiness weights into a specular byte value.

    ``metal`` and ``gloss`` are float arrays in ``[0, 1]`` of identical shape.
    The result is a float64 array of the same shape:
    ``(base + (peak - base) * metal) * (gloss_min + (gloss_max - gloss_min) *
    gloss)`` with each input clipped to ``[0, 1]``.
    """
    metal_arr = np.asarray(metal, dtype=np.float64)
    gloss_arr = np.asarray(gloss, dtype=np.float64)
    if metal_arr.shape != gloss_arr.shape:
        raise ValueError(
            "metal and gloss must have identical shapes, got "
            f"{metal_arr.shape} and {gloss_arr.shape}"
        )
    metal_c = np.clip(metal_arr, 0.0, 1.0)
    gloss_c = np.clip(gloss_arr, 0.0, 1.0)
    specular = (base + (peak - base) * metal_c) * (
        gloss_min + (gloss_max - gloss_min) * gloss_c
    )
    return specular.astype(np.float64)


def _to_byte(values) -> np.ndarray:
    """Convert a float channel in ``[0, 1]`` to bytes, round-half-to-even."""
    return np.rint(np.clip(np.asarray(values, dtype=np.float64), 0.0, 1.0) * 255.0).astype(
        np.uint8
    )


def _require_file(value, label: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise FileNotFoundError(f"{label} file not found: {path}")
    return path


def _resized(image: Image.Image, size: tuple[int, int], mode: str) -> Image.Image:
    converted = image.convert(mode)
    if converted.size != size:
        converted = converted.resize(size, Image.BILINEAR)
    return converted


def _grey(image: Image.Image, size: tuple[int, int]) -> np.ndarray:
    """Read a single-channel map as its grey (mean RGB) value in ``[0, 1]``."""
    rgb = np.asarray(_resized(image, size, "RGB"), dtype=np.float64)
    return rgb.mean(axis=2) / 255.0


def _apply_surface(text: str, preset: dict) -> str:
    """Replace the template's placeholder power/fresnel with a preset's."""
    text = text.replace(
        _DEFAULT_FRESNEL_LINE, f'texture="{preset["fresnel"]}";'
    )
    text = text.replace(
        _DEFAULT_POWER_LINE, f"specularPower={preset['specular_power']};"
    )
    return text


def convert(
    *,
    base_color,
    normal=None,
    orm=None,
    mr=None,
    roughness=None,
    metallic=None,
    ao=None,
    out_dir,
    stem,
    surface="METAL",
    prefix=None,
    base=None,
    metal_peak=0.32,
    flip_green=True,
    damage_overlay=r"dz\weapons\data\weapons_damage_generic_mc.paa",
    destruct_overlay=r"dz\weapons\data\weapons_destruct_generic_mc.paa",
) -> dict[str, Path]:
    """Convert a PBR texture set into DayZ PNGs and three ``.rvmat`` files.

    Image arguments are paths (or ``None``). Missing files raise
    ``FileNotFoundError`` and an unknown ``surface`` raises ``ValueError``.
    The returned dict has the keys ``color, nohq, smdi, as, rvmat,
    rvmat_damage, rvmat_destruct``, each a :class:`~pathlib.Path`.
    """
    preset = surface_preset.preset(surface)

    sources = {
        "color": base_color,
        "normal": normal,
        "orm": orm,
        "mr": mr,
        "roughness": roughness,
        "metallic": metallic,
        "ao": ao,
    }
    checked: dict[str, Path] = {"color": _require_file(base_color, "base colour")}
    for key in ("normal", "orm", "mr", "roughness", "metallic", "ao"):
        value = sources[key]
        if value is not None:
            checked[key] = _require_file(value, key)

    opened = {key: Image.open(path) for key, path in checked.items()}
    try:
        return _convert_open(
            opened,
            out_dir=Path(out_dir),
            stem=stem,
            preset=preset,
            prefix=prefix,
            base=base,
            metal_peak=metal_peak,
            flip_green=flip_green,
            damage_overlay=damage_overlay,
            destruct_overlay=destruct_overlay,
        )
    finally:
        for image in opened.values():
            image.close()


def _convert_open(
    opened: dict[str, Image.Image],
    *,
    out_dir: Path,
    stem: str,
    preset: dict,
    prefix,
    base,
    metal_peak: float,
    flip_green: bool,
    damage_overlay: str,
    destruct_overlay: str,
) -> dict[str, Path]:
    base_size = opened["color"].size
    target = base_size
    max_area = base_size[0] * base_size[1]
    for key in ("normal", "orm", "mr", "roughness", "metallic", "ao"):
        image = opened.get(key)
        if image is None:
            continue
        width, height = image.size
        if width * height > max_area:
            max_area = width * height
            target = (width, height)

    color_rgba = _resized(opened["color"], target, "RGBA")
    color_rgba_arr = np.asarray(color_rgba)
    opaque = bool((color_rgba_arr[:, :, 3] == 255).all())

    if "normal" in opened:
        normal_rgb = np.asarray(
            _resized(opened["normal"], target, "RGB"), dtype=np.uint8
        ).copy()
        if flip_green:
            normal_rgb[:, :, 1] = 255 - normal_rgb[:, :, 1]
        nohq = Image.fromarray(normal_rgb, "RGB")
    else:
        nohq = Image.new("RGB", target, (128, 128, 255))

    height, width = target[1], target[0]
    metallic_arr = np.full((height, width), float(preset["metal"]), dtype=np.float64)
    roughness_arr = np.full(
        (height, width), 1.0 - float(preset["gloss"]), dtype=np.float64
    )
    ao_arr = np.ones((height, width), dtype=np.float64)

    if "orm" in opened:
        packed = np.asarray(
            _resized(opened["orm"], target, "RGB"), dtype=np.float64
        ) / 255.0
        ao_arr = packed[:, :, 0]
        roughness_arr = packed[:, :, 1]
        metallic_arr = packed[:, :, 2]

    if "mr" in opened:
        packed_mr = np.asarray(
            _resized(opened["mr"], target, "RGB"), dtype=np.float64
        ) / 255.0
        roughness_arr = packed_mr[:, :, 1]
        metallic_arr = packed_mr[:, :, 2]

    if "roughness" in opened:
        roughness_arr = _grey(opened["roughness"], target)
    if "metallic" in opened:
        metallic_arr = _grey(opened["metallic"], target)
    if "ao" in opened:
        ao_arr = _grey(opened["ao"], target)

    gloss_arr = 1.0 - roughness_arr
    spec_base = float(preset["base"]) if base is None else float(base)
    specular_arr = metal_to_specular(
        metallic_arr, gloss_arr, base=spec_base, peak=metal_peak
    )

    smdi_arr = np.empty((height, width, 3), dtype=np.uint8)
    smdi_arr[:, :, 0] = 255
    smdi_arr[:, :, 1] = _to_byte(specular_arr)
    smdi_arr[:, :, 2] = _to_byte(gloss_arr)
    smdi = Image.fromarray(smdi_arr, "RGB")

    as_arr = np.empty((height, width, 3), dtype=np.uint8)
    as_arr[:, :, 0] = 255
    as_arr[:, :, 1] = _to_byte(ao_arr)
    as_arr[:, :, 2] = 255
    as_image = Image.fromarray(as_arr, "RGB")

    out_dir.mkdir(parents=True, exist_ok=True)
    paths: dict[str, Path] = {}

    if opaque:
        color_path = out_dir / f"{stem}_co.png"
        color_rgba.convert("RGB").save(color_path)
    else:
        color_path = out_dir / f"{stem}_ca.png"
        color_rgba.save(color_path)
    paths["color"] = color_path

    nohq_path = out_dir / f"{stem}_nohq.png"
    nohq.save(nohq_path)
    paths["nohq"] = nohq_path

    smdi_path = out_dir / f"{stem}_smdi.png"
    smdi.save(smdi_path)
    paths["smdi"] = smdi_path

    as_path = out_dir / f"{stem}_as.png"
    as_image.save(as_path)
    paths["as"] = as_path

    prefix_value = stem if prefix is None else prefix
    base_text = _apply_surface(rvmat_template.render_super(prefix_value), preset)
    damage_text = _apply_surface(
        rvmat_template.render_damage(prefix_value, damage_overlay, level="damage"),
        preset,
    )
    destruct_text = _apply_surface(
        rvmat_template.render_damage(prefix_value, destruct_overlay, level="destruct"),
        preset,
    )

    rvmat_path = out_dir / f"{stem}.rvmat"
    rvmat_path.write_text(base_text, encoding="utf-8")
    paths["rvmat"] = rvmat_path

    damage_path = out_dir / f"{stem}_damage.rvmat"
    damage_path.write_text(damage_text, encoding="utf-8")
    paths["rvmat_damage"] = damage_path

    destruct_path = out_dir / f"{stem}_destruct.rvmat"
    destruct_path.write_text(destruct_text, encoding="utf-8")
    paths["rvmat_destruct"] = destruct_path

    return paths


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Convert a PBR texture set into DayZ PNGs and .rvmat files."
    )
    parser.add_argument("--base-color", required=True,
                        help="Base-colour texture.")
    parser.add_argument("--normal", help="Tangent-space normal map.")
    parser.add_argument("--orm", help="Packed occlusion/roughness/metallic map.")
    parser.add_argument("--mr", help="Packed roughness/metallic map.")
    parser.add_argument("--roughness", help="Separate roughness map.")
    parser.add_argument("--metallic", help="Separate metallic map.")
    parser.add_argument("--ao", help="Separate ambient-occlusion map.")
    parser.add_argument("--surface", default="METAL",
                        help="Surface preset key (default METAL).")
    parser.add_argument("--stem", help="Output name stem (default: base-colour stem).")
    parser.add_argument("--prefix", help="Packed prefix for the .rvmat stages.")
    parser.add_argument("--out", required=True, help="Output directory.")
    args = parser.parse_args(argv)

    stem = args.stem if args.stem else Path(args.base_color).stem
    try:
        convert(
            base_color=args.base_color,
            normal=args.normal,
            orm=args.orm,
            mr=args.mr,
            roughness=args.roughness,
            metallic=args.metallic,
            ao=args.ao,
            out_dir=args.out,
            stem=stem,
            surface=args.surface,
            prefix=args.prefix,
        )
    except (ValueError, OSError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
