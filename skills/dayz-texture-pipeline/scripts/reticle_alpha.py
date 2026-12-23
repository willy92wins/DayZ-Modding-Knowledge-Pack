#!/usr/bin/env python3
"""Derive an eyepiece reticle texture from a flat image.

Given a flat illustration (dark lines on light paper, bright lines on a dark
ground, or an image that already carries meaningful alpha), the tool produces a
square RGBA texture in which the reticle lines are opaque and the glass between
them is fully transparent, with everything outside the circular eyepiece forced
to opaque black.

Every input, real-alpha included, is resampled with bilinear filtering so thin
strokes survive a downscale. Sixteen-bit greyscale sources are scaled over
their real range instead of saturating.

Usage:
    python reticle_alpha.py --input reticle.png --output reticle_rgba.png \\
        [--size 1024] [--fill-fraction 0.92]

numpy and Pillow are required for a real conversion; ``--help`` works without
them and a real invocation reports the missing dependency instead of raising.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import sys

_SIXTEEN_BIT_MODES = frozenset({"I;16", "I;16L", "I;16B", "I;16N", "I"})


def _dependencies():
    """Import numpy and Pillow, turning a missing dependency into a clear error."""
    try:
        import numpy
        from PIL import Image
    except ImportError as exc:
        missing = getattr(exc, "name", None) or exc
        raise ImportError(
            "reticle_alpha requires numpy and Pillow; missing dependency: "
            f"{missing}") from exc
    return numpy, Image


def _as_rgba(source, np, Image):
    """Return the source as a float RGBA array, scaling 16-bit input by range.

    A ``tRNS`` transparency value on a 16-bit source is resolved against the
    original 16-bit samples before the 8-bit reduction: the sample equal to
    the marker becomes alpha 0 and every other sample alpha 255. This is the
    real alpha that the composition must carry, not the derived luminance
    alpha of an opaque image.
    """
    if source.mode in _SIXTEEN_BIT_MODES:
        raw = np.asarray(source, dtype=np.float64)
        scaled = np.clip(np.rint(raw / 65535.0 * 255.0), 0, 255).astype(np.uint8)
        rgba = np.asarray(Image.fromarray(scaled, "L").convert("RGBA")).copy()
        transparency = source.info.get("transparency")
        if transparency is not None:
            rgba[:, :, 3] = np.where(raw == float(transparency), 0, 255)
        return rgba.astype(np.float64)
    rgba_image = source.convert("RGBA")
    return np.asarray(rgba_image, dtype=np.float64)


def _derive_layer(source, np, Image):
    """Return the source as an RGBA reticle layer with alpha filled in if needed."""
    rgba = _as_rgba(source, np, Image)
    height, width = rgba.shape[:2]

    if rgba[:, :, 3].min() <= 249:
        return Image.fromarray(rgba.astype(np.uint8), "RGBA")

    red = rgba[:, :, 0]
    green = rgba[:, :, 1]
    blue = rgba[:, :, 2]
    lum = (0.299 * red + 0.587 * green + 0.114 * blue) / 255.0

    k = max(2, min(width, height) // 20)
    corners = np.concatenate([
        lum[:k, :k].ravel(),
        lum[:k, -k:].ravel(),
        lum[-k:, :k].ravel(),
        lum[-k:, -k:].ravel(),
    ])
    light_background = float(corners.mean()) >= 0.5

    if light_background:
        alpha = np.clip((1.0 - lum) / 0.92 - 0.08, 0.0, 1.0)
    else:
        alpha = np.clip(lum / 0.92 - 0.08, 0.0, 1.0)

    layer = np.zeros((height, width, 4), dtype=np.float64)
    if light_background:
        high = np.maximum(np.maximum(red, green), blue)
        low = np.minimum(np.minimum(red, green), blue)
        saturation = (high - low) / 255.0
        keep_colour = saturation >= 0.25
        layer[:, :, 0] = np.where(keep_colour, red, 0.0)
        layer[:, :, 1] = np.where(keep_colour, green, 0.0)
        layer[:, :, 2] = np.where(keep_colour, blue, 0.0)
    else:
        layer[:, :, 0] = red
        layer[:, :, 1] = green
        layer[:, :, 2] = blue
    layer[:, :, 3] = alpha * 255.0

    return Image.fromarray(
        np.clip(np.rint(layer), 0, 255).astype(np.uint8), "RGBA")


def derive_reticle(image, *, size: int = 1024, fill_fraction: float = 0.92):
    """Return a ``size`` x ``size`` RGBA eyepiece reticle."""
    np, Image = _dependencies()

    if size < 1:
        raise ValueError("size must be >= 1")
    if not 0.0 < fill_fraction <= 1.0:
        raise ValueError("fill_fraction must be in (0, 1]")

    layer = _derive_layer(image, np, Image)
    width, height = layer.size

    scale = min(fill_fraction * size / width, fill_fraction * size / height)
    new_width = max(1, int(round(width * scale)))
    new_height = max(1, int(round(height * scale)))
    resized = layer.resize((new_width, new_height), Image.BILINEAR)

    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    offset_x = (size - new_width) // 2
    offset_y = (size - new_height) // 2
    canvas.paste(resized, (offset_x, offset_y))

    result = np.asarray(canvas).copy()
    coords = np.arange(size, dtype=np.float64) + 0.5
    dx = coords[np.newaxis, :] - size / 2.0
    dy = coords[:, np.newaxis] - size / 2.0
    distance = np.sqrt(dx * dx + dy * dy)
    radius = fill_fraction * size / 2.0
    outside = distance > radius
    result[outside] = (0, 0, 0, 255)

    return Image.fromarray(result, "RGBA")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Derive an eyepiece reticle RGBA texture from a flat image.")
    parser.add_argument("--input", required=True, help="Input image.")
    parser.add_argument("--output", required=True, help="Output RGBA PNG.")
    parser.add_argument("--size", type=int, default=1024,
                        help="Output canvas edge length in pixels.")
    parser.add_argument("--fill-fraction", type=float, default=0.92,
                        help="Fraction of the canvas the eyepiece circle fills.")
    args = parser.parse_args(argv)

    try:
        _, Image = _dependencies()
    except ImportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        with Image.open(args.input) as source:
            result = derive_reticle(source, size=args.size,
                                    fill_fraction=args.fill_fraction)
        result.save(args.output)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
