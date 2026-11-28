"""Outside-Blender runner for the Smart Remesh auto-remesh tool.

Standard library only. It builds a job document, launches Blender in
background mode so it executes ``driver.py`` inside the add-on's host, enforces
a hard timeout on its own process tree, and always leaves a ``result.json``
and a ``blender.log`` in the output directory.

On Windows the child is contained in a Job Object with
``JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE`` so a descendant cannot outlive the
parent, even if the parent exited before the timeout fired. On POSIX the child
starts a new session and the whole process group is signalled, including after
the group leader has already exited.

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

PROFILE_ENV_VARS = (
    "BLENDER_USER_RESOURCES",
    "BLENDER_USER_EXTENSIONS",
    "BLENDER_USER_CONFIG",
    "BLENDER_USER_SCRIPTS",
    "BLENDER_USER_DATAFILES",
)
OUTPUT_FILES = ("result.glb", "result.json", "job.json", "blender.log")

_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000
_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_PROCESS_TERMINATE = 0x0001
_PROCESS_SET_QUOTA = 0x0100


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
    is requested. Every other ``BLENDER_USER_*`` override is dropped from the
    child copy in that case, because Blender 5.1 prefers
    ``BLENDER_USER_EXTENSIONS`` (and friends) over the resources directory. The
    caller's environment (``base`` or ``os.environ``) is copied and never
    mutated.
    """

    env = dict(base if base is not None else os.environ)
    if profile_dir:
        for name in PROFILE_ENV_VARS:
            env.pop(name, None)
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


def _safe_write_json(path, value):
    """Write ``value`` but never raise; return whether it was written."""

    try:
        _write_json(path, value)
        return True
    except OSError:
        return False


def _load_json(path):
    try:
        with open(path, "r", encoding="utf-8") as stream:
            value = json.load(stream)
    except (OSError, ValueError):
        return None
    return value if isinstance(value, dict) else None


def _job_limit_information(ctypes):
    """Define the ``JOBOBJECT_EXTENDED_LIMIT_INFORMATION`` layout."""

    class LargeInteger(ctypes.Structure):
        _fields_ = [("QuadPart", ctypes.c_longlong)]

    class IoCounters(ctypes.Structure):
        _fields_ = [
            ("ReadOperationCount", ctypes.c_ulonglong),
            ("WriteOperationCount", ctypes.c_ulonglong),
            ("OtherOperationCount", ctypes.c_ulonglong),
            ("ReadTransferCount", ctypes.c_ulonglong),
            ("WriteTransferCount", ctypes.c_ulonglong),
            ("OtherTransferCount", ctypes.c_ulonglong),
        ]

    class BasicLimitInformation(ctypes.Structure):
        _fields_ = [
            ("PerProcessUserTimeLimit", LargeInteger),
            ("PerJobUserTimeLimit", LargeInteger),
            ("LimitFlags", ctypes.c_uint32),
            ("MinimumWorkingSetSize", ctypes.c_size_t),
            ("MaximumWorkingSetSize", ctypes.c_size_t),
            ("ActiveProcessLimit", ctypes.c_uint32),
            ("Affinity", ctypes.c_size_t),
            ("PriorityClass", ctypes.c_uint32),
            ("SchedulingClass", ctypes.c_uint32),
        ]

    class ExtendedLimitInformation(ctypes.Structure):
        _fields_ = [
            ("BasicLimitInformation", BasicLimitInformation),
            ("IoInfo", IoCounters),
            ("ProcessMemoryLimit", ctypes.c_size_t),
            ("JobMemoryLimit", ctypes.c_size_t),
            ("PeakProcessMemoryUsed", ctypes.c_size_t),
            ("PeakJobMemoryUsed", ctypes.c_size_t),
        ]

    return ExtendedLimitInformation


def _create_job_object(process):
    """Assign ``process`` to a kill-on-close Job Object; return it or ``None``."""

    if os.name != "nt" or process is None:
        return None
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return None
    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateJobObjectW.restype = wintypes.HANDLE
        kernel32.CreateJobObjectW.argtypes = [
            ctypes.c_void_p,
            wintypes.LPCWSTR,
        ]
        kernel32.SetInformationJobObject.restype = wintypes.BOOL
        kernel32.SetInformationJobObject.argtypes = [
            wintypes.HANDLE,
            ctypes.c_int,
            ctypes.c_void_p,
            wintypes.DWORD,
        ]
        kernel32.AssignProcessToJobObject.restype = wintypes.BOOL
        kernel32.AssignProcessToJobObject.argtypes = [
            wintypes.HANDLE,
            wintypes.HANDLE,
        ]
        kernel32.OpenProcess.restype = wintypes.HANDLE
        kernel32.OpenProcess.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
        kernel32.TerminateJobObject.restype = wintypes.BOOL
        kernel32.TerminateJobObject.argtypes = [wintypes.HANDLE, wintypes.UINT]

        job = kernel32.CreateJobObjectW(None, None)
        if not job:
            return None
        information_type = _job_limit_information(ctypes)
        information = information_type()
        information.BasicLimitInformation.LimitFlags = (
            _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
        )
        configured = kernel32.SetInformationJobObject(
            job,
            _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
            ctypes.byref(information),
            ctypes.sizeof(information),
        )
        if not configured:
            kernel32.CloseHandle(job)
            return None
        process_handle = kernel32.OpenProcess(
            _PROCESS_TERMINATE | _PROCESS_SET_QUOTA, False, int(process.pid)
        )
        if not process_handle:
            kernel32.CloseHandle(job)
            return None
        try:
            assigned = kernel32.AssignProcessToJobObject(job, process_handle)
        finally:
            kernel32.CloseHandle(process_handle)
        if not assigned:
            kernel32.CloseHandle(job)
            return None
        return (kernel32, job)
    except Exception:
        return None


