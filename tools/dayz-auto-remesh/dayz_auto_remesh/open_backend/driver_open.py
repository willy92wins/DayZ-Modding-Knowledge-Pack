"""In-Blender orchestration for the clean-room open backend.

This is the ``backend = open`` counterpart of ``driver.py``: import the GLB,
prep the mesh, export an OBJ, calibrate against Instant Meshes, import the
winner, handle UVs, optionally bake, measure with the same functions as the
Smart Remesh path, export ``result.glb`` and write ``result.json`` atomically.

It contains no code from the GPL add-on. ``bpy`` is imported inside the
functions so importing this module from pytest never needs Blender.
"""

import copy
import os
import shutil
import tempfile

from . import calibrate as calibrate_module
from . import engine as engine_module
from .engine import EngineError

SMOOTH_ITERS = engine_module.DEFAULT_SMOOTH_ITERS
SOURCE_OBJ_NAME = "_open_source.obj"
ATTEMPT_OBJ_PREFIX = "_open_attempt_"
RESULT_NAME = "dayz_auto_remesh_result"


def _duplicate(obj, name):
    import bpy

    copy = obj.copy()
    copy.data = obj.data.copy()
    copy.name = name
    copy.data.name = name
    bpy.context.scene.collection.objects.link(copy)
    return copy


def _import_obj(path, name):
    import bpy

    before = set(bpy.data.objects)
    import_op = getattr(bpy.ops.wm, "obj_import", None)
    if import_op is not None:
        import_op(filepath=path)
    else:
        bpy.ops.import_scene.obj(filepath=path)
    meshes = [
        obj
        for obj in bpy.data.objects
        if obj not in before and obj.type == "MESH"
    ]
    if not meshes:
        raise RuntimeError("OBJ import produced no mesh objects")
    bpy.ops.object.select_all(action="DESELECT")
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


def _delete_object(obj):
    import bpy

    try:
        bpy.data.objects.remove(obj, do_unlink=True)
    except Exception:
        pass


def _remove(path):
    try:
        os.remove(path)
    except OSError:
        pass


def _score_factory(hp_vertices, hp_triangles, hp_bvh):
    from .. import metrics

    def score(attempt):
        obj = _import_obj(attempt.out_obj, "dayz_auto_remesh_candidate")
        try:
            topo = metrics.topo_stats(obj)
            geo = metrics.geo_error(
                obj, hp_vertices, hp_triangles, hp_bvh
            )
            return calibrate_module.combined_score(
                geo["p95_sym_pct_diag"],
                topo["components"],
                topo["nonmanifold_edges"],
            )
        finally:
            _delete_object(obj)

    return score


def _has_uv(obj):
    return len(obj.data.uv_layers) > 0


def run_open(job, result):
    """Run one open-backend job, filling ``result`` in place."""

    import bpy

    from .. import metrics
    from ..driver import (
        _export_glb,
        _guard_input_output,
        _import_glb,
        _select_only,
    )
    from . import bake as bake_module
    from . import prep as prep_module
    from . import uv as uv_module

    if not job.get("engine"):
        raise EngineError(
            "ENGINE_MISSING", "the job has no Instant Meshes executable"
        )

    out_dir = job["out_dir"]
    _guard_input_output(job["input"], out_dir)
    result["backend"] = "open"
    result["versions"]["blender"] = bpy.app.version_string
    result["versions"]["engine"] = {
        "name": job.get("engine_name") or "Instant Meshes",
        "sha256": job.get("engine_sha256"),
        "path_basename": os.path.basename(job["engine"]),
        "pinned": bool(job.get("engine_pinned")),
    }

    bpy.ops.wm.read_factory_settings(use_empty=True)
    original = _import_glb(job["input"], "dayz_auto_remesh_source")
    hp_vertices = metrics.world_np(original)
    hp_triangles = metrics.tri_arrays(original)
    hp_bvh = metrics.bvh_of(hp_vertices, hp_triangles)
    extent = hp_vertices.max(0) - hp_vertices.min(0)
    diagonal = float((extent * extent).sum() ** 0.5)
    source_has_uv = _has_uv(original)
    result["source"] = {
        "tris": int(len(hp_triangles)),
        "has_uv": source_has_uv,
        "bbox": [
            round(float(value), 4)
            for value in list(hp_vertices.min(0)) + list(hp_vertices.max(0))
        ],
    }

    working = _duplicate(original, "dayz_auto_remesh_working")
    result["prep"] = prep_module.prepare(
        working,
        diagonal,
        solid=job.get("solid", "auto"),
        holes_max_sides=int(job.get("holes_max_sides", 200)),
    )

    work_dir = tempfile.mkdtemp(prefix=".open_work_", dir=out_dir)
    try:
        source_obj = os.path.join(work_dir, SOURCE_OBJ_NAME)
        prep_module.export_obj(working, source_obj)

        counter = {"value": 0}

        def engine_fn(crease, target, remaining=None):
            counter["value"] += 1
            target_obj = os.path.join(
                work_dir, "%s%03d.obj" % (ATTEMPT_OBJ_PREFIX, counter["value"])
            )
            timeout = float(job.get("engine_timeout", 120))
            if remaining is not None:
                if float(remaining) <= 0:
                    return engine_module.EngineAttempt(
                        status="timeout", seconds=0.0, faces=0,
                    )
                timeout = min(timeout, float(remaining))
            return engine_module.run_engine(
                job["engine"],
                source_obj,
                target_obj,
                crease,
                SMOOTH_ITERS,
                target,
                timeout,
            )

        score = _score_factory(hp_vertices, hp_triangles, hp_bvh)
        try:
            calibration = calibrate_module.calibrate(
                target_faces=int(job["target_faces"]),
                crease_candidates=job.get("crease_candidates", [30, 45, 60]),
                engine=engine_fn,
                score=score,
                budget_seconds=float(job.get("engine_budget", 600)),
            )
        except EngineError as error:
            if error.calibration is not None:
                result["calibration"] = error.calibration.as_json()
            raise

        result["calibration"] = calibration.as_json()
        product = _import_obj(calibration.chosen.out_obj, RESULT_NAME)

        uv_mode = str(job.get("uv", "auto"))
        if uv_mode == "auto":
            uv_mode = "keep" if source_has_uv else "new"
        after_uv = uv_module.apply_uv(original, product, uv_mode, result)

        has_bake = int(job.get("bake_size") or 0) > 0
        if has_bake:
            bake_module.bake(
                original, product, int(job["bake_size"]), out_dir, result,
                diagonal,
            )

        result["topo"] = metrics.topo_stats(product)
        if has_bake:
            result["uv"] = metrics.uv_stats(product)
        else:
            result["uv"] = copy.deepcopy(after_uv)
        result["geo"] = metrics.geo_error(
            product, hp_vertices, hp_triangles, hp_bvh
        )

        output_glb = os.path.join(out_dir, "result.glb")
        _select_only(product)
        _export_glb(product, output_glb)
        result.setdefault("files", {})["result_glb"] = output_glb
        result["export"] = {
            "note": (
                "glTF export splits vertices per UV/normal seam; weld by position "
                "before reconnecting; topology metrics above were measured on the "
                "Blender mesh before export"
            )
        }

        _delete_object(working)
        return product
    finally:
        shutil.rmtree(work_dir, ignore_errors=True)
