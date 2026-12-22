import subprocess
import sys

from dayz_auto_remesh.open_backend import engine

from _support import pid_alive, wait_dead


FAKE_ENGINE = r"""
import os
import sys

args = sys.argv[1:]


def value(flag, default=None):
    return args[args.index(flag) + 1] if flag in args else default


out = value("-o")
faces = int(value("-f", "0"))
with open(out, "w", encoding="utf-8") as stream:
    for index in range(faces):
        base = index * 4 + 1
        stream.write("f %d %d %d %d\n" % (base, base + 1, base + 2, base + 3))
"""


HANGING_ENGINE = r"""
import os
import subprocess
import sys
import time

args = sys.argv[1:]
out = args[args.index("-o") + 1]
child = subprocess.Popen(
    [sys.executable, "-c", "import time; time.sleep(120)"]
)
with open(
    os.path.join(os.path.dirname(out), "engine_grandchild_pid.txt"), "w"
) as stream:
    stream.write(str(child.pid))
time.sleep(120)
"""


def _script(tmp_path, name, source):
    path = tmp_path / name
    path.write_text(source, encoding="utf-8")
    return path


def test_run_engine_counts_faces_written_by_the_process(tmp_path):
    script = _script(tmp_path, "fake_engine.py", FAKE_ENGINE)
    out = tmp_path / "out.obj"
    attempt = engine.run_engine(
        [sys.executable, str(script)],
        str(tmp_path / "in.obj"),
        str(out),
        30,
        4,
        37,
        10,
    )

    assert attempt.status == "ok"
    assert attempt.faces == 37
    assert attempt.returncode == 0
    assert out.is_file()


def test_obj_parser_counts_quads_and_triangles(tmp_path):
    path = tmp_path / "mesh.obj"
    path.write_text(
        "v 0 0 0\n"
        "v 1 0 0\n"
        "v 1 1 0\n"
        "v 0 1 0\n"
        "f 1 2 3 4\n"
        "f 1 2 3\n"
        "f 2/1 3/2 4/3\n",
        encoding="utf-8",
    )
    assert engine.obj_face_count(str(path)) == 3


def test_timeout_kills_the_engine_tree_and_leaves_foreign_processes(
    tmp_path,
):
    script = _script(tmp_path, "hang_engine.py", HANGING_ENGINE)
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
        pid_path = tmp_path / "engine_grandchild_pid.txt"
        assert pid_path.is_file()
        pid = int(pid_path.read_text(encoding="utf-8"))
        assert wait_dead(pid)
        assert not pid_alive(pid)
        assert unrelated.poll() is None
    finally:
        unrelated.kill()
        try:
            unrelated.wait(timeout=10)
        except subprocess.TimeoutExpired:
            pass


def test_a_missing_engine_is_an_error_not_an_exception(tmp_path):
    attempt = engine.run_engine(
        str(tmp_path / "no-such-engine"),
        str(tmp_path / "in.obj"),
        str(tmp_path / "out.obj"),
        30,
        4,
        100,
        1,
    )
    assert attempt.status == "error"
    assert attempt.faces == 0
