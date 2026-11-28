import json
import os
import subprocess
import sys
import time

from dayz_auto_remesh import runner


FAKE_BLENDER = r"""
import os
import subprocess
import sys
import time

job = sys.argv[1]
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(60)"]
)
with open(os.path.join(os.path.dirname(job), "child_pid.txt"), "w") as stream:
    stream.write(str(child.pid))
time.sleep(60)
"""

STILL_ACTIVE = 259


def _pid_alive(pid):
    if os.name == "nt":
        import ctypes

        handle = ctypes.windll.kernel32.OpenProcess(
            0x1000, False, int(pid)
        )
        if not handle:
            return False
        code = ctypes.c_ulong()
        ok = ctypes.windll.kernel32.GetExitCodeProcess(
            handle, ctypes.byref(code)
        )
        ctypes.windll.kernel32.CloseHandle(handle)
        return bool(ok) and code.value == STILL_ACTIVE
    try:
        os.kill(int(pid), 0)
    except OSError:
        return False
    stat = "/proc/%d/stat" % int(pid)
    if os.path.exists(stat):
        try:
            with open(stat, "r", encoding="utf-8") as stream:
                fields = stream.read().split()
            if len(fields) > 2 and fields[2] == "Z":
                return False
        except OSError:
            pass
    return True


def _wait_dead(pid, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not _pid_alive(pid):
            return True
        time.sleep(0.1)
    return False


def test_timeout_kills_the_child_tree_and_leaves_foreign_processes(
    tmp_path, monkeypatch
):
    out_dir = tmp_path / "out"
    out_dir.mkdir()
    source = tmp_path / "in.glb"
    source.write_bytes(b"glTF")
    fake = tmp_path / "fake_blender.py"
    fake.write_text(FAKE_BLENDER, encoding="utf-8")

    monkeypatch.setattr(
        runner,
        "build_command",
        lambda blender, driver, job: [sys.executable, str(fake), str(job)],
    )

    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"]
    )
    try:
        code = runner.run_job(
            blender=[sys.executable],
            input_path=str(source),
            out_dir=str(out_dir),
            timeout=2,
        )

        assert code == 3
        result = json.loads(
            (out_dir / "result.json").read_text(encoding="utf-8")
        )
        assert result["status"] == "timeout"
        assert result["timeout_seconds"] == 2
        assert (out_dir / "blender.log").is_file()

        pid_file = out_dir / "child_pid.txt"
        assert pid_file.is_file()
        child_pid = int(pid_file.read_text(encoding="utf-8"))
        assert _wait_dead(child_pid)

        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        try:
            unrelated.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
