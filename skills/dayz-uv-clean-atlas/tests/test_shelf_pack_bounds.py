"""Run with Blender --background --factory-startup --python-exit-code 1 --python this_file."""
from pathlib import Path
import sys
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from uv_shelf_pack import shelf_pack

# Golden coordinates from the unmodified packer, with a tolerance for float32 UVs.
GOLDEN = {
    False: ((2, 1, 1, 0), ((.008,.008),(.466505,.008),(.466505,.466505),(.008,.466505),(.466505,.008),(.925011,.008),(.925011,.466505),(.466505,.466505),(.992,.008),(.992,.457335),(.963916,.457335),(.963916,.008))),
    True: ((3, 2, 1, 0), ((.008,.008),(.493139,.008),(.493139,.493139),(.008,.493139),(.008,.506861),(.493139,.506861),(.493139,.992),(.008,.992),(.898439,.008),(.898439,.97232),(.838169,.97232),(.838169,.008))),
}

def check(seam):
    verts = [(0,0,0),(1,0,0),(2,0,0),(0,1,0),(1,1,0),(2,1,0),(3,0,0),(4,0,0),(4,1,0),(3,1,0)]
    faces = [(0,1,4,3),(1,2,5,4),(6,7,8,9)]
    mesh = bpy.data.meshes.new("decorative_tile_fixture")
    try:
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        dx = .25 if seam else 0
        pts = [(0,0),(1,0),(1,1),(0,1),(1+dx,0),(2+dx,0),(2+dx,1),(1+dx,1),(0,0),(2,0),(2,.125),(0,.125)]
        for i, p in enumerate(pts):
            layer.data[i].uv = p
        counts, expected = GOLDEN[seam]
        assert shelf_pack(mesh) == counts
        assert [tuple(v.co) for v in mesh.vertices] == verts
        assert [tuple(p.vertices) for p in mesh.polygons] == faces
        actual = [tuple(u.uv) for u in mesh.uv_layers.active.data]
        assert len(actual) == len(expected)
        for point, target in zip(actual, expected):
            assert all(abs(a-b) <= 2e-6 for a,b in zip(point,target)), (point,target)
    finally:
        bpy.data.meshes.remove(mesh)

def test_connected_tiles_and_rotated_strip():
    check(False)

def test_seamed_tiles_and_rotated_strip():
    check(True)

if __name__ == "__main__":
    test_connected_tiles_and_rotated_strip()
    test_seamed_tiles_and_rotated_strip()
    print("PASS: two UV shelf bounds regression fixtures")
