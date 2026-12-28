"""Run with Blender --background --factory-startup --python-exit-code 1 --python this_file."""
import random
import sys
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
# Preserve the runner RNG when the legacy module seeds on first import.
_import_state = random.getstate()
try:
    from uv_metrics import _uv_tris, mc_overlap, stretch_stats
finally:
    random.setstate(_import_state)

# Golden scores from the original function at seed 123, spf 17.
CASES = ((0, False, 100.0), (.6, False, 0.0), (.2, False, 100.0*36/68),
         (-.2, False, 100.0*32/68), (0, True, 0.0))

def check(delta, degenerate, expected):
    mesh = bpy.data.meshes.new("decorative_overlap_fixture")
    obj = None
    state = random.getstate()
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0),(2,0,0),(3,0,0),(3,1,0),(2,1,0)], [], [(0,1,2,3),(4,5,6,7)])
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        pts = [(.1,.1),(.5,.1),(.5,.5),(.1,.5),(.1+delta,.1),(.5+delta,.1),(.5+delta,.5),(.1+delta,.5)]
        if degenerate:
            pts[4:] = [(.2,.2)]*4
        for i, p in enumerate(pts):
            layer.data[i].uv = p
        unchanged = tuple(tuple(d.uv) for d in layer.data)
        obj = bpy.data.objects.new("decorative_overlap_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        before_faces = tuple(tuple(p.vertices) for p in mesh.polygons)
        default_xyz, default_uv = _uv_tris(obj)
        explicit_xyz, explicit_uv = _uv_tris(obj, need_3d=True)
        unused_xyz, uv_only = _uv_tris(obj, need_3d=False)
        assert len(default_xyz) == len(default_uv) == 4
        assert (default_xyz, default_uv) == (explicit_xyz, explicit_uv)
        assert unused_xyz == [] and uv_only == default_uv
        assert obj.mode == 'OBJECT'
        assert tuple(tuple(p.vertices) for p in mesh.polygons) == before_faces
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) == unchanged
        # All triangles have positive 3D area, even when some UVs collapse.
        density = stretch_stats(obj)
        assert density[1] == 1.0
        reference_rng = random.Random(123)
        for _ in range((2 if degenerate else 4) * 17 * 2):
            reference_rng.random()
        random.seed(123)
        assert mc_overlap(obj, spf=17) == expected
        assert random.getstate() == reference_rng.getstate()
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) == unchanged
        random.seed(123)
        initial = random.getstate()
        assert mc_overlap(obj, spf=0) == 0.0
        assert random.getstate() == initial
    finally:
        random.setstate(state)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)

def test_exact_overlap_scores_and_rng():
    for case in CASES:
        check(*case)

if __name__ == "__main__":
    test_exact_overlap_scores_and_rng()
    print("PASS: five UV overlap fixtures, exact score/RNG and optional coordinate extraction")
