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
import warnings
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

# Opt-in calibration. weapon and tool copy the exposed-metal medians of vanilla
# weapons and tools: ``diffuse`` multiplies the stored colour bytes where
# metallic = 1; ``peak``/``base`` feed ``metal_to_specular``; ``specular`` is the
# rvmat specular[] of the base material (references/pbr-to-super.md).
PROFILES: dict[str, dict] = {
    "weapon": {"diffuse": 0.38, "peak": 0.58, "base": 0.145, "specular": 0.8,
               "power": 150, "fresnel": "#(ai,32,128,1)fresnel(0.7,0.8)"},
    "tool": {"diffuse": 0.60, "peak": 0.70, "base": 0.145, "specular": 0.8,
             "power": 150, "fresnel": "#(ai,32,128,1)fresnel(0.7,0.8)"},
    # Does not copy vanilla levels: it inverts the Super shader as measured in
    # game, so the result looks like the PBR source (``measured_super_maps``).
    # One rule for metal, paint, wood, plastic, cloth...; specularPower follows
    # the roughness map and specular[] grows if a metal needs it.
    "physical": {"measured": True, "specular": 1.2, "power": "auto",
                 "nk": (0.9, 1.8), "fresnel": "#(ai,64,64,1)fresnel(0.9,1.8)"},
}
_LUMA = (0.2126, 0.7152, 0.0722)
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


def fresnel_f0(n: float, k: float) -> float:
    """Reflectance at normal incidence of ``fresnel(n,k)``."""
    return ((n - 1.0) ** 2 + k * k) / ((n + 1.0) ** 2 + k * k)


def _to_linear(values):
    """Decode sRGB values in ``[0, 1]``."""
    return np.where(values <= 0.04045, values / 12.92,
                    ((values + 0.055) / 1.055) ** 2.4)


def _to_srgb(values):
    """Encode linear values in ``[0, 1]`` as sRGB."""
    return np.where(values <= 0.0031308, values * 12.92,
                    1.055 * np.maximum(values, 1e-9) ** (1.0 / 2.4) - 0.055)


def metal_tint(colour, metallic) -> tuple[float, float, float]:
    """Mean colour of the metal texels, scaled to luminance 1.

    ``colour`` is sRGB in ``[0, 1]``. Goes into ``specular[]``, because G is
    grey and cannot carry the hue of brass or copper. Neutral metal, or no
    metal at all, returns ``(1, 1, 1)``.
    """
    _load_dependencies()
    weight = np.where(np.asarray(metallic) > 0.5, metallic, 0.0)
    total = float(weight.sum())
    if total <= 0.0:
        return (1.0, 1.0, 1.0)
    linear = _to_linear(np.asarray(colour, dtype=np.float32))
    mean = [float((linear[..., i] * weight).sum()) / total for i in range(3)]
    luma = sum(c * w for c, w in zip(mean, _LUMA))
    if luma <= 0.0 or (max(mean) - min(mean)) / luma < 0.08:
        return (1.0, 1.0, 1.0)
    return tuple(c / luma for c in mean)


def _tinted_grey(base, hue):
    """Largest grey that fits under ``base`` when multiplied by ``hue``.

    Channels where ``hue`` is zero carry no light and constrain nothing, so
    they are skipped instead of dividing zero by zero; a saturated metal
    (gold, copper, anodised red) has one of them at zero.
    """
    _load_dependencies()
    allowed = hue > 0
    if not allowed.any():
        return np.min(base, axis=-1)
    fast = (
        type(base) is np.ndarray
        and type(hue) is np.ndarray
        and base.dtype == np.float32
        and hue.dtype == np.float32
        and base.ndim >= 1
        and base.shape[-1] == 3
        and hue.shape == (3,)
        and allowed.all()
    )
    divisor = hue if fast else np.where(allowed, hue, np.float32(1.0))
    quotient = base / divisor
    if not fast:
        quotient = np.where(allowed, quotient, np.float32(np.inf))
    return quotient.min(axis=-1)


def specular_level(colour, metallic, *, f0: float, least: float,
                   tint=(1.0, 1.0, 1.0)) -> float:
    """``specular[]`` that lets G reach the brightest metal without clipping.

    G stops at 1, so ``specular[] x f0`` is the most a texel can reflect.
    Returns ``least`` unless the metal texels (99th percentile) need more.
    """
    _load_dependencies()
    metal = np.asarray(metallic) > 0.5
    if not metal.any():
        return float(least)
    linear = _to_linear(np.asarray(colour, dtype=np.float32)[metal])
    grey = _tinted_grey(linear, np.asarray(tint, dtype=np.float32))
    need = 1.05 * float(np.percentile(grey, 99)) / f0
    return max(float(least), float(np.ceil(need * 100.0) / 100.0))


