"""Query DayZ map cells: usage and loot tier flags per cell, plus the terrain
surface under each queried point.

The tool reads a mission directory (areaflags.map and cfglimitsdefinition.xml)
and/or a world data PBO (worlds_X_data.pbo), and something is written only for
the new --out report that --out asks for.  JSON goes to stdout always; with
--out it is also written to a file that must not exist yet.

Exit 0: the report was produced (and --out written when requested).
Exit 1: input or output error; stderr explains why, nothing else is printed.
Exit 2: usage error.

Read-only: the only file written is the new --out report (same helpers as
tools/dayz-pbo-diff).
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from pathlib import Path

_TOOL_DIR = Path(__file__).resolve().parent
if str(_TOOL_DIR) not in sys.path:
    sys.path.insert(0, str(_TOOL_DIR))

from areaflags import AreaFlags, AreaFlagsError, mask_names, read_flag_names  # noqa: E402
from terrain_layers import PaaError, Terrain, TerrainError  # noqa: E402

import lzo1x  # noqa: E402
import rap  # noqa: E402
from vehicle_proxy.pbo import PboFormatError  # noqa: E402

SCHEMA_VERSION = 1


class QueryError(Exception):
    """An input or output the tool refuses; nothing (else) is written."""


_INPUT_ERRORS = (
    QueryError,
    AreaFlagsError,
    TerrainError,
    PaaError,
    rap.RapError,
    lzo1x.LzoError,
    PboFormatError,
    OSError,
)


def _refuse_existing(out: Path) -> None:
    if out.exists() or out.is_symlink():
        raise QueryError(f"--out already exists, refusing to overwrite it: {out}")


def _write_new(out: Path, text: str) -> None:
    try:
        handle = out.open("x", encoding="utf-8", newline="\n")
    except FileExistsError as error:
        raise QueryError(f"--out already exists, refusing to overwrite it: {out}") from error
    except OSError as error:
        raise QueryError(
            f"cannot open --out {out} for writing; if created, the report may be incomplete: {error}"
        ) from error
    try:
        with handle:
            handle.write(text)
    except OSError as error:
        raise QueryError(
            f"cannot finish writing --out {out}; the file was created and may be "
            f"incomplete: {error}"
        ) from error


def _load_mission(mission: Path) -> AreaFlags:
    if not mission.is_dir():
        raise QueryError(f"--mission is not a directory: {mission}")
    map_path = mission / "areaflags.map"
    xml_path = mission / "cfglimitsdefinition.xml"
    if not map_path.is_file():
        raise QueryError(f"missing areaflags.map in --mission directory: {mission}")
    if not xml_path.is_file():
        raise QueryError(f"missing cfglimitsdefinition.xml in --mission directory: {mission}")
    usage_names, value_names = read_flag_names(xml_path)
    return AreaFlags(map_path, usage_names, value_names)


def _empty_point(x: float, z: float) -> dict:
    return {
        "x": float(x),
        "z": float(z),
        "inside": False,
        "cell": None,
        "usages": None,
        "usage_mask": None,
        "tiers": None,
        "value_mask": None,
        "surface": None,
    }


def _query_point(mission: AreaFlags | None, terrain: Terrain | None, x: float, z: float) -> dict:
    point = _empty_point(x, z)
    if mission is not None:
        if not mission.inside(x, z):
            return point
        col, row = mission.cell_of(x, z)
        usage_mask, value_mask = mission.lookup(x, z)
        point["inside"] = True
        point["cell"] = [col, row]
        point["usage_mask"] = usage_mask
        point["usages"] = None if usage_mask is None else mask_names(usage_mask, mission.usage_names)
        point["value_mask"] = value_mask
        point["tiers"] = mask_names(value_mask, mission.value_names)
        if terrain is not None:
            point["surface"] = terrain.surface(x, z)
        return point
    # No mission: the tile grid alone decides inside, and there is no cell data.
    surface = terrain.surface(x, z) if terrain is not None else None
    point["surface"] = surface
    point["inside"] = surface is not None
    return point


def _build_report(args: argparse.Namespace) -> dict:
    mission = _load_mission(args.mission) if args.mission is not None else None
    terrain = Terrain(args.world_data) if args.world_data is not None else None
    return {
        "schema_version": SCHEMA_VERSION,
        "mission": str(args.mission) if args.mission is not None else None,
        "world_data": str(args.world_data) if args.world_data is not None else None,
        "world_size": mission.world_size if mission is not None else None,
        "points": [_query_point(mission, terrain, x, z) for x, z in args.at],
    }


def _build_summary(args: argparse.Namespace) -> dict:
    mission = _load_mission(args.mission)
    summary = mission.summary()
    return {
        "schema_version": SCHEMA_VERSION,
        "mission": str(args.mission),
        "world_size": summary["world_size"],
        "cells": summary["cells"],
        "cell_m": summary["cell_m"],
        "usages": summary["usages"],
        "tiers": summary["tiers"],
    }


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="map_query.py",
        description=(
            "Report the usage flags, loot tier flags and terrain surface of DayZ map points "
            "(or the flag counts of every cell with --summary)."
        ),
    )
    parser.add_argument("--mission", type=Path, help="mission directory with areaflags.map and cfglimitsdefinition.xml")
    parser.add_argument("--world-data", type=Path, help="worlds_X_data.pbo with the layers\\ tile data")
    parser.add_argument(
        "--at",
        nargs=2,
        type=float,
        action="append",
        default=[],
        metavar=("X", "Z"),
        help="map position to query in metres (repeatable)",
    )
    parser.add_argument("--summary", action="store_true", help="count cells per usage/tier name (needs --mission)")
    parser.add_argument("--out", type=Path, help="JSON report to create; must not exist")
    return parser


def _validate_usage(parser: argparse.ArgumentParser, args: argparse.Namespace) -> None:
    if args.mission is None and args.world_data is None:
        parser.error("at least one of --mission or --world-data is required")
    if args.summary:
        if args.at:
            parser.error("--at and --summary cannot be used together")
        if args.mission is None:
            parser.error("--summary requires --mission")
    elif not args.at:
        parser.error("one of --at or --summary is required")
    for x, z in args.at or []:
        if not (math.isfinite(x) and math.isfinite(z)):
            parser.error(f"--at coordinates must be finite numbers: {x!r} {z!r}")


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    _validate_usage(parser, args)
    try:
        if args.out is not None:
            _refuse_existing(args.out)
        if args.world_data is not None and str(args.world_data).lower().endswith(".ebo"):
            raise QueryError("encrypted PBO (.ebo), not read")
        report = _build_summary(args) if args.summary else _build_report(args)
        text = json.dumps(report, indent=1) + "\n"
        if args.out is not None:
            _write_new(args.out, text)
    except _INPUT_ERRORS as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    sys.stdout.write(text)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
