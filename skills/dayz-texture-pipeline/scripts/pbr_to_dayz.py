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
                    normal_convention="gl",
                    orm="gun_ORM.png",
                    out_dir="out", stem="gun", surface="METAL")

Usage from the command line::

    python pbr_to_dayz.py --base-color gun_BaseColor.png \\
        --normal gun_Normal.png --normal-convention gl --orm gun_ORM.png \\
        --surface METAL --stem gun --out out

The normal convention is mandatory whenever a normal map is supplied: it must
have been measured first (``normal_convention.py``), never guessed. The glass
surface is not the generic Super material and is refused here; use the glass
templates in ``rvmat_template.py`` instead.

numpy and Pillow are imported lazily so ``--help`` works without them; a real
invocation fails with a clear message naming the missing dependency.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

import rvmat_template
import surface_preset

np = None
Image = None

_GLASS_MESSAGE = (
    "the glass surface is not the generic Super material; "
    "use rvmat_template.py glass"
)
_AS_PROCEDURAL = 'texture="#(argb,8,8,3)color(1,1,1,1,AS)";'

_DEFAULT_FRESNEL_LINE = 'texture="#(ai,32,1,1)fresnel(1.12,0.78)";'
_DEFAULT_POWER_LINE = "specularPower=80;"

# Opt-in metal calibration. ``diffuse`` multiplies the stored colour bytes where
# metallic = 1; ``peak``/``base`` feed ``metal_to_specular``; ``specular`` is the
# rvmat specular[] of the base material. Levels follow the exposed-metal medians
# of vanilla weapons and tools (references/metal-pbr-calibration.md). [DESIGN]:
# compared offline only, not in game.
METAL_PROFILES: dict[str, dict] = {
    "weapon": {"diffuse": 0.38, "peak": 0.58, "base": 0.145, "specular": 0.8,
               "power": 150, "fresnel": "#(ai,32,128,1)fresnel(0.7,0.8)"},
    "tool": {"diffuse": 0.60, "peak": 0.70, "base": 0.145, "specular": 0.8,
             "power": 150, "fresnel": "#(ai,32,128,1)fresnel(0.7,0.8)"},
}
_TEMPLATE_SPECULAR = 0.4  # specular[] written by rvmat_template.render_super


def _load_dependencies() -> None:
    """Import numpy and Pillow lazily, with a dependency-named error."""
    global np, Image
    if np is None:
        try:
            import numpy
        except ImportError as exc:  # pragma: no cover - exercised in subprocess
            raise ImportError(
                "numpy is required by pbr_to_dayz; install it with "
                "'pip install numpy'"
            ) from exc
        np = numpy
    if Image is None:
        try:
            from PIL import Image as _Image
        except ImportError as exc:  # pragma: no cover - exercised in subprocess
            raise ImportError(
                "Pillow is required by pbr_to_dayz; install it with "
                "'pip install Pillow'"
            ) from exc
        Image = _Image


def _bilinear():
    """Return the bilinear resampling enum across Pillow versions."""
    try:
        return Image.Resampling.BILINEAR
    except AttributeError:  # pragma: no cover - very old Pillow
        return Image.BILINEAR


def metal_to_specular(metal, gloss, *, base: float = 0.10, peak: float = 0.32,
                      gloss_min: float = 0.35, gloss_max: float = 1.0):
    """Blend metallic and glossiness weights into a specular weight.

    ``metal`` and ``gloss`` are float arrays in ``[0, 1]`` of identical shape.
    The result is a float64 array of the same shape:
    ``(base + (peak - base) * metal) * (gloss_min + (gloss_max - gloss_min) *
    gloss)`` with each input clipped to ``[0, 1]``.
    """
    _load_dependencies()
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
    return np.rint(
        np.clip(np.asarray(values, dtype=np.float64), 0.0, 1.0) * 255.0
    ).astype(np.uint8)


