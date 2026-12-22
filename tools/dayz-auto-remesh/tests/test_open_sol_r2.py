"""Sol round 2 P1 regressions for the open backend (one test per finding)."""

import os
import subprocess
import sys

import pytest

from dayz_auto_remesh import runner
from dayz_auto_remesh.__main__ import main
from dayz_auto_remesh.open_backend import calibrate as calibrate_module
from dayz_auto_remesh.open_backend import engine
from dayz_auto_remesh.open_backend.engine import EngineAttempt

from _support import pid_alive, wait_dead
from test_cli_backend import _args, _fake


ESCAPED_GRANDCHILD = r"""
import os
import subprocess
import sys
import time

args = sys.argv[1:]
out = args[args.index("-o") + 1]
kwargs = {}
if os.name == "nt":
    kwargs["creationflags"] = subprocess.CREATE_NEW_PROCESS_GROUP
else:
    kwargs["start_new_session"] = True
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(120)"],
    **kwargs
)
with open(
    os.path.join(os.path.dirname(out), "engine_grandchild_pid.txt"), "w"
) as stream:
    stream.write(str(child.pid))
time.sleep(120)
"""


def test_timeout_kills_a_grandchild_that_left_the_process_group(tmp_path):
    script = tmp_path / "escape.py"
    script.write_text(ESCAPED_GRANDCHILD, encoding="utf-8")
    out = tmp_path / "out.obj"
    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"]
    )
    try:
        attempt = engine.run_engine(
            [sys.executable, str(script)],
            str(tmp_path / "in.obj"),
            str(out),
            30,
            4,
            100,
            2,
        )
        assert attempt.status == "timeout"
        pid = int((tmp_path / "engine_grandchild_pid.txt").read_text(encoding="utf-8"))
        assert wait_dead(pid)
        assert not pid_alive(pid)
        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        try:
            unrelated.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass


def test_budget_does_not_overshoot_a_later_attempt():
    now = [0.0]
    seen = []

    def eng(crease, faces, remaining=None):
        seen.append(remaining)
        now[0] += 0.9
        return EngineAttempt("ok", 0.9, faces)

    result = calibrate_module.calibrate(
        5000, [30, 45], eng, lambda _attempt: 0.0,
        budget_seconds=1.0, clock=lambda: now[0], max_attempts=1,
    )
    assert seen[0] == 1.0
    assert len(seen) == 2
    assert seen[1] == pytest.approx(0.1)
    assert result.budget_exhausted is True

    now2 = [0.0]
    seen2 = []

    def eng2(crease, faces, remaining=None):
        seen2.append(remaining)
        now2[0] += 1.0
        return EngineAttempt("ok", 1.0, faces)

    result2 = calibrate_module.calibrate(
        5000, [30, 45], eng2, lambda _attempt: 0.0,
        budget_seconds=1.0, clock=lambda: now2[0], max_attempts=1,
    )
    assert seen2 == [1.0]
    assert result2.budget_exhausted is True


def test_empty_engine_sha256_is_an_explicit_error(tmp_path, monkeypatch):
    info, code, message = runner._resolve_engine(sys.executable, "")
    assert info is None
    assert code == "ENGINE_HASH_INVALID"
    assert "empty" in message.lower()

    info, code, message = runner._resolve_engine(sys.executable, "   ")
    assert info is None and code == "ENGINE_HASH_INVALID"

    out_dir, source = _fake(tmp_path, monkeypatch)
    exit_code = main(
        _args(out_dir, source)
        + [
            "--backend", "open",
            "--engine", sys.executable,
            "--engine-sha256", "",
        ]
    )
    assert exit_code == 5
    text = (out_dir / "result.json").read_text(encoding="utf-8")
    assert "ENGINE_HASH_INVALID" in text
    assert "empty" in text.lower()
