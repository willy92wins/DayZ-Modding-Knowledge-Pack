#!/usr/bin/env python3
"""Soften a tangent-space normal map for small glove/hand parts.

The filter mirrors the intent of the "calm normals" step of the DayZ Model
Tools addon, but removes its two defects: it never wraps the 3x3 kernel across
an atlas edge (a reflect pad is used instead of a roll), and it never flattens
detail that is already below the threshold (quiet X/Y are kept, while Z is
always rebuilt from the resulting X/Y so it stays a positive unit normal).

Usage:
    python calm_normals.py --input glove_nohq.png --output glove_calm.png \\
        [--limit 0.35] [--strength 0.7] [--threshold 0.2]

numpy and Pillow are required for a real conversion; ``--help`` works without
them and a real invocation reports the missing dependency instead of raising.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import math
import sys

_KERNEL = ((1.0, 1.0, 1.0),
           (1.0, 4.0, 1.0),
           (1.0, 1.0, 1.0))
_KERNEL_SUM = 12.0


def _dependencies():
    """Import numpy and Pillow, turning a missing dependency into a clear error."""
    try:
        import numpy
        from PIL import Image
    except ImportError as exc:
        missing = getattr(exc, "name", None) or exc
        raise ImportError(
            "calm_normals requires numpy and Pillow; missing dependency: "
            f"{missing}") from exc
    return numpy, Image


def _smooth(np, channel: "np.ndarray") -> "np.ndarray":
    """3x3 weighted box blur of one float channel with reflect padding."""
    height, width = channel.shape
    padded = np.pad(channel, 1, mode="reflect")
    out = np.zeros((height, width), dtype=np.float64)
    for row in range(3):
        for col in range(3):
            weight = _KERNEL[row][col]
            out += weight * padded[row:row + height, col:col + width]
    return out / _KERNEL_SUM


def _encode(np, value: "np.ndarray") -> "np.ndarray":
    """Encode a [-1, 1] float channel to a byte, round-half-to-even."""
    return np.clip(np.rint((value + 1.0) * 127.5), 0, 255).astype(np.uint8)


def calm_normals(image, *, limit: float = 0.35, strength: float = 0.7,
                 threshold: float = 0.2):
    """Return a new RGB Pillow image with the tangent-space normals calmed."""
    np, Image = _dependencies()

    if not math.isfinite(limit) or limit < 0:
        raise ValueError("limit must be finite and >= 0")
    if not math.isfinite(strength) or not 0.0 <= strength <= 1.0:
        raise ValueError("strength must be finite and in [0, 1]")
    if not math.isfinite(threshold) or threshold < 0:
        raise ValueError("threshold must be finite and >= 0")

    rgb = np.asarray(image.convert("RGB"), dtype=np.float64)
    red = rgb[:, :, 0]
    green = rgb[:, :, 1]

    x_orig = (2.0 * red - 255.0) / 255.0
    y_orig = (2.0 * green - 255.0) / 255.0

    length_orig = np.sqrt(x_orig * x_orig + y_orig * y_orig)
    quiet = length_orig <= threshold

    exact_float = (type(limit) is float and type(strength) is float
                   and type(threshold) is float)
    optimized = exact_float and np.geterr().get("under") == "ignore"

    if optimized and quiet.size and quiet.all():
        x_out = x_orig
        y_out = y_orig
    else:
        x_smooth = _smooth(np, x_orig)
        y_smooth = _smooth(np, y_orig)
        length_smooth = np.sqrt(x_smooth * x_smooth + y_smooth * y_smooth)
        rescale = np.ones_like(length_smooth)
        over = length_smooth > limit
        rescale[over] = limit / length_smooth[over]
        if optimized:
            x_smooth *= rescale
            x_smooth *= strength
            y_smooth *= rescale
            y_smooth *= strength
            x_out = np.where(quiet, x_orig, x_smooth)
            y_out = np.where(quiet, y_orig, y_smooth)
        else:
            x_processed = x_smooth * rescale * strength
            y_processed = y_smooth * rescale * strength
            x_out = np.where(quiet, x_orig, x_processed)
            y_out = np.where(quiet, y_orig, y_processed)

    # Z is rebuilt from the output X/Y for every texel, quiet ones included:
    # a stored negative or near-zero Z is never carried through.
    z_out = np.sqrt(np.clip(1.0 - x_out * x_out - y_out * y_out, 0.0, None))

    result = np.stack([_encode(np, x_out), _encode(np, y_out),
                       _encode(np, z_out)], axis=2)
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
                        help="Original length below which X/Y are preserved.")
    args = parser.parse_args(argv)

    try:
        _, Image = _dependencies()
    except ImportError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1

    try:
        with Image.open(args.input) as source:
            result = calm_normals(source, limit=args.limit,
                                  strength=args.strength,
                                  threshold=args.threshold)
        result.save(args.output)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
