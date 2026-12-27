"""Mesh measurements taken inside Blender.

The geometry helpers are adapted from this project's own bench script
(``_ref/sr_bench.py``); they are original code and are not copied from the
GPL add-on. ``bpy``/``bmesh``/``numpy`` are imported lazily so that importing
this module from a normal Python process (for example pytest) never requires
Blender.
"""

import math


def world_np(obj):
    import numpy as np

    mesh = obj.data
    count = len(mesh.vertices)
    coords = np.empty(count * 3)
    mesh.vertices.foreach_get("co", coords)
    coords = coords.reshape(count, 3)
    matrix = np.array(obj.matrix_world)
    return coords @ matrix[:3, :3].T + matrix[:3, 3]


def tri_arrays(obj):
    import numpy as np

    mesh = obj.data
    mesh.calc_loop_triangles()
    count = len(mesh.loop_triangles)
    triangles = np.empty(count * 3, dtype=np.int64)
    mesh.loop_triangles.foreach_get("vertices", triangles)
    return triangles.reshape(count, 3)


def sample_surface(vertices, triangles, count, rng):
    import numpy as np

    a = vertices[triangles[:, 0]]
    b = vertices[triangles[:, 1]]
    c = vertices[triangles[:, 2]]
    area = np.linalg.norm(np.cross(b - a, c - a), axis=1) * 0.5
    total = area.sum()
    if total <= 0:
        raise ValueError("surface has zero area")
    probability = area / total
    index = rng.choice(len(triangles), size=count, p=probability)
    r1 = np.sqrt(rng.random(count))
    r2 = rng.random(count)
    return (
        (1 - r1)[:, None] * a[index]
        + (r1 * (1 - r2))[:, None] * b[index]
        + (r1 * r2)[:, None] * c[index]
    )


def bvh_of(vertices, triangles):
    from mathutils.bvhtree import BVHTree

    return BVHTree.FromPolygons(
        [tuple(v) for v in vertices], [tuple(t) for t in triangles]
    )


def dists(points, bvh):
    import numpy as np
    from mathutils import Vector

    distances = np.empty(len(points))
    for index, point in enumerate(points):
        nearest = bvh.find_nearest(Vector(point))
        distances[index] = nearest[3] if nearest[0] is not None else np.inf
    return distances


def topo_stats(obj):
    import bmesh
    import numpy as np

    mesh = obj.data
    sizes = np.empty(len(mesh.polygons), dtype=np.int64)
    mesh.polygons.foreach_get("loop_total", sizes)
    quads = int((sizes == 4).sum())
    tri_faces = int((sizes == 3).sum())
    ngons = int((sizes > 4).sum())
    tris = int(np.maximum(sizes - 2, 0).sum())

    bm = bmesh.new()
    bm.from_mesh(mesh)
    nonmanifold_edges = 0
    boundary = 0
    multi = 0
    loose = 0
    for edge in bm.edges:
        if not edge.is_manifold:
            nonmanifold_edges += 1
        linked = len(edge.link_faces)
        if linked == 1:
            boundary += 1
        elif linked > 2:
            multi += 1
        elif linked == 0:
            loose += 1
    nonmanifold_verts = sum(1 for vert in bm.verts if not vert.is_manifold)

    seen = set()
    components = 0
    for vert in bm.verts:
        if vert.index in seen:
            continue
        components += 1
        stack = [vert]
        seen.add(vert.index)
        while stack:
            current = stack.pop()
            for edge in current.link_edges:
                other = edge.other_vert(current)
                if other.index not in seen:
                    seen.add(other.index)
                    stack.append(other)
    bm.free()

    faces = len(mesh.polygons)
    return {
        "verts": len(mesh.vertices),
        "faces": faces,
        "tris": tris,
        "quads": quads,
        "tri_faces": tri_faces,
        "ngons": ngons,
        "quad_pct": round(100.0 * quads / max(1, faces), 1),
        "nonmanifold_edges": nonmanifold_edges,
        "boundary_edges": boundary,
        "multi_edges": multi,
        "loose_edges": loose,
        "nonmanifold_verts": nonmanifold_verts,
        "components": components,
    }


