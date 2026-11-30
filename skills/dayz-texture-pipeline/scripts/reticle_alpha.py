#!/usr/bin/env python3
"""Derive an eyepiece reticle texture from a flat image.

Given a flat illustration (dark lines on light paper, bright lines on a dark
ground, or an image that already carries meaningful alpha), the tool produces a
square RGBA texture in which the reticle lines are opaque and the glass between
them is fully transparent, with everything outside the circular eyepiece forced
to opaque black.

Usage:
    python reticle_alpha.py --input reticle.png --output reticle_rgba.png \\
        [--size 1024] [--fill-fraction 0.92]

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
from PIL import Image


def _byte_channel(value: np.ndarray) -> np.ndarray:
    """Encode a [0, 1] float channel to a byte, round-half-to-even."""
    return np.clip(np.rint(value * 255.0), 0, 255).astype(np.uint8)


def _derive_layer(source: Image.Image) -> tuple[Image.Image, bool]:
    """Return the source reticle layer as RGBA and whether alpha was real.

    ``real_alpha`` is ``True`` when the source already carries meaningful
    transparency; such a mask must keep its exact alpha, so it is resampled
    with nearest-neighbour rather than blended.
    """
    rgba = np.asarray(source.convert("RGBA"), dtype=np.float64)
    height, width = rgba.shape[:2]

    if rgba[:, :, 3].min() <= 249:
        return Image.fromarray(rgba.astype(np.uint8), "RGBA"), True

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

    image_out = Image.fromarray(
        np.clip(np.rint(layer), 0, 255).astype(np.uint8), "RGBA")
    return image_out, False


def derive_reticle(image: Image.Image, *, size: int = 1024,
                   fill_fraction: float = 0.92) -> Image.Image:
    """Return a ``size`` x ``size`` RGBA eyepiece reticle."""
    if size < 1:
        raise ValueError("size must be >= 1")
    if not 0.0 < fill_fraction <= 1.0:
        raise ValueError("fill_fraction must be in (0, 1]")

    layer, real_alpha = _derive_layer(image)
    width, height = layer.size

    scale = min(fill_fraction * size / width, fill_fraction * size / height)
    new_width = max(1, int(round(width * scale)))
    new_height = max(1, int(round(height * scale)))
    resample = Image.NEAREST if real_alpha else Image.BILINEAR
    resized = layer.resize((new_width, new_height), resample)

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
        with Image.open(args.input) as source:
            result = derive_reticle(source, size=args.size,
                                    fill_fraction=args.fill_fraction)
        result.save(args.output)
    except FileNotFoundError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
