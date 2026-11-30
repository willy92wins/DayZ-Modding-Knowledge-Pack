#!/usr/bin/env python3
"""Index model folders by texture basename/stem and plan broken relinks.

The module never opens Blender and never invents a texture. It walks a model
folder, builds a case-insensitive index of image files, and maps each broken
texture reference to an existing file when one can be found. Missing files are
reported as unresolved.

Usage::

    python texture_relink.py --model-folder DIR --images images.json \\
        [--extensions .png,.tga] [--max-depth N]

``images.json`` is a JSON list of ``{"filepath": ..., "name": ...}`` objects.
The plan ``{"resolved": {...}, "unresolved": [...]}`` is printed as JSON.

Adapted from DayZ Model Tools 1.37.2 (MIT); values are [DESIGN] starting
points, not measured vanilla data.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

DEFAULT_EXTENSIONS = (".png", ".jpg", ".jpeg", ".tga", ".tif", ".tiff",
                      ".bmp", ".dds", ".exr", ".hdr", ".webp", ".paa")

SOURCE_LAYOUT_NAMES = {"source", "sources", "model", "models", "mesh",
                       "meshes", "fbx", "obj"}


def _extension_set(extensions) -> set[str]:
    if extensions is None:
        extensions = DEFAULT_EXTENSIONS
    return {str(ext).lower() for ext in extensions}


def build_index(root, *, extensions=None, max_depth: int = 3) -> dict:
    """Index image files below *root* by lower-case basename and stem."""
    root_path = Path(root)
    allowed = _extension_set(extensions)
    by_name: dict[str, list[str]] = {}
    by_stem: dict[str, list[str]] = {}

    for current_dir, _dirs, files in os.walk(root_path):
        relative_dir = os.path.relpath(current_dir, root_path)
        depth = 0 if relative_dir == "." else len(Path(relative_dir).parts)
        if depth > max_depth:
            continue
        for filename in files:
            if Path(filename).suffix.lower() not in allowed:
                continue
            relative_file = os.path.relpath(os.path.join(current_dir, filename),
                                            root_path)
            path = str(root_path / relative_file)
            by_name.setdefault(filename.lower(), []).append(path)
            by_stem.setdefault(Path(filename).stem.lower(), []).append(path)

    return {
        "by_name": {key: sorted(values) for key, values in by_name.items()},
        "by_stem": {key: sorted(values) for key, values in by_stem.items()},
    }


def _merge_indexes(indexes) -> dict:
    names: dict[str, set[str]] = {}
    stems: dict[str, set[str]] = {}
    for index in indexes:
        for key, values in index["by_name"].items():
            names.setdefault(key, set()).update(values)
        for key, values in index["by_stem"].items():
            stems.setdefault(key, set()).update(values)
    return {
        "by_name": {key: sorted(values) for key, values in names.items()},
        "by_stem": {key: sorted(values) for key, values in stems.items()},
    }


def _search_roots(root_path: Path) -> list[Path]:
    roots = [root_path]
    if root_path.name.lower() in SOURCE_LAYOUT_NAMES:
        parent = root_path.parent
        roots.append(parent)
        roots.append(parent / "textures")
    return roots


def plan_relink(root, images, *, extensions=None, max_depth: int = 3) -> dict:
    """Plan a rebind for each image reference, reporting what is unresolved."""
    root_path = Path(root)
    if not root_path.exists():
        raise FileNotFoundError(root_path)

    indexes = [build_index(search_root, extensions=extensions, max_depth=max_depth)
               for search_root in _search_roots(root_path)]
    combined = _merge_indexes(indexes)

    resolved: dict[str, str] = {}
    unresolved: list[str] = []

    for image in images:
        filepath = image.get("filepath") or ""
        name = image.get("name") or ""
        key = filepath if filepath else name

        if filepath and Path(filepath).is_file():
            resolved[key] = filepath
            continue

        query = filepath if filepath else name
        basename = Path(query).name.lower()
        candidates = combined["by_name"].get(basename)
        if not candidates:
            stem = Path(query).stem.lower()
            candidates = combined["by_stem"].get(stem)
        if candidates:
            resolved[key] = candidates[0]
        else:
            unresolved.append(key)

    return {"resolved": resolved, "unresolved": unresolved}


def _parse_extensions(value: str):
    return [part.strip().lower() for part in value.split(",") if part.strip()]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Plan texture relinks for a model folder."
    )
    parser.add_argument("--model-folder", required=True,
                        help="Root folder of the model/texture tree.")
    parser.add_argument("--images", required=True,
                        help="JSON list of {\"filepath\", \"name\"} objects.")
    parser.add_argument("--extensions",
                        help="Comma-separated image extensions (default: built-in set).")
    parser.add_argument("--max-depth", type=int, default=3,
                        help="Maximum directory depth below each search root (default 3).")
    args = parser.parse_args(argv)

    try:
        with open(args.images, "r", encoding="utf-8") as handle:
            images = json.load(handle)
        if not isinstance(images, list):
            raise ValueError("images JSON must be a list")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"texture_relink: invalid images JSON: {exc}", file=sys.stderr)
        return 1

    extensions = _parse_extensions(args.extensions) if args.extensions else None
    try:
        plan = plan_relink(args.model_folder, images,
                           extensions=extensions, max_depth=args.max_depth)
    except FileNotFoundError as exc:
        print(f"texture_relink: model folder not found: {exc}", file=sys.stderr)
        return 1

    print(json.dumps(plan))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