def _terminate_job_object(job_object):
    if not job_object:
        return
    kernel32, handle = job_object
    try:
        kernel32.TerminateJobObject(handle, 1)
    except Exception:
        pass


def _close_job_object(job_object):
    """Closing a kill-on-close job reaps any surviving descendant."""

    if not job_object:
        return
    kernel32, handle = job_object
    try:
        kernel32.CloseHandle(handle)
    except Exception:
        pass


def _kill_windows_fallback(process):
    """Fallback tree kill used only when the Job Object could not be built."""

    if process is None:
        return
    succeeded = False
    try:
        completed = subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            capture_output=True,
            check=False,
        )
        succeeded = completed.returncode == 0
    except OSError:
        succeeded = False
    if not succeeded:
        try:
            if process.poll() is None:
                process.kill()
        except OSError:
            pass


def _kill_process_group(process):
    """Signal the child's own session/group, even if the leader already exited."""

    if process is None:
        return
    try:
        group = os.getpgid(process.pid)
    except OSError:
        # The leader is gone; its pid still names the group survivors join.
        group = process.pid
    try:
        os.killpg(group, signal.SIGKILL)
    except OSError:
        try:
            if process.poll() is None:
                process.kill()
        except OSError:
            pass


def _kill_tree(process, job_object=None):
    """Kill only ``process`` and the descendants it created."""

    if os.name == "nt":
        if job_object is not None:
            _terminate_job_object(job_object)
        else:
            _kill_windows_fallback(process)
        return
    _kill_process_group(process)


def _contain_tree(process, job_object):
    """Best-effort containment on every exit path, including KeyboardInterrupt."""

    _kill_tree(process, job_object)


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
    _safe_write_json(result_path, result)
    return exit_code


def _same_path(left, right):
    try:
        return os.path.normcase(os.path.realpath(left)) == os.path.normcase(
            os.path.realpath(right)
        )
    except OSError:
        return False


def _input_output_conflict(input_path, out_dir):
    """Return a message when the input path is also an output, else ``None``."""

    input_real = os.path.realpath(os.path.abspath(input_path))
    out_real = os.path.realpath(os.path.abspath(out_dir))
    try:
        common = os.path.commonpath([
            os.path.normcase(input_real),
            os.path.normcase(out_real),
        ])
    except ValueError:
        common = None
    if common and common == os.path.normcase(out_real):
        return "input file lives inside the output directory"
    for name in OUTPUT_FILES:
        if _same_path(input_real, os.path.join(out_real, name)):
            return "input file collides with output %s" % (name,)
    return None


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

    conflict = _input_output_conflict(job["input"], out_dir)
    if conflict is not None:
        if _same_path(job["input"], result_path):
            # Writing the error result would itself overwrite the input.
            return 2
        return _fail(job, result_path, conflict)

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

    log_path = os.path.join(out_dir, "blender.log")
    try:
        job_path = write_job(os.path.join(out_dir, "job.json"), job)
        command = build_command(blender_parts, real_driver, job_path)
        env = build_env(profile_dir, base_env)
    except OSError as error:
        return _fail(
            job,
            result_path,
            "cannot prepare the job: %s" % (error,),
            code="IO_ERROR",
        )
    except (TypeError, ValueError) as error:
        return _fail(
            job, result_path, "invalid job parameters: %s" % (error,)
        )

    try:
        log = open(log_path, "wb")
    except OSError as error:
        return _fail(
            job,
            result_path,
            "cannot open the Blender log: %s" % (error,),
            code="IO_ERROR",
        )

    timed_out = False
    process = None
    job_object = None
    try:
        with log:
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
                _safe_write_json(result_path, result)
                return 4

            job_object = _create_job_object(process)
            try:
                process.wait(timeout=job["timeout"])
            except subprocess.TimeoutExpired:
                timed_out = True
                _kill_tree(process, job_object)
                try:
                    process.wait(timeout=30)
                except subprocess.TimeoutExpired:
                    pass
            finally:
                _contain_tree(process, job_object)
    finally:
        _close_job_object(job_object)

    loaded = _load_json(result_path)

    if timed_out:
        result = loaded or _base_result(job)
        result["status"] = "timeout"
        result["timeout_seconds"] = job["timeout"]
        if process is not None:
            result["blender_pid"] = process.pid
        result.setdefault("files", {})["blender_log"] = log_path
        _safe_write_json(result_path, result)
        return 3

    returncode = process.returncode
    if returncode == 0 and loaded is not None and loaded.get("status") == "ok":
        return 0

    result = loaded if loaded is not None else _base_result(job)
    result["status"] = "error"
    error = result.get("error")
    if not isinstance(error, dict):
        error = {}
        result["error"] = error
    error.setdefault("type", "DriverError")
    error.setdefault("code", "DRIVER_FAILED")
    if returncode != 0:
        error.setdefault(
            "message",
            "Blender exited with code %s without a successful result"
            % (returncode,),
        )
    else:
        error.setdefault(
            "message",
            "Blender exited with code 0 without a successful result",
        )
    error["exit_code"] = returncode
    result.setdefault("files", {})["blender_log"] = log_path
    _safe_write_json(result_path, result)
    return _exit_for_result(result, returncode)
