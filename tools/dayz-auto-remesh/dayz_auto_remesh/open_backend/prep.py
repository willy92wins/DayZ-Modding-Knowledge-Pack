"""Geometry cleanup that runs inside Blender, before the engine sees the mesh.

Imports ``bpy``/``bmesh`` lazily. It welds by a distance relative to the
bounding-box diagonal, removes loose and degenerate geometry, fills small
holes, and optionally voxel-remeshes when the result is still not a single
manifold piece.
"""

import os


def _bmesh():
    import bmesh

    return bmesh


def _stats(obj):
    from .. import metrics

    topo = metrics.topo_stats(obj)
    return {
        "tris": int(topo["tris"]),
        "nonmanifold_edges": int(topo["nonmanifold_edges"]),
        "components": int(topo["components"]),
    }


def _weld(bm, distance):
    import bmesh

    if distance <= 0:
        return 0
    before = len(bm.verts)
    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=distance)
    return before - len(bm.verts)


def _delete_loose_and_degenerate(bm, area_epsilon):
    import bmesh

    removed_verts = 0
    loose_verts = [vert for vert in bm.verts if not vert.link_faces]
    if loose_verts:
        removed_verts = len(loose_verts)
        bmesh.ops.delete(bm, geom=loose_verts, context="VERTS")
    loose_edges = [edge for edge in bm.edges if not edge.link_faces]
    if loose_edges:
        bmesh.ops.delete(bm, geom=loose_edges, context="EDGES")
    degenerate = [
        face for face in bm.faces if face.calc_area() <= area_epsilon
    ]
    if degenerate:
        bmesh.ops.delete(bm, geom=degenerate, context="FACES")
    return {
        "loose_verts": removed_verts,
        "loose_edges": len(loose_edges),
        "degenerate_faces": len(degenerate),
    }


def _count_boundary(bm):
    return sum(1 for edge in bm.edges if len(edge.link_faces) == 1)


def _holes(bm, max_sides):
    import bmesh

    before = _count_boundary(bm)
    if before == 0:
        return {"boundary_edges_before": 0, "faces_filled": 0,
                "boundary_edges_left": 0}
    filled = bmesh.ops.holes_fill(
        bm, edges=list(bm.edges), sides=int(max_sides)
    )
    faces = len(filled.get("faces", [])) if isinstance(filled, dict) else 0
    after = _count_boundary(bm)
    return {
        "boundary_edges_before": int(before),
        "faces_filled": int(faces),
        "boundary_edges_left": int(after),
    }


def _voxel_remesh(obj, voxel_size):
    import bpy

    if bpy.context.mode != "OBJECT":
        bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    obj.data.remesh_voxel_size = float(voxel_size)
    obj.data.remesh_voxel_adaptivity = 0.0
    bpy.ops.object.voxel_remesh()


def prepare(obj, diagonal, solid="auto", holes_max_sides=200):
    """Clean ``obj`` in place and return the ``prep`` record for result.json.

    ``solid`` is ``"auto"`` (voxel only when still non-manifold or split),
    ``"off"`` (never) or ``"force"`` (always).
    """

    bmesh = _bmesh()
    diagonal = float(diagonal)
    tolerance = diagonal * 1e-5
    area_epsilon = tolerance * tolerance
    before = _stats(obj)

    bm = bmesh.new()
    bm.from_mesh(obj.data)
    welded = _weld(bm, tolerance)
    removed = _delete_loose_and_degenerate(bm, area_epsilon)
    holes = _holes(bm, holes_max_sides)
    bm.to_mesh(obj.data)
    bm.free()
    obj.data.update()

    middle = _stats(obj)
    apply_solid = solid == "force" or (
        solid == "auto"
        and (middle["nonmanifold_edges"] > 0 or middle["components"] > 1)
    )
    solid_record = {"requested": str(solid), "applied": False}
    if apply_solid:
        _voxel_remesh(obj, diagonal / 256.0)
        solid_record.update({"applied": True, "voxel_size": diagonal / 256.0})

    after = _stats(obj)
    return {
        "diagonal": round(diagonal, 6),
        "tolerance": tolerance,
        "weld": {"removed_verts": int(welded)},
        "removed": removed,
        "holes": holes,
        "solid": solid_record,
        "before": before,
        "after": after,
    }


def export_obj(obj, path):
    """Export only ``obj``'s geometry to ``path`` for the engine."""

    import bpy

    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    bpy.ops.object.select_all(action="DESELECT")
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj
    options = {
        "filepath": path,
        "export_selected_objects": True,
        "export_materials": False,
        "export_uv": False,
        "export_normals": False,
        "export_triangulated_mesh": False,
    }
    try:
        bpy.ops.wm.obj_export(**options)
    except TypeError:
        options.pop("export_triangulated_mesh", None)
        bpy.ops.wm.obj_export(**options)
    return path