def uv_stats(obj, res=1024):
    """UV islands, rasterised overlap and 0-1 bounds.

    Returns ``{"has_uv": false}`` when the mesh has no UV layer, which matches
    the organic remesh path before a bake.
    """

    import bmesh
    import numpy as np

    mesh = obj.data
    if not mesh.uv_layers:
        return {"has_uv": False}

    layer = mesh.uv_layers.active
    bm = bmesh.new()
    bm.from_mesh(mesh)
    uv_layer = bm.loops.layers.uv.active
    bm.faces.ensure_lookup_table()
    count = len(bm.faces)
    parent = list(range(count))

    def find(index):
        while parent[index] != index:
            parent[index] = parent[parent[index]]
            index = parent[index]
        return index

    for face in bm.faces:
        for loop in face.loops:
            edge = loop.edge
            if len(edge.link_faces) != 2:
                continue
            other_face = (
                edge.link_faces[0]
                if edge.link_faces[1] is face
                else edge.link_faces[1]
            )
            other_loop = next(
                item for item in other_face.loops if item.edge is edge
            )
            a1, b1 = loop[uv_layer].uv, loop.link_loop_next[uv_layer].uv
            if other_loop.vert is loop.vert:
                a2, b2 = (
                    other_loop[uv_layer].uv,
                    other_loop.link_loop_next[uv_layer].uv,
                )
            else:
                a2, b2 = (
                    other_loop.link_loop_next[uv_layer].uv,
                    other_loop[uv_layer].uv,
                )
            if (a1 - a2).length < 1e-5 and (b1 - b2).length < 1e-5:
                parent[find(face.index)] = find(other_face.index)

    islands = len({find(index) for index in range(count)})

    coverage = np.zeros((res, res), dtype=np.uint16)
    umin = np.array([1e9, 1e9])
    umax = -umin
    flipped = 0
    for face in bm.faces:
        uvs = [np.array(loop[uv_layer].uv) for loop in face.loops]
        for k in range(1, len(uvs) - 1):
            a, b, c = uvs[0], uvs[k], uvs[k + 1]
            area = 0.5 * (
                (b[0] - a[0]) * (c[1] - a[1])
                - (c[0] - a[0]) * (b[1] - a[1])
            )
            if area < 0:
                flipped += 1
            triangle = np.array([a, b, c])
            lo = triangle.min(0)
            hi = triangle.max(0)
            umin = np.minimum(umin, lo)
            umax = np.maximum(umax, hi)
            x0 = max(0, int(math.floor(lo[0] * res)))
            x1 = min(res - 1, int(math.ceil(hi[0] * res)))
            y0 = max(0, int(math.floor(lo[1] * res)))
            y1 = min(res - 1, int(math.ceil(hi[1] * res)))
            if x1 < x0 or y1 < y0:
                continue
            xs, ys = np.meshgrid(
                (np.arange(x0, x1 + 1) + 0.5) / res,
                (np.arange(y0, y1 + 1) + 0.5) / res,
                sparse=True,
            )
            determinant = (
                (b[1] - c[1]) * (a[0] - c[0])
                + (c[0] - b[0]) * (a[1] - c[1])
            )
            if abs(determinant) < 1e-14:
                continue
            w1 = (
                (b[1] - c[1]) * (xs - c[0])
                + (c[0] - b[0]) * (ys - c[1])
            ) / determinant
            w2 = (
                (c[1] - a[1]) * (xs - c[0])
                + (a[0] - c[0]) * (ys - c[1])
            ) / determinant
            w3 = 1 - w1 - w2
            inside = (w1 >= 0) & (w2 >= 0) & (w3 >= 0)
            coverage[y0:y1 + 1, x0:x1 + 1] += inside.astype(np.uint16)
    bm.free()

    covered = int((coverage >= 1).sum())
    over = int((coverage >= 2).sum())
    return {
        "has_uv": True,
        "uv_layers": len(mesh.uv_layers),
        "islands": islands,
        "overlap_pct_of_covered": round(100.0 * over / max(1, covered), 2),
        "uv_coverage_pct": round(100.0 * covered / (res * res), 1),
        "uv_bounds": [round(float(x), 3) for x in list(umin) + list(umax)],
        "uv_in_0_1": bool(umin.min() >= -1e-4 and umax.max() <= 1 + 1e-4),
        "flipped_uv_tris": flipped,
    }


def geo_error(obj, hp_vertices, hp_triangles, hp_bvh, samples=30000, seed=7):
    """Symmetric distances from result to original, as % of its bbox diagonal."""

    import numpy as np

    rng = np.random.default_rng(seed)
    vertices = world_np(obj)
    triangles = tri_arrays(obj)
    diagonal = float(
        np.linalg.norm(hp_vertices.max(0) - hp_vertices.min(0))
    )
    points = sample_surface(vertices, triangles, samples, rng)
    forward = dists(points, hp_bvh)
    result_bvh = bvh_of(vertices, triangles)
    reverse_points = sample_surface(
        hp_vertices, hp_triangles, samples, rng
    )
    backward = dists(reverse_points, result_bvh)

    def summarise(values):
        return {
            "mean": float(values.mean()),
            "p95": float(np.percentile(values, 95)),
            "max": float(values.max()),
        }

    def as_percent(summary):
        return {
            "mean": round(100 * summary["mean"] / diagonal, 4),
            "p95": round(100 * summary["p95"] / diagonal, 3),
            "max": round(100 * summary["max"] / diagonal, 3),
        }

    a, b = summarise(forward), summarise(backward)
    return {
        "bbox_diag": diagonal,
        "res_to_hp": a,
        "hp_to_res": b,
        "res_to_hp_pct_diag": as_percent(a),
        "hp_to_res_pct_diag": as_percent(b),
        "hausdorff": max(a["max"], b["max"]),
        "hausdorff_pct_diag": round(
            100 * max(a["max"], b["max"]) / diagonal, 3
        ),
        "mean_sym": (a["mean"] + b["mean"]) / 2,
        "mean_sym_pct_diag": round(
            100 * (a["mean"] + b["mean"]) / 2 / diagonal, 4
        ),
        "p95_sym_pct_diag": round(
            100 * max(a["p95"], b["p95"]) / diagonal, 3
        ),
    }
