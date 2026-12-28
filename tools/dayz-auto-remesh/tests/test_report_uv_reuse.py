"""Exercise the exact report-building block without starting an external engine."""
import ast
import copy
from pathlib import Path
from types import SimpleNamespace

SOURCE = Path(__file__).resolve().parents[1] / 'dayz_auto_remesh/open_backend/driver_open.py'


def report_block():
    tree = ast.parse(SOURCE.read_text(encoding='utf-8'))
    run = next(n for n in tree.body if isinstance(n, ast.FunctionDef) and n.name == 'run_open')
    for node in ast.walk(run):
        if not isinstance(node, ast.Try):
            continue
        start = next((i for i, n in enumerate(node.body) if isinstance(n, ast.Assign)
                      and isinstance(n.value, ast.Call) and isinstance(n.value.func, ast.Attribute)
                      and n.value.func.attr == 'apply_uv'), None)
        if start is None:
            continue
        stop = next(i for i, n in enumerate(node.body) if isinstance(n, ast.Assign)
                    and any(isinstance(t, ast.Subscript) and isinstance(t.slice, ast.Constant)
                            and t.slice.value == 'geo' for t in n.targets))
        return compile(ast.Module(body=node.body[start:stop], type_ignores=[]), str(SOURCE), 'exec')
    raise AssertionError('UV report block not found')


def exercise(bake_size):
    calls = []
    result = {}
    product = object()
    initial = {'has_uv': True, 'uv_bounds': [0.0,0.0,1.0,1.0]}
    after_bake = {'has_uv': True, 'uv_bounds': [-.5,0.0,1.0,1.0]}
    def apply(original, p, mode, r):
        assert p is product and r is result and mode == 'none'
        calls.append('apply')
        r['uv_transfer'] = {'before': copy.deepcopy(initial), 'after': initial}
        return initial
    def bake(original, p, size, outdir, r, diagonal):
        assert p is product and size == bake_size and r is result
        calls.append('bake')
    def topo(p):
        assert p is product
        calls.append('topo')
        return {'faces': 1}
    def stats(p):
        assert p is product and 'bake' in calls
        calls.append('stats')
        return after_bake
    ns = dict(copy=copy, uv_module=SimpleNamespace(apply_uv=apply), original=object(),
              product=product,uv_mode='none',result=result,job={'bake_size':bake_size},
              bake_module=SimpleNamespace(bake=bake),out_dir='unused',diagonal=1.0,
              metrics=SimpleNamespace(topo_stats=topo,uv_stats=stats))
    exec(report_block(), ns)
    assert result['topo'] == {'faces': 1}
    if (bake_size or 0) > 0:
        assert calls == ['apply','bake','topo','stats'] and result['uv'] is after_bake
    else:
        assert calls == ['apply','topo'] and result['uv'] == initial
        assert result['uv'] is not initial and result['uv']['uv_bounds'] is not initial['uv_bounds']
        result['uv']['uv_bounds'][0] = .25
        assert result['uv_transfer']['after']['uv_bounds'][0] == 0.0


def test_no_bake_reuses_independent_uv_report():
    for size in (None,0,-1):
        exercise(size)


def test_bake_still_reads_fresh_uv_report():
    exercise(128)
