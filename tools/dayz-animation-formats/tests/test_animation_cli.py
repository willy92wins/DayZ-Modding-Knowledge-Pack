import hashlib
import json
import errno
import os
from pathlib import Path
import subprocess
import sys

from jsonschema import Draft202012Validator
import pytest


TOOL_ROOT = Path(__file__).parents[1]
FIXTURES = Path(__file__).with_name("fixtures")
SCHEMA_PATH = TOOL_ROOT / "schemas" / "animation-inspect-v1.schema.json"


def _run_cli(*arguments):
    return subprocess.run(
        [sys.executable, "-m", "dayz_animation_formats", *map(str, arguments)],
        cwd=TOOL_ROOT,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )


@pytest.mark.parametrize(
    ("filename", "expected"),
    [
        (
            "seanim-v1-full.seanim",
            {
                "format": "seanim",
                "schema_version": 1,
                "sha256": (
                    "75af1c6ab01ae715e6cea01e6897b804"
                    "586687ccf7a234c21be6bef871288b29"
                ),
                "summary": {
                    "anim_type": 3,
                    "bone_count": 2,
                    "frame_count": 11,
                    "framerate": 60.0,
                    "looped": True,
                    "modifier_count": 1,
                    "note_count": 1,
                    "position_key_count": 3,
                    "precision": "float64",
                    "rotation_key_count": 3,
                    "scale_key_count": 2,
                },
                "version": 1,
            },
        ),
        (
            "rtm-0101-mdat.rtm",
            {
                "format": "rtm",
                "schema_version": 1,
                "sha256": (
                    "37aa63f705d874c79b94721027d376a7"
                    "cab347fc94691ad419e1172c5597c3f8"
                ),
                "summary": {
                    "bone_count": 1,
                    "frame_count": 2,
                    "metadata_count": 1,
                    "motion": [1.0, 2.0, 3.0],
                    "transform_count": 2,
                },
                "version": "RTM_0101",
            },
        ),
    ],
)
def test_inspect_cli_returns_deterministic_schema_valid_json(
    filename, expected
):
    """Rompe si inspect filtra rutas/tiempo o cambia su contrato v1."""
    result = _run_cli("inspect", FIXTURES / filename)
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout.endswith("\n")
    assert json.loads(result.stdout) == expected
    assert result.stdout == json.dumps(
        expected, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ) + "\n"
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    Draft202012Validator(schema).validate(expected)
    assert str(FIXTURES) not in result.stdout
    assert "timestamp" not in result.stdout


def test_output_file_bytes_equal_stdout_bytes(tmp_path):
    """Rompe si --output usa otra serialización o añade metadatos físicos."""
    fixture = FIXTURES / "seanim-v1-full.seanim"
    stdout_result = _run_cli("inspect", fixture)
    destination = tmp_path / "inspection.json"
    file_result = _run_cli("inspect", fixture, "--output", destination)
    assert file_result.returncode == 0
    assert file_result.stdout == ""
    assert file_result.stderr == ""
    assert destination.read_bytes() == stdout_result.stdout.encode("utf-8")


@pytest.mark.parametrize(
    ("payload", "expected_code"),
    [
        (b"not-a-format", "ANIM_FORMAT_UNSUPPORTED"),
        (b"SEAnim", "ANIM_TRUNCATED"),
        (b"BMTR" + b"\0" * 20, "ANIM_FORMAT_UNSUPPORTED"),
    ],
)
def test_invalid_input_exits_two_with_machine_error_on_stdout(
    tmp_path, payload, expected_code
):
    """Rompe si hay fallback, traceback o error esperado en stderr."""
    source = tmp_path / "invalid.bin"
    source.write_bytes(payload)
    result = _run_cli("inspect", source)
    assert result.returncode == 2
    assert result.stderr == ""
    value = json.loads(result.stdout)
    assert value["error"]["code"] == expected_code
    assert set(value) == {"error"}
    assert set(value["error"]) == {"code", "message", "offset"}
    assert str(source) not in result.stdout
    assert result.stdout.endswith("\n")


