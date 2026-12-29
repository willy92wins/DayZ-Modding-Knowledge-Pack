"""Run with Blender --background --factory-startup --python-exit-code 1 --python this_file."""
import inspect
import struct
import sys
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from uv_straighten import straighten_boundaries


def _panel_data(active, small):
    verts, faces, uvs = [], [], []
    for i, size in enumerate([8] * active + [2] * small):
        off = len(verts)
        verts.extend((2 * i + x / size, y / size, 0)
                     for y in range(size + 1) for x in range(size + 1))
        for y in range(size):
            for x in range(size):
                a = off + y * (size + 1) + x
                f = (a, a + 1, a + size + 2, a + size + 1)
                faces.append(f)
                uvs.extend((verts[v][0], verts[v][1]) for v in f)
    return verts, faces, uvs


def _check(active, small):
    verts, faces, uvs = _panel_data(active, small)
    mesh = bpy.data.meshes.new("decorative_panel_diffusion")
    try:
        mesh.from_pydata(verts, [], faces)
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        for i, p in enumerate(uvs):
            layer.data[i].uv = p
        before = tuple(struct.pack("!ff", *p.uv) for p in layer.data)
        source, start = inspect.getsourcelines(straighten_boundaries)
        tail = start + next(i for i, s in enumerate(source) if "# Interior decay:" in s)
        end = start + next(i for i, s in enumerate(source) if "bm.to_mesh(me)" in s)
        code = straighten_boundaries.__code__
        scans = 0

        def trace(frame, event, arg):
            nonlocal scans
            if event == "call" and frame.f_code.co_name == "find":
                parent = frame.f_back
                while parent is not None and parent.f_code is not code:
                    parent = parent.f_back
                if parent is not None and tail <= parent.f_lineno < end:
                    scans += 1
            return None

        prior = sys.gettrace()
        try:
            sys.settrace(trace)
            result = straighten_boundaries(mesh)
        finally:
            sys.settrace(prior)
        assert result == (active, 32 * active), result
        # All chosen roots use one face traversal total; no roots means none.
        assert scans == (len(faces) if active else 0), (active, small, scans)
        assert tuple(tuple(v.co) for v in mesh.vertices) == tuple(verts)
        assert tuple(tuple(p.vertices) for p in mesh.polygons) == tuple(faces)
        after = tuple(struct.pack("!ff", *p.uv) for p in mesh.uv_layers.active.data)
        active_loops = active * 64 * 4
        if active:
            assert after[:active_loops] != before[:active_loops]
        assert after[active_loops:] == before[active_loops:]
    finally:
        bpy.data.meshes.remove(mesh)


def test_diffusion_scans_selected_roots_once():
    for active, small in ((0, 3), (1, 0), (4, 0), (4, 8)):
        _check(active, small)


if __name__ == "__main__":
    test_diffusion_scans_selected_roots_once()
    print("PASS: four UV diffusion fixtures, selected-root scan counts and unchanged background")
