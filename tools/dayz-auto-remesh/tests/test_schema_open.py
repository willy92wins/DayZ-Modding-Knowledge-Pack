import json
from pathlib import Path

from dayz_auto_remesh.__main__ import main

SCHEMA_PATH = (
    Path(__file__).resolve().parents[1]
    / "schemas"
    / "dayz-auto-remesh-result-v1.schema.json"
)


def _geo():
    summary = {"mean": 0.01, "p95": 0.1, "max": 0.2}
    return {
        "bbox_diag": 2.283,
        "res_to_hp": summary,
        "hp_to_res": summary,
        "res_to_hp_pct_diag": summary,
        "hp_to_res_pct_diag": summary,
        "hausdorff": 0.2,
        "hausdorff_pct_diag": 0.2,
        "mean_sym": 0.01,
        "mean_sym_pct_diag": 0.01,
        "p95_sym_pct_diag": 0.33,
    }


def _example():
    attempt = {
        "crease": 30,
        "target_arg": 5000,
        "faces": 4998,
        "seconds": 2.5,
        "status": "ok",
        "score": 0.33,
    }
    return {
        "schema_version": "dayz-auto-remesh-result-v1",
        "status": "ok",
        "backend": "open",
        "versions": {
            "tool": "0.1.0",
            "blender": "5.1.1",
            "addon": None,
            "engine": {
                "name": "Instant Meshes",
                "sha256": "a" * 64,
                "path_basename": "Instant Meshes.exe",
                "pinned": True,
            },
        },
        "parameters": {
            "input": "in.glb",
            "target_faces": 5000,
            "backend": "open",
            "bake_size": 0,
            "timeout": 900,
        },
        "files": {
            "blender_log": "blender.log",
            "result_glb": "result.glb",
        },
        "source": {"tris": 335182, "has_uv": False},
        "prep": {
            "diagonal": 2.283,
            "tolerance": 2.283e-05,
            "weld": {"removed_verts": 12},
            "removed": {
                "loose_verts": 0,
                "loose_edges": 0,
                "degenerate_faces": 2,
            },
            "holes": {
                "boundary_edges_before": 0,
                "faces_filled": 0,
                "boundary_edges_left": 0,
            },
            "solid": {"requested": "auto", "applied": False},
            "before": {
                "tris": 335182,
                "nonmanifold_edges": 4,
                "components": 3,
            },
            "after": {
                "tris": 335100,
                "nonmanifold_edges": 0,
                "components": 1,
            },
        },
        "calibration": {
            "attempts": [
                attempt,
                dict(attempt, crease=45, status="timeout", score=None),
            ],
            "chosen": attempt,
            "budget_exhausted": False,
        },
        "topo": {
            "verts": 5002,
            "faces": 4998,
            "tris": 9996,
            "quads": 4998,
            "tri_faces": 0,
            "ngons": 0,
            "quad_pct": 100.0,
            "nonmanifold_edges": 0,
            "boundary_edges": 0,
            "multi_edges": 0,
            "loose_edges": 0,
            "nonmanifold_verts": 0,
            "components": 1,
        },
        "geo": _geo(),
        "uv": {"has_uv": False},
        "uv_transfer": {
            "mode": "new",
            "before": {"has_uv": False},
            "after": {"has_uv": True, "islands": 12},
        },
        "export": {"note": "measured before export"},
    }


def _minimal_validate(schema, document):
    properties = schema["properties"]
    assert set(document) <= set(properties)
    for key in schema["required"]:
        assert key in document
    assert schema["additionalProperties"] is False
    assert "calibration" in properties
    assert "engine" in properties["versions"]["properties"]
    assert document["backend"] in properties["backend"]["enum"]
    for attempt in document["calibration"]["attempts"]:
        for key in ("crease", "target_arg", "faces", "seconds", "status"):
            assert key in attempt
    engine = document["versions"]["engine"]
    assert len(engine["sha256"]) == 64


def test_open_result_validates_against_the_updated_schema(tmp_path):
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    document = _example()
    _minimal_validate(schema, document)

    try:
        import jsonschema
    except ImportError:
        jsonschema = None
    if jsonschema is not None:
        jsonschema.validate(instance=document, schema=schema)


def test_gate_accepts_the_open_example(tmp_path, capsys):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(_example()), encoding="utf-8")
    assert main([
        "gate",
        "--result",
        str(path),
        "--max-tris",
        "12000",
        "--max-p95",
        "0.5",
        "--max-pieces",
        "1",
    ]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "PASS"
