import json
import subprocess
import sys

from dayz_auto_remesh import runner

from _support import pid_alive, wait_dead


FAKE_BLENDER_HANG = r"""
import os
import subprocess
import sys
import time

job = sys.argv[1]
grandchild = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(120)"]
)
with open(
    os.path.join(os.path.dirname(job), "grandchild_pid.txt"), "w"
) as stream:
    stream.write(str(grandchild.pid))
time.sleep(120)
"""


FAKE_BLENDER_EXITS_BEFORE_TIMEOUT = r"""
import os
import subprocess
import sys
import time

job = sys.argv[1]
grandchild = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(120)"]
)
with open(
    os.path.join(os.path.dirname(job), "grandchild_pid.txt"), "w"
) as stream:
    stream.write(str(grandchild.pid))
time.sleep(1.0)
sys.exit(0)
"""


def _prepare(tmp_path, script, monkeypatch):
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


def _read_pid(out_dir, name="grandchild_pid.txt"):
    path = out_dir / name
    assert path.is_file(), "the fake Blender did not record its descendant"
    return int(path.read_text(encoding="utf-8"))


def test_timeout_kills_the_child_tree_and_leaves_foreign_processes(
    tmp_path, monkeypatch
):
    out_dir, source = _prepare(tmp_path, FAKE_BLENDER_HANG, monkeypatch)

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
        assert isinstance(result["blender_pid"], int)
        assert (out_dir / "blender.log").is_file()

        grandchild_pid = _read_pid(out_dir)
        assert wait_dead(grandchild_pid)

        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        try:
            unrelated.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass


def test_timeout_contains_a_grandchild_spawned_immediately(
    tmp_path, monkeypatch
):
    """The descendant exists before any post-``Popen`` assignment could run.

    The fake Blender spawns the grandchild as its very first action and only
    then records the pid. Repeating the scenario exposes the race instead of
    trusting one lucky timing.
    """

    for iteration in range(5):
        case = tmp_path / ("case-%d" % iteration)
        case.mkdir()
        out_dir, source = _prepare(case, FAKE_BLENDER_HANG, monkeypatch)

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
        assert result["containment"] in (
            "job-object",
            "taskkill-fallback",
            "process-group",
        )

        grandchild_pid = _read_pid(out_dir)
        assert wait_dead(grandchild_pid), (
            "iteration %d: grandchild %d survived the timeout"
            % (iteration, grandchild_pid)
        )


def test_grandchild_dies_when_parent_exits_before_timeout(
    tmp_path, monkeypatch
):
    """The parent exits on its own; ``taskkill /T`` would have no live parent."""

    out_dir, source = _prepare(
        tmp_path, FAKE_BLENDER_EXITS_BEFORE_TIMEOUT, monkeypatch
    )

    unrelated = subprocess.Popen(
        [sys.executable, "-c", "import time; time.sleep(60)"]
    )
    try:
        code = runner.run_job(
            blender=[sys.executable],
            input_path=str(source),
            out_dir=str(out_dir),
            timeout=3,
        )

        assert code == 4
        result = json.loads(
            (out_dir / "result.json").read_text(encoding="utf-8")
        )
        assert result["status"] == "error"

        grandchild_pid = _read_pid(out_dir)
        assert wait_dead(grandchild_pid)
        assert not pid_alive(grandchild_pid)

        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        try:
            unrelated.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass
