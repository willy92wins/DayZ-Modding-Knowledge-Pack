#!/usr/bin/env python3
"""Show how a Super ``.rvmat`` will look in DayZ without opening the game.

Draws a ball that carries the whole texture on its visible half, under three
lights measured in game: midday, overcast and low sun. When the
metallic/roughness source is given as well, a second row shows the same ball
lit by a GGX model under the same light, and the mean difference on screen is
printed.

    python super_preview.py out/gun.rvmat --root P:\\ --out gun_preview.png \\
        --base-color gun_BaseColor.png --metallic gun_Metallic.png \\
        --roughness gun_Roughness.png --ao gun_AO.png

The formula and the lights are photographs turned into numbers
(references/pbr-to-super.md, DayZDiag 1.30.164.484, one place and one set of
video settings); nothing comes from the code of the engine. The result is a
prediction: it chooses between recipes, and the game has the last word.

Every map is read with the same UV, so ``uvTransform`` is ignored. Detail (DT)
and macro (MC) maps count only when they are a procedural colour. Relief finer
than a pixel is averaged. Textures are looked up next to the ``.rvmat`` as
``.png`` or ``.paa``, then under ``--root``. A ``.paa`` other than the Stage7
image needs ``--tool`` (ImageToPAA.exe).

numpy and Pillow are imported lazily so ``--help`` works without them.
"""

from __future__ import annotations

import argparse
import re
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

import paa_convert
import pbr_to_dayz as pbr
import rvmat_lint as rv

np = None
Image = None

# Measured in game. ``sun``: direction towards the sun in world axes (x east,
# y up, z north). ``direct``: sunlight on a white surface that faces it.
# ``ground`` + ``sky`` x height of the normal: ambient light. ``env``:
# brightness of a white texel of the Stage7 image. ``cap``: the specularPower
# at which the sun highlight stops growing. ``curve``: logarithm of the light
# that shows as each level of _SCREEN.
_SCREEN = (0, 2, 5, 10, 16, 24, 34, 46, 60, 76, 94, 112, 130, 148, 166, 184,
           202, 220, 238, 255)
LIGHTS: dict[str, dict] = {
    "midday": {
        "sun": (-0.0219, 0.4977, -0.8671), "direct": (2.052, 1.803, 1.775),
        "ground": (0.055, 0.095, 0.128), "sky": (0.248, 0.392, 0.522),
        "env": (1.392, 1.480, 1.634), "cap": 137.0,
        "curve": (-9.78, -8.58, -7.5, -6.13, -5.23, -4.59, -3.92, -3.34,
                  -2.88, -2.4, -2.0, -1.64, -1.33, -1.05, -0.78, -0.52,
                  -0.25, 0.05, 0.31, 1.15)},
    "overcast": {
        "sun": (-0.0227, 0.4985, -0.8666), "direct": (0.761, 0.772, 0.873),
        "ground": (0.266, 0.365, 0.471), "sky": (1.512, 2.052, 2.615),
        "env": (2.233, 2.868, 3.584), "cap": 31.0,
        "curve": (-6.06, -4.99, -4.08, -3.34, -2.79, -2.23, -1.68, -1.16,
                  -0.68, -0.22, 0.2, 0.55, 0.86, 1.15, 1.33, 1.51, 1.68,
                  1.84, 2.0, 2.15)},
    "low sun": {
        "sun": (0.8596, 0.3811, -0.3403), "direct": (4.084, 3.561, 3.509),
        "ground": (0.142, 0.228, 0.309), "sky": (0.705, 1.049, 1.380),
        "env": (2.966, 3.161, 3.551), "cap": 134.0,
        "curve": (-8.77, -7.74, -6.79, -5.62, -4.54, -3.85, -3.15, -2.62,
                  -2.12, -1.67, -1.26, -0.9, -0.59, -0.3, -0.04, 0.23, 0.5,
                  0.78, 1.12, 1.67)},
}
_SUN_HIGHLIGHT = 0.105
# Level of a 256 px Stage7 image (7 levels, 256 to 4 px) by B x specularPower.
_LEVEL_POWER = (6, 21, 43, 64, 86, 107, 129, 150, 300, 1000)
_LEVEL = (5.95, 5.9, 5.85, 5.5, 4.95, 4.4, 4.05, 3.97, 2.05, 0.05)
_TOWARDS_CAMERA = (0.0, 0.0, -1.0)   # the camera of the measurements looks north
_BACKGROUND = (30, 31, 34)


