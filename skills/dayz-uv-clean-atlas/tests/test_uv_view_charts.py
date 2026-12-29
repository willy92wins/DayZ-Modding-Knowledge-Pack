"""Real Blender parity for decorative UV view normal clustering.

Run with Blender --background --factory-startup --python-exit-code 1 --python this_file.
"""
import math
import random
import sys
from pathlib import Path
try:
    from mathutils import Vector
except ImportError:
    import pytest
    pytest.skip("requires Blender mathutils", allow_module_level=True)

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from uv_view_charts import _kmeans_normals

def _reference(faces, normals, areas, k, iters=15):
    # seeds: farthest-point on normals
    seeds = [max(faces, key=lambda fi: areas[fi])]
    while len(seeds) < k:
        far = max(faces, key=lambda fi: min((normals[fi] - normals[s]).length for s in seeds))
        seeds.append(far)
    cents = [normals[s].copy() for s in seeds]
    assign = {}
    for _ in range(iters):
        changed = False
        for fi in faces:
            best = min(range(k), key=lambda c: (normals[fi] - cents[c]).length)
            if assign.get(fi) != best:
                assign[fi] = best
                changed = True
        for c in range(k):
            acc = Vector((0, 0, 0))
            tot = 0.0
            for fi in faces:
                if assign[fi] == c:
                    acc += normals[fi] * areas[fi]
                    tot += areas[fi]
            if tot > 0 and acc.length > 1e-12:
                cents[c] = acc.normalized()
        if not changed:
            break
    return assign

def outcome(fn, args):
    try:
        result = fn(*args)
        return ("return", [(type(k), k, type(v), v) for k, v in result.items()])
    except Exception as exc:
        return ("raise", type(exc), str(exc))


def compare(faces, normals, areas, k, iters):
    args = (faces, normals, areas, k, iters)
    assert outcome(_kmeans_normals, args) == outcome(_reference, args)


def test_stock_clusters():
    rng = random.Random(20261229)
    axes = [(1, 0, 0), (-1, 0, 0), (0, 1, 0),
            (0, -1, 0), (0, 0, 1), (0, 0, -1)]
    for kind in ("box", "planter", "lamp", "vase", "repeat", "nan"):
        for n in (1, 2, 12, 31):
            normals = []
            for i in range(n):
                theta = 2 * math.pi * i / n
                if kind == "box":
                    v = axes[i % 6]
                elif kind == "planter":
                    v = (math.cos(theta), math.sin(theta), 0.25)
                elif kind == "lamp":
                    v = (math.cos(theta), math.sin(theta), (-1) ** i * 0.5)
                elif kind == "vase":
                    v = tuple(rng.uniform(-1, 1) for _ in range(3))
                elif kind == "repeat":
                    v = (0, 0, 1)
                else:
                    v = (float("nan"), 0, 0) if i % 3 == 0 else axes[i % 6]
                normals.append(Vector(v))
            for mode in ("ties", "zero", "mixed", "tiny", "negative", "duplicate"):
                faces = list(range(n))
                areas = [1.0] * n
                if mode == "zero":
                    areas = [0.0] * n
                elif mode == "mixed":
                    areas = [float((i % 3) - 1) for i in faces]
                elif mode == "tiny":
                    areas = [1e-13 if i % 2 else 1e-12 for i in faces]
                elif mode == "negative":
                    faces = [-n, -1] + faces[::-1]
                elif mode == "duplicate":
                    faces = faces + faces[:2]
                for k in (2, 3):
                    for iters in (0, 1, 3, 15):
                        compare(faces, normals, areas, k, iters)


