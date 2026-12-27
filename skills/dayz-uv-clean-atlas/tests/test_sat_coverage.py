"""Run with Blender --background --factory-startup --python-exit-code 1 --python this_file."""
import contextlib
import io
import runpy
import sys
from pathlib import Path
try:
    import bpy
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "sat_gate.py"

def check(case, expected_coverage, expected_pair_count, status_text):
    mesh = bpy.data.meshes.new("decorative_sat_fixture")
    obj = None
    old_argv = sys.argv
    active = bpy.context.view_layer.objects.active
    try:
        verts=[]; faces=[]; points=[]
        n = {"empty":0,"valid":2,"partial":2,"all_collapsed":2,"overlap":2,"overlap_partial":3}[case]
        for i in range(n):
            x=i*2;k=len(verts)
            verts.extend([(x,0,0),(x+1,0,0),(x+1,1,0),(x,1,0)])
            faces.append((k,k+1,k+2,k+3))
            uv = [(.1,.1),(.4,.1),(.4,.4),(.1,.4)] if i==0 or case in ("overlap","overlap_partial") else [(.6,.6),(.9,.6),(.9,.9),(.6,.9)]
            if case=="all_collapsed" or (case in ("partial","overlap_partial") and i==n-1):
                uv=[(.6,.6)]*4
            points.extend(uv)
        mesh.from_pydata(verts,[],faces);mesh.update()
        layer=mesh.uv_layers.new(name="UVMap")
        for i,p in enumerate(points): layer.data[i].uv=p
        old_uv=tuple(tuple(d.uv) for d in layer.data)
        obj=bpy.data.objects.new("decorative_sat_fixture",mesh)
        bpy.context.collection.objects.link(obj)
        sys.argv=["blender","--",obj.name]
        out=io.StringIO();error=None
        try:
            with contextlib.redirect_stdout(out):
                result=runpy.run_path(str(SCRIPT))
        except ValueError as exc:
            error=exc
        report=out.getvalue();total,evaluated,excluded=expected_coverage
        assert f"COVERAGE: FAN_TRIANGLES total={total} evaluated={evaluated} excluded={excluded}" in report, report
        assert "pairs are between distinct faces only" in report
        assert status_text in report and "ZERO OVERLAP PROVEN" not in report, report
        if evaluated==0:
            assert error is not None and "overlap gate cannot run" in str(error)
            assert "SAT_PAIRS:" not in report
        else:
            assert error is None
            assert f"SAT_PAIRS: {expected_pair_count}  SAT_FACES: {2 if expected_pair_count else 0}" in report
            assert len(result["pairs"])==expected_pair_count
            assert len(result["faces"])==(2 if expected_pair_count else 0)
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data)==old_uv
    finally:
        sys.argv=old_argv
        if obj is not None:bpy.data.objects.remove(obj,do_unlink=True)
        bpy.data.meshes.remove(mesh)
        bpy.context.view_layer.objects.active=active

def test_coverage_reports():
    check("valid",(4,4,0),0,"no inter-face overlap at configured tolerances")
    check("partial",(4,2,2),0,"zero overlap not established")
    check("all_collapsed",(4,0,4),None,"overlap was not evaluated")
    check("empty",(0,0,0),None,"mesh produced no fan triangles")
    check("overlap",(4,4,0),1,"residual overlap")
    check("overlap_partial",(6,4,2),1,"residual overlap AND INCOMPLETE COVERAGE")

if __name__ == "__main__":
    test_coverage_reports()
    print("PASS: six SAT coverage fixtures (empty, filtered, retained, overlap) and UV unchanged")
