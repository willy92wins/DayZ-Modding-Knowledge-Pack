"""In-Blender driver for dayz-auto-remesh.

Run by ``runner.py`` as::

    blender -b --factory-startup --python-exit-code 1 \
        --python driver.py -- <job.json>

This file talks to the Smart Remesh add-on only through its public Blender
operators (``bpy.ops.mesh.quadremesh_run`` and
``bpy.ops.mesh.quadremesh_bake_from_original``) and the two documented
settings groups (``scene.quadremesh`` and ``scene.quadremesh_lines``). It
contains no add-on code and no vendored payload.
"""

import json
import os
import re
import sys
import time
import traceback

_HERE = os.path.dirname(os.path.abspath(__file__))
_PARENT = os.path.dirname(_HERE)
if _PARENT not in sys.path:
    sys.path.insert(0, _PARENT)

SCHEMA_VERSION = "dayz-auto-remesh-result-v1"
ADDON_MODULE = "bl_ext.user_default.smart_remesh"
EXPECTED_ADDON_VERSION = "3.0.7"

BAKE_IMAGE_SUFFIXES = ("_Color", "_Normal", "_Roughness", "_Metallic")


class AddonError(Exception):
    def __init__(self, code, message):
        self.code = code
        self.message = message
        super().__init__(message)


class InputConflictError(ValueError):
    """Raised when the input file is also one of the tool's output paths."""


OUTPUT_FILES = ("result.glb", "result.json", "job.json", "blender.log")


def _read_job():
    argv = sys.argv
    tail = argv[argv.index("--") + 1:] if "--" in argv else argv[1:]
    if not tail:
        raise SystemExit(2)
    with open(tail[0], "r", encoding="utf-8") as stream:
        return json.load(stream)


def _base_result(job):
    out_dir = job.get("out_dir", "")
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "error",
        "versions": {
            "tool": job.get("tool_version"),
            "blender": None,
            "addon": None,
            "addon_expected": job.get(
                "expected_addon_version", EXPECTED_ADDON_VERSION
            ),
        },
        "parameters": {
            "input": job.get("input"),
            "target_faces": job.get("target_faces"),
            "backend": job.get("backend"),
            "bake_size": job.get("bake_size"),
            "timeout": job.get("timeout"),
        },
        "files": {"blender_log": os.path.join(out_dir, "blender.log")},
    }


