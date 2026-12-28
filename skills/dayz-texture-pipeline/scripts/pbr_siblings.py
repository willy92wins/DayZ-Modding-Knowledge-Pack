#!/usr/bin/env python3
"""Resolve PBR sibling maps next to a base-colour texture file.

Given the path of a colour map, this module looks in the same folder for
files whose names are derived from the colour map's stem plus a suffix that
identifies a PBR channel. Packed maps (ORM/ARM, MR) and single-channel maps
are recognised by filename; nothing is opened or decoded.

Usage::

    python pbr_siblings.py path/to/Gun_BaseColor.png [--max-rest N]

The CLI prints ``{key: [path, channel, invert]}`` as JSON. Channel meaning is
``0=R, 1=G, 2=B, -1=grey``; ``invert`` is true only for gloss.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

IMAGE_EXTENSIONS = {".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff", ".bmp"}

# Longest first, as specified by the contract.
COLOUR_WORDS = (
    "_base_color",
    "_basecolour",
    "_basecolor",
    "base_color",
    "basecolour",
    "_albedo",
    "_diffuse",
    "_color",
    "_colour",
    "_col",
    "_bc",
    "_co",
    "_d",
    "albedo",
    "diffuse",
)

ORM_RE = re.compile(r"^[_-]?(?:occlusion_?roughness_?metal(?:lic|ness)?|orm|arm)(?:[_-].*)?$")
MR_RE = re.compile(r"^[_-]?(?:metal(?:lic|ness)?_?roughness|mr)(?:[_-].*)?$")
ROUGH_RE = re.compile(r"^[_-]?(?:roughness|rough)(?:[_-].*)?$")
ROUGH_LETTER_RE = re.compile(r"^[_-]?r$")
GLOSS_RE = re.compile(r"^[_-]?(?:glossiness|gloss)(?:[_-].*)?$")
GLOSS_LETTER_RE = re.compile(r"^[_-]?g$")
METAL_RE = re.compile(r"^[_-]?(?:metallic|metalness|metal)(?:[_-].*)?$")
METAL_LETTER_RE = re.compile(r"^[_-]?m$")
AO_RE = re.compile(r"^[_-]?(?:ambient_?occlusion|occlusion|mixed_?ao|ao)(?:[_-].*)?$")

PRIORITY_PACKED_ORM = 0
PRIORITY_PACKED_MR = 1
PRIORITY_SINGLE = 2


def _derive_base(stem_lower: str) -> str:
    """Remove one trailing colour word from an already lower-cased stem.

    Working on the lower-cased form keeps the returned base in the same
    representation used to cut the remainder, so a lower-case expansion such
    as ``İ`` -> ``i`` + U+0307 cannot misalign the two.
    """
    for word in COLOUR_WORDS:
        if stem_lower.endswith(word) and len(stem_lower) > len(word):
            return stem_lower[: -len(word)]
    return stem_lower


def _claim(claims, key, priority, filename, path, channel, invert):
    """Keep the best claim for a key: lower priority, then filename."""
    record = (priority, filename.lower(), filename, path, channel, invert)
    current = claims.get(key)
    if current is None or record[:3] < current[:3]:
        claims[key] = record


def resolve_siblings(color_path: str | Path, *, max_rest: int = 32) -> dict[str, tuple[str, int, bool]]:
    """Return ``{key: (path, channel, invert)}`` for maps beside *color_path*."""
    color_path = Path(color_path)
    folder = color_path.parent
    if not folder.is_dir():
        return {}

    stem = color_path.stem
    base_l = _derive_base(stem.lower())
    color_name = color_path.name

    claims: dict[str, tuple] = {}
    for candidate in folder.iterdir():
        if not candidate.is_file():
            continue
        name = candidate.name
        if name == color_name:
            continue
        if candidate.suffix.lower() not in IMAGE_EXTENSIONS:
            continue

        candidate_l = candidate.stem.lower()
        if not candidate_l.startswith(base_l):
            continue
        rest_l = candidate_l[len(base_l):]
        if not (1 <= len(rest_l) <= max_rest):
            continue

        if ORM_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "ao", PRIORITY_PACKED_ORM, name, path, 0, False)
            _claim(claims, "rough", PRIORITY_PACKED_ORM, name, path, 1, False)
            _claim(claims, "metal", PRIORITY_PACKED_ORM, name, path, 2, False)
        elif MR_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "rough", PRIORITY_PACKED_MR, name, path, 1, False)
            _claim(claims, "metal", PRIORITY_PACKED_MR, name, path, 2, False)
        elif ROUGH_RE.match(rest_l) or ROUGH_LETTER_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "rough", PRIORITY_SINGLE, name, path, -1, False)
        elif GLOSS_RE.match(rest_l) or GLOSS_LETTER_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "gloss", PRIORITY_SINGLE, name, path, -1, True)
        elif METAL_RE.match(rest_l) or METAL_LETTER_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "metal", PRIORITY_SINGLE, name, path, -1, False)
        elif AO_RE.match(rest_l):
            path = str(folder / name)
            _claim(claims, "ao", PRIORITY_SINGLE, name, path, -1, False)

    return {key: (rec[3], rec[4], rec[5]) for key, rec in claims.items()}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Resolve PBR sibling maps next to a base-colour texture."
    )
    parser.add_argument("color_file", help="Path to the base-colour texture.")
    parser.add_argument("--max-rest", type=int, default=32,
                        help="Maximum length of the suffix after the base stem (default 32).")
    args = parser.parse_args(argv)

    result = resolve_siblings(args.color_file, max_rest=args.max_rest)
    payload = {key: [path, channel, invert]
               for key, (path, channel, invert) in result.items()}
    print(json.dumps(payload))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
