import hashlib
import io
import json
import os
import subprocess
import zipfile

import pytest

from dayz_auto_remesh import engine_pins


def _make_zip(members):
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in members.items():
            archive.writestr(name, data)
    return buffer.getvalue()


def _sha(data):
    return hashlib.sha256(data).hexdigest()


def _patched_pins(monkeypatch, **overrides):
    pins = {key: dict(value) for key, value in engine_pins.PINS.items()}
    pins["windows"].update(overrides)
    monkeypatch.setattr(engine_pins, "PINS", pins)
    return pins


def test_pin_table_is_complete_and_well_formed():
    assert set(engine_pins.PLATFORMS) == {"windows", "linux", "macos"}
    for platform in engine_pins.PLATFORMS:
        pin = engine_pins.PINS[platform]
        assert pin["url"].startswith("https://")
        assert engine_pins.HOST in pin["url"]
        assert len(pin["zip_sha256"]) == 64
        int(pin["zip_sha256"], 16)
        assert pin["member"]
        assert not os.path.isabs(pin["member"])


def test_fetch_extracts_only_the_pinned_member(tmp_path, monkeypatch):
    archive = _make_zip({
        "Instant Meshes.exe": b"engine-bytes",
        "README.txt": b"not shipped",
    })
    _patched_pins(monkeypatch, zip_sha256=_sha(archive))
    dest = tmp_path / "engine"

    def opener(url):
        assert url == engine_pins.PINS["windows"]["url"]
        return io.BytesIO(archive)

    binary = engine_pins.fetch_engine("windows", str(dest), opener=opener)

    assert binary.endswith("Instant Meshes.exe")
    assert open(binary, "rb").read() == b"engine-bytes"
    assert not (dest / "README.txt").exists()
    metadata = json.loads(
        (dest / "engine.json").read_text(encoding="utf-8")
    )
    assert metadata["platform"] == "windows"
    assert metadata["zip_sha256"] == _sha(archive)
    assert metadata["binary_sha256"] == _sha(b"engine-bytes")
    assert metadata["url"] == engine_pins.PINS["windows"]["url"]
    assert metadata["fetched_utc"]


def test_fetch_rejects_a_bad_hash_and_writes_nothing(tmp_path, monkeypatch):
    archive = _make_zip({"Instant Meshes.exe": b"engine-bytes"})
    dest = tmp_path / "engine"
    with pytest.raises(engine_pins.EngineFetchError) as raised:
        engine_pins.fetch_engine(
            "windows", str(dest), opener=lambda url: io.BytesIO(archive)
        )
    assert raised.value.code == "ZIP_HASH_MISMATCH"
    assert not dest.exists() or list(dest.iterdir()) == []


@pytest.mark.parametrize("member", ["../evil", "/evil", "C:/evil", "a//b"])
def test_unsafe_member_is_refused(tmp_path, monkeypatch, member):
    archive = _make_zip({member: b"x"})
    _patched_pins(monkeypatch, member=member, zip_sha256=_sha(archive))
    dest = tmp_path / "engine"
    with pytest.raises(engine_pins.EngineFetchError) as raised:
        engine_pins.fetch_engine(
            "windows", str(dest), opener=lambda url: io.BytesIO(archive)
        )
    assert raised.value.code == "MEMBER_UNSAFE"
    assert not (tmp_path / "evil").exists()


def test_fetch_never_executes_the_binary(tmp_path, monkeypatch):
    archive = _make_zip({"Instant Meshes.exe": b"engine-bytes"})
    _patched_pins(monkeypatch, zip_sha256=_sha(archive))

    def bomb(*args, **kwargs):
        raise AssertionError("the fetched binary must never be executed")

    monkeypatch.setattr(subprocess, "Popen", bomb)
    monkeypatch.setattr(os, "system", bomb)

    binary = engine_pins.fetch_engine(
        "windows",
        str(tmp_path / "engine"),
        opener=lambda url: io.BytesIO(archive),
    )
    assert os.path.isfile(binary)


def test_default_engine_dir_is_per_user_cache(tmp_path, monkeypatch):
    monkeypatch.setenv("LOCALAPPDATA", str(tmp_path / "local"))
    path = engine_pins.default_engine_dir("windows")
    assert str(tmp_path / "local") in path
    assert "dayz-auto-remesh" in path


def test_fetch_engine_cli_prints_the_binary_and_exits_0(
    tmp_path, monkeypatch, capsys
):
    from dayz_auto_remesh.__main__ import main

    binary = str(tmp_path / "Instant Meshes.exe")
    monkeypatch.setattr(
        engine_pins,
        "fetch_engine",
        lambda platform=None, dest=None: binary,
    )
    assert main(["fetch-engine", "--platform", "windows"]) == 0
    assert binary in capsys.readouterr().out


def test_fetch_engine_cli_exits_5_on_a_hash_failure(
    tmp_path, monkeypatch, capsys
):
    from dayz_auto_remesh.__main__ import main

    def fail(platform=None, dest=None):
        raise engine_pins.EngineFetchError(
            "ZIP_HASH_MISMATCH", "wrong hash"
        )

    monkeypatch.setattr(engine_pins, "fetch_engine", fail)
    assert main(["fetch-engine", "--platform", "windows"]) == 5
    assert "ZIP_HASH_MISMATCH" in capsys.readouterr().err

