#!/usr/bin/env python3
"""Classify a DayZ surface and return a nominal PBR ``[DESIGN]`` preset.

This is a filename/heuristic first guess, never a measurement: use it to seed
a material and then calibrate against the nearest vanilla asset. The preset
table carries the specular power, fresnel expression, base and gloss factors,
and the metallic weight that the texture pipeline consumes.

Usage::

    python surface_preset.py --name steel_plate --kind weapon
    python surface_preset.py --name body --image-name wooden_door_co.png --json

Without ``--json`` the classified surface key is printed; with ``--json`` the
full preset dict is printed.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import json
import sys

SURFACES: dict[str, dict] = {
    "METAL": {
        "surface": "METAL",
        "specular_power": 100,
        "fresnel": "#(ai,64,64,1)fresnel(1.82,0.71)",
        "base": 0.10,
        "gloss": 0.50,
        "metal": 1.0,
    },
    "PAINT": {
        "surface": "PAINT",
        "specular_power": 150,
        "fresnel": "#(ai,64,64,1)fresnel(1,0.8)",
        "base": 0.22,
        "gloss": 0.65,
        "metal": 0.0,
    },
    "PLASTIC": {
        "surface": "PLASTIC",
        "specular_power": 80,
        "fresnel": "#(ai,64,64,1)fresnel(1,0.8)",
        "base": 0.10,
        "gloss": 0.45,
        "metal": 0.0,
    },
    "RUBBER": {
        "surface": "RUBBER",
        "specular_power": 30,
        "fresnel": "#(ai,32,128,1)fresnel(0.6,0.6)",
        "base": 0.05,
        "gloss": 0.25,
        "metal": 0.0,
    },
    "WOOD": {
        "surface": "WOOD",
        "specular_power": 50,
        "fresnel": "#(ai,32,128,1)fresnel(0.6,0.6)",
        "base": 0.06,
        "gloss": 0.35,
        "metal": 0.0,
    },
    "LEATHER": {
        "surface": "LEATHER",
        "specular_power": 70,
        "fresnel": "#(ai,64,64,1)fresnel(0.85,0.36)",
        "base": 0.09,
        "gloss": 0.40,
        "metal": 0.0,
    },
    "CLOTH": {
        "surface": "CLOTH",
        "specular_power": 60,
        "fresnel": "#(ai,64,64,1)fresnel(0.85,0.36)",
        "base": 0.05,
        "gloss": 0.25,
        "metal": 0.0,
    },
    "STONE": {
        "surface": "STONE",
        "specular_power": 20,
        "fresnel": "#(ai,32,128,1)fresnel(0.6,0.6)",
        "base": 0.03,
        "gloss": 0.15,
        "metal": 0.0,
    },
    "GLASS": {
        "surface": "GLASS",
        "specular_power": 2500,
        "fresnel": "#(ai,32,128,1)fresnel(2.86,0.1)",
        "base": 0.17,
        "gloss": 1.00,
        "metal": 0.0,
    },
}

KEYWORDS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("GLASS", ("glass", "crystal")),
    ("RUBBER", ("rubber", "tyre", "tire")),
    ("WOOD", ("wood", "timber", "plank")),
    ("LEATHER", ("leather",)),
    ("CLOTH", ("cloth", "fabric", "textile")),
    ("PAINT", ("paint", "painted", "lacquer")),
    ("STONE", ("stone", "concrete", "brick")),
    ("METAL", ("metal", "steel", "iron", "aluminium", "aluminum")),
    ("PLASTIC", ("plastic", "polymer")),
)

GLASS_VETO = ("opaque", "mirror", "frame", "_ram")

KIND_DEFAULTS = {
    "weapon": "METAL",
    "clothing": "CLOTH",
    "item": "PLASTIC",
    "vehicle": "PAINT",
    "building": "STONE",
}


def preset(surface: str) -> dict:
    """Return a copy of the preset row for ``surface`` (case-insensitive)."""
    key = str(surface).strip().upper()
    row = SURFACES.get(key)
    if row is None:
        raise ValueError("unknown surface: %s" % surface)
    return dict(row)


def _keyword_hit(text: str) -> str | None:
    vetoed_glass = any(veto in text for veto in GLASS_VETO)
    for surface, words in KEYWORDS:
        if not any(word in text for word in words):
            continue
        if surface == "GLASS" and vetoed_glass:
            continue
        return surface
    return None


def classify(
    name: str,
    *,
    kind: str = "item",
    transmission: float = 0.0,
    metal_hint: float | None = None,
    image_name: str = "",
    explicit: str | None = None,
) -> str:
    """Classify a surface key from a name, kind, transmission and metal hint."""
    if explicit is not None:
        key = str(explicit).strip().upper()
        if key in SURFACES:
            return key
        raise ValueError("unknown surface: %s" % explicit)

    text = ("%s %s" % (name, image_name)).lower()
    hit = _keyword_hit(text)
    if hit is not None:
        return hit

    if transmission > 0.5:
        return "GLASS"

    kind_key = str(kind).strip().lower()
    if kind_key not in KIND_DEFAULTS:
        raise ValueError("unknown kind: %s" % kind)
    result = KIND_DEFAULTS[kind_key]

    if metal_hint is not None:
        if metal_hint > 0.5:
            result = "METAL"
        elif metal_hint < 0.3 and result in ("METAL", "PAINT"):
            result = "PLASTIC"
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Classify a DayZ surface and print its [DESIGN] preset."
    )
    parser.add_argument("--name", required=True, help="Asset or material name.")
    parser.add_argument("--image-name", default="", help="Optional texture filename.")
    parser.add_argument("--kind", default="item", help="weapon/clothing/item/vehicle/building.")
    parser.add_argument("--transmission", type=float, default=0.0, help="Transmission fraction.")
    parser.add_argument("--metal-hint", type=float, default=None, help="Optional metallic hint.")
    parser.add_argument("--explicit", default=None, help="Force a known surface key.")
    parser.add_argument("--json", action="store_true", help="Print the full preset dict as JSON.")
    args = parser.parse_args(argv)

    try:
        surface = classify(
            args.name,
            kind=args.kind,
            transmission=args.transmission,
            metal_hint=args.metal_hint,
            image_name=args.image_name,
            explicit=args.explicit,
        )
        if args.json:
            print(json.dumps(preset(surface), indent=2))
        else:
            print(surface)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
