"""Outside-Blender runner for the Smart Remesh auto-remesh tool.

Standard library only. It builds a job document, launches Blender in
background mode so it executes ``driver.py`` inside the add-on's host, enforces
a hard timeout on its own process tree, and always leaves a ``result.json``
and a ``blender.log`` in the output directory.

Exit codes
----------
0  OK
2  invalid arguments or input
3  timeout
4  driver or Blender failure
5  add-on missing or unexpected version
"""

import json
import os
import shutil
import signal
import subprocess

from . import __version__

SCHEMA_VERSION = "dayz-auto-remesh-result-v1"
JOB_SCHEMA_VERSION = "dayz-auto-remesh-job-v1"
ADDON_MODULE = "bl_ext.user_default.smart_remesh"
EXPECTED_ADDON_VERSION = "3.0.7"

BACKENDS = ("AUTO", "STABLE", "CLOTH")
BAKE_SIZES = (0, 512, 1024, 2048, 4096)
ADDON_ERROR_CODES = ("ADDON_MISSING", "ADDON_VERSION_MISMATCH")


def driver_path():
    return os.path.join(os.path.dirname(os.path.abspath(__file__)), "driver.py")


def _as_sequence(value):
    if isinstance(value, (list, tuple)):
        return [str(item) for item in value]
    return [str(value)]


def _command_exists(executable):
    if not executable:
        return False
    if os.path.isabs(executable) or os.sep in executable:
        return os.path.isfile(executable)
    return shutil.which(executable) is not None


def build_command(blender, driver, job_path):
    """Return the Blender argv that runs ``driver.py`` against ``job_path``.

    ``blender`` is either the executable path or a sequence whose first item is
    the executable (a test harness can use ``[python, fake_blender.py]``).
    Everything after ``--`` is read by the driver from ``sys.argv``.
    """

    parts = _as_sequence(blender)
    return parts + [
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(driver),
        "--",
        str(job_path),
    ]


def build_env(profile_dir=None, base=None):
    """Return a child-only environment mapping.

    ``BLENDER_USER_RESOURCES`` is set only when a disposable profile directory
    is requested. The caller's environment (``base`` or ``os.environ``) is
    copied and never mutated.
    """

    env = dict(base if base is not None else os.environ)
    if profile_dir:
        env["BLENDER_USER_RESOURCES"] = str(profile_dir)
    return env


def write_job(path, job):
    """Write ``job`` as deterministic JSON and return its path."""

    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(job, stream, indent=1, sort_keys=True)
        stream.write("\n")
    return path


def _make_job(input_path, out_dir, target_faces, backend, bake_size, timeout):
    return {
        "schema_version": JOB_SCHEMA_VERSION,
        "tool_version": __version__,
        "input": os.path.abspath(input_path),
        "out_dir": os.path.abspath(out_dir),
        "target_faces": int(target_faces),
        "backend": str(backend),
        "bake_size": int(bake_size),
        "bake_gpu": False,
        "bake_pbr": False,
        "timeout": float(timeout),
        "addon_module": ADDON_MODULE,
        "expected_addon_version": EXPECTED_ADDON_VERSION,
    }


def _base_result(job):
    return {
        "schema_version": SCHEMA_VERSION,
        "status": "error",
        "versions": {
            "tool": job.get("tool_version"),
            "blender": None,
            "addon": None,
            "addon_expected": job.get("expected_addon_version"),
        },
        "parameters": {
            "input": job.get("input"),
            "target_faces": job.get("target_faces"),
            "backend": job.get("backend"),
            "bake_size": job.get("bake_size"),
            "timeout": job.get("timeout"),
        },
        "files": {
            "blender_log": os.path.join(job.get("out_dir", ""), "blender.log"),
        },
    }


def _write_json(path, value):
    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as stream:
        json.dump(value, stream, indent=1, sort_keys=True, default=str)
        stream.write("\n")


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _kill_tree(process):
    """Kill only ``process`` and the descendants it created."""

    if process.poll() is not None:
        return
    if os.name == "nt":
        try:
            subprocess.run(
                ["taskkill", "/PID", str(process.pid), "/T", "/F"],
                capture_output=True,
                check=False,
            )
        except OSError:
            pass
        try:
            process.kill()
        except OSError:
            pass
        return
    try:
        os.killpg(os.getpgid(process.pid), signal.SIGKILL)
    except (OSError, ProcessLookupError):
        try:
            process.kill()
        except OSError:
            pass


