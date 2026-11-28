import json
import os
import sys
from pathlib import Path

import pytest

from dayz_auto_remesh import __version__, runner
from dayz_auto_remesh.__main__ import main


def test_build_command_uses_blender_flags_and_job_marker():
    command = runner.build_command("blender.exe", "driver.py", "job.json")
    assert command == [
        "blender.exe",
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        "driver.py",
        "--",
        "job.json",
    ]
    assert command.index("--") == len(command) - 2


def test_build_command_accepts_a_python_launcher_prefix():
    command = runner.build_command(
        [sys.executable, "fake_blender.py"], "driver.py", "job.json"
    )
    assert command[:2] == [sys.executable, "fake_blender.py"]
    assert command[-2:] == ["--", "job.json"]


def test_build_env_sets_profile_only_in_the_child():
    base = {"PATH": "/usr/bin", "HOME": "/home/example"}
    child = runner.build_env("profile-dir", base)
    assert child["BLENDER_USER_RESOURCES"] == "profile-dir"
    assert "BLENDER_USER_RESOURCES" not in base
    assert base == {"PATH": "/usr/bin", "HOME": "/home/example"}

    plain = runner.build_env(None, base)
    assert "BLENDER_USER_RESOURCES" not in plain
    assert plain == base


def test_build_env_drops_other_profile_variables():
    base = {
        "BLENDER_USER_EXTENSIONS": "ext",
        "BLENDER_USER_CONFIG": "cfg",
        "BLENDER_USER_SCRIPTS": "scripts",
        "BLENDER_USER_DATAFILES": "data",
        "KEEP": "yes",
    }
    child = runner.build_env("profile-dir", base)
    for name in (
        "BLENDER_USER_EXTENSIONS",
        "BLENDER_USER_CONFIG",
        "BLENDER_USER_SCRIPTS",
        "BLENDER_USER_DATAFILES",
    ):
        assert name not in child
    assert child["BLENDER_USER_RESOURCES"] == "profile-dir"
    assert child["KEEP"] == "yes"
    assert base["BLENDER_USER_EXTENSIONS"] == "ext"

    plain = runner.build_env(None, base)
    assert plain["BLENDER_USER_EXTENSIONS"] == "ext"
    assert plain["KEEP"] == "yes"


def test_write_job_roundtrips_deterministic_json(tmp_path):
    target = tmp_path / "nested" / "job.json"
    job = {
        "schema_version": runner.JOB_SCHEMA_VERSION,
        "tool_version": __version__,
        "target_faces": 5000,
        "backend": "AUTO",
    }
    returned = runner.write_job(target, job)
    assert Path(returned) == target
    assert json.loads(target.read_text(encoding="utf-8")) == job
    assert target.read_bytes().endswith(b"\n")
    first = target.read_bytes()
    runner.write_job(target, job)
    assert target.read_bytes() == first


def test_missing_input_exits_2_and_writes_error_result(tmp_path):
    out_dir = tmp_path / "out"
    code = main([
        "run",
        "--blender",
        sys.executable,
        "--input",
        str(tmp_path / "missing.glb"),
        "--out-dir",
        str(out_dir),
    ])
    assert code == 2
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "INVALID_INPUT"


def test_missing_blender_exits_2_and_writes_error_result(tmp_path):
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    out_dir = tmp_path / "out"
    code = main([
        "run",
        "--blender",
        str(tmp_path / "does-not-exist"),
        "--input",
        str(source),
        "--out-dir",
        str(out_dir),
    ])
    assert code == 2
    assert (out_dir / "result.json").is_file()


def test_invalid_backend_is_rejected_by_the_parser(tmp_path):
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    with pytest.raises(SystemExit) as raised:
        main([
            "run",
            "--blender",
            sys.executable,
            "--input",
            str(source),
            "--out-dir",
            str(tmp_path / "out"),
            "--backend",
            "NOPE",
        ])
    assert raised.value.code == 2


FAKE_BLENDER_STALE_OK = r"""
import json
import os
import sys

with open(sys.argv[1], "r", encoding="utf-8") as stream:
    job = json.load(stream)
out_dir = job["out_dir"]
stale = {
    "schema_version": "dayz-auto-remesh-result-v1",
    "status": "ok",
    "versions": {"tool": "0.1.0", "blender": "5.1.1"},
    "parameters": {
        "input": job["input"],
        "target_faces": job["target_faces"],
        "backend": job["backend"],
        "bake_size": job["bake_size"],
        "timeout": job["timeout"],
    },
    "files": {"blender_log": os.path.join(out_dir, "blender.log")},
    "topo": {
        "tris": 9996,
        "components": 1,
        "nonmanifold_edges": 0,
        "nonmanifold_verts": 0,
    },
    "geo": {"p95_sym_pct_diag": 0.1},
}
with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as stream:
    json.dump(stale, stream)
sys.exit(42)
"""


