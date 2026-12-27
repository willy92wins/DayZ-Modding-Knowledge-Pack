"""Offline uv_stats fixture: exact sparse-grid output and grid shapes."""

import sys
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from dayz_auto_remesh.metrics import uv_stats


class _Loop:
    def __init__(self, edge, vert, uv_layer, uv):
        self.edge = edge
        self.vert = vert
        self.link_loop_next = None
        self._uv_layer = uv_layer
        self._uv = np.array(uv, dtype=float)

    def __getitem__(self, layer):
        if layer is not self._uv_layer:
            raise KeyError(layer)
        return SimpleNamespace(uv=self._uv)


class _UVLayers:
    def __init__(self, active):
        self.active = active

    def __len__(self):
        return 1

    def __bool__(self):
        return True


class _Faces(list):
    def ensure_lookup_table(self):
        pass


class _BMesh:
    def __init__(self):
        self.faces = _Faces()
        self.loops = SimpleNamespace(
            layers=SimpleNamespace(uv=SimpleNamespace(active=None))
        )

    def from_mesh(self, mesh):
        self.faces = _Faces(mesh._faces)
        self.loops.layers.uv.active = mesh._uv_layer

    def free(self):
        pass


def _single_quad(uvs=((0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0))):
    uv_layer = object()
    face = SimpleNamespace(index=0, loops=[])
    loops = []
    for uv in uvs:
        edge = SimpleNamespace(link_faces=[face])
        loops.append(_Loop(edge, object(), uv_layer, uv))
    for index, loop in enumerate(loops):
        loop.link_loop_next = loops[(index + 1) % len(loops)]
    face.loops = loops
    mesh = SimpleNamespace(
        uv_layers=_UVLayers(uv_layer),
        _uv_layer=uv_layer,
        _faces=[face],
    )
    return SimpleNamespace(data=mesh)


def test_uv_stats_sparse_grid_exact_output_and_shapes():
    obj = _single_quad()
    real_meshgrid = np.meshgrid
    calls = []

    def recording_meshgrid(*args, **kwargs):
        result = real_meshgrid(*args, **kwargs)
        calls.append(
            (
                kwargs.get("sparse", False),
                tuple(result[0].shape),
                tuple(result[1].shape),
            )
        )
        return result

    fake_bmesh = SimpleNamespace(new=_BMesh)
    with mock.patch.dict(sys.modules, {"bmesh": fake_bmesh}), mock.patch.object(
        np, "meshgrid", recording_meshgrid
    ):
        report = uv_stats(obj, res=4)

    assert report == {
        "has_uv": True,
        "uv_layers": 1,
        "islands": 1,
        "overlap_pct_of_covered": 25.0,
        "uv_coverage_pct": 100.0,
        "uv_bounds": [0.0, 0.0, 1.0, 1.0],
        "uv_in_0_1": True,
        "flipped_uv_tris": 0,
    }
    assert calls == [(True, (1, 4), (4, 1)), (True, (1, 4), (4, 1))]


def test_uv_stats_preserves_dense_grid_reports_across_bounds():
    real_meshgrid = np.meshgrid
    cases = (
        ((.125, .25), (.875, .25), (.875, .5), (.125, .5)),
        ((.875, .25), (.125, .25), (.125, .5), (.875, .5)),
        ((-.25, .125), (.375, .125), (.375, .875), (-.25, .875)),
        ((1.125, .25), (1.5, .25), (1.5, .75), (1.125, .75)),
        ((.25, .25), (.25, .25), (.25, .25), (.25, .25)),
        ((.125, .25), (.875, .25), (.625, .75), (.25, .5)),
    )

    def dense_meshgrid(*args, **kwargs):
        kwargs.pop("sparse", None)
        return real_meshgrid(*args, **kwargs)

    with mock.patch.dict(sys.modules, {"bmesh": SimpleNamespace(new=_BMesh)}):
        for coords in cases:
            for res in (4, 7, 32):
                obj = _single_quad(coords)
                original = tuple(tuple(loop._uv) for loop in obj.data._faces[0].loops)
                with mock.patch.object(np, "meshgrid", dense_meshgrid):
                    dense = uv_stats(obj, res=res)
                assert uv_stats(obj, res=res) == dense
                assert tuple(tuple(loop._uv) for loop in obj.data._faces[0].loops) == original
