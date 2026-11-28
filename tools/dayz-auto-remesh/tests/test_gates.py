import json

from dayz_auto_remesh.__main__ import main
from dayz_auto_remesh.gates import evaluate


def _topo(**overrides):
    topo = {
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
    }
    topo.update(overrides)
    return topo


def _result(p95=0.33, status="ok", **topo_overrides):
    return {
        "schema_version": "dayz-auto-remesh-result-v1",
        "status": status,
        "versions": {"tool": "0.1.0", "blender": "5.1.1"},
        "parameters": {
            "input": "in.glb",
            "target_faces": 5000,
            "backend": "AUTO",
            "bake_size": 0,
        },
        "files": {"blender_log": "blender.log"},
        "topo": _topo(**topo_overrides),
        "geo": {"p95_sym_pct_diag": p95},
        "uv": {"has_uv": False},
    }


def _write(tmp_path, value):
    path = tmp_path / "result.json"
    path.write_text(json.dumps(value), encoding="utf-8")
    return path


def test_auto_5k_measured_numbers_pass():
    report = evaluate(_result(), max_tris=12000, max_p95_pct=0.5,
                      max_pieces=1)
    assert report["verdict"] == "PASS"
    assert all(check["ok"] for check in report["checks"])


def test_auto_2k_nonmanifold_vertices_fails():
    result = _result(p95=0.88, nonmanifold_verts=2, tris=4096)
    report = evaluate(result, max_tris=12000, max_p95_pct=2.0,
                      max_pieces=1)
    assert report["verdict"] == "FAIL"
    checks = {check["name"]: check for check in report["checks"]}
    assert checks["manifold_verts"]["ok"] is False


def test_manual_221_pieces_fails():
    result = _result(p95=0.22, components=221, nonmanifold_verts=220)
    report = evaluate(result, max_tris=12000, max_p95_pct=0.5,
                      max_pieces=1)
    assert report["verdict"] == "FAIL"
    checks = {check["name"]: check for check in report["checks"]}
    assert checks["pieces"]["ok"] is False


def test_non_ok_status_always_fails():
    report = evaluate(_result(status="timeout"), max_tris=12000)
    assert report["verdict"] == "FAIL"


def test_cli_exit_codes_and_json(tmp_path, capsys):
    passing = _write(tmp_path, _result())
    assert main(["gate", "--result", str(passing), "--max-tris", "12000"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "PASS"

    failing = _write(
        tmp_path,
        _result(p95=0.9, components=3, nonmanifold_verts=4),
    )
    assert main(["gate", "--result", str(failing), "--max-tris", "12000"]) == 1
    payload = json.loads(capsys.readouterr().out)
    assert payload["verdict"] == "FAIL"


def test_broken_result_document_exits_2(tmp_path, capsys):
    broken = tmp_path / "broken.json"
    broken.write_text("{", encoding="utf-8")
    assert main(["gate", "--result", str(broken)]) == 2
    assert json.loads(capsys.readouterr().out)["verdict"] == "INVALID"

    wrong = tmp_path / "wrong.json"
    wrong.write_text("{}", encoding="utf-8")
    assert main(["gate", "--result", str(wrong)]) == 2