FAKE_BLENDER_OK = r"""
import json
import os
import sys

with open(sys.argv[1], "r", encoding="utf-8") as stream:
    job = json.load(stream)
out_dir = job["out_dir"]
result = {
    "schema_version": "dayz-auto-remesh-result-v1",
    "status": "ok",
    "versions": {"tool": "0.1.0", "blender": "5.1.1"},
    "parameters": {
        "input": job["input"],
        "target_faces": job["target_faces"],
        "backend": job["backend"],
        "bake_size": job["bake_size"],
        "timeout": job["timeout"],
    },
    "files": {"blender_log": os.path.join(out_dir, "blender.log")},
    "topo": {
        "tris": 9996,
        "components": 1,
        "nonmanifold_edges": 0,
        "nonmanifold_verts": 0,
    },
    "geo": {"p95_sym_pct_diag": 0.1},
}
with open(os.path.join(out_dir, "result.json"), "w", encoding="utf-8") as stream:
    json.dump(result, stream)
sys.exit(0)
"""


def _use_fake(tmp_path, monkeypatch, script):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    fake = tmp_path / "fake_blender.py"
    fake.write_text(script, encoding="utf-8")
    monkeypatch.setattr(
        runner,
        "build_command",
        lambda blender, driver, job: [sys.executable, str(fake), str(job)],
    )
    return out_dir, source


def _link_or_skip(source, destination):
    try:
        os.link(str(source), str(destination))
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("this filesystem cannot create hard links")


def test_nonzero_exit_overrides_a_stale_ok_result(tmp_path, monkeypatch):
    out_dir, source = _use_fake(
        tmp_path, monkeypatch, FAKE_BLENDER_STALE_OK
    )
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=30,
    )
    assert code == 4
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "DRIVER_FAILED"
    assert result["error"]["exit_code"] == 42
    assert main([
        "gate",
        "--result",
        str(out_dir / "result.json"),
        "--max-tris",
        "12000",
    ]) == 1


def test_input_equal_to_an_output_glb_is_rejected(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = out_dir / "result.glb"
    source.write_bytes(b"glTF")
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=10,
    )
    assert code == 2
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "INVALID_INPUT"


def test_input_inside_the_output_directory_is_rejected(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = out_dir / "model.glb"
    source.write_bytes(b"glTF")
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=10,
    )
    assert code == 2
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "INVALID_INPUT"


def test_job_write_failure_returns_2(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "job.json").mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=10,
    )
    assert code == 2
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "IO_ERROR"


def test_unwritable_result_still_returns_2(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    (out_dir / "result.json").mkdir()
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(tmp_path / "missing.glb"),
        out_dir=str(out_dir),
        timeout=10,
    )
    assert code == 2


def test_successful_run_records_containment(tmp_path, monkeypatch):
    out_dir, source = _use_fake(tmp_path, monkeypatch, FAKE_BLENDER_OK)
    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=30,
    )
    assert code == 0
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "ok"
    if os.name == "nt":
        assert result["containment"] in ("job-object", "taskkill-fallback")
    else:
        assert result["containment"] == "process-group"


def test_hard_link_to_job_json_cannot_truncate_the_input(tmp_path):
    """The reviewer's reproducer: ``out/job.json`` hard-linked to the input."""

    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    _link_or_skip(source, out_dir / "job.json")
    assert os.path.samefile(str(source), str(out_dir / "job.json"))

    code = runner.run_job(
        [sys.executable, "-c", "pass"],
        str(source),
        str(out_dir),
        timeout=10,
    )

    assert code == 2
    assert source.read_bytes() == b"glTF"
    assert os.path.samefile(str(source), str(out_dir / "job.json"))
    result = json.loads((out_dir / "result.json").read_text(encoding="utf-8"))
    assert result["status"] == "error"
    assert result["error"]["code"] == "INVALID_INPUT"


def test_symlink_to_job_json_cannot_truncate_the_input(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    try:
        os.symlink(str(source), str(out_dir / "job.json"))
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("this filesystem cannot create symlinks")

    code = runner.run_job(
        [sys.executable, "-c", "pass"],
        str(source),
        str(out_dir),
        timeout=10,
    )

    assert code == 2
    assert source.read_bytes() == b"glTF"


def test_stale_job_json_is_replaced_by_a_new_file(tmp_path, monkeypatch):
    out_dir, source = _use_fake(tmp_path, monkeypatch, FAKE_BLENDER_OK)
    stale = out_dir / "job.json"
    stale.write_bytes(b"stale")
    before = os.stat(str(stale))

    code = runner.run_job(
        blender=[sys.executable],
        input_path=str(source),
        out_dir=str(out_dir),
        timeout=30,
    )

    assert code == 0
    assert stale.read_bytes() != b"stale"
    json.loads(stale.read_text(encoding="utf-8"))
    after = os.stat(str(stale))
    if before.st_ino and after.st_ino:
        assert before.st_ino != after.st_ino
    assert source.read_bytes() == b"glTF"
