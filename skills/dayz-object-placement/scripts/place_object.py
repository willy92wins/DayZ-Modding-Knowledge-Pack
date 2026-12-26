#!/usr/bin/env python3
"""Position to write so that a DayZ object stands on a wanted ground point.

Input is the JSON of dayzmake's `model info` (>= 3.3.0): a name (the script runs
the `dayzmake` from $DAYZMAKE or PATH) or --json FILE ("-" reads standard input).

  place_object.py Land_Wall_Gate_Wood1 --at 1000 50 2000 --yaw 90
  place_object.py --json rock.json --at 1000 50 2000 --yaw 45 --spawner

--at is x, height of the ground, z. The output is one JSON object. Only a turn
about the vertical axis is handled; pitch and roll are refused by design,
because the "lowest point" is then another point of the model.
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
from pathlib import Path

# 3_Game/ObjectSpawner.c, VALID_PATHS: matched with Contains, so case counts.
SPAWNER_PATHS = ("DZ\\plants", "DZ\\rocks", "DZ/plants", "DZ/rocks")


class PlacementError(ValueError):
    """The object cannot be placed from the given data."""


def turn(point, yaw_degrees):
    """Turn a model-space point about y; a positive yaw is clockwise from above."""
    x, y, z = point
    a = math.radians(yaw_degrees)
    return (x * math.cos(a) + z * math.sin(a), y, z * math.cos(a) - x * math.sin(a))


def _vector(value):
    return (value["x"], value["y"], value["z"])


def place(entry, at, yaw=0.0, scale=1.0, on_ground="author-zero", over="author-zero"):
    """Return the position, the angles and the footprint for one `model info` entry."""
    if entry.get("error"):
        raise PlacementError(f"the model is unreadable: {entry['error']}")
    if entry.get("center") is None:
        raise PlacementError("an MLOD model stores no centre; binarize it first")
    if not (math.isfinite(scale) and scale > 0):
        raise PlacementError("the scale must be a positive number")
    parts = entry.get("with_parts")
    warnings = []
    if parts and (parts.get("cut") or parts.get("left_out")):
        warnings.append("a part of the object is not measured; the box can be too small")
    box = (parts or {}).get("box") or entry.get("box")
    needs_box = on_ground == "lowest-point" or over == "middle"
    if box is None and needs_box:
        raise PlacementError("the model has no visible mesh to measure")

    centre = _vector(entry["center"])
    zero = tuple(-c for c in centre)  # the author's zero in model space
    anchor = list(zero)
    if over == "middle":
        anchor[0] = (box["min"]["x"] + box["max"]["x"]) / 2
        anchor[2] = (box["min"]["z"] + box["max"]["z"]) / 2
    if on_ground == "lowest-point":
        anchor[1] = box["min"]["y"]

    # A model path adds the centre without turn and scale; a class name does not.
    by_path = entry.get("class") is None
    shift = centre if by_path else (0.0, 0.0, 0.0)

    def offset(point):
        return tuple(scale * v + s for v, s in zip(turn(point, yaw), shift))

    position = [a - o for a, o in zip(at, offset(anchor))]
    result = {
        "name": entry["model"] if by_path else entry["class"].split("/")[-1],
        "method": "model_path" if by_path else "class_name",
        "position": [round(v, 4) for v in position],
        "yaw_degrees": yaw,
        "orientation": [round(math.radians(yaw), 6) if by_path else yaw, 0.0, 0.0],
        "orientation_unit": "radians" if by_path else "degrees",
        "scale": scale,
    }
    if box is not None:
        corners = [
            [p + o for p, o in zip(position, offset((x, y, z)))]
            for x in (box["min"]["x"], box["max"]["x"])
            for y in (box["min"]["y"], box["max"]["y"])
            for z in (box["min"]["z"], box["max"]["z"])
        ]
        result["world_box"] = {
            "min": [round(min(c[i] for c in corners), 3) for i in range(3)],
            "max": [round(max(c[i] for c in corners), 3) for i in range(3)],
        }
    if (entry.get("ground") or {}).get("follows_slope"):
        warnings.append("the model follows the slope; heights are good to some centimetres")
    if entry.get("all_parts_hidden"):
        warnings.append("the start state hides every part; the box is that of all parts")
    result["warnings"] = warnings
    return result


def spawner_item(result):
    """The entry of an object spawner file; refuses a path that the spawner refuses."""
    if result["method"] == "model_path" and not any(
        p in result["name"] for p in SPAWNER_PATHS
    ):
        raise PlacementError(
            f"the object spawner takes no model path outside plants and rocks: {result['name']}"
        )
    return {
        "name": result["name"],
        "pos": result["position"],
        "ypr": result["orientation"],
        "scale": result["scale"],
        "enableCEPersistency": False,
        "customString": "",
    }


def load(args):
    if args.json:
        data = sys.stdin.buffer.read() if args.json == "-" else Path(args.json).read_bytes()
        text = data.decode("utf-8-sig")
    else:
        command = [os.environ.get("DAYZMAKE") or "dayzmake", "model", "info", "--json"]
        if args.mods:
            command += ["-m", args.mods]
        run = subprocess.run(command + [args.name], capture_output=True, text=True, encoding="utf-8", check=False)
        if run.returncode:
            raise PlacementError(run.stderr.strip() or "dayzmake model info failed")
        text = run.stdout
    entries = json.loads(text).get("entries") or []
    if len(entries) != 1:
        names = ", ".join(str(e.get("class")) for e in entries)
        raise PlacementError(f"expected one object, got {len(entries)}: {names}")
    return entries[0]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("name", nargs="?", help="class name or model path")
    source.add_argument("--json", help="file with the JSON of model info; - is standard input")
    parser.add_argument("--mods", help="mods to read, as for dayzmake -m")
    parser.add_argument("--at", nargs=3, type=float, required=True, metavar=("X", "GROUND_Y", "Z"))
    parser.add_argument("--yaw", type=float, default=0.0, help="degrees, clockwise from above")
    parser.add_argument("--scale", type=float, default=1.0)
    parser.add_argument("--on-ground", choices=("author-zero", "lowest-point"), default="author-zero")
    parser.add_argument("--over", choices=("author-zero", "middle"), default="author-zero",
                        help="the point of the object that stands over X, Z")
    parser.add_argument("--spawner", action="store_true", help="print an object spawner entry")
    args = parser.parse_args(argv)
    try:
        result = place(load(args), args.at, args.yaw, args.scale, args.on_ground, args.over)
        for warning in result["warnings"]:
            print(f"warning: {warning}", file=sys.stderr)
        print(json.dumps(spawner_item(result) if args.spawner else result, indent=2))
    except (PlacementError, OSError, ValueError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