def _require_file(value, label: str) -> Path:
    path = Path(value)
    if not path.is_file():
        raise FileNotFoundError(f"{label} file not found: {path}")
    return path


def _resized(image, size: tuple[int, int], mode: str):
    converted = image.convert(mode)
    if converted.size != size:
        converted = converted.resize(size, _bilinear())
    return converted


def _is_wide(image) -> bool:
    """True for sixteen-bit greyscale images that must scale over 0..65535."""
    mode = image.mode
    return mode.startswith("I;16") or mode == "I"


_ADMITTED_MODES = frozenset({"L", "LA", "RGB", "RGBA", "P"})


def _validate_mode(image, filename: str, key: str) -> None:
    """Reject image modes the contract does not admit, before any output.

    Pillow can open a TIFF float map as mode ``F``; reading it as grey would
    silently produce zeros or saturation, so it is refused with a diagnostic
    instead of being quantised as if it were byte data.
    """
    mode = image.mode
    if mode in _ADMITTED_MODES or mode.startswith("I;16") or mode == "I":
        return
    raise ValueError(
        f"unsupported image mode {mode!r} for {key} file {filename}; admitted "
        "modes are L, LA, RGB, RGBA, P and 16-bit integer (I;16)"
    )


def _color_to_rgba(image, size: tuple[int, int]):
    """Load a colour image as RGBA, scaling sixteen-bit greys over its range."""
    if _is_wide(image):
        work = image.convert("I")
        if work.size != size:
            work = work.resize(size, _bilinear())
        grey = np.asarray(work, dtype=np.float64) / 65535.0
        byte = _to_byte(grey)
        arr = np.empty((grey.shape[0], grey.shape[1], 4), dtype=np.uint8)
        arr[:, :, 0] = byte
        arr[:, :, 1] = byte
        arr[:, :, 2] = byte
        arr[:, :, 3] = 255
        return Image.fromarray(arr, "RGBA")
    return _resized(image, size, "RGBA")


def _grey(image, size: tuple[int, int]):
    """Read a single-channel map as its grey value in ``[0, 1]``.

    Sixteen-bit inputs are scaled over their real range (``v / 65535``) rather
    than saturated to 255.
    """
    if _is_wide(image):
        work = image.convert("I")
        if work.size != size:
            work = work.resize(size, _bilinear())
        return np.asarray(work, dtype=np.float64) / 65535.0
    rgb = np.asarray(_resized(image, size, "RGB"), dtype=np.float64)
    return rgb.mean(axis=2) / 255.0


def _packed(image, size: tuple[int, int]):
    """Read a packed RGB map as three channels in ``[0, 1]``."""
    if _is_wide(image):
        grey = _grey(image, size)
        return np.repeat(grey[:, :, None], 3, axis=2)
    return np.asarray(_resized(image, size, "RGB"), dtype=np.float64) / 255.0


def _scale_specular(text: str, factor: float) -> str:
    """Multiply the RGB of ``specular[]`` by ``factor``, keeping its alpha."""
    def repl(match):
        values = [float(v) for v in match.group(2).split(",")]
        rgb = ",".join(f"{v * factor:.6g}" for v in values[:3])
        return f"{match.group(1)}{rgb},{values[3]:.6g}}}"

    text, count = re.subn(r"(specular\[\]=\{)([^}]*)\}", repl, text)
    if count != 1:
        raise ValueError(f"expected one specular[] in the template, found {count}")
    return text


def _apply_surface(text: str, preset: dict) -> str:
    """Replace the template's placeholder power/fresnel with a preset's."""
    text = text.replace(
        _DEFAULT_FRESNEL_LINE, f'texture="{preset["fresnel"]}";'
    )
    text = text.replace(
        _DEFAULT_POWER_LINE, f"specularPower={preset['specular_power']};"
    )
    return text


def _point_stage4(text: str, prefix: str, ao_present: bool) -> str:
    """Point Stage4 at the generated ``_as`` map when an AO source exists."""
    if not ao_present:
        return text
    return text.replace(_AS_PROCEDURAL, f'texture="{prefix}_as.paa";')


