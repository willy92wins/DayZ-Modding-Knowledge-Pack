"""An interrupt between process creation and containment must not leave a child alive."""

import os
import sys

import pytest

from dayz_auto_remesh import runner
from _support import wait_dead


@pytest.mark.skipif(
    os.name != "nt",
    reason="Job Object assign/resume run only on the Windows launch path",
)
@pytest.mark.parametrize("step", ["_assign_process_to_job", "_resume_process"])
def test_keyboard_interrupt_during_launch_leaves_no_child(tmp_path, monkeypatch, step):
    """Windows Job Object path only. POSIX process-group coverage is in
    test_sigint_inside_popen_does_not_orphan_the_child and
    test_deferred_interrupt_kills_descendants_too.
    """
    fake = tmp_path / "fake_blender.py"
    fake.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")

    monkeypatch.setattr(
        runner, "build_command",
        lambda blender, driver, job: [sys.executable, str(fake)],
    )
    launched = []
    real_popen = runner.subprocess.Popen

    def recording_popen(*args, **kwargs):
        child = real_popen(*args, **kwargs)
        launched.append(child)
        return child

    monkeypatch.setattr(runner.subprocess, "Popen", recording_popen)
    if not hasattr(runner, step):
        pytest.skip("%s exists only on the Windows launch path" % step)

    def interrupt(*args, **kwargs):
        raise KeyboardInterrupt()

    monkeypatch.setattr(runner, step, interrupt)
    try:
        with pytest.raises(KeyboardInterrupt):
            runner.run_job([sys.executable], str(source), str(tmp_path / "out"), timeout=30)
        if not launched:
            pytest.skip("launch step was not reached")
        assert wait_dead(launched[0].pid, 5.0)
    finally:
        for child in launched:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)


def test_sigint_inside_popen_does_not_orphan_the_child(tmp_path, monkeypatch):
    """SIGINT delivered while ``Popen`` is still running (child created, handle
    not yet returned) is held, then raised once the child is contained."""
    import signal

    fake = tmp_path / "fake_blender.py"
    fake.write_text("import time\ntime.sleep(60)\n", encoding="utf-8")
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    monkeypatch.setattr(
        runner, "build_command",
        lambda blender, driver, job: [sys.executable, str(fake)],
    )
    launched = []
    real_popen = runner.subprocess.Popen

    def popen_interrupted_late(*args, **kwargs):
        child = real_popen(*args, **kwargs)
        launched.append(child)
        signal.raise_signal(signal.SIGINT)
        return child

    monkeypatch.setattr(runner.subprocess, "Popen", popen_interrupted_late)
    try:
        with pytest.raises(KeyboardInterrupt):
            runner.run_job([sys.executable], str(source), str(tmp_path / "out"), timeout=30)
        assert launched
        assert wait_dead(launched[0].pid, 5.0)
    finally:
        for child in launched:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)


def test_deferred_interrupt_kills_descendants_too(tmp_path, monkeypatch):
    """The cleanup after a deferred interrupt must reap grandchildren, not
    only the direct child (process group on POSIX, Job Object on Windows)."""
    import os
    import signal
    import time

    pid_file = tmp_path / "grandchild.pid"
    fake = tmp_path / "fake_blender.py"
    fake.write_text(
        "import subprocess, sys, time\n"
        "g = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(60)'])\n"
        "open(%r, 'w').write(str(g.pid))\n"
        "time.sleep(60)\n" % str(pid_file),
        encoding="utf-8",
    )
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    monkeypatch.setattr(
        runner, "build_command",
        lambda blender, driver, job: [sys.executable, str(fake)],
    )
    launched = []
    real_popen = runner.subprocess.Popen

    def popen_then_interrupt(*args, **kwargs):
        child = real_popen(*args, **kwargs)
        launched.append(child)
        if os.name != "nt":
            deadline = time.time() + 10
            while not pid_file.exists() and time.time() < deadline:
                time.sleep(0.05)
            time.sleep(0.1)
        signal.raise_signal(signal.SIGINT)
        return child

    monkeypatch.setattr(runner.subprocess, "Popen", popen_then_interrupt)
    try:
        with pytest.raises(KeyboardInterrupt):
            runner.run_job([sys.executable], str(source), str(tmp_path / "out"), timeout=30)
        assert launched and wait_dead(launched[0].pid, 5.0)
        if os.name != "nt":
            assert pid_file.exists()
        deadline = time.time() + 3
        while not pid_file.exists() and time.time() < deadline:
            time.sleep(0.05)
        if pid_file.exists():
            assert wait_dead(int(pid_file.read_text()), 5.0)
    finally:
        for child in launched:
            if child.poll() is None:
                child.kill()
                child.wait(timeout=5)
        if pid_file.exists():
            try:
                os.kill(int(pid_file.read_text()), signal.SIGTERM)
            except OSError:
                pass