def fitted_power(roughness) -> float:
    """``specularPower`` for the glossier quarter of a roughness map.

    The sun highlight is as strong as ``specularPower`` (up to about 137) and B
    cannot dim it, only widen it. With 300 on everything, cloth, rubber and old
    wood shine in the sun like wet plastic.
    """
    _load_dependencies()
    glossy = max(float(np.percentile(np.asarray(roughness), 25)), 0.05)
    return float(np.clip(np.rint(5.0 / glossy ** 2), 10.0, 300.0))


def measured_super_maps(colour, metallic, roughness, ao, *, specular: float,
                        power: float, f0: float, tint=(1.0, 1.0, 1.0)):
    """Maps that make the Super shader show a metallic/roughness material.

    ``colour`` is sRGB in ``[0, 1]`` with three channels; the other maps are
    single channels of the same size. Returns the new sRGB colour, G, B and the
    occlusion for ``_as``. The constants invert the shader response measured in
    game (references/pbr-to-super.md): ``specular[] x G x fresnel`` is the
    reflection, ``specularPower x B`` its sharpness, and ``_as`` darkens the
    direct sun too but no reflection. That is why the occlusion goes into G as
    it is and into ``_as`` as its square root.
    """
    _load_dependencies()
    base = _to_linear(np.asarray(colour, dtype=np.float32))
    metal = np.clip(np.asarray(metallic, dtype=np.float32), 0.0, 1.0)
    rough = np.clip(np.asarray(roughness, dtype=np.float32), 0.0, 1.0)
    shade = np.clip(np.asarray(ao, dtype=np.float32), 0.0, 1.0)
    hue = np.asarray(tint, dtype=np.float32)
    grey = _tinted_grey(base, hue)             # what a grey G can reflect
    excess = base - grey[..., None] * hue      # the hue that it cannot
    square = rough * rough
    ramp = np.clip((rough - 0.23) / 0.53, 0.0, 1.0)
    scatter = 0.5 * ramp * ramp * (3.0 - 2.0 * ramp)   # rough metal looks matte
    out = (
        base * (1.0 - metal)[..., None]
        + (scatter * metal)[..., None] * base
        + (0.35 * metal)[..., None] * excess
        + (0.02 * square * (1.0 - metal))[..., None]
    )
    reflect = (
        0.04 * (1.0 - square * square) * (1.0 - metal)
        + 1.05 * (1.0 - 0.75 * square) * grey * metal
    )
    exponent = np.clip(
        8.0 / np.maximum(rough, 0.05) ** 2, min(30.0, power), power
    )
    return (
        np.clip(_to_srgb(np.clip(out, 0.0, 1.0)), 0.0, 1.0),
        np.clip(reflect / (specular * f0) * shade, 0.0, 1.0),
        exponent / power,
        np.sqrt(shade),
    )


def _to_byte(values) -> np.ndarray:
    """Convert a float channel in ``[0, 1]`` to bytes, round-half-to-even."""
    source = np.asarray(values, dtype=np.float64)

    # Preserve the exact original expression for scalar/0-D and empty
    # inputs, where return-type/layout quirks and allocation savings do
    # not justify taking the in-place path.
    if source.ndim == 0 or source.size == 0:
        return np.rint(
            np.clip(source, 0.0, 1.0) * 255.0
        ).astype(np.uint8)

    clipped = np.clip(source, 0.0, 1.0)

    # np.clip normally returns a fresh private buffer when out is omitted.
    # If an unusual path returns the input, a view, or a read-only result,
    # fall back to the original out-of-place chain instead of mutating it.
    if clipped is source or clipped.base is not None or not clipped.flags.writeable:
        return np.rint(clipped * 255.0).astype(np.uint8)

    # Reuse the private clip result for the remaining full-size float64
    # operations.  Operation order and rounding mode are unchanged:
    # clip -> multiply 255 -> rint -> uint8 cast.
    np.multiply(clipped, 255.0, out=clipped)
    np.rint(clipped, out=clipped)
    return clipped.astype(np.uint8)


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
    rgb = np.asarray(_resized(image, size, "RGB"), dtype=np.uint8)
    total = np.add(rgb[:, :, 0], rgb[:, :, 1], dtype=np.uint16)
    total += rgb[:, :, 2]
    return (total / 3.0) / 255.0


