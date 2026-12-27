"""UV handling for the open backend (``keep``, ``new``, ``none``).

Imports ``bpy`` lazily. ``keep`` transfers the original's UVs by face with a
Data Transfer modifier; ``new`` runs a smart projection followed by an island
pack; ``none`` leaves the mesh untouched. Every mode records UV island and
overlap metrics before and after in ``result["uv_transfer"]``, while
``result["uv"]`` keeps the same flat metrics the Smart Remesh backend writes.
"""

import copy
import math


def _metrics():
    from .. import metrics

    return metrics


def _select_only(obj):
    import bpy

    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def _before(obj):
    stats = _metrics().uv_stats(obj)
    return stats if isinstance(stats, dict) else {"has_uv": False}


def _transfer(original, product):
    import bpy

    if not original.data.uv_layers:
        return {"mode": "keep", "note": "source has no UV layer"}
    if not product.data.uv_layers:
        product.data.uv_layers.new(name="UVMap")
    _select_only(product)
    modifier = product.modifiers.new("dayz_auto_remesh_uv", "DATA_TRANSFER")
    modifier.object = original
    modifier.use_loop_data = True
    modifier.data_types_loops = {"UV"}
    modifier.loop_mapping = "POLYINTERP_NEAREST"
    bpy.ops.object.modifier_apply(modifier=modifier.name)
    return {"mode": "keep"}


def _smart_project(obj):
    import bpy

    _select_only(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    try:
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(66.0), island_margin=0.02
        )
        try:
            bpy.ops.uv.pack_islands(margin=0.02)
            packed = True
        except Exception:
            packed = False
    finally:
        bpy.ops.object.mode_set(mode="OBJECT")
    return {"mode": "new", "packed": packed}


def apply_uv(original, product, mode, result=None):
    """Apply the requested UV mode and return the final ``metrics.uv_stats``."""

    mode = str(mode)
    detail = {"mode": mode}
    if mode == "none":
        stats = _metrics().uv_stats(product)
        if isinstance(stats, dict):
            before = copy.deepcopy(stats)
            after = copy.deepcopy(stats)
        else:
            before = {"has_uv": False}
            after = stats
    else:
        before = _before(product)
        if mode == "keep":
            detail.update(_transfer(original, product))
        elif mode == "new":
            detail.update(_smart_project(product))
        else:
            detail["note"] = "unknown mode; no UV change"
        after = _metrics().uv_stats(product)
    detail["before"] = before
    detail["after"] = after
    if result is not None:
        result["uv_transfer"] = detail
    return after