def test_frozen_fixture_hashes_are_the_bytes_inspected():
    """Rompe si el test compara JSON con un fixture distinto al versionado."""
    for name in ("seanim-v1-full.seanim", "rtm-0101-mdat.rtm"):
        path = FIXTURES / name
        result = _run_cli("inspect", path)
        assert json.loads(result.stdout)["sha256"] == hashlib.sha256(
            path.read_bytes()
        ).hexdigest()


def _fixture_copy(tmp_path):
    destination = tmp_path / "copy.seanim"
    destination.write_bytes((FIXTURES / "seanim-v1-full.seanim").read_bytes())
    return destination


def _assert_io_error(result, *forbidden):
    assert result.returncode == 2
    assert result.stderr == ""
    value = json.loads(result.stdout)
    assert set(value) == {"error"}
    assert set(value["error"]) == {"code", "message", "offset"}
    assert value["error"]["code"] == "ANIM_IO_ERROR"
    assert result.stdout.endswith("\n")
    for path in forbidden:
        assert str(path) not in result.stdout


@pytest.mark.parametrize("mode", ["same", "relative-output", "relative-input", "hardlink", "symlink"])
def test_output_alias_preserves_animation_input(tmp_path, mode):
    source = _fixture_copy(tmp_path)
    original = source.read_bytes()
    alias = source
    if mode.startswith("relative"):
        (tmp_path / "sub").mkdir()
        alias = tmp_path / "sub" / ".." / source.name
    elif mode in ("hardlink", "symlink"):
        alias = tmp_path / "alias.seanim"
        create = os.link if mode == "hardlink" else os.symlink
        try:
            create(source, alias)
        except NotImplementedError:
            pytest.skip(f"{mode} unsupported")
        except OSError as error:
            if error.errno in (errno.ENOSYS, errno.ENOTSUP, errno.EOPNOTSUPP) or getattr(error, "winerror", None) in (1, 50, 1314):
                pytest.skip(f"{mode} unavailable: {error}")
            raise
    args = (alias, source) if mode == "relative-input" else (source, alias)
    result = _run_cli("inspect", args[0], "--output", args[1])
    _assert_io_error(result, source, alias)
    assert source.read_bytes() == original
    assert alias.read_bytes() == original


def test_distinct_existing_output_still_succeeds(tmp_path):
    source = _fixture_copy(tmp_path)
    original = source.read_bytes()
    destination = tmp_path / "output.json"
    destination.write_bytes(b"old report")
    stdout = _run_cli("inspect", source)
    result = _run_cli("inspect", source, "--output", destination)
    assert result.returncode == 0
    assert result.stdout == result.stderr == ""
    assert destination.read_bytes() == stdout.stdout.encode("utf-8")
    assert source.read_bytes() == original


def test_invalid_or_missing_input_precedes_output_guard(tmp_path):
    source = tmp_path / "invalid.seanim"
    original = b"not-a-format"
    source.write_bytes(original)
    result = _run_cli("inspect", source, "--output", source)
    assert result.returncode == 2 and result.stderr == ""
    assert json.loads(result.stdout)["error"]["code"] == "ANIM_FORMAT_UNSUPPORTED"
    assert source.read_bytes() == original
    missing = tmp_path / "missing.seanim"
    result = _run_cli("inspect", missing, "--output", missing)
    _assert_io_error(result, missing)
    assert json.loads(result.stdout)["error"]["message"] == "could not read input file"
    assert not missing.exists()


def test_output_identity_stat_failure_preserves_existing_destination(tmp_path, monkeypatch, capsys):
    import dayz_animation_formats.__main__ as cli
    source = _fixture_copy(tmp_path)
    before = source.read_bytes()
    destination = tmp_path / "report.json"
    destination.write_bytes(b"old report")
    original_stat = Path.stat
    def stat(path, *args, **kwargs):
        if path == destination:
            raise PermissionError("private path detail")
        return original_stat(path, *args, **kwargs)
    monkeypatch.setattr(Path, "stat", stat)
    assert cli.main(["inspect", str(source), "--output", str(destination)]) == 2
    captured = capsys.readouterr()
    assert captured.err == ""
    assert json.loads(captured.out)["error"]["code"] == "ANIM_IO_ERROR"
    assert "private path detail" not in captured.out
    assert source.read_bytes() == before
    assert destination.read_bytes() == b"old report"
