"""Regression tests for the Sol round 1 findings on the open backend."""

import os
import sys

import pytest

from dayz_auto_remesh import engine_pins, proctree, runner
from dayz_auto_remesh.open_backend import calibrate as calibrate_module
from dayz_auto_remesh.open_backend.engine import EngineAttempt


def test_budget_caps_the_attempt_in_flight_and_flags_exhaustion():
    now = [0.0]
    seen = []

    def engine(crease, faces, remaining=None):
        seen.append(remaining)
        now[0] += 119.0
        return EngineAttempt("ok", 119.0, faces)

    result = calibrate_module.calibrate(
        5000, [30], engine, lambda _attempt: 0.0,
        budget_seconds=1.0, clock=lambda: now[0],
    )
    assert seen == [1.0]
    assert result.budget_exhausted is True


def test_two_argument_engines_still_work():
    def engine(crease, faces):
        return EngineAttempt("ok", 0.1, faces)

    result = calibrate_module.calibrate(
        1000, [30], engine, lambda _attempt: 0.0, budget_seconds=None,
    )
    assert result.chosen is not None


def test_explicit_sha_is_checked_against_the_cache_engine(tmp_path, monkeypatch):
    exe = tmp_path / "Instant Meshes.exe"
    exe.write_bytes(b"engine bytes")
    actual = engine_pins.sha256_file(str(exe))
    monkeypatch.setattr(engine_pins, "installed_engine_path", lambda: str(exe))
    monkeypatch.setattr(
        engine_pins, "read_engine_json", lambda _path: {"binary_sha256": actual}
    )
    info, code, _message = runner._resolve_engine(None, "0" * 64)
    assert info is None and code == "ENGINE_HASH_MISMATCH"
    info, code, _message = runner._resolve_engine(None, actual.upper())
    assert code is None and info["engine_sha256"] == actual


@pytest.mark.skipif(os.name == "nt", reason="POSIX process-group behaviour")
def test_engine_launch_shares_the_callers_group_on_posix(tmp_path):
    process, job, containment = proctree.launch_contained(
        [sys.executable, "-c", "import os,time; time.sleep(30)"],
        share_group=True,
    )
    try:
        assert containment == "inherited-group" and job is None
        assert os.getpgid(process.pid) == os.getpgid(0)
    finally:
        proctree.kill_attempt(process, job, containment)
        process.wait(timeout=5)
    assert process.poll() is not None


def test_engine_launch_is_reaped_with_share_group_on_any_platform():
    process, job, containment = proctree.launch_contained(
        [sys.executable, "-c", "import time; time.sleep(30)"],
        share_group=True,
    )
    proctree.kill_attempt(process, job, containment)
    try:
        process.wait(timeout=10)
    finally:
        proctree.contain_attempt(process, job, containment)
        proctree.close_job_object(job)
    assert process.poll() is not None