def _normal_rgb(image, size: tuple[int, int]):
    """X, Y, Z of a normal map, also when another game keeps X in alpha."""
    rgba = np.asarray(_resized(image, size, "RGBA"), dtype=np.uint8)
    if np.ptp(rgba[:, :, 0]) <= 2 and np.ptp(rgba[:, :, 3]) > 8:
        warnings.warn("the normal map keeps X in its alpha channel and nothing "
                      "in red; X taken from alpha", stacklevel=2)
        rgb = rgba[:, :, :3].copy()
        rgb[:, :, 0] = rgba[:, :, 3]
        return rgb
    return rgba[:, :, :3].copy()


def _with_blue(normal_rgb):
    """The normal map with Z in blue, rebuilt when the file keeps none there.

    The game ignores blue, but ImageToPAA divides the vector by its length
    before it stores X and Y: a two-channel map with blue at 128 turns every
    slope into a wall, and with 255 or 0 it flattens the steep ones.
    """
    # For large byte RGB arrays, only 256 x 256 red/green pairs are
    # possible. Keep the original path for small or nonstandard arrays.
    if (type(normal_rgb) is np.ndarray
            and normal_rgb.dtype == np.uint8
            and normal_rgb.ndim == 3
            and normal_rgb.shape[2] == 3
            and normal_rgb.shape[0] * normal_rgb.shape[1] >= 262144):
        flat = max(np.ptp(normal_rgb[:, :, 0]),
                   np.ptp(normal_rgb[:, :, 1])) <= 8
        if flat:
            return normal_rgb

        levels = np.arange(256, dtype=np.uint8)
        red = levels[np.newaxis, :] / 127.5 - 1.0
        green = levels[:, np.newaxis] / 127.5 - 1.0
        blue_table = np.rint(
            (np.sqrt(np.clip(1.0 - (red ** 2 + green ** 2), 0.0, 1.0))
             + 1.0) * 127.5
        ).astype(np.uint8)
        blue = blue_table[normal_rgb[:, :, 1], normal_rgb[:, :, 0]]
        off = np.abs(normal_rgb[:, :, 2].astype(np.int16)
                     - blue.astype(np.int16))
        constant = np.ptp(normal_rgb[:, :, 2]) <= 2 and off.max() > 2
        if not (constant or off.mean() > 12):
            return normal_rgb
        warnings.warn("the blue channel of the normal map is not Z; rebuilt from "
                      "red and green", stacklevel=2)
        return np.dstack([normal_rgb[:, :, :2], blue])

    slopes = normal_rgb[:, :, :2] / 127.5 - 1.0
    blue = np.rint((np.sqrt(np.clip(1.0 - (slopes ** 2).sum(-1), 0.0, 1.0))
                    + 1.0) * 127.5)
    off = np.abs(normal_rgb[:, :, 2] - blue)
    flat = max(np.ptp(normal_rgb[:, :, 0]), np.ptp(normal_rgb[:, :, 1])) <= 8
    constant = np.ptp(normal_rgb[:, :, 2]) <= 2 and off.max() > 2
    if flat or not (constant or off.mean() > 12):
        return normal_rgb
    warnings.warn("the blue channel of the normal map is not Z; rebuilt from "
                  "red and green", stacklevel=2)
    return np.dstack([normal_rgb[:, :, :2], blue.astype(np.uint8)])


def _packed(image, size: tuple[int, int]):
    """Read a packed RGB map as three channels in ``[0, 1]``."""
    if _is_wide(image):
        grey = _grey(image, size)
        return np.repeat(grey[:, :, None], 3, axis=2)
    rgb = np.asarray(_resized(image, size, "RGB"), dtype=np.uint8)
    return np.divide(rgb, 255.0, dtype=np.float64)