def _add_nozwrite(text: str) -> str:
    """Add ``renderFlags[]={"nozwrite"}`` after the specularPower line."""
    line = 'renderFlags[]={"nozwrite"};\n'
    return re.sub(r"(specularPower=[^\n]*;\n)", r"\1" + line, text, count=1)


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
    metal_profile=None,
    normal_convention=None,
    damage_overlay=r"dz\weapons\data\weapons_damage_generic_mc.paa",
    destruct_overlay=r"dz\weapons\data\weapons_destruct_generic_mc.paa",
) -> dict[str, Path]:
    """Convert a PBR texture set into DayZ PNGs and three ``.rvmat`` files.

    Image arguments are paths (or ``None``). Missing files raise
    ``FileNotFoundError`` and an unknown ``surface`` raises ``ValueError``.
    ``normal_convention`` (``"gl"``/``"dx"``, case-insensitive) is mandatory
    **only** when ``normal`` is given: omitting it then raises
    :class:`TypeError`, because the convention must be measured, not guessed.
    Without a normal it may be omitted and a flat NOHQ is emitted.
    ``metal_profile`` (``"weapon"``/``"tool"``) darkens the colour map and raises
    the specular where the metallic map is white. It needs a real metallic
    source (``orm``, ``mr`` or ``metallic``) and takes the place of ``base`` and
    ``metal_peak``.
    The returned dict has the keys ``color, nohq, smdi, as, rvmat,
    rvmat_damage, rvmat_destruct``, each a :class:`~pathlib.Path`.
    """
    _load_dependencies()

    if str(surface).strip().upper() == "GLASS":
        raise ValueError(_GLASS_MESSAGE)
    convention = None
    if normal is not None and normal_convention is None:
        raise TypeError(
            "normal_convention is required when a normal map is given (gl or dx)"
        )
    if normal_convention is not None:
        convention = str(normal_convention).strip().lower()
        if convention not in ("gl", "dx"):
            raise ValueError(
                "normal_convention must be 'gl' or 'dx', got "
                f"{normal_convention!r}"
            )

    preset = surface_preset.preset(surface)
    profile = None
    if metal_profile is not None:
        key = str(metal_profile).strip().lower()
        if key not in METAL_PROFILES:
            raise ValueError(
                f"metal_profile must be one of {sorted(METAL_PROFILES)}, got "
                f"{metal_profile!r}"
            )
        if orm is None and mr is None and metallic is None:
            raise ValueError(
                "metal_profile needs a metallic source (orm, mr or metallic); "
                "without one the whole atlas would be darkened"
            )
        profile = METAL_PROFILES[key]
        base, metal_peak = profile["base"], profile["peak"]
        preset = {**preset, "specular_power": profile["power"],
                  "fresnel": profile["fresnel"]}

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
        for key, image in opened.items():
            _validate_mode(image, checked[key].name, key)
        return _convert_open(
            opened,
            out_dir=Path(out_dir),
            stem=stem,
            preset=preset,
            prefix=prefix,
            base=base,
            metal_peak=metal_peak,
            profile=profile,
            convention=convention,
            damage_overlay=damage_overlay,
            destruct_overlay=destruct_overlay,
        )
    finally:
        for image in opened.values():
            image.close()


