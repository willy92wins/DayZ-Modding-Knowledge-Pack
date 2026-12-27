"""Full orchestration: P3D + PAA + RVMAT → interactive Three.js viewer."""

from __future__ import annotations

import glob
import os
import shutil
from pathlib import Path

from .paa_to_png import convert_paa_to_png
from .p3d_to_gltf import p3d_info, p3d_to_glb
from .rvmat_parser import parse_rvmat
from .viewer_template import extract_geometry_for_viewer, generate_viewer_html


_TEXTURE_SUFFIX_INDEX = {".paa": 0, ".pac": 1, ".png": 2, ".jpg": 3, ".tga": 4}


def _collect_texture_files(tex_dir):
    """Single preorder scandir walk returning five glob-ordered match lists.

    Returns None for anything not provably matching the original recursive
    glob behavior (magic roots, missing/non-directory roots, symlinks,
    unreadable directories, unsupported path forms), so the caller can use
    the original five glob passes. Only stable ordinary trees take this path.
    """
    root = os.fspath(tex_dir)
    if not isinstance(root, str):
        return None
    drive, tail = os.path.splitdrive(root)
    if drive and (not tail or not tail.startswith(("/", "\\"))):
        return None
    seps = os.sep if os.altsep is None else os.sep + os.altsep
    stripped = root.rstrip(seps)
    if len(root) - len(stripped) >= 2 or (
        os.altsep is not None and root.endswith(os.altsep)
    ):
        return None
    if (
        not root
        or "*" in root
        or "?" in root
        or "[" in root
        or not os.path.isdir(root)
        or os.path.islink(stripped or root)
    ):
        return None
    buckets = [[], [], [], [], []]
    pending = [root]
    try:
        while pending:
            directory = pending.pop()
            child_dirs = []
            with os.scandir(directory) as entries:
                for entry in entries:
                    name = entry.name
                    if name.startswith("."):
                        continue
                    if entry.is_symlink():
                        return None
                    normalized = os.path.normcase(name)
                    index = _TEXTURE_SUFFIX_INDEX.get(normalized[-4:])
                    if index is not None:
                        buckets[index].append(entry.path)
                    if entry.is_dir():
                        child_dirs.append(entry.path)
            pending.extend(reversed(child_dirs))
    except OSError:
        return None
    return buckets


