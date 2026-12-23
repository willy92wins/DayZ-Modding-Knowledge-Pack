import json
import os
import sys

import pytest

from dayz_auto_remesh import engine_pins, runner
from dayz_auto_remesh.__main__ import main


FAKE_BLENDER_OK = r"""
import json
import os
import sys

with open(sys.argv[1], "r", encoding="utf-8") as stream:
    job = json.load(stream)
result = {
    "schema_version": "dayz-auto-remesh-result-v1",
    "status": "ok",
    "versions": {"tool": job.get("tool_version"), "blender": "5.1.1"},
    "parameters": {
        "input": job["input"],
        "target_faces": job["target_faces"],
        "backend": job["backend"],
        "bake_size": job["bake_size"],
        "timeout": job["timeout"],
    },
    "files": {"blender_log": os.path.join(job["out_dir"], "blender.log")},
    "topo": {
        "tris": 100,
        "components": 1,
        "nonmanifold_edges": 0,
        "nonmanifold_verts": 0,
    },
    "geo": {"p95_sym_pct_diag": 0.1},
}
with open(os.path.join(job["out_dir"], "result.json"), "w",
          encoding="utf-8") as stream:
    json.dump(result, stream)
sys.exit(0)
"""


def _fake(tmp_path, monkeypatch):
    out_dir = tmp_path / "out"
    out_dir.mkdir(exist_ok=True)
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    script = tmp_path / "fake_blender.py"
    script.write_text(FAKE_BLENDER_OK, encoding="utf-8")
    monkeypatch.setattr(
        runner,
        "build_command",
        lambda blender, driver, job: [sys.executable, str(script), str(job)],
    )
    return out_dir, source


def _args(out_dir, source):
    return [
        "run",
        "--blender",
        sys.executable,
        "--input",
        str(source),
        "--out-dir",
        str(out_dir),
        "--timeout",
        "30",
    ]


def test_open_backend_job_carries_the_open_options(tmp_path, monkeypatch):
    out_dir, source = _fake(tmp_path, monkeypatch)
    arguments = _args(out_dir, source) + [
        "--backend",
        "open",
        "--engine",
        sys.executable,
        "--engine-timeout",
        "7",
        "--engine-budget",
        "99",
        "--crease-candidates",
        "15,30",
        "--uv",
        "new",
        "--solid",
        "force",
        "--holes-max-sides",
        "42",
    ]
    assert main(arguments) == 0

    job = json.loads((out_dir / "job.json").read_text(encoding="utf-8"))
    assert job["backend"] == "open"
    assert job["engine"] == os.path.abspath(sys.executable)
    assert job["engine_timeout"] == 7
    assert job["engine_budget"] == 99
    assert job["crease_candidates"] == [15, 30]
    assert job["uv"] == "new"
    assert job["solid"] == "force"
    assert job["holes_max_sides"] == 42
    assert len(job["engine_sha256"]) == 64
    assert job["engine_pinned"] is False


def test_obsolete_auto_alias_warns_and_becomes_smartremesh(
    tmp_path, monkeypatch, capsys
):
    out_dir, source = _fake(tmp_path, monkeypatch)
    assert main(_args(out_dir, source) + ["--backend", "AUTO"]) == 0

    captured = capsys.readouterr()
    assert "obsolete" in captured.err
    job = json.loads((out_dir / "job.json").read_text(encoding="utf-8"))
    assert job["backend"] == "smartremesh"
    assert job["sr_mode"] == "AUTO"


def test_smartremesh_uses_sr_mode(tmp_path, monkeypatch):
    out_dir, source = _fake(tmp_path, monkeypatch)
    arguments = _args(out_dir, source) + [
        "--backend",
        "smartremesh",
        "--sr-mode",
        "STABLE",
    ]
    assert main(arguments) == 0
    job = json.loads((out_dir / "job.json").read_text(encoding="utf-8"))
    assert job["backend"] == "smartremesh"
    assert job["sr_mode"] == "STABLE"


@pytest.mark.parametrize(
    "extra",
    [
        ["--uv", "bogus"],
        ["--solid", "bogus"],
        ["--crease-candidates", "not-numbers"],
        ["--crease-candidates", ""],
    ],
)
def test_open_option_validation_is_exit_2(
    tmp_path, monkeypatch, extra
):
    out_dir, source = _fake(tmp_path, monkeypatch)
    with pytest.raises(SystemExit) as raised:
        main(_args(out_dir, source) + ["--backend", "open"] + extra)
    assert raised.value.code == 2


def test_open_without_an_engine_exits_5(tmp_path, monkeypatch, capsys):
    out_dir, source = _fake(tmp_path, monkeypatch)
    monkeypatch.setattr(
        engine_pins,
        "installed_engine_path",
        lambda platform=None, dest=None: str(tmp_path / "missing-engine"),
    )
    code = main(_args(out_dir, source) + ["--backend", "open"])
    assert code == 5
    result = json.loads(
        (out_dir / "result.json").read_text(encoding="utf-8")
    )
    assert result["error"]["code"] == "ENGINE_MISSING"
    assert "fetch-engine" in result["error"]["message"]


def test_open_with_a_wrong_hash_exits_5(tmp_path, monkeypatch):
    out_dir, source = _fake(tmp_path, monkeypatch)
    code = main(
        _args(out_dir, source)
        + [
            "--backend",
            "open",
            "--engine",
            sys.executable,
            "--engine-sha256",
            "0" * 64,
        ]
    )
    assert code == 5
    result = json.loads(
        (out_dir / "result.json").read_text(encoding="utf-8")
    )
    assert result["error"]["code"] == "ENGINE_HASH_MISMATCH"
