#!/usr/bin/env python3
"""Soften a tangent-space normal map for small glove/hand parts.

The filter mirrors the intent of the "calm normals" step of the DayZ Model
Tools addon, but removes its two defects: it never wraps the 3x3 kernel across
an atlas edge (a reflect pad is used instead of a roll), and it never flattens
detail that is already below the threshold.

Usage:
    python calm_normals.py --input glove_nohq.png --output glove_calm.png \\
        [--limit 0.35] [--strength 0.7] [--threshold 0.2]

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import sys

import numpy as np
from PIL import Image

_KERNEL = np.array([[1.0, 1.0, 1.0],
                    [1.0, 4.0, 1.0],
                    [1.0, 1.0, 1.0]], dtype=np.float64)
_KERNEL_SUM = 12.0
_UNIT_TOLERANCE = 2.0 / 255.0


def _smooth(channel: np.ndarray) -> np.ndarray:
    """3x3 weighted box blur of one float channel with reflect padding."""
    height, width = channel.shape
    padded = np.pad(channel, 1, mode="reflect")
    out = np.zeros((height, width), dtype=np.float64)
    for row in range(3):
        for col in range(3):
            weight = _KERNEL[row, col]
            out += weight * padded[row:row + height, col:col + width]
    return out / _KERNEL_SUM


def _encode(value: np.ndarray) -> np.ndarray:
    """Encode a [-1, 1] float channel to a byte, round-half-to-even."""
    return np.clip(np.rint((value + 1.0) * 127.5), 0, 255).astype(np.uint8)


def calm_normals(image: Image.Image, *, limit: float = 0.35,
                 strength: float = 0.7, threshold: float = 0.2) -> Image.Image:
    """Return a new RGB image with the tangent-space normals calmed."""
    if limit < 0:
        raise ValueError("limit must be >= 0")
    if not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be in [0, 1]")
    if threshold < 0:
        raise ValueError("threshold must be >= 0")

    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    red = rgb[:, :, 0]
    green = rgb[:, :, 1]
    blue = rgb[:, :, 2]

    x_orig = (2.0 * red - 255.0) / 255.0
    y_orig = (2.0 * green - 255.0) / 255.0
    z_orig = (2.0 * blue - 255.0) / 255.0

    length_orig = np.sqrt(x_orig * x_orig + y_orig * y_orig)
    quiet = length_orig <= threshold

    x_smooth = _smooth(x_orig)
    y_smooth = _smooth(y_orig)
    length_smooth = np.sqrt(x_smooth * x_smooth + y_smooth * y_smooth)
    rescale = np.ones_like(length_smooth)
    over = length_smooth > limit
    rescale[over] = limit / length_smooth[over]
    x_processed = x_smooth * rescale * strength
    y_processed = y_smooth * rescale * strength

    x_out = np.where(quiet, x_orig, x_processed)
    y_out = np.where(quiet, y_orig, y_processed)

    z_rebuilt = np.sqrt(np.clip(1.0 - x_out * x_out - y_out * y_out, 0.0, None))

    # Quiet texels keep their original encoding byte-for-byte whenever the
    # original normal is already unit length within the contract's +-2/255
    # tolerance; this is what makes low-amplitude detail survive untouched.
    length_original_full = np.sqrt(
        x_orig * x_orig + y_orig * y_orig + z_orig * z_orig)
    keep_original = quiet & (length_original_full <= 1.0 + _UNIT_TOLERANCE)
    z_out = np.where(keep_original, z_orig, z_rebuilt)

    result = np.stack([_encode(x_out), _encode(y_out), _encode(z_out)], axis=2)
    return Image.fromarray(result, "RGB")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Calm a tangent-space normal map for small parts.")
    parser.add_argument("--input", required=True, help="Input normal-map PNG.")
    parser.add_argument("--output", required=True, help="Output PNG.")
    parser.add_argument("--limit", type=float, default=0.35,
                        help="Maximum softened vector length.")
    parser.add_argument("--strength", type=float, default=0.7,
                        help="Scale applied to processed vectors.")
    parser.add_argument("--threshold", type=float, default=0.2,
                        help="Original length below which detail is preserved.")
    args = parser.parse_args(argv)

    try:
        with Image.open(args.input) as source:
            result = calm_normals(source, limit=args.limit,
                                  strength=args.strength,
                                  threshold=args.threshold)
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