def run_pipeline(
    p3d_path: str,
    texture_dirs: list | None = None,
    rvmat_dirs: list | None = None,
    output_dir: str | None = None,
    model_name: str | None = None,
    mode: str = "embedded",
    generate_viewer: bool = True,
    verbose: bool = False,
) -> dict:
    """Run the P3D + textures + materials → 3D viewer pipeline.

    Returns a dict of generated paths. Search directories are recorded as
    given; generated file names are relative to `output_dir`.
    """
    results = {
        "input_p3d": Path(p3d_path).name,
        "converted_textures": [],
        "parsed_rvmats": [],
        "glb_path": None,
        "viewer_path": None,
        "errors": [],
    }

    if output_dir is None:
        output_dir = os.path.join(os.path.dirname(p3d_path) or ".", "output")
    os.makedirs(output_dir, exist_ok=True)
    tex_output_dir = os.path.join(output_dir, "textures")
    os.makedirs(tex_output_dir, exist_ok=True)

    if model_name is None:
        model_name = Path(p3d_path).stem
    if texture_dirs is None:
        texture_dirs = []
    else:
        texture_dirs = list(texture_dirs)
    if rvmat_dirs is None:
        rvmat_dirs = []
    else:
        rvmat_dirs = list(rvmat_dirs)

    p3d_parent = os.path.dirname(os.path.abspath(p3d_path))
    if p3d_parent not in texture_dirs:
        texture_dirs.append(p3d_parent)
    if p3d_parent not in rvmat_dirs:
        rvmat_dirs.append(p3d_parent)

    if verbose:
        print("=" * 60)
        print("STEP 1: Analyzing P3D: %s" % p3d_path)
        print("=" * 60)

    info = p3d_info(p3d_path)
    p3d_textures = set()
    p3d_materials = set()
    for lod_info in info["lods"]:
        for tex in lod_info.get("textures", []):
            if tex:
                p3d_textures.add(tex)
        for mat in lod_info.get("materials", []):
            if mat:
                p3d_materials.add(mat)

    if verbose:
        print("  LODs: %s" % info["num_lods"])
        print("  Textures referenced: %s" % sorted(p3d_textures))
        print("  Materials referenced: %s" % sorted(p3d_materials))

    if verbose:
        print()
        print("=" * 60)
        print("STEP 2: Converting textures (PAA → PNG)")
        print("=" * 60)

    texture_map = {}
    available_files = {}
    for tex_dir in texture_dirs:
        buckets = _collect_texture_files(tex_dir)
        if buckets is None:
            for ext in ("*.paa", "*.pac", "*.png", "*.jpg", "*.tga"):
                for filepath in glob.glob(os.path.join(tex_dir, "**", ext), recursive=True):
                    available_files[Path(filepath).stem.lower()] = filepath
        else:
            for matches in buckets:
                for filepath in matches:
                    available_files[Path(filepath).stem.lower()] = filepath

    for tex_ref in p3d_textures:
        basename = os.path.basename(tex_ref.replace("\\", "/"))
        stem = os.path.splitext(basename)[0].lower()
        if stem not in available_files:
            if verbose:
                print("  ? %s not found in search dirs" % basename)
            continue
        src = available_files[stem]
        if src.lower().endswith(".paa") or src.lower().endswith(".pac"):
            png_out = os.path.join(tex_output_dir, stem + ".png")
            try:
                convert_paa_to_png(src, png_out, verbose=verbose)
                texture_map[stem] = png_out
                results["converted_textures"].append(
                    {"source": Path(src).name, "output": os.path.abspath(png_out), "status": "ok"}
                )
                if verbose:
                    print("  + %s -> %s" % (basename, png_out))
            except Exception as exc:
                results["errors"].append("PAA convert failed: %s: %s" % (Path(src).name, exc))
                if verbose:
                    print("  x %s: %s" % (basename, exc))
        elif src.lower().endswith(".png"):
            png_out = os.path.join(tex_output_dir, stem + ".png")
            shutil.copyfile(src, png_out)
            texture_map[stem] = png_out
            results["converted_textures"].append(
                {"source": Path(src).name, "output": os.path.abspath(png_out), "status": "copied"}
            )
            if verbose:
                print("  -> %s (PNG, copied)" % basename)

    if verbose:
        print()
        print("=" * 60)
        print("STEP 3: Parsing RVMAT materials")
        print("=" * 60)

    def try_parse_rvmat(filepath, basename):
        try:
            parsed = parse_rvmat(filepath)
            results["parsed_rvmats"].append(parsed)
            for role, tex_path in parsed.get("textures", {}).items():
                if tex_path.startswith("#("):
                    continue
                tex_basename = os.path.basename(tex_path.replace("\\", "/"))
                tex_stem = os.path.splitext(tex_basename)[0].lower()
                if tex_stem in available_files and tex_stem not in texture_map:
                    src = available_files[tex_stem]
                    if src.lower().endswith((".paa", ".pac")):
                        png_out = os.path.join(tex_output_dir, tex_stem + ".png")
                        try:
                            convert_paa_to_png(src, png_out)
                            texture_map[tex_stem] = png_out
                        except Exception:
                            pass
            if verbose:
                print(
                    "  + %s: stages=%s, emissive=%s"
                    % (basename, len(parsed["stages"]), parsed.get("is_emissive", False))
                )
            return True
        except Exception as exc:
            results["errors"].append(
                "RVMAT parse failed: %s: %s" % (Path(filepath).name, exc)
            )
            if verbose:
                print("  x %s: %s" % (basename, exc))
            return False

    if len(p3d_materials) <= 1:
        # Preserve the original short-circuit scan for zero or one material
        # reference; do not construct an index in this mode.
        for mat_ref in p3d_materials:
            basename = os.path.basename(mat_ref.replace("\\", "/"))
            stem = os.path.splitext(basename)[0].lower()
            found = False
            for rvmat_dir in rvmat_dirs:
                pattern = os.path.join(rvmat_dir, "**", "*.rvmat")
                for filepath in glob.glob(pattern, recursive=True):
                    if Path(filepath).stem.lower() != stem:
                        continue
                    if try_parse_rvmat(filepath, basename):
                        found = True
                        break
                if found:
                    break
            if not found and verbose:
                print("  ? %s not found" % basename)
    else:
        # Multi-material lazy index, one slot per rvmat_dirs position. A
        # directory is globbed only when a material first reaches it, and its
        # listing is then snapshotted for the rest of this invocation. The
        # source tree is assumed immutable for one offline run: files
        # created/removed concurrently after a directory is first reached are
        # not observed, so this does not claim parity with re-globbing under
        # concurrent mutation.
        rvmat_indexes = [None] * len(rvmat_dirs)

        def get_rvmat_index(position):
            index = rvmat_indexes[position]
            if index is None:
                index = {}
                pattern = os.path.join(rvmat_dirs[position], "**", "*.rvmat")
                for filepath in glob.glob(pattern, recursive=True):
                    candidate_stem = Path(filepath).stem.lower()
                    index.setdefault(candidate_stem, []).append(filepath)
                rvmat_indexes[position] = index
            return index

        for mat_ref in p3d_materials:
            basename = os.path.basename(mat_ref.replace("\\", "/"))
            stem = os.path.splitext(basename)[0].lower()
            found = False
            for rvmat_pos in range(len(rvmat_dirs)):
                rvmat_index = get_rvmat_index(rvmat_pos)
                for filepath in rvmat_index.get(stem, []):
                    if try_parse_rvmat(filepath, basename):
                        found = True
                        break
                if found:
                    break
            if not found and verbose:
                print("  ? %s not found" % basename)

    if verbose:
        print()
        print("=" * 60)
        print("STEP 4: Converting P3D -> GLB")
        print("=" * 60)

    rvmat_dict = {}
    for parsed in results["parsed_rvmats"]:
        stem = os.path.splitext(os.path.basename(parsed["file"]))[0].lower()
        rvmat_dict[stem] = parsed

    glb_path = os.path.join(output_dir, model_name + ".glb")
    try:
        p3d_to_glb(
            p3d_path=p3d_path,
            output_path=glb_path,
            texture_map=texture_map,
            rvmat_data=rvmat_dict,
            verbose=verbose,
        )
        # Report a path the caller can open. The basename alone is unusable: the file
        # lands under output_dir, so a consumer parsing this JSON looked in the wrong place.
        results["glb_path"] = os.path.abspath(glb_path)
    except Exception as exc:
        results["errors"].append("P3D->GLB failed: %s" % exc)
        if verbose:
            print("  x Conversion failed: %s" % exc)
        return results

    if generate_viewer:
        if verbose:
            print()
            print("=" * 60)
            print("STEP 5: Generating Three.js viewer")
            print("=" * 60)
        viewer_path = os.path.join(output_dir, model_name + "_viewer.html")
        try:
            if mode == "web":
                generate_viewer_html(
                    model_name=model_name,
                    mode="web",
                    glb_url=model_name + ".glb",
                    output_path=viewer_path,
                )
            else:
                geo_data = extract_geometry_for_viewer(
                    p3d_path=p3d_path,
                    texture_map=texture_map,
                    rvmat_data=rvmat_dict,
                )
                generate_viewer_html(
                    model_name=model_name,
                    mode="embedded",
                    geometry_data=geo_data,
                    output_path=viewer_path,
                )
            results["viewer_path"] = os.path.abspath(viewer_path)
            if verbose:
                print("  + %s" % viewer_path)
        except Exception as exc:
            results["errors"].append("Viewer generation failed: %s" % exc)
            if verbose:
                print("  x %s" % exc)

    if verbose:
        print()
        print("=" * 60)
        print("PIPELINE COMPLETE")
        print("=" * 60)
        print("  GLB: %s" % results["glb_path"])
        print("  Viewer: %s" % results["viewer_path"])
        print("  Textures converted: %s" % len(results["converted_textures"]))
        print("  RVMATs parsed: %s" % len(results["parsed_rvmats"]))
        if results["errors"]:
            print("  Errors: %s" % len(results["errors"]))
            for err in results["errors"]:
                print("    - %s" % err)
    return results
