import json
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
