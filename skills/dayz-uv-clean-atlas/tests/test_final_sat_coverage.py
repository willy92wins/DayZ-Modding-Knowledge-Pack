"""Exercise extracted reporting code only, not the full atlas pipeline or unwrap solver."""
import ast, contextlib, io
from pathlib import Path
from collections import defaultdict
from types import SimpleNamespace
try:
    import bpy
    import bmesh
except ImportError:
    import pytest
    pytest.skip("requires Blender's bpy", allow_module_level=True)
SOURCE=Path(__file__).resolve().parents[1]/"scripts"/"uv_clean_atlas.py"
TEXT=SOURCE.read_text(encoding="utf-8")
TREE=ast.parse(TEXT)
FUNCTIONS=[n for n in TREE.body if isinstance(n,ast.FunctionDef) and n.name in ("sat_offenders","sat_verdict")]
CODE=compile(ast.Module(body=FUNCTIONS,type_ignores=[]),str(SOURCE),"exec")
FINAL=compile(TEXT[TEXT.index("# --- 6. semantic shelf pack"):TEXT.index("os.makedirs(os.path.dirname(BLEND_OUT)")],str(SOURCE),"exec")

def check(case, expected, npairs):
    n={"empty":0,"valid":2,"partial":2,"all_collapsed":2,"overlap":2,"overlap_partial":3}[case]
    mesh=bpy.data.meshes.new("decorative_coverage_fixture")
    try:
        verts=[];faces=[];points=[]
        for i in range(n):
            x=i*2;k=len(verts);verts.extend([(x,0,0),(x+1,0,0),(x+1,1,0),(x,1,0)]);faces.append((k,k+1,k+2,k+3))
            uv=[(.1,.1),(.4,.1),(.4,.4),(.1,.4)] if i==0 or case in ("overlap","overlap_partial") else [(.6,.6),(.9,.6),(.9,.9),(.6,.9)]
            if case=="all_collapsed" or (case in ("partial","overlap_partial") and i==n-1):uv=[(.6,.6)]*4
            points.extend(uv)
        mesh.from_pydata(verts,[],faces);mesh.update();layer=mesh.uv_layers.new(name="UVMap")
        for i,p in enumerate(points):layer.data[i].uv=p
        uv_before=tuple(tuple(d.uv) for d in layer.data)
        ns={"bmesh":bmesh,"defaultdict":defaultdict,"me":mesh};exec(CODE,ns)
        total,evaluated,excluded=expected;buf=io.StringIO()
        if not evaluated:
            with contextlib.redirect_stdout(buf):
                try:ns["sat_offenders"]()
                except ValueError as exc:assert "no evaluable triangles" in str(exc)
                else:raise AssertionError("empty coverage did not fail")
            assert f"total={total} evaluated={evaluated} excluded={excluded}" in buf.getvalue()
        else:
            pairs,found,coverage=ns["sat_offenders"]();assert len(pairs)==npairs and len(found)==(2 if npairs else 0)
            assert coverage==dict(total=total,evaluated=evaluated,excluded=excluded)
            verdict=ns["sat_verdict"](pairs,coverage);assert f"pairs={npairs}" in verdict and "unit=fan_triangles" in verdict
            assert ("INCOMPLETE COVERAGE" in verdict)==bool(excluded)
            assert ("residual overlap" in verdict)==bool(npairs)
            assert "ZERO OVERLAP PROVEN" not in verdict
        assert tuple(tuple(d.uv) for d in mesh.uv_layers.active.data)==uv_before
    finally:bpy.data.meshes.remove(mesh)

def test_coverage_counts():
    for args in [("valid",(4,4,0),0),("partial",(4,2,2),0),("all_collapsed",(4,0,4),None),("empty",(0,0,0),None),("overlap",(4,4,0),1),("overlap_partial",(6,4,2),1)]:check(*args)

def test_rollback_uses_latest_coverage():
    events=[];ns={};exec(CODE,ns)
    results=iter([(set((i,i+1) for i in range(51)),set(range(52)),dict(total=100,evaluated=100,excluded=0)),(set(),set(),dict(total=4,evaluated=2,excluded=2))])
    def sat_mock():events.append("sat");return next(results)
    def pack_mock(me):events.append("pack");return (1,1,0,0)
    ns.update(sat_offenders=sat_mock,uv_shelf_pack=SimpleNamespace(shelf_pack=pack_mock),restore_uvs=lambda snap:events.append("restore"),uv_straighten=SimpleNamespace(clear_pins=lambda me:events.append("clear")),did_straighten=True,me=None,snap=None)
    out=io.StringIO()
    with contextlib.redirect_stdout(out):exec(FINAL,ns)
    report=out.getvalue();assert events==["pack","sat","restore","clear","pack","sat"],events
    assert "SAT_FINAL: pairs=0 faces=0 total=4 evaluated=2 excluded=2" in report
    assert "SAT_VERDICT: pairs=0 total=4 evaluated=2 excluded=2" in report and "INCOMPLETE COVERAGE" in report
    assert "SAT_VERDICT: pairs=51" not in report

if __name__ == "__main__":
    test_coverage_counts();test_rollback_uses_latest_coverage();print("PASS: six extracted coverage fixtures and mocked final rollback report")