def test_fallback_and_errors():
    normals = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0))]
    areas = [1.0, 2.0, 3.0]
    faces = [0, 1, 2]
    class MyInt(int):
        pass
    class MyFloat(float):
        pass
    class LoggedList(list):
        def __init__(self, values):
            super().__init__(values)
            self.reads = []
        def __getitem__(self, index):
            self.reads.append(index)
            return super().__getitem__(index)
    for args in (
        (tuple(faces), normals, areas, 2, 3),
        (faces, tuple(normals), areas, 2, 3),
        (faces, normals, tuple(areas), 3, 3),
        (faces, normals, [1, 2, 3], 2, 3),
        (faces, normals, [1.0, MyFloat(2), 3.0], 2, 3),
        ([0, True, 2], normals, areas, 2, 3),
        ([MyInt(0), 1, 2], normals, areas, 2, 3),
        (faces, normals, areas, MyInt(2), 3),
        (faces, normals, areas, 2, MyInt(3)),
        (faces, normals + ["unused"], areas, 2, 3),
        (faces, normals, areas + [7], 2, 3),
        ([], [], [], 2, 3),
        ([0, 5], normals, areas, 2, 3),
        (faces, normals[:1], areas, 2, 3),
        (faces, normals, areas[:1], 2, 3),
        (faces, normals, areas, 0, 3),
        (faces, normals, areas, 1, 3),
        (faces, normals, areas, 4, 3),
        (faces, normals, areas, True, 3),
        (faces, normals, areas, 2.0, 3),
        (faces, normals, areas, 2, -1),
        (faces, normals, areas, 2, True),
        (faces, normals, areas, 2, 2.0),
        (faces, normals, areas, 2, None),
    ):
        compare(*args)
    for values, slot in ((normals, 1), (areas, 2)):
        def logged(fn):
            args = [faces, normals, areas, 3, 3]
            args[slot] = proxy = LoggedList(values)
            return outcome(fn, tuple(args)), proxy.reads
        assert logged(_reference) == logged(_kmeans_normals)


def test_sparse_face_subset_and_mutations():
    normals = [Vector((1, 0, 0)), Vector((-1, 0, 0)), Vector((0, 1, 0))]
    areas = [1.0, 2.0, 3.0]
    # The helper receives the entire mesh arrays for each shell. Unused
    # entries are irrelevant and the guard must not rely on a global cache.
    normals.extend([object()] * 1000)
    areas.extend([object()] * 1000)
    faces = [0, 1, 2, 1]
    compare(faces, normals, areas, 2, 3)
    normals[-1] = None
    areas[-1] = "unused"
    compare(faces, normals, areas, 3, 3)
    normals[1] = Vector((0, -1, 0))
    areas[1] = 4.0
    compare(faces, normals, areas, 2, 3)
    compare([0, 1], normals, areas[:2], 3, 3)
    compare([-len(normals), -len(normals) + 1], normals, areas, 2, 3)
    compare([0, 1], normals, areas, 2, 0)
    compare([-len(normals)-1], normals, areas, 2, 3)
    compare([0, 1, len(areas)], normals, areas, 3, 3)

    class IndexOnly:
        def __index__(self):
            return 1
    compare([IndexOnly(), 0, 2], normals, areas, 2, 3)


def test_fragmented_chart_outputs():
    import uv_view_charts as charts
    # Synthetic connected shells of decorative radial normals. Each helper
    # sees only one shell's indices but receives the global arrays.
    for count, size in ((1, 128), (10, 32), (25, 32), (100, 16), (100, 32)):
        n = count * size
        normals, areas, shell = [], [], []
        adj = [[] for _ in range(n)]
        edge = 0
        for i in range(n):
            angle = 2 * math.pi * (i % size) / size
            normals.append(Vector((math.cos(angle), math.sin(angle), 0.01)).normalized())
            areas.append(1.0 + (i % 5) * 0.02)
            shell.append(i // size)
            if i % size:
                adj[i].append((i - 1, edge))
                adj[i - 1].append((i, edge))
                edge += 1
        args = (n, normals, areas, adj, shell, count)
        actual = charts.view_charts(*args)
        saved = charts._kmeans_normals
        try:
            charts._kmeans_normals = _reference
            expected = charts.view_charts(*args)
        finally:
            charts._kmeans_normals = saved
        assert actual == expected


if __name__ == "__main__":
    test_stock_clusters()
    test_fallback_and_errors()
    test_sparse_face_subset_and_mutations()
    test_fragmented_chart_outputs()
    print("PASS: 1152 stock assignments, 23 fallback/error cases, two access-order checks, nine sparse cases and five fragmented chart cases")
