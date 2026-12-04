#!/usr/bin/env python3
"""Emit DayZ ``healthLevels[]`` text and a ``DamageSystem`` config block.

Given a list of base ``.rvmat`` paths, this module derives the matching
``_damage`` and ``_destruct`` asset variants and writes the five health
thresholds the engine expects (1.0, 0.7, 0.5, 0.3, 0.0). Every level lists
every material, in input order; a level that needs a damaged or destroyed
look lists the correspondingly suffixed path.

Usage::

    python healthlevels.py --material myaddon\\data\\body.rvmat \\
        --material myaddon\\data\\glass.rvmat --hitpoints 250 [--output FILE]

Without ``--output`` the block is printed to stdout. The input paths are the
base (undamaged) materials; feeding an already ``_damage``/``_destruct``
suffixed path is idempotent. Only packed game paths are accepted (forward
slashes are normalised to backslashes); a drive letter, a UNC prefix or any
rooted/absolute filesystem path raises ``ValueError`` because a config block
may only name resources inside a packed addon.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import math
import re
import sys
from pathlib import Path

DAMAGE_LEVELS = (1.0, 0.7, 0.5, 0.3, 0.0)

_DRIVE_LETTER = re.compile(r"^[A-Za-z]:")


def _normalize_packed(path: str) -> str:
    """Return a packed path with forward slashes unified to backslashes."""
    return str(path).strip().strip('"').replace("/", "\\")


def _require_packed(text: str, original: str) -> None:
    """Reject filesystem absolute paths; only packed game paths are valid.

    ``healthLevels[]`` is a config block naming resources inside a packed
    addon, so a drive letter, a UNC prefix or any rooted path is an error.
    """
    if text.startswith("\\") or _DRIVE_LETTER.match(text):
        raise ValueError(
            "material must be a packed game path, not an absolute path: %r"
            % original
        )


def _base_stem(path: str) -> str:
    """Strip a trailing ``.rvmat`` and ``_damage``/``_destruct`` suffix."""
    text = _normalize_packed(path)
    _require_packed(text, path)
    if text.lower().endswith(".rvmat"):
        text = text[: -len(".rvmat")]
    lowered = text.lower()
    if lowered.endswith("_damage"):
        text = text[: -len("_damage")]
    elif lowered.endswith("_destruct"):
        text = text[: -len("_destruct")]
    if not text.rsplit("\\", 1)[-1].strip():
        raise ValueError("material path has no file name: %r" % path)
    return text


def _variants(materials: list[str]) -> tuple[list[str], list[str], list[str]]:
    """Return ``(base, damage, destruct)`` path lists, deduplicated in order."""
    base: list[str] = []
    damage: list[str] = []
    destruct: list[str] = []
    seen: set[str] = set()
    for material in materials:
        stem = _base_stem(material)
        key = stem.lower()
        if key in seen:
            continue
        seen.add(key)
        base.append(stem + ".rvmat")
        damage.append(stem + "_damage.rvmat")
        destruct.append(stem + "_destruct.rvmat")
    if not base:
        raise ValueError("at least one material is required")
    return base, damage, destruct


def _format_path_list(paths: list[str]) -> str:
    return "{" + ",".join('"%s"' % path for path in paths) + "}"


def _level_rows(materials: list[str]) -> list[tuple[float, list[str]]]:
    base, damage, destruct = _variants(materials)
    return [
        (1.0, base),
        (0.7, base),
        (0.5, damage),
        (0.3, damage),
        (0.0, destruct),
    ]


def health_levels(materials: list[str]) -> str:
    """Return the ``healthLevels[]=`` block as text."""
    rows = _level_rows(materials)
    lines = ["healthLevels[]=", "{"]
    last = len(rows) - 1
    for index, (threshold, paths) in enumerate(rows):
        comma = "," if index < last else ""
        lines.append(
            "    {%s,%s}%s" % (("%g" % threshold), _format_path_list(paths), comma)
        )
    lines.append("};")
    return "\n".join(lines)


def _format_hitpoints(hitpoints) -> str:
    value = float(hitpoints)
    if value.is_integer():
        return str(int(value))
    return "%g" % value


def damage_system(materials: list[str], hitpoints) -> str:
    """Return a ``DamageSystem``/``GlobalHealth`` block with health levels."""
    try:
        value = float(hitpoints)
    except (TypeError, ValueError):
        raise ValueError("hitpoints must be a finite positive number") from None
    if not math.isfinite(value) or value <= 0:
        raise ValueError("hitpoints must be a finite positive number")
    levels = health_levels(materials)
    indented = "\n".join("            " + line for line in levels.splitlines())
    return (
        "class DamageSystem\n"
        "{\n"
        "    class GlobalHealth\n"
        "    {\n"
        "        class Health\n"
        "        {\n"
        "            hitpoints=%s;\n"
        "            %s\n"
        "        };\n"
        "    };\n"
        "};"
    ) % (_format_hitpoints(hitpoints), indented)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Emit DayZ healthLevels[] and DamageSystem text."
    )
    parser.add_argument(
        "--material",
        action="append",
        required=True,
        metavar="PATH",
        help="Base .rvmat packed game path, e.g. myaddon\\data\\body.rvmat "
        "(repeatable, at least one; absolute/rooted filesystem paths are "
        "rejected).",
    )
    parser.add_argument(
        "--hitpoints",
        type=float,
        required=True,
        help="Total hitpoints for the DamageSystem Health block.",
    )
    parser.add_argument(
        "--output",
        metavar="FILE",
        help="Optional output file (default: stdout).",
    )
    args = parser.parse_args(argv)

    try:
        content = damage_system(args.material, args.hitpoints)
    except ValueError as exc:
        print("error: %s" % exc, file=sys.stderr)
        return 1

    if args.output:
        path = Path(args.output)
        try:
            if path.parent and str(path.parent):
                path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(content + "\n", encoding="utf-8")
        except OSError as exc:
            print("error: cannot write %s: %s" % (path, exc), file=sys.stderr)
            return 1
    else:
        print(content)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