def _convert_open(
    opened: dict,
    *,
    out_dir: Path,
    stem: str,
    preset: dict,
    prefix,
    base,
    metal_peak: float,
    profile,
    convention: str,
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

    color_rgba = _color_to_rgba(opened["color"], target)
    color_rgba_arr = np.asarray(color_rgba)
    opaque = bool((color_rgba_arr[:, :, 3] == 255).all())

    if "normal" in opened:
        normal_rgb = np.asarray(
            _resized(opened["normal"], target, "RGB"), dtype=np.uint8
        ).copy()
        if convention == "gl":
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
    ao_present = False

    if "orm" in opened:
        packed = _packed(opened["orm"], target)
        ao_arr = packed[:, :, 0]
        roughness_arr = packed[:, :, 1]
        metallic_arr = packed[:, :, 2]
        ao_present = True

    if "mr" in opened:
        packed_mr = _packed(opened["mr"], target)
        roughness_arr = packed_mr[:, :, 1]
        metallic_arr = packed_mr[:, :, 2]

    if "roughness" in opened:
        roughness_arr = _grey(opened["roughness"], target)
    if "metallic" in opened:
        metallic_arr = _grey(opened["metallic"], target)
    if "ao" in opened:
        ao_arr = _grey(opened["ao"], target)
        ao_present = True

    if profile is not None:
        keep = 1.0 - np.clip(metallic_arr, 0.0, 1.0) * (1.0 - profile["diffuse"])
        dark = color_rgba_arr.copy()
        dark[:, :, :3] = np.rint(color_rgba_arr[:, :, :3] * keep[:, :, None])
        color_rgba = Image.fromarray(dark, "RGBA")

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
        stale = out_dir / f"{stem}_ca.png"
        color_rgba.convert("RGB").save(color_path)
    else:
        color_path = out_dir / f"{stem}_ca.png"
        stale = out_dir / f"{stem}_co.png"
        color_rgba.save(color_path)
    if stale.exists() and stale != color_path:
        stale.unlink()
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

    prefix_value = rvmat_template.normalize_prefix(
        stem if prefix is None else str(prefix)
    )

    def finish(text: str) -> str:
        text = _apply_surface(text, preset)
        if profile is not None:
            text = _scale_specular(text, profile["specular"] / _TEMPLATE_SPECULAR)
        text = _point_stage4(text, prefix_value, ao_present)
        if not opaque:
            text = _add_nozwrite(text)
        return text

    base_text = finish(rvmat_template.render_super(prefix_value))
    damage_text = finish(
        rvmat_template.render_damage(prefix_value, damage_overlay, level="damage")
    )
    destruct_text = finish(
        rvmat_template.render_damage(prefix_value, destruct_overlay, level="destruct")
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
    parser.add_argument("--normal-convention", choices=["dx", "gl"],
                        help="Normal map convention (required with --normal).")
    parser.add_argument("--orm", help="Packed occlusion/roughness/metallic map.")
    parser.add_argument("--mr", help="Packed roughness/metallic map.")
    parser.add_argument("--roughness", help="Separate roughness map.")
    parser.add_argument("--metallic", help="Separate metallic map.")
    parser.add_argument("--ao", help="Separate ambient-occlusion map.")
    parser.add_argument("--surface", default="METAL",
                        help="Surface preset key (default METAL).")
    parser.add_argument("--metal-profile", choices=sorted(METAL_PROFILES),
                        help="Calibrate metal texels to vanilla weapon or tool "
                             "levels: darker colour, stronger specular. Needs a "
                             "metallic source.")
    parser.add_argument("--stem", help="Output name stem (default: base-colour stem).")
    parser.add_argument("--prefix", help="Packed prefix for the .rvmat stages.")
    parser.add_argument("--out", required=True, help="Output directory.")
    args = parser.parse_args(argv)

    if args.surface.strip().lower() == "glass":
        parser.error(_GLASS_MESSAGE)
    if args.normal and not args.normal_convention:
        parser.error("--normal-convention {dx,gl} is required with --normal")

    stem = args.stem if args.stem else Path(args.base_color).stem
    try:
        convert(
            base_color=args.base_color,
            normal=args.normal,
            normal_convention=args.normal_convention,
            orm=args.orm,
            mr=args.mr,
            roughness=args.roughness,
            metallic=args.metallic,
            ao=args.ao,
            out_dir=args.out,
            stem=stem,
            surface=args.surface,
            metal_profile=args.metal_profile,
            prefix=args.prefix,
        )
    except (ValueError, OSError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