def _write_result(path, result):
    """Write ``result`` atomically: temp file in the same directory, then replace."""

    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    temporary = "%s.tmp-%d" % (path, os.getpid())
    with open(temporary, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(result, stream, indent=1, sort_keys=True, default=str)
        stream.write("\n")
    os.replace(temporary, path)


def _same_file(left, right):
    """Return whether two existing paths name the same file, hard links included."""

    try:
        left_stat = os.stat(left)
        right_stat = os.stat(right)
    except OSError:
        return False
    left_inode = getattr(left_stat, "st_ino", 0)
    right_inode = getattr(right_stat, "st_ino", 0)
    if (
        left_inode
        and right_inode
        and left_stat.st_dev == right_stat.st_dev
        and left_inode == right_inode
    ):
        return True
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def _existing_bake_images(out_dir):
    try:
        names = os.listdir(out_dir)
    except OSError:
        return []
    return [
        os.path.join(out_dir, name)
        for name in names
        if name.startswith("bake_") and name.lower().endswith(".png")
    ]


def _guard_input_output(input_path, out_dir):
    """Raise ``InputConflictError`` when the input is also an output path.

    Path identity alone misses a hard link such as ``out/result.glb`` ->
    ``input``: the two names share an inode but not a realpath, and exporting
    would then truncate the input. Every destination that already exists is
    therefore also compared by device and inode, bake PNGs included.
    """

    input_real = os.path.realpath(os.path.abspath(input_path))
    out_real = os.path.realpath(os.path.abspath(out_dir))
    try:
        common = os.path.commonpath([
            os.path.normcase(input_real),
            os.path.normcase(out_real),
        ])
    except ValueError:
        common = None
    if common and common == os.path.normcase(out_real):
        raise InputConflictError(
            "input %s lives inside the output directory %s"
            % (input_path, out_dir)
        )
    for name in OUTPUT_FILES:
        target = os.path.realpath(os.path.join(out_real, name))
        if os.path.normcase(input_real) == os.path.normcase(target):
            raise InputConflictError(
                "input %s collides with output %s" % (input_path, name)
            )
    for target in (
        [os.path.join(out_real, name) for name in OUTPUT_FILES]
        + _existing_bake_images(out_real)
    ):
        if _same_file(input_real, target):
            raise InputConflictError(
                "input %s is the same file as output %s"
                % (input_path, os.path.basename(target))
            )


def _version_tuple(value):
    return tuple(int(part) for part in re.findall(r"\d+", str(value)))


def _versions_match(found, expected):
    left = _version_tuple(found)
    right = _version_tuple(expected)
    return bool(left) and left == right


def _manifest_version(module):
    import importlib.util

    root = None
    try:
        spec = importlib.util.find_spec(ADDON_MODULE)
    except (ImportError, AttributeError, ValueError):
        spec = None
    if spec is not None:
        locations = getattr(spec, "submodule_search_locations", None)
        if locations:
            root = list(locations)[0]
    if root is None and getattr(module, "__file__", None):
        root = os.path.dirname(module.__file__)
    if not root:
        return None
    manifest = os.path.join(root, "blender_manifest.toml")
    if not os.path.isfile(manifest):
        return None
    try:
        with open(manifest, "r", encoding="utf-8") as stream:
            for line in stream:
                match = re.match(
                    r"\s*version\s*=\s*[\"']([^\"']+)[\"']", line
                )
                if match:
                    return match.group(1)
    except OSError:
        return None
    return None


def _addon_version():
    """Read the add-on version from bl_info, then from the extension manifest."""

    module = None
    try:
        import addon_utils

        try:
            addon_utils.modules_refresh()
        except Exception:
            pass
        for candidate in addon_utils.modules():
            if getattr(candidate, "__name__", None) == ADDON_MODULE:
                module = candidate
                info = getattr(candidate, "bl_info", None) or {}
                version = info.get("version")
                if version:
                    return ".".join(str(part) for part in version)
                break
    except Exception:
        pass
    return _manifest_version(module)


def _enable_addon(job):
    import bpy

    expected = job.get("expected_addon_version", EXPECTED_ADDON_VERSION)
    try:
        bpy.ops.preferences.addon_enable(module=ADDON_MODULE)
    except Exception as error:
        raise AddonError(
            "ADDON_MISSING",
            "cannot enable %s: %s" % (ADDON_MODULE, error),
        )
    if ADDON_MODULE not in bpy.context.preferences.addons:
        raise AddonError(
            "ADDON_MISSING", "%s is not enabled" % ADDON_MODULE
        )
    version = _addon_version()
    if version is not None and not _versions_match(version, expected):
        raise AddonError(
            "ADDON_VERSION_MISMATCH",
            "expected %s, found %s" % (expected, version),
        )
    return version


def _select_only(obj):
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _import_glb(path, name):
    import bpy

    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    meshes = [
        obj
        for obj in bpy.data.objects
        if obj not in before and obj.type == "MESH"
    ]
    if not meshes:
        raise RuntimeError("import produced no mesh objects")
    _select_only(meshes[0])
    for obj in meshes:
        obj.select_set(True)
    bpy.context.view_layer.objects.active = meshes[0]
    if len(meshes) > 1:
        bpy.ops.object.join()
    joined = bpy.context.view_layer.objects.active
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    joined.name = name
    joined.data.name = name
    return joined


def _run_remesh(job, source, result):
    import bpy

    scene = bpy.context.scene
    settings = scene.quadremesh
    settings.backend = job.get("sr_mode") or job.get("backend")
    settings.mode = "FACES"
    settings.target_faces = int(job["target_faces"])
    settings.replace = False

    _select_only(source)
    start = time.perf_counter()
    returned = bpy.ops.mesh.quadremesh_run("EXEC_DEFAULT")
    elapsed = time.perf_counter() - start
    result["op_seconds"] = round(elapsed, 2)
    result["op_return"] = [str(item) for item in returned]
    if "FINISHED" not in returned:
        raise RuntimeError("quadremesh_run did not finish: %r" % (returned,))
    product = bpy.context.view_layer.objects.active
    if product is None or product.type != "MESH":
        raise RuntimeError("quadremesh_run produced no active mesh")
    result["parameters"]["settings"] = {
        "backend": settings.backend,
        "mode": settings.mode,
        "target_faces": settings.target_faces,
        "replace": settings.replace,
    }
    return product


def _placeholder_material():
    import bpy

    material = bpy.data.materials.new("dayz_auto_remesh_placeholder")
    material.use_nodes = True
    tree = material.node_tree
    if tree is not None:
        bsdf = tree.nodes.get("Principled BSDF")
        if bsdf is not None:
            bsdf.inputs["Base Color"].default_value = (0.8, 0.8, 0.8, 1.0)
    return material


def _save_bake_images(out_dir, result):
    import bpy

    saved = []
    for image in list(bpy.data.images):
        if image.size[0] <= 0:
            continue
        baked = image.name.endswith(BAKE_IMAGE_SUFFIXES) or (
            "Baked" in image.name
        )
        if not baked:
            continue
        target = os.path.join(out_dir, "bake_" + image.name + ".png")
        try:
            image.filepath_raw = target
            image.file_format = "PNG"
            image.save()
            saved.append(target)
        except Exception as error:
            result.setdefault("bake_image_errors", []).append(str(error))
    result.setdefault("files", {})["bake_images"] = saved


def _run_bake(job, original, product, result, out_dir):
    import bpy

    has_material = any(
        material is not None for material in original.data.materials
    )
    if not has_material:
        original.data.materials.append(_placeholder_material())
        result["bake_note"] = (
            "original had no material; assigned a neutral placeholder"
        )

    lines = bpy.context.scene.quadremesh_lines
    lines.bake_size = str(int(job["bake_size"]))
    lines.bake_gpu = bool(job.get("bake_gpu", False))
    lines.bake_pbr = bool(job.get("bake_pbr", False))

    _select_only(product)
    start = time.perf_counter()
    returned = bpy.ops.mesh.quadremesh_bake_from_original("EXEC_DEFAULT")
    elapsed = time.perf_counter() - start
    result["bake_seconds"] = round(elapsed, 2)
    result["bake_return"] = [str(item) for item in returned]
    if "FINISHED" not in returned:
        raise RuntimeError("bake did not finish: %r" % (returned,))
    active = bpy.context.view_layer.objects.active
    if active is not None and active.type == "MESH":
        product = active
    _save_bake_images(out_dir, result)
    return product


def _export_glb(obj, path):
    import bpy

    _select_only(obj)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", use_selection=True
    )