def _scale_specular(text: str, factor: float, tint=(1.0, 1.0, 1.0)) -> str:
    """Multiply the RGB of ``specular[]`` by ``factor``, keeping its alpha."""
    def repl(match):
        values = [float(v) for v in match.group(2).split(",")]
        rgb = ",".join(f"{v * factor * t:.6g}" for v, t in zip(values, tint))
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
    profile=None,
    tint_specular=False,
    specular_power=None,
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
    ``profile`` ``"weapon"``/``"tool"`` darkens the colour map and raises the
    specular where the metallic map is white. It needs a real metallic source
    (``orm``, ``mr`` or ``metallic``) and takes the place of ``base`` and
    ``metal_peak``. ``"physical"`` instead rewrites colour, G and B so that the
    shader shows the PBR source (:func:`measured_super_maps`). It works for any
    opaque material: without a metallic source, ``surface`` has to be one that
    is not metal (``WOOD``, ``PLASTIC``, ``CLOTH``...). Only it accepts
    ``tint_specular`` (hue of the metal into ``specular[]``) and
    ``specular_power`` (a number instead of :func:`fitted_power`).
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
    calibration = None
    measured = PROFILES.get(str(profile).strip().lower(), {})
    if (tint_specular or specular_power is not None) and not measured.get("measured"):
        raise ValueError(
            "tint_specular and specular_power need profile physical"
        )
    if profile is not None:
        key = str(profile).strip().lower()
        if key not in PROFILES:
            raise ValueError(
                f"profile must be one of {sorted(PROFILES)}, got {profile!r}"
            )
        if orm is None and mr is None and metallic is None and not (
            measured.get("measured") and preset["metal"] == 0.0
        ):
            raise ValueError(
                "profile needs a metallic source (orm, mr or metallic); without "
                "one the whole atlas would be darkened. physical also accepts a "
                "surface that is not metal, such as WOOD, PLASTIC or CLOTH"
            )
        calibration = dict(PROFILES[key])
        if calibration.get("measured"):
            if specular_power is not None:
                if str(specular_power).strip().lower() == "auto":
                    calibration["power"] = "auto"
                elif 5 <= float(specular_power) <= 1000:
                    calibration["power"] = f"{float(specular_power):g}"
                else:
                    raise ValueError(
                        "specular_power must be auto or between 5 and 1000"
                    )
            calibration["tinted"] = bool(tint_specular)
        else:
            base, metal_peak = calibration["base"], calibration["peak"]
        preset = {**preset, "specular_power": calibration["power"],
                  "fresnel": calibration["fresnel"]}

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
            profile=calibration,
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
        normal_rgb = _normal_rgb(opened["normal"], target)
        if convention == "gl":
            normal_rgb[:, :, 1] = 255 - normal_rgb[:, :, 1]
        nohq = Image.fromarray(_with_blue(normal_rgb), "RGB")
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

    tint = (1.0, 1.0, 1.0)
    if profile is not None and profile.get("measured"):
        colour = color_rgba_arr[:, :, :3] / np.float32(255.0)
        if profile["power"] == "auto":
            profile["power"] = f"{fitted_power(roughness_arr):g}"
            preset = {**preset, "specular_power": profile["power"]}
        if profile["tinted"]:
            tint = metal_tint(colour, metallic_arr)
        f0 = fresnel_f0(*profile["nk"])
        profile["specular"] = specular_level(
            colour, metallic_arr, f0=f0, least=profile["specular"], tint=tint
        )
        colour, specular_arr, gloss_arr, ao_arr = measured_super_maps(
            colour, metallic_arr, roughness_arr, ao_arr,
            specular=profile["specular"], power=float(profile["power"]),
            f0=f0, tint=tint,
        )
        fitted = color_rgba_arr.copy()
        fitted[:, :, :3] = _to_byte(colour)
        color_rgba = Image.fromarray(fitted, "RGBA")
    elif profile is not None:
        keep = 1.0 - np.clip(metallic_arr, 0.0, 1.0) * (1.0 - profile["diffuse"])
        dark = color_rgba_arr.copy()
        dark[:, :, :3] = np.rint(color_rgba_arr[:, :, :3] * keep[:, :, None])
        color_rgba = Image.fromarray(dark, "RGBA")

    if profile is None or not profile.get("measured"):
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
            text = _scale_specular(
                text, profile["specular"] / _TEMPLATE_SPECULAR, tint
            )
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
    parser.add_argument("--profile", choices=sorted(PROFILES),
                        help="physical: rewrite the maps so the shader shows "
                             "the PBR source, for any opaque material. "
                             "weapon/tool: bring metal texels to vanilla "
                             "levels. Needs a metallic source, or physical "
                             "with a --surface that is not metal.")
    parser.add_argument("--tint-specular", action="store_true",
                        help="With physical: put the hue of the metal "
                             "(brass, copper) into specular[]. Only for a "
                             "section that is all the same metal.")
    parser.add_argument("--specular-power",
                        help="With physical: specularPower of the rvmat, 5 to "
                             "1000. The default, auto, is 5 / r^2 with r the "
                             "roughness of the glossier quarter of the map "
                             "(10 to 300).")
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
            profile=args.profile,
            tint_specular=args.tint_specular,
            specular_power=args.specular_power,
            prefix=args.prefix,
        )
    except (ValueError, OSError, ImportError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