def _popen_kwargs():
    if os.name == "nt":
        return {}
    return {"start_new_session": True}


def _error_code(result):
    error = result.get("error") if isinstance(result, dict) else None
    if isinstance(error, dict):
        return error.get("code")
    return None


def _exit_for_result(result, returncode):
    if _error_code(result) in ADDON_ERROR_CODES or returncode == 5:
        return 5
    return 4


def _fail(job, result_path, message, code="INVALID_INPUT", exit_code=2):
    result = _base_result(job)
    result["status"] = "error"
    result["error"] = {
        "type": "RunnerError",
        "code": code,
        "message": message,
    }
    _write_json(result_path, result)
    return exit_code


def run_job(blender, input_path, out_dir, target_faces=5000, backend="AUTO",
            bake_size=0, profile_dir=None, timeout=900, driver=None,
            base_env=None):
    """Run one headless remesh job and return the process exit code."""

    out_dir = os.path.abspath(out_dir)
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        return 2

    job = _make_job(
        input_path, out_dir, target_faces, backend, bake_size, timeout
    )
    result_path = os.path.join(out_dir, "result.json")
    try:
        os.remove(result_path)
    except OSError:
        pass

    if job["target_faces"] <= 0:
        return _fail(job, result_path, "target faces must be positive")
    if job["backend"] not in BACKENDS:
        return _fail(
            job, result_path, "backend must be one of %s" % (BACKENDS,)
        )
    if job["bake_size"] not in BAKE_SIZES:
        return _fail(
            job, result_path, "bake size must be one of %s" % (BAKE_SIZES,)
        )
    if job["timeout"] <= 0:
        return _fail(job, result_path, "timeout must be positive")
    if not os.path.isfile(job["input"]):
        return _fail(job, result_path, "input file does not exist")

    blender_parts = _as_sequence(blender)
    if not blender_parts or not _command_exists(blender_parts[0]):
        return _fail(job, result_path, "Blender executable does not exist")

    real_driver = driver or driver_path()
    if not os.path.isfile(real_driver):
        return _fail(job, result_path, "driver.py does not exist")

    job_path = write_job(os.path.join(out_dir, "job.json"), job)
    command = build_command(blender_parts, real_driver, job_path)
    env = build_env(profile_dir, base_env)
    log_path = os.path.join(out_dir, "blender.log")

    timed_out = False
    with open(log_path, "wb") as log:
        try:
            process = subprocess.Popen(
                command,
                stdout=log,
                stderr=subprocess.STDOUT,
                env=env,
                **_popen_kwargs()
            )
        except OSError as error:
            result = _base_result(job)
            result["status"] = "error"
            result["error"] = {
                "type": "BlenderError",
                "code": "BLENDER_LAUNCH_FAILED",
                "message": str(error),
            }
            _write_json(result_path, result)
            return 4
        try:
            process.wait(timeout=job["timeout"])
        except subprocess.TimeoutExpired:
            timed_out = True
            _kill_tree(process)
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                pass

    loaded = _load_json(result_path)

    if timed_out:
        result = loaded or _base_result(job)
        result["status"] = "timeout"
        result["timeout_seconds"] = job["timeout"]
        result.setdefault("files", {})["blender_log"] = log_path
        _write_json(result_path, result)
        return 3

    returncode = process.returncode
    if returncode == 0 and loaded is not None and loaded.get("status") == "ok":
        return 0

    if loaded is None:
        result = _base_result(job)
        result["status"] = "error"
        result["error"] = {
            "type": "BlenderError",
            "code": "DRIVER_FAILED",
            "message": "Blender exited with code %s and wrote no result"
            % (returncode,),
        }
    else:
        result = loaded
        result.setdefault("status", "error")
    result.setdefault("files", {})["blender_log"] = log_path
    _write_json(result_path, result)
    return _exit_for_result(result, returncode)
