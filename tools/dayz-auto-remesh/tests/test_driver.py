import json
import os

import pytest

from dayz_auto_remesh import driver


def test_guard_rejects_input_that_is_an_output_file(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = out_dir / "result.glb"
    source.write_bytes(b"glTF")
    with pytest.raises(driver.InputConflictError):
        driver._guard_input_output(str(source), str(out_dir))


def test_guard_rejects_input_inside_the_output_directory(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = out_dir / "model.glb"
    source.write_bytes(b"glTF")
    with pytest.raises(ValueError):
        driver._guard_input_output(str(source), str(out_dir))


def test_guard_accepts_a_separate_input(tmp_path):
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    driver._guard_input_output(str(source), str(tmp_path / "out"))


def test_guard_rejects_a_hard_link_to_result_glb(tmp_path):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    try:
        os.link(str(source), str(out_dir / "result.glb"))
    except (OSError, NotImplementedError, AttributeError):
        pytest.skip("this filesystem cannot create hard links")

    with pytest.raises(driver.InputConflictError):
        driver._guard_input_output(str(source), str(out_dir))
    assert source.read_bytes() == b"glTF"


def test_result_is_written_atomically(tmp_path):
    path = tmp_path / "result.json"
    driver._write_result(str(path), {"schema_version": "x", "status": "ok"})
    assert json.loads(path.read_text(encoding="utf-8")) == {
        "schema_version": "x",
        "status": "ok",
    }
    assert [item.name for item in tmp_path.iterdir()] == ["result.json"]