def _run(job, result):
    import bpy

    from dayz_auto_remesh import metrics

    out_dir = job["out_dir"]
    _guard_input_output(job["input"], out_dir)
    result["backend"] = "smartremesh"
    result["versions"]["blender"] = bpy.app.version_string

    bpy.ops.wm.read_factory_settings(use_empty=True)
    version = _enable_addon(job)
    result["versions"]["addon"] = version or "unknown"
    if version is None:
        result["versions"]["addon_version_unverified"] = True

    original = _import_glb(job["input"], "dayz_auto_remesh_source")
    hp_vertices = metrics.world_np(original)
    hp_triangles = metrics.tri_arrays(original)
    hp_bvh = metrics.bvh_of(hp_vertices, hp_triangles)
    result["source"] = {
        "tris": int(len(hp_triangles)),
        "has_uv": len(original.data.uv_layers) > 0,
        "bbox": [
            round(float(value), 4)
            for value in list(hp_vertices.min(0)) + list(hp_vertices.max(0))
        ],
    }

    product = _run_remesh(job, original, result)
    if int(job.get("bake_size") or 0) > 0:
        product = _run_bake(job, original, product, result, out_dir)

    result["topo"] = metrics.topo_stats(product)
    result["uv"] = metrics.uv_stats(product)
    result["geo"] = metrics.geo_error(
        product, hp_vertices, hp_triangles, hp_bvh
    )

    output_glb = os.path.join(out_dir, "result.glb")
    try:
        os.unlink(output_glb)
    except FileNotFoundError:
        pass
    _export_glb(product, output_glb)
    result.setdefault("files", {})["result_glb"] = output_glb
    result["export"] = {
        "note": (
            "glTF export splits vertices per UV/normal seam; weld by position "
            "before reconnecting; topology metrics above were measured on the "
            "Blender mesh before export"
        )
    }


def _dispatch(job, result):
    if str(job.get("backend") or "smartremesh") == "open":
        from dayz_auto_remesh.open_backend import driver_open

        return driver_open.run_open(job, result)
    return _run(job, result)


def main():
    from dayz_auto_remesh.driver import (
        InputConflictError as SharedInputConflictError,
    )
    from dayz_auto_remesh.open_backend.engine import EngineError

    job = _read_job()
    out_dir = job["out_dir"]
    os.makedirs(out_dir, exist_ok=True)
    result_path = os.path.join(out_dir, "result.json")
    result = _base_result(job)
    try:
        _dispatch(job, result)
        result["status"] = "ok"
        _write_result(result_path, result)
        return 0
    except (InputConflictError, SharedInputConflictError) as error:
        result["status"] = "error"
        result["error"] = {
            "type": "InputConflictError",
            "code": "INVALID_INPUT",
            "message": str(error),
        }
        _write_result(result_path, result)
        return 2
    except AddonError as error:
        result["status"] = "error"
        result["error"] = {
            "type": "AddonError",
            "code": error.code,
            "message": error.message,
        }
        _write_result(result_path, result)
        return 5
    except EngineError as error:
        result["status"] = "error"
        result["error"] = {
            "type": "EngineError",
            "code": error.code,
            "message": error.message,
        }
        if error.calibration is not None:
            result["calibration"] = error.calibration.as_json()
        _write_result(result_path, result)
        return 5 if error.code == "ENGINE_MISSING" else 4
    except Exception as error:
        result["status"] = "error"
        result["error"] = {
            "type": type(error).__name__,
            "code": "DRIVER_FAILED",
            "message": str(error),
            "traceback": traceback.format_exc(),
        }
        _write_result(result_path, result)
        return 4


if __name__ == "__main__":
    raise SystemExit(main())
