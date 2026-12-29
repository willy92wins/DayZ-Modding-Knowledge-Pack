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

_memory_assertion_ran = False


def check(size, pattern="square", *, bound_memory=False):
    global _memory_assertion_ran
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
                from array import array
                if (struct.calcsize("P") == 8 and array('f').itemsize == 4
                        and not tracemalloc.is_tracing()):
                    tracemalloc.start()
                    try:
                        draw_layout(obj, str(path), size=size)
                        peak = tracemalloc.get_traced_memory()[1]
                    finally:
                        tracemalloc.stop()
                    # At 512² the old list transfer exceeds 50 Python bytes per
                    # pixel; the packed float buffer keeps the full helper below 44.
                    assert peak < 44 * size * size, peak
                    _memory_assertion_ran = True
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
    global _memory_assertion_ran
    _memory_assertion_ran = False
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


def test_unsupported_native_float_width_uses_original_setter():
    import types
    import uv_metrics
    mesh = bpy.data.meshes.new("decorative_preview_width_fixture")
    obj = None
    calls = []
    class FakeImage:
        @property
        def pixels(self):
            return self
        @pixels.setter
        def pixels(self, values):
            calls.append("setter")
            assert type(values) is list and len(values) == 16 * 16 * 4
            assert all(value == 1.0 for value in values[3::4])
        def foreach_set(self, values):
            raise AssertionError("unexpected packed path")
        def save(self):
            calls.append("save")
    def fake_array(*args):
        assert args == ('f',), args
        calls.append("width")
        return types.SimpleNamespace(itemsize=8)
    def new(*args, **kwargs):
        calls.append("new")
        return FakeImage()
    def remove(image):
        assert type(image) is FakeImage
        calls.append("remove")
    proxy = types.SimpleNamespace(context=bpy.context, ops=bpy.ops,
                                  types=types.SimpleNamespace(Image=FakeImage),
                                  data=types.SimpleNamespace(images=types.SimpleNamespace(new=new, remove=remove)))
    saved_bpy = uv_metrics.bpy
    missing = object()
    saved_array = sys.modules.get("array", missing)
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        for i, p in enumerate([(0.25,0.25),(0.75,0.25),(0.75,0.75),(0.25,0.75)]):
            layer.data[i].uv = p
        obj = bpy.data.objects.new("decorative_preview_width_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        uv_metrics.bpy = proxy
        sys.modules["array"] = types.SimpleNamespace(array=fake_array)
        draw_layout(obj, "not-written.png", size=16)
        assert calls == ["new", "width", "setter", "save", "remove"]
    finally:
        uv_metrics.bpy = saved_bpy
        if saved_array is missing:
            sys.modules.pop("array", None)
        else:
            sys.modules["array"] = saved_array
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def test_failed_preview_save_releases_only_created_image():
    mesh = bpy.data.meshes.new("decorative_cleanup_fixture")
    obj = None
    retained = bpy.data.images.new("Lay", 8, 8, alpha=True)
    name = retained.name
    original_pixels = tuple(retained.pixels[:])
    before = tuple(sorted(i.name for i in bpy.data.images))
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        pts = [(0.25,0.25),(0.75,0.25),(0.75,0.75),(0.25,0.75)]
        for i, uv in enumerate(pts):
            layer.data[i].uv = uv
        obj = bpy.data.objects.new("decorative_cleanup_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        with tempfile.TemporaryDirectory() as d:
            target = Path(d) / "directory.png"
            target.mkdir()
            try:
                draw_layout(obj, str(target), size=16)
            except RuntimeError as err:
                assert "could not" in str(err).lower() or "error" in str(err).lower()
            else:
                raise AssertionError("expected a save exception")
            assert tuple(target.iterdir()) == ()
        assert bpy.data.images.get(name) == retained
        assert tuple(retained.pixels[:]) == original_pixels
        assert tuple(sorted(i.name for i in bpy.data.images)) == before
        assert obj.mode == "OBJECT"
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) == tuple(pts)
    finally:
        # Clean the isolated test's newly created image if the baseline leaks.
        for im in list(bpy.data.images):
            if im.name not in before:
                bpy.data.images.remove(im)
        bpy.data.images.remove(retained)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


def test_preview_cleanup_preserves_original_failure_and_removes_once():
    import types
    import uv_metrics
    class Abort(BaseException):
        pass
    mesh = bpy.data.meshes.new("decorative_failure_fixture")
    obj = None
    saved_bpy = uv_metrics.bpy
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        layer = mesh.uv_layers.new(name="UVMap")
        for i, uv in enumerate([(0.25,0.25),(0.75,0.25),(0.75,0.75),(0.25,0.75)]):
            layer.data[i].uv = uv
        obj = bpy.data.objects.new("decorative_failure_fixture", mesh)
        bpy.context.collection.objects.link(obj)
        for packed, original, secondary, fail_at in [
            (True, RuntimeError("upload"), None, "upload"),
            (False, Abort("upload abort"), None, "upload"),
            (True, RuntimeError("upload"), RuntimeError("remove"), "upload"),
            (False, RuntimeError("save"), Abort("remove abort"), "save"),
            (True, None, RuntimeError("remove"), "remove"),
            (False, None, None, "none"),
        ]:
            calls = []
            old = object()
            membership = [old]
            class FakeImage:
                @property
                def pixels(self):
                    return self
                @pixels.setter
                def pixels(self, values):
                    calls.append("setter")
                    if fail_at == "upload":
                        raise original
                def foreach_set(self, values):
                    calls.append("packed")
                    if fail_at == "upload":
                        raise original
                def save(self):
                    calls.append("save")
                    if fail_at == "save":
                        raise original
            new = FakeImage()
            def create(*args, **kwargs):
                calls.append("new")
                membership.append(new)
                return new
            def remove(img):
                assert img is new
                calls.append("remove")
                if secondary is not None:
                    raise secondary
                membership.remove(img)
            proxy = types.SimpleNamespace(context=bpy.context, ops=bpy.ops,
                                          types=types.SimpleNamespace(Image=FakeImage if packed else object),
                                          data=types.SimpleNamespace(images=types.SimpleNamespace(new=create, remove=remove)))
            uv_metrics.bpy = proxy
            expected = original if original is not None else secondary
            try:
                draw_layout(obj, "not-written.png", size=16)
            except BaseException as err:
                assert err is expected
            else:
                assert expected is None
            assert calls == (["new", "packed" if packed else "setter"] +
                             ([] if fail_at == "upload" else ["save"]) + ["remove"]), calls
            assert membership == ([old, new] if secondary is not None else [old])
    finally:
        uv_metrics.bpy = saved_bpy
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == "__main__":
    test_exact_layout_pixels()
    test_large_preview_preserves_pixels_and_bounds_python_memory()
    test_unsupported_native_float_width_uses_original_setter()
    test_failed_preview_save_releases_only_created_image()
    test_preview_cleanup_preserves_original_failure_and_removes_once()
    if _memory_assertion_ran:
        memory_note = "512-pixel Python allocation assertion ran"
    else:
        memory_note = "512-pixel Python allocation assertion SKIPPED (requires 64-bit Python, four-byte native float and no active tracemalloc)"
    print("PASS: seven exact UV preview pixel fixtures, image retention and unsupported native float width fallback, failure cleanup; " + memory_note)
