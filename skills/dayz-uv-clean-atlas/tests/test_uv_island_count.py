"""Actual Blender fixtures for UV island counts on ordinary decorative tiles."""
import random
import sys
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
_import_state = random.getstate()
try:
    from uv_metrics import count_uv_islands
finally:
    random.setstate(_import_state)


def check(vertices, faces, face_offsets, expected):
    mesh = bpy.data.meshes.new("decorative_island_fixture")
    obj = None
    try:
        mesh.from_pydata(vertices, [], faces)
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        for poly, offset in zip(mesh.polygons, face_offsets):
            for i in poly.loop_indices:
                x, y, _ = mesh.vertices[mesh.loops[i].vertex_index].co
                layer.data[i].uv = (x * .1 + offset, y * .1)
        before_uv = tuple(tuple(d.uv) for d in layer.data)
        before_faces = tuple(tuple(p.vertices) for p in mesh.polygons)
        obj = bpy.data.objects.new("decorative_island_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        assert count_uv_islands(obj) == expected
        assert obj.mode == 'OBJECT'
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) == before_uv
        assert tuple(tuple(p.vertices) for p in mesh.polygons) == before_faces
    finally:
        if obj is not None:
            if obj.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def test_island_counts():
    v = [(0,0,0), (1,0,0), (2,0,0), (0,1,0), (1,1,0), (2,1,0)]
    f = [(0,1,4,3), (1,2,5,4)]
    for offset, expected in ((0,1), (1e-6,1), (2e-5,2), (.4,2)):
        check(v, f, (0,offset), expected)
    check(v + [(3,0,0),(3,1,0),(4,1,0),(4,0,0)],
          [f[0], (6,7,8,9)], (0,0), 2)
    # Three faces sharing one edge: the non-manifold edge joins none.
    check([(0,0,0),(1,0,0),(0,1,0),(0,-1,0),(0,0,1)],
          [(0,1,2),(1,0,3),(0,1,4)], (0,0,0), 3)


if __name__ == '__main__':
    test_island_counts()
    print('PASS: six UV island count fixtures, unchanged UVs and polygons')
