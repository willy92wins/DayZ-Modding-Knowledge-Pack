"""Run one Instant Meshes attempt, contained and time-limited.

Standard library only. One call is one process: a short per-attempt timeout
kills only that process tree (see ``proctree``). The output OBJ is counted with
a minimal parser, so no Blender is needed to know how many faces the engine
produced.
"""

import os
import subprocess
import time
from dataclasses import dataclass

from .. import proctree

STDERR_TAIL_CHARS = 2000
DEFAULT_SMOOTH_ITERS = 4


class EngineError(Exception):
    """A backend failure that must reach ``result.json`` with its own code."""

    def __init__(self, code, message, calibration=None):
        self.code = code
        self.message = message
        self.calibration = calibration
        super().__init__(message)


@dataclass
class EngineAttempt:
    status: str
    seconds: float
    faces: int
    stderr_tail: str = ""
    out_obj: str = None
    returncode: int = None
    command: list = None


def obj_face_count(path):
    """Count ``f`` records in a Wavefront OBJ file (quads and triangles alike)."""

    count = 0
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as stream:
            for line in stream:
                stripped = line.strip()
                if stripped.startswith("f ") or stripped.startswith("f\t"):
                    count += 1
    except OSError:
        return 0
    return count


count_faces = obj_face_count


def _as_command(exe):
    if isinstance(exe, (list, tuple)):
        return [str(item) for item in exe]
    return [str(exe)]


def build_engine_command(exe, in_obj, out_obj, crease, smooth, target_faces,
                         threads=None):
    command = _as_command(exe) + [
        str(in_obj),
        "-o",
        str(out_obj),
        "-c",
        str(crease),
        "-S",
        str(smooth),
        "-f",
        str(int(target_faces)),
        "-d",
    ]
    if threads is not None:
        command.extend(["-t", str(int(threads))])
    return command


def _tail(value):
    if not value:
        return ""
    if isinstance(value, bytes):
        value = value.decode("utf-8", "replace")
    return value[-STDERR_TAIL_CHARS:]


def run_engine(exe, in_obj, out_obj, crease, smooth, target_faces, timeout,
               threads=None):
    """Run the engine once and return an :class:`EngineAttempt`.

    ``status`` is ``"ok"`` only when the process exited 0 and its output OBJ
    exists with at least one face. A timeout kills this process tree before
    returning. A command that cannot start is ``"error"``.
    """

    command = build_engine_command(
        exe, in_obj, out_obj, crease, smooth, target_faces, threads
    )
    try:
        os.remove(out_obj)
    except OSError:
        pass

    start = time.perf_counter()
    try:
        process, job_object, containment = proctree.launch_contained(
            command,
            share_group=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
    except OSError as error:
        return EngineAttempt(
            status="error",
            seconds=round(time.perf_counter() - start, 3),
            faces=0,
            stderr_tail=str(error),
            out_obj=out_obj,
            command=command,
        )

    timed_out = False
    stdout = b""
    stderr = b""
    try:
        try:
            stdout, stderr = process.communicate(timeout=timeout)
        except subprocess.TimeoutExpired:
            timed_out = True
            proctree.kill_attempt(process, job_object, containment)
            try:
                stdout, stderr = process.communicate(timeout=10)
            except subprocess.TimeoutExpired:
                stdout, stderr = b"", b""
    finally:
        proctree.contain_attempt(process, job_object, containment)
        proctree.close_job_object(job_object)

    seconds = round(time.perf_counter() - start, 3)
    faces = obj_face_count(out_obj) if os.path.isfile(out_obj) else 0
    if timed_out:
        status = "timeout"
    elif process.returncode == 0 and faces > 0:
        status = "ok"
    else:
        status = "error"

    return EngineAttempt(
        status=status,
        seconds=seconds,
        faces=faces,
        stderr_tail=_tail(stderr) or _tail(stdout),
        out_obj=out_obj,
        returncode=process.returncode,
        command=command,
    )
