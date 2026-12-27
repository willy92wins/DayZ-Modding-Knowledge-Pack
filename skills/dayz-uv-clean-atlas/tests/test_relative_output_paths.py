"""Ordinary decorative mesh exporter and isolated atlas directory-path regression."""
import ast
import os
import runpy
import sys
import tempfile
from pathlib import Path
try:
    import bpy
except ImportError:
    bpy = None

SCRIPTS = Path(__file__).resolve().parents[1] / 'scripts'


def test_export_paths():
    if bpy is None:
        import pytest
        pytest.skip("requires Blender's bpy")
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        old_cwd = Path.cwd()
        old_argv = sys.argv[:]
        mesh = bpy.data.meshes.new('decorative_output_fixture')
        obj = None
        try:
            os.chdir(folder)
            mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
            mesh.update()
            obj = bpy.data.objects.new('decorative_output_fixture', mesh)
            bpy.context.collection.objects.link(obj)
            before = tuple(tuple(p.vertices) for p in mesh.polygons)
            for path in ('tile.obj', 'nested/tile.obj', str(folder/'absolute'/'tile.obj')):
                prior = set(bpy.data.objects)
                prior_meshes = set(bpy.data.meshes)
                try:
                    sys.argv = ['blender', '--', obj.name, path]
                    runpy.run_path(str(SCRIPTS/'export_objs_tri.py'), run_name='__main__')
                    output = folder / path
                    assert output.is_file(), path
                    lines = output.read_text(encoding='utf-8').splitlines()
                    assert sum(line.startswith('v ') for line in lines) == 4
                    faces = [line for line in lines if line.startswith('f ')]
                    assert len(faces) == 2 and all(len(line.split()) == 4 for line in faces)
                    assert tuple(tuple(p.vertices) for p in mesh.polygons) == before
                finally:
                    for created in set(bpy.data.objects) - prior:
                        bpy.data.objects.remove(created, do_unlink=True)
                    for created in set(bpy.data.meshes) - prior_meshes:
                        bpy.data.meshes.remove(created)
        finally:
            sys.argv = old_argv
            os.chdir(old_cwd)
            if obj is not None:
                bpy.data.objects.remove(obj, do_unlink=True)
            bpy.data.meshes.remove(mesh)


def test_atlas_directory_statement():
    path = SCRIPTS/'uv_clean_atlas.py'
    tree = ast.parse(path.read_text(encoding='utf-8'))
    nodes = [n for n in tree.body if isinstance(n, ast.Expr) and isinstance(n.value, ast.Call)
             and isinstance(n.value.func, ast.Attribute) and n.value.func.attr == 'makedirs'
             and any(isinstance(c, ast.Name) and c.id == 'BLEND_OUT' for c in ast.walk(n))]
    assert len(nodes) == 1
    code = compile(ast.Module(body=nodes, type_ignores=[]), str(path), 'exec')
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        old_cwd = Path.cwd()
        try:
            os.chdir(folder)
            for output in ('atlas.blend', 'nested/atlas.blend', str(folder/'absolute'/'atlas.blend')):
                exec(code, {'os': os, 'BLEND_OUT': output})
                assert (folder / output).parent.is_dir()
                assert not (folder / output).exists()
        finally:
            os.chdir(old_cwd)


if __name__ == '__main__':
    test_export_paths()
    test_atlas_directory_statement()
    print('PASS: three actual OBJ exports and three isolated atlas directory cases')
