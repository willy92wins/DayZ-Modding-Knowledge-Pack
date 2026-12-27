"""No-op UV mode measures once; exact independent report objects."""
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dayz_auto_remesh.open_backend import uv


def test_none_one_measurement_and_independent_nested_reports():
    calls = []
    stats = {'has_uv': True, 'uv_bounds': [0.0, 0.0, 1.0, 1.0]}
    def measure(obj):
        calls.append(obj)
        return stats
    product = object()
    result = {}
    with patch.object(uv, '_metrics', return_value=SimpleNamespace(uv_stats=measure)):
        after = uv.apply_uv(object(), product, 'none', result)
        assert calls == [product]
        detail = result['uv_transfer']
        assert detail['before'] == detail['after'] == stats
        assert after is detail['after'] and detail['before'] is not after
        after['uv_bounds'][0] = .25
        assert detail['before']['uv_bounds'][0] == 0.0
        assert stats['uv_bounds'][0] == 0.0
        calls.clear()
        assert uv.apply_uv(object(), product, 'none') == stats and calls == [product]


def test_non_dict_none_and_other_modes_preserve_contract():
    product = object()
    result = {}
    with patch.object(uv, '_metrics', return_value=SimpleNamespace(uv_stats=lambda _: None)):
        assert uv.apply_uv(object(), product, 'none', result) is None
        assert result['uv_transfer']['before'] == {'has_uv': False}
    for mode in ('keep', 'new', 'other'):
        calls = []
        def measure(obj):
            calls.append(obj)
            return {'has_uv': bool(len(calls) > 1)}
        with patch.object(uv, '_metrics', return_value=SimpleNamespace(uv_stats=measure)), \
             patch.object(uv, '_transfer', return_value={'mode': 'keep'}) as transfer, \
             patch.object(uv, '_smart_project', return_value={'mode': 'new'}) as project:
            result = {}
            after = uv.apply_uv(object(), product, mode, result)
            assert calls == [product, product]
            assert result['uv_transfer']['before'] == {'has_uv': False}
            assert after == {'has_uv': True} and after is result['uv_transfer']['after']
            assert transfer.called == (mode == 'keep')
            assert project.called == (mode == 'new')


def test_actual_blender_none():
    try:
        import bpy
    except ImportError:
        import pytest
        pytest.skip('requires Blender bpy')
    from dayz_auto_remesh import metrics
    mesh = bpy.data.meshes.new('decorative_uv_none_fixture')
    obj = None
    try:
        mesh.from_pydata([(0,0,0),(1,0,0),(1,1,0),(0,1,0)], [], [(0,1,2,3)])
        mesh.update()
        obj = bpy.data.objects.new('decorative_uv_none_fixture', mesh)
        bpy.context.collection.objects.link(obj)
        for has_uv in (False, True):
            if has_uv:
                u = mesh.uv_layers.new()
                for i, coord in enumerate(((.1,.1),(.4,.1),(.4,.4),(.1,.4))):
                    u.data[i].uv = coord
            assert len(mesh.uv_layers) == int(has_uv)
            before_uv = tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) if has_uv else None
            expected = metrics.uv_stats(obj)
            with patch.object(metrics, 'uv_stats', wraps=metrics.uv_stats) as measure:
                result = {}
                after = uv.apply_uv(obj, obj, 'none', result)
                assert measure.call_count == 1 and after == expected
                detail = result['uv_transfer']
                assert detail['before'] == after and detail['before'] is not after
                if has_uv:
                    assert detail['before']['uv_bounds'] is not after['uv_bounds']
            assert len(mesh.uv_layers) == int(has_uv)
            assert (tuple(tuple(d.uv) for d in mesh.uv_layers.active.data) if has_uv else None) == before_uv
            assert tuple(tuple(p.vertices) for p in mesh.polygons) == ((0,1,2,3),)
    finally:
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.meshes.remove(mesh)


if __name__ == '__main__':
    test_none_one_measurement_and_independent_nested_reports()
    test_non_dict_none_and_other_modes_preserve_contract()
    test_actual_blender_none()
    print('PASS: no-op UV single measurement and independent report fields; valid/no-UV cases')
