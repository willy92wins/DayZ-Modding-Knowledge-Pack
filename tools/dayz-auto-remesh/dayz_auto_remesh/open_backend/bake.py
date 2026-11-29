"""Colour bake from the original to the open backend's result, using Cycles CPU.

Imports ``bpy`` lazily. It reuses ``driver._placeholder_material`` and
``driver._select_only`` instead of duplicating them.
"""

import os
import time

BAKE_FILENAME = "bake_open.png"
BAKE_MARGIN_PX = 8
CAGE_FRACTION_OF_DIAGONAL = 0.02


def _ensure_uv(product, note):
    if product.data.uv_layers:
        return note
    from . import uv as uv_module

    uv_module._smart_project(product)
    return (note + "; result had no UV, generated a new set").strip("; ")


def _ensure_material(obj):
    from ..driver import _placeholder_material

    if not any(material is not None for material in obj.data.materials):
        obj.data.materials.append(_placeholder_material())
        return True
    return False


def _image_material(target, image):
    import bpy

    material = None
    for candidate in target.data.materials:
        if candidate is not None:
            material = candidate
            break
    if material is None:
        from ..driver import _placeholder_material

        material = _placeholder_material()
        target.data.materials.append(material)
    material.use_nodes = True
    tree = material.node_tree
    if tree is None:
        return material
    bsdf = tree.nodes.get("Principled BSDF")
    node = tree.nodes.new("ShaderNodeTexImage")
    node.image = image
    node.location = (-400, 300)
    tree.nodes.active = node
    if bsdf is not None:
        tree.links.new(node.outputs["Color"], bsdf.inputs["Base Color"])
    return material


def bake(original, product, size, out_dir, result, diagonal):
    """Bake diffuse colour from ``original`` onto ``product`` and save a PNG."""

    import bpy

    from ..driver import _select_only

    note = ""
    if _ensure_material(original):
        note = "original had no material; assigned a neutral placeholder"
    note = _ensure_uv(product, note)

    scene = bpy.context.scene
    scene.render.engine = "CYCLES"
    if getattr(scene, "cycles", None) is not None:
        scene.cycles.device = "CPU"

    image = bpy.data.images.new(
        "dayz_auto_remesh_bake", int(size), int(size), alpha=False
    )
    _image_material(product, image)

    bpy.ops.object.select_all(action="DESELECT")
    original.select_set(True)
    product.select_set(True)
    bpy.context.view_layer.objects.active = product

    start = time.perf_counter()
    returned = bpy.ops.object.bake(
        type="DIFFUSE",
        pass_filter={"COLOR"},
        use_selected_to_active=True,
        use_clear=True,
        margin=BAKE_MARGIN_PX,
        cage_extrusion=float(diagonal) * CAGE_FRACTION_OF_DIAGONAL,
    )
    elapsed = time.perf_counter() - start
    result["bake_seconds"] = round(elapsed, 2)
    result["bake_return"] = [str(item) for item in returned]
    result["bake_note"] = note or None
    if "FINISHED" not in returned:
        raise RuntimeError("Cycles bake did not finish: %r" % (returned,))

    target = os.path.join(out_dir, BAKE_FILENAME)
    image.filepath_raw = target
    image.file_format = "PNG"
    image.save()
    result.setdefault("files", {})["bake_images"] = [target]
    result.setdefault("files", {})["bake_image"] = target
    return target