def _load_dependencies() -> None:
    global np, Image
    pbr._load_dependencies()
    np, Image = pbr.np, pbr.Image


# --- reading -----------------------------------------------------------------

def _dxt1(data: bytes, width: int, height: int):
    """Decode one plain DXT1 level to sRGB values in ``[0, 1]``."""
    across, down = max(1, width // 4), max(1, height // 4)
    blocks = np.frombuffer(data, np.uint8, across * down * 8).reshape(-1, 8)
    ends = blocks[:, :4].copy().view("<u2").astype(np.int64)
    ends_rgb = np.stack([(ends >> 11 & 31) / 31.0, (ends >> 5 & 63) / 63.0,
                         (ends & 31) / 31.0], axis=-1)
    first, second = ends_rgb[:, 0], ends_rgb[:, 1]
    four = (ends[:, 0] > ends[:, 1])[:, None]
    palette = np.stack([
        first, second,
        np.where(four, (2 * first + second) / 3, (first + second) / 2),
        np.where(four, (first + 2 * second) / 3, 0.0)], axis=1)
    bits = blocks[:, 4:].copy().view("<u4")[:, 0]
    index = np.stack([bits >> 2 * i & 3 for i in range(16)], axis=1)
    texels = np.take_along_axis(palette, index[:, :, None].astype(np.int64), 1)
    image = texels.reshape(down, across, 4, 4, 3).transpose(0, 2, 1, 3, 4)
    return image.reshape(down * 4, across * 4, 3)[:height, :width]


def _halved(image):
    """Average every 2 x 2 texels."""
    return (image[::2, ::2] + image[1::2, ::2] + image[::2, 1::2]
            + image[1::2, 1::2]) / 4.0


def read_env(path) -> list:
    """Linear levels of a Stage7 image, largest first, down to 4 px.

    The smaller levels of a ``.paa`` are read as they are, because vanilla does
    not ship plain averages. The largest one is LZO packed in vanilla files; it
    is replaced by the next one enlarged, which only shows when
    ``B x specularPower`` passes 300.
    """
    _load_dependencies()
    path = Path(path)
    if path.suffix.lower() != ".paa":
        levels = [pbr._to_linear(np.asarray(
            Image.open(path).convert("RGB"), dtype=np.float64) / 255.0)]
        if levels[0].shape[0] != levels[0].shape[1]:
            raise ValueError(f"the environment image is not square: {path}")
        while levels[-1].shape[0] >= 8:
            levels.append(_halved(levels[-1]))
        return levels
    data = path.read_bytes()
    if len(data) < 16 or struct.unpack_from("<H", data)[0] != 0xFF01:
        raise ValueError(f"the environment image is not a DXT1 .paa: {path}")
    at = 2
    while data[at:at + 4] == b"GGAT":
        at += 12 + struct.unpack_from("<I", data, at + 8)[0]
    at += 2 + 3 * struct.unpack_from("<H", data, at)[0]
    levels, largest = [], 0
    while at + 7 <= len(data):
        width, height = struct.unpack_from("<HH", data, at)
        size = int.from_bytes(data[at + 4:at + 7], "little")
        if not width or not height:
            break
        packed, width = width & 0x8000, width & 0x7FFF
        largest = largest or width
        if width >= 4 and not packed:
            levels.append(pbr._to_linear(
                _dxt1(data[at + 7:at + 7 + size], width, height)))
        at += 7 + size
    if not levels:
        raise ValueError(f"no plain level to read in {path}")
    while levels[0].shape[1] < largest:
        levels.insert(0, levels[0].repeat(2, axis=0).repeat(2, axis=1))
    return levels


def _procedural(texture: str):
    """``(r, g, b, a)`` of ``#(...)color(r,g,b,a,X)``, else ``None``."""
    match = re.match(r"#\([^)]*\)color\(([^)]*)\)", texture.replace(" ", ""),
                     re.IGNORECASE)
    if not match:
        return None
    values = [float(v) for v in match.group(1).split(",")[:4]]
    return tuple(values + [1.0] * (4 - len(values)))


def _find(texture: str, folder: Path, root) -> Path:
    """File behind a packed path: next to the ``.rvmat``, then under ``root``."""
    name = Path(texture.replace("\\", "/"))
    tried = [folder / f"{name.stem}{ext}" for ext in (".png", ".paa")]
    packed = rv.resolve_packed_path(texture, Path(root) if root else None)
    if packed is not None:
        tried += [packed.with_suffix(".png"), packed]
    for path in tried:
        if path.is_file():
            return path
    raise FileNotFoundError(
        f"texture not found: {texture}; looked in "
        + ", ".join(str(p) for p in tried) + ("" if root else " (no --root)"))


def _read_map(path: Path, tool):
    """Pixels in ``[0, 1]``, three channels; a ``.paa`` goes through ``tool``."""
    if path.suffix.lower() != ".paa":
        with Image.open(path) as image:
            return pbr._packed(image, image.size)
    if not tool:
        raise ValueError(f"--tool (ImageToPAA.exe) is needed to read {path}")
    with tempfile.TemporaryDirectory() as folder:
        out = Path(folder) / (path.stem + ".png")
        run = subprocess.run(
            paa_convert._resolve_prefix(tool) + [str(path), str(out)],
            capture_output=True, text=True, timeout=120)
        if run.returncode != 0 or not out.is_file():
            raise ValueError(f"ImageToPAA could not read {path}: "
                             f"{(run.stdout + run.stderr).strip()[-200:]}")
        with Image.open(out) as image:
            return pbr._packed(image, image.size)


def _fitted(image, width: int = 512):
    """Halve until the texture is about as fine as the ball shows it."""
    while (min(image.shape[:2]) >= 2 * width and image.shape[0] % 2 == 0
           and image.shape[1] % 2 == 0):
        image = _halved(image)
    return image


def read_material(rvmat, *, co=None, env=None, root=None, tool=None) -> dict:
    """Constants and maps of a Super material, ready for :func:`super_light`."""
    _load_dependencies()
    rvmat = Path(rvmat)
    text = rv.strip_comments(rvmat.read_text(encoding="utf-8", errors="replace"))
    shader = rv.string_value(text, "PixelShaderID")
    if (shader or "").lower() != "super":
        raise ValueError(f"{rvmat}: PixelShaderID is {shader!r}, and only Super "
                         "was measured")
    notes, folder = [], rvmat.parent

    def stage(number: int) -> str:
        body = rv.class_body(text, f"Stage{number}")
        return (rv.string_value(body, "texture") or "") if body else ""

    def stage_map(number: int, neutral):
        texture = stage(number)
        if not texture:
            return np.full((1, 1, 3), neutral, dtype=np.float64)
        flat = _procedural(texture)
        if flat is not None:
            return np.array([[flat[:3]]], dtype=np.float64)
        return _fitted(_read_map(_find(texture, folder, root), tool))

    def vector(name: str, default, size: int = 3):
        value = rv.vector_value(text, name)
        values = list(value) if value else list(default)
        return np.array((values + [0.0] * size)[:size], dtype=np.float64)

    if co is None:
        near = [folder / f"{rvmat.stem}{end}" for end in
                ("_co.png", "_ca.png", "_co.paa", "_ca.paa")]
        co = next((p for p in near if p.is_file()), None)
        if co is None:
            raise FileNotFoundError(
                f"no _co next to {rvmat}; give it with --co")
    curve = _curve(stage(6))
    if not curve:
        raise ValueError(f"{rvmat}: Stage6 is not a fresnel(n,k) or "
                         "fresnelGlass(n) texture")
    power = re.search(r"\bspecularPower\s*=\s*([\d.]+)", text, re.IGNORECASE)
    colour = pbr._to_linear(_read_map(Path(co), tool))
    for number, kind, neutral in ((2, "DT", 0.5), (3, "MC", 0.0)):
        flat = _procedural(stage(number)) if stage(number) else (neutral,) * 4
        if flat is None:
            notes.append(f"Stage{number} ({kind}) is a texture and is ignored")
        elif kind == "DT":
            colour = colour * 2.0 * np.array(flat[:3])
        else:
            colour = (colour * (1.0 - flat[3])
                      + pbr._to_linear(np.array(flat[:3])) * flat[3])
    if env is None:
        flat = _procedural(stage(7)) if stage(7) else (0.0,) * 4
        levels = ([pbr._to_linear(np.array([[flat[:3]]]))] if flat is not None
                  else read_env(_find(stage(7), folder, root)))
    else:
        levels = read_env(env)
    smdi = stage_map(5, 0.0)
    power = float(power.group(1)) if power else 1.0
    if power * float(smdi[..., 2].max()) > 300.0:
        notes.append("B x specularPower passes 300: the real reflection is "
                     "sharper than this one")
    return {
        "co": _fitted(colour), "nohq": stage_map(1, (0.5, 0.5, 1.0)),
        "as": stage_map(4, 1.0)[..., 1:2], "g": smdi[..., 1:2],
        "b": smdi[..., 2:3], "specular": vector("specular", (1, 1, 1)),
        "diffuse": vector("diffuse", (1, 1, 1)),
        # RGB plus the fourth number: by day it multiplies the light.
        "emissive": vector("emmisive", (0, 0, 0, 0), 4), "power": power,
        "curve": curve,
        "env": levels, "notes": notes,
    }


def read_source(base_color, *, metallic=None, roughness=None, ao=None,
                orm=None, mr=None) -> dict:
    """The metallic/roughness set, packed the way ``pbr_to_dayz`` reads it."""
    _load_dependencies()

    def grey(path):
        with Image.open(path) as image:
            return pbr._grey(image, image.size)[..., None]

    base = _read_map(Path(base_color), None)
    maps = {"metal": np.zeros((1, 1, 1)), "rough": None, "ao": np.ones((1, 1, 1))}
    if orm:
        packed = _read_map(Path(orm), None)
        maps = {"ao": packed[..., :1], "rough": packed[..., 1:2],
                "metal": packed[..., 2:3]}
    if mr:
        packed = _read_map(Path(mr), None)
        maps.update(rough=packed[..., 1:2], metal=packed[..., 2:3])
    maps.update({k: grey(p) for k, p in
                 (("metal", metallic), ("rough", roughness), ("ao", ao)) if p})
    if maps["rough"] is None:
        raise ValueError("the source needs a roughness map")
    return {"base": _fitted(pbr._to_linear(base)),
            **{k: _fitted(v) for k, v in maps.items()}}


# --- light -------------------------------------------------------------------

def _tap(image, u, v):
    """Bilinear read, clamped at the edges."""
    height, width = image.shape[:2]
    x, y = np.asarray(u) * width - 0.5, np.asarray(v) * height - 0.5
    left, top = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy = (x - left)[..., None], (y - top)[..., None]

    def at(i, j):
        return image[np.clip(j, 0, height - 1), np.clip(i, 0, width - 1)]

    return ((at(left, top) * (1 - fx) + at(left + 1, top) * fx) * (1 - fy)
            + (at(left, top + 1) * (1 - fx) + at(left + 1, top + 1) * fx) * fy)


def _env(levels, direction, level):
    """Stage7 image seen in ``direction`` at a fractional level."""
    level = np.clip(level, 0, len(levels) - 1)
    low = np.floor(level).astype(int)
    part = (level - low)[..., None]
    u, v = 0.5 - 0.5 * direction[..., 0], 0.5 - 0.5 * direction[..., 1]
    out = np.zeros(direction.shape)
    for index in np.unique(np.concatenate([low.ravel(), low.ravel() + 1])):
        if index < len(levels):
            weight = np.where(low == index, 1 - part[..., 0], 0.0) + np.where(
                low + 1 == index, part[..., 0], 0.0)
            out += _tap(levels[index], u, v) * weight[..., None]
    return out


def _curve(texture: str):
    """``(n, k, pane)`` of a Stage6 texture; None when it is another kind."""
    found = re.search(r"\bfresnel\(\s*([\d.]+)\s*,\s*([\d.]+)\s*\)", texture,
                      re.IGNORECASE)
    if found:
        return float(found.group(1)), float(found.group(2)), False
    found = re.search(r"\bfresnelglass\(\s*([\d.]*)\s*\)", texture,
                      re.IGNORECASE)
    return (float(found.group(1) or 1.7), 0.0, True) if found else None


def fresnel(n: float, k: float, cosine):
    """The curve of ``fresnel(n,k)`` at the viewing angle: the exact one."""
    sine = 1.0 - cosine ** 2
    base = n * n - k * k - sine
    size = np.sqrt(base ** 2 + (2.0 * n * k) ** 2)
    two = cosine * np.sqrt(np.maximum(2.0 * (size + base), 0.0))
    side = (size + cosine ** 2 - two) / (size + cosine ** 2 + two)
    flat = size * cosine ** 2 + sine ** 2
    along = side * (flat - two * sine) / (flat + two * sine)
    return (side + along) / 2.0


def reflectance(curve, cosine):
    """What Stage6 gives; ``fresnelGlass`` adds both faces of a pane."""
    n, k, pane = curve
    face = fresnel(n, k, cosine)
    return 2.0 * face / (1.0 + face) if pane else face


def _geometry(normal, sun):
    camera = np.array(_TOWARDS_CAMERA)
    facing = np.clip(normal @ camera, 1e-3, 1.0)
    half = camera + np.array(sun)
    half = half / np.linalg.norm(half)
    return (facing, 2.0 * facing[..., None] * normal - camera,
            np.clip(normal @ half, 0.0, 1.0),
            np.clip(normal @ np.array(sun), 0.0, 1.0),
            float(np.clip(camera @ half, 0.0, 1.0)))


def _ambient(light: dict, normal):
    return (np.array(light["ground"])
            + np.array(light["sky"]) * np.clip(normal[..., 1:2], 0.0, None))


def super_light(light: dict, normal, texels: dict, material: dict):
    """Light that leaves a Super surface, by the response measured in game."""
    facing, mirrored, near_sun, sunlit, _ = _geometry(normal, light["sun"])
    curve = reflectance(material["curve"], facing)[..., None]
    power, gloss = material["power"], texels["b"][..., 0]
    sharp = np.maximum(power * gloss, 0.01)
    direct = np.array(light["direct"])
    level = (np.interp(np.log(sharp), np.log(_LEVEL_POWER), _LEVEL)
             + len(material["env"]) - 7)
    diffuse = texels["co"] * texels["as"] * (
        _ambient(light, normal)
        + (1 - texels["g"] * curve) * direct * sunlit[..., None]
        * material["diffuse"])
    mirror = curve * np.array(light["env"]) * _env(
        material["env"], mirrored, level)
    glint = (reflectance(material["curve"], np.array(1.0)) * _SUN_HIGHLIGHT
             * min(power, light["cap"]) * direct
             * (near_sun ** sharp * (sunlit > 0))[..., None])
    emissive = material["emissive"]
    return (diffuse + material["specular"] * texels["g"] * (mirror + glint)
            + texels["co"] * emissive[:3] * emissive[3])


def blurred_env(levels, normal, roughness, samples: int = 64):
    """Stage7 image gathered by a GGX lobe, one roughness per pixel."""
    order = (np.arange(samples) + 0.5) / samples
    turn = np.arange(samples) * np.pi * (3.0 - np.sqrt(5.0))   # golden angle
    camera = np.array(_TOWARDS_CAMERA)
    facing = np.clip(normal @ camera, 1e-3, 1.0)[..., None]
    axis = 2.0 * facing * normal - camera
    up = np.where(np.abs(axis[:, 1:2]) < 0.9, [[0.0, 1.0, 0.0]], [[1.0, 0.0, 0.0]])
    side = np.cross(up, axis)
    side /= np.linalg.norm(side, axis=1, keepdims=True)
    other = np.cross(axis, side)
    alpha = np.maximum(roughness, 0.03) ** 2
    texel = 2.0 / levels[0].shape[0]
    level = np.log2(np.maximum(alpha * 2.0 / np.sqrt(samples), 1e-6) / texel)
    if len(order) == 0:
        total, weights = np.zeros(axis.shape), np.zeros((len(axis), 1))
        return total / np.maximum(weights, 1e-6)
    level = np.clip(level, 0, len(levels) - 1)
    low = np.floor(level).astype(int)
    part = (level - low)[..., None]
    del level
    lod_weights = [
        (index, np.where(low == index, 1 - part[..., 0], 0.0)
         + np.where(low + 1 == index, part[..., 0], 0.0))
        for index in np.unique(np.concatenate([low.ravel(), low.ravel() + 1]))
        if index < len(levels)
    ]
    del low, part
    alpha_squared_minus_one = alpha ** 2 - 1
    del alpha

    def gathered(direction):
        u, v = 0.5 - 0.5 * direction[..., 0], 0.5 - 0.5 * direction[..., 1]
        out = np.zeros(direction.shape)
        for index, weight in lod_weights:
            out += _tap(levels[index], u, v) * weight[..., None]
        return out

    total, weights = np.zeros(axis.shape), np.zeros((len(axis), 1))
    for part, angle in zip(order, turn):
        cosine = np.sqrt((1 - part) / (1 + alpha_squared_minus_one * part))
        sine = np.sqrt(np.clip(1 - cosine ** 2, 0, 1))
        half = (axis * cosine[:, None] + side * (sine * np.cos(angle))[:, None]
                + other * (sine * np.sin(angle))[:, None])
        lit = 2.0 * cosine[:, None] * half - axis
        weight = np.clip((lit * axis).sum(axis=1), 0.0, None)[:, None]
        total += gathered(lit) * weight
        weights += weight
    return total / np.maximum(weights, 1e-6)


def source_light(light: dict, normal, texels: dict, gathered):
    """The PBR source: Lambert and GGX under the same sun and Stage7 image."""
    facing, _, near_sun, sunlit, half_view = _geometry(normal, light["sun"])
    base, metal = texels["base"], texels["metal"]
    rough = np.maximum(texels["rough"], 0.03)
    head_on = 0.04 + (base - 0.04) * metal
    grazing = head_on + (np.maximum(1 - rough, head_on) - head_on) * (
        (1 - facing) ** 5)[..., None]
    sun_curve = head_on + (1 - head_on) * (1 - half_view) ** 5
    alpha = rough[..., 0] ** 2
    lobe = alpha ** 2 / (np.pi * (near_sun ** 2 * (alpha ** 2 - 1) + 1) ** 2)
    k = alpha / 2
    shadow = 1 / (4 * (sunlit * (1 - k) + k) * (facing * (1 - k) + k))
    direct = np.array(light["direct"])
    return (base * (1 - metal) * (
        _ambient(light, normal) * texels["ao"] * (1 - grazing)
        + direct * sunlit[..., None] * (1 - sun_curve))
        + grazing * np.array(light["env"]) * gathered * texels["ao"]
        + (np.pi * lobe * shadow * sunlit)[..., None] * sun_curve * direct)


def to_screen(light: dict, radiance):
    """Screen level, 0 to 255, of a linear light."""
    clipped = np.maximum(radiance, 1e-7)
    if (
        type(radiance) is np.ndarray
        and radiance.dtype == np.float64
        and radiance.flags.c_contiguous
        and radiance.ndim > 0
    ):
        clipped = np.log(clipped, out=clipped)
    else:
        clipped = np.log(clipped)
    return np.interp(clipped, light["curve"], _SCREEN)


# --- picture -----------------------------------------------------------------

def ball(size: int) -> dict:
    """Pixels of a ball with the whole texture on its visible half."""
    grid = (np.arange(size) + 0.5) / size * 2.04 - 1.02
    safe_root = 2.0 ** -511  # sqrt(float64 smallest normal)
    if (type(grid) is np.ndarray and grid.ndim == 1
            and grid.dtype == np.float64 and grid.size
            and -1e150 <= grid.min() and grid.max() <= 1e150
            and not np.any((grid != 0)
                           & (np.abs(grid) < safe_root))):
        # Zero-stride broadcast views keep row-major mask selection identical.
        sq = grid * grid
        mask = sq[None, :] + sq[:, None] < 0.998
        x = np.broadcast_to(grid[None, :], mask.shape)[mask]
        y = -np.broadcast_to(grid[:, None], mask.shape)[mask]
    else:
        # Original dense path preserves exotic, empty, and overflow/underflow-prone inputs.
        px, down = np.meshgrid(grid, grid)
        mask = px * px + down * down < 0.998
        x, y = px[mask], -down[mask]
    normal = np.stack([x, y, -np.sqrt(np.clip(1 - x * x - y * y, 0, 1))], -1)
    ring = np.maximum(np.sqrt(1 - y * y), 1e-6)
    longitude = np.arcsin(np.clip(x / ring, -1, 1))
    along = np.stack([np.cos(longitude), 0 * y, np.sin(longitude)], -1)
    downwards = np.cross(normal, along)       # green of a DirectX normal map
    return {"mask": mask, "normal": normal, "along": along, "down": downwards,
            "u": 0.5 + longitude / np.pi, "v": 0.5 - np.arcsin(y) / np.pi}


def bumped(shape: dict, nohq):
    """Normals of the ball after the ``_nohq`` (DirectX, green down)."""
    lean = _tap(nohq, shape["u"], shape["v"]) * 255.0 / 127.5 - 1.0
    normal = (lean[:, :1] * shape["along"] + lean[:, 1:2] * shape["down"]
              + np.maximum(lean[:, 2:], 0.05) * shape["normal"])
    return normal / np.linalg.norm(normal, axis=1, keepdims=True)


def preview(material: dict, source: dict | None = None, size: int = 256):
    """Return ``(image, errors)``; ``errors`` is empty without a source."""
    _load_dependencies()
    from PIL import ImageDraw

    shape = ball(size)

    def texels(maps, names):
        return {k: _tap(maps[k], shape["u"], shape["v"]) for k in names}

    normal = bumped(shape, material["nohq"])
    game = texels(material, ("co", "g", "b", "as"))
    rows = [("in DayZ (computed)", lambda light: super_light(
        light, normal, game, material))]
    if source is not None:
        origin = texels(source, ("base", "metal", "rough", "ao"))
        gathered = blurred_env(material["env"], normal, origin["rough"][:, 0])
        rows.append(("PBR source", lambda light: source_light(
            light, normal, origin, gathered)))
    top, gap = 22, 18
    sheet = Image.new("RGB", (len(LIGHTS) * (size + 8) + 8,
                              len(rows) * (size + top + gap) + 8), _BACKGROUND)
    draw = ImageDraw.Draw(sheet)
    judged = shape["normal"] @ np.array(_TOWARDS_CAMERA) > 0.35
    errors: dict[str, tuple[float, float]] = {}
    for column, (name, light) in enumerate(LIGHTS.items()):
        shown = []
        for row, (title, shade) in enumerate(rows):
            levels = to_screen(light, shade(light))
            shown.append(levels[judged])
            tile = np.tile(np.array(_BACKGROUND, dtype=np.float64),
                           (size, size, 1))
            tile[shape["mask"]] = levels
            at = (8 + column * (size + 8), 8 + row * (size + top + gap) + top)
            sheet.paste(Image.fromarray(np.rint(tile).astype(np.uint8)), at)
            draw.text((at[0] + 4, at[1] - top + 4), f"{title}, {name}",
                      fill=(235, 236, 240))
        if len(shown) == 2:
            gapped = shown[0] - shown[1]
            errors[name] = (float(np.abs(gapped).mean()), float(gapped.mean()))
            draw.text((12 + column * (size + 8), 8 + size + top + 2),
                      f"error {errors[name][0]:.1f}, bias {errors[name][1]:+.1f}",
                      fill=(255, 214, 120))
    return sheet, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Predict how a Super .rvmat looks in DayZ under three "
                    "measured lights, next to its PBR source.")
    parser.add_argument("rvmat", help="The .rvmat, with its PNG maps beside it.")
    parser.add_argument("--co", help="Colour map (default: <rvmat>_co next to it).")
    parser.add_argument("--root", help="Root of the packed paths, usually P:\\.")
    parser.add_argument("--env", help="Stage7 image, .paa or square .png "
                                      "(default: the one in the .rvmat).")
    parser.add_argument("--tool", help="ImageToPAA.exe, to read other .paa maps.")
    parser.add_argument("--base-color", help="PBR source: base colour.")
    parser.add_argument("--metallic", help="PBR source: metallic map.")
    parser.add_argument("--roughness", help="PBR source: roughness map.")
    parser.add_argument("--ao", help="PBR source: ambient occlusion.")
    parser.add_argument("--orm", help="PBR source: packed AO/roughness/metallic.")
    parser.add_argument("--mr", help="PBR source: packed roughness/metallic.")
    parser.add_argument("--size", type=int, default=256,
                        help="Diameter of each ball in pixels (default 256).")
    parser.add_argument("--out", required=True, help="PNG to write.")
    args = parser.parse_args(argv)
    if not 32 <= args.size <= 1024:
        parser.error("--size goes from 32 to 1024")
    try:
        material = read_material(args.rvmat, co=args.co, env=args.env,
                                 root=args.root, tool=args.tool)
        source = read_source(
            args.base_color, metallic=args.metallic, roughness=args.roughness,
            ao=args.ao, orm=args.orm, mr=args.mr) if args.base_color else None
        sheet, errors = preview(material, source, args.size)
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        sheet.save(args.out)
    except (ValueError, OSError, ImportError,
            subprocess.SubprocessError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    for note in material["notes"]:
        print(f"note: {note}")
    for name, (error, bias) in errors.items():
        print(f"{name:9s} mean error {error:5.1f}   bias {bias:+5.1f}   (0-255)")
    print(args.out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
