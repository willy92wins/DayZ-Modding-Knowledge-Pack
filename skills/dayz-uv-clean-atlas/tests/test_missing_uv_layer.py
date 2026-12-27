"""Actual Blender missing active UV layer should fail without editing the mesh."""
import random
import sys
import tempfile
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'scripts'))
_import_state = random.getstate()
try:
    from uv_metrics import _uv_tris, count_uv_islands, draw_layout, mc_overlap, stretch_stats
finally:
    random.setstate(_import_state)


def test_missing_layer():
    mesh = bpy.data.meshes.new('decorative_missing_uv_fixture')
    obj = None
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        obj = bpy.data.objects.new('decorative_missing_uv_fixture', mesh)
        bpy.context.collection.objects.link(obj)
        bpy.context.view_layer.objects.active = obj
        obj.select_set(True)
        before_faces = tuple(tuple(p.vertices) for p in mesh.polygons)
        before_coords = tuple(tuple(v.co) for v in mesh.vertices)
        assert not mesh.uv_layers
        with tempfile.TemporaryDirectory() as td:
            preview = Path(td)/'preview.png'
            for run in (lambda:count_uv_islands(obj), lambda:_uv_tris(obj),
                        lambda:mc_overlap(obj), lambda:stretch_stats(obj),
                        lambda:draw_layout(obj, str(preview), size=16)):
                before_rng = random.getstate()
                try:
                    run()
                except ValueError as exc:
                    assert 'UV' in str(exc), str(exc)
                else:
                    raise AssertionError('missing UV must not report a metric')
                assert obj.mode == 'OBJECT'
                assert not mesh.uv_layers and not preview.exists()
                assert tuple(tuple(p.vertices) for p in mesh.polygons) == before_faces
                assert tuple(tuple(v.co) for v in mesh.vertices) == before_coords
                assert random.getstate() == before_rng
    finally:
        if obj is not None:
            if obj.mode != 'OBJECT':
                bpy.ops.object.mode_set(mode='OBJECT')
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == '__main__':
    test_missing_layer()
    print('PASS: five missing-UV operations reject before metric/image; mode and mesh unchanged')
