"""Run with Blender --background --factory-startup --python-exit-code 1 --python this_file."""
import random
import sys
import tempfile
import tracemalloc
import struct
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
# uv_metrics has a legacy import-time seed. Do not disturb a shared test runner.
_import_state = random.getstate()
try:
    from uv_metrics import draw_layout
finally:
    random.setstate(_import_state)

def check(size, pattern="square", *, bound_memory=False):
    mesh = bpy.data.meshes.new("decorative_preview_fixture")
    obj = None
    image = None
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        pts = [(0.25,0.25),(0.75,0.25),(0.75,0.75),(0.25,0.75)]
        if pattern == "diamond":
            pts = [(0.5,0.25),(0.75,0.5),(0.5,0.75),(0.25,0.5)]
        elif pattern == "offtile":
            pts = [(-0.25,0.25),(0.5,0.25),(0.5,0.75),(-0.25,0.75)]
        for i, p in enumerate(pts):
            layer.data[i].uv = p
        obj = bpy.data.objects.new("decorative_preview_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "layout.png"
            if bound_memory:
                # Warm the Blender image path before tracing Python allocations.
                draw_layout(obj, str(path), size=size)
                if struct.calcsize("P") == 8 and not tracemalloc.is_tracing():
                    tracemalloc.start()
                    try:
                        draw_layout(obj, str(path), size=size)
                        peak = tracemalloc.get_traced_memory()[1]
                    finally:
                        tracemalloc.stop()
                    # At 512² the old list transfer exceeds 50 Python bytes per
                    # pixel; the packed float buffer keeps the full helper below 44.
                    assert peak < 44 * size * size, peak
            else:
                draw_layout(obj, str(path), size=size)
            assert path.is_file()
            image = bpy.data.images.load(str(path), check_existing=False)
            assert tuple(image.size) == (size,size)
            lo, hi = int(.25*(size-1)), int(.75*(size-1))
            pixels = tuple(image.pixels[:])
            assert len(pixels) == size*size*4
            for y in range(size):
                for x in range(size):
                    dark = ((x in (lo,hi) and lo<=y<=hi) or
                            (y in (lo,hi) and lo<=x<=hi))
                    if pattern == "diamond":
                        mid = (size-1)//2
                        dark = abs(x-mid) + abs(y-mid) == (size-1)//4
                    elif pattern == "offtile":
                        mid = (size-1)//2
                        dark = (y in (lo,hi) and 0<=x<=mid) or (x==mid and lo<=y<=hi)
                    rgb = 0.0 if dark else 1.0
                    i = (y*size+x)*4
                    assert pixels[i:i+4] == (rgb,rgb,rgb,1.0), (size,x,y,pixels[i:i+4])
            bpy.data.images.remove(image)
            image = None
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) == tuple(pts)
    finally:
        if image is not None:
            bpy.data.images.remove(image)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)

def test_exact_layout_pixels():
    for size in (16,32):
        check(size)
    for size in (17,33):
        for pattern in ("diamond", "offtile"):
            check(size, pattern)

def test_large_preview_preserves_pixels_and_bounds_python_memory():
    # The existing Lay image must survive alongside the private preview image.
    existing = bpy.data.images.new("Lay", 8, 8, alpha=True)
    existing_name = existing.name
    before = tuple(sorted(i.name for i in bpy.data.images))
    try:
        check(512, bound_memory=True)
        assert bpy.data.images.get(existing_name) == existing
        assert tuple(sorted(i.name for i in bpy.data.images)) == before
    finally:
        bpy.data.images.remove(existing)


if __name__ == "__main__":
    test_exact_layout_pixels()
    test_large_preview_preserves_pixels_and_bounds_python_memory()
    print("PASS: seven exact UV preview pixel fixtures, including 512-pixel allocation and image retention")
