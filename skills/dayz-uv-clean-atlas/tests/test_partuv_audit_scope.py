"""Run in a disposable Blender process: actual OBJ imports, mocked scoring/packing."""
import os
import runpy
import sys
import tempfile
from pathlib import Path
from types import SimpleNamespace
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)

SCRIPT = Path(__file__).resolve().parents[1] / 'scripts' / 'audit_partuv.py'
ONE = '''o Tile_A
v 0 0 0
v 1 0 0
v 1 1 0
v 0 1 0
vt 0.1 0.1
vt 0.4 0.1
vt 0.4 0.4
vt 0.1 0.4
f 1/1 2/2 3/3
f 1/1 3/3 4/4
'''
TWO = ONE + '''o Tile_B
v 2 0 0
v 3 0 0
v 2 1 0
vt 0.6 0.1
vt 0.9 0.1
vt 0.6 0.4
f 5/5 6/6 7/7
'''
WIRE = '''o Wire
v 0 0 0
v 1 0 0
l 1 2
'''


def run(text, expected_error, output_path="absolute"):
    with tempfile.TemporaryDirectory() as td:
        d = Path(td)
        source = d / 'tile.obj'
        source.write_text(text, encoding='utf-8')
        output = d / 'reports'
        blend = d / ('nested/result.blend' if output_path == 'nested' else 'result.blend')
        blend_arg = str(blend) if output_path == 'absolute' else str(blend.relative_to(d))
        saved_cwd = Path.cwd()
        events = []
        saved_argv = sys.argv[:]
        saved_path = sys.path[:]
        modules = {name: sys.modules.get(name) for name in ('uv_metrics', 'uv_shelf_pack')}
        def score(ob, outdir, tag):
            assert len(ob.data.polygons) == 2
            assert outdir == str(output)
            events.append(tag)
        def pack(me):
            assert len(me.polygons) == 2
            events.append('pack')
            return (1, 1, 0, 0)
        try:
            os.chdir(d)
            sys.modules['uv_metrics'] = SimpleNamespace(score_and_render=score)
            sys.modules['uv_shelf_pack'] = SimpleNamespace(shelf_pack=pack)
            sys.argv = ['blender', '--', str(source), str(output), 'test', blend_arg]
            try:
                runpy.run_path(str(SCRIPT), run_name='__main__')
            except RuntimeError as exc:
                assert expected_error and expected_error in str(exc), str(exc)
                assert not events and not output.exists() and not blend.exists()
                return
            assert expected_error is None
            assert events == ['test_raw', 'pack', 'test_shelf']
            assert blend.is_file()
        finally:
            os.chdir(saved_cwd)
            sys.argv = saved_argv
            sys.path[:] = saved_path
            for name, old in modules.items():
                if old is None:
                    sys.modules.pop(name, None)
                else:
                    sys.modules[name] = old


def test_audit_scope():
    for output_path in ("absolute", "bare", "nested"):
        run(ONE, None, output_path)
    run(TWO, 'found 2 mesh object(s)')
    run(WIRE, 'has 0 polygons')
    run('# empty OBJ\n', 'found 0 mesh object(s)')


if __name__ == '__main__':
    test_audit_scope()
    print('PASS: single mesh absolute/bare/nested blend save; invalid scopes fail before outputs')
