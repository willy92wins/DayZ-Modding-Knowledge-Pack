"""Outside-Blender runner for dayz-auto-remesh.

Standard library only. It builds a job document, launches Blender in
background mode so it executes ``driver.py`` inside Blender, enforces a hard
timeout on its own process tree, and always leaves a ``result.json`` and a
``blender.log`` in the output directory.

Process-tree containment (Job Object on Windows, process group on POSIX) is
reused by the open backend's engine calls through ``proctree.py``.

Exit codes
----------
0  OK
2  invalid arguments or input
3  timeout
4  driver, Blender or engine failure
5  add-on missing/unexpected, or open engine missing/bad hash
"""

import contextlib
import json
import os
import shutil
import signal
import subprocess
import tempfile

from . import __version__, engine_pins

SCHEMA_VERSION = "dayz-auto-remesh-result-v1"
JOB_SCHEMA_VERSION = "dayz-auto-remesh-job-v1"
ADDON_MODULE = "bl_ext.user_default.smart_remesh"
EXPECTED_ADDON_VERSION = "3.0.7"

BACKENDS = ("smartremesh", "open")
SR_MODES = ("AUTO", "STABLE", "CLOTH")
LEGACY_BACKENDS = SR_MODES
BAKE_SIZES = (0, 512, 1024, 2048, 4096)
UV_MODES = ("auto", "keep", "new", "none")
SOLID_MODES = ("auto", "off", "force")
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
_CREATE_SUSPENDED = 0x00000004
_THREAD_SUSPEND_RESUME = 0x0002
_TH32CS_SNAPTHREAD = 0x00000004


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
    """Write ``job`` as deterministic JSON and return its path.

    The write lands through an exclusive temp file and ``os.replace`` so a
    pre-existing hard link at ``path`` is replaced, never written through.
    """

    _write_json(path, job)
    return path


def _make_job(input_path, out_dir, target_faces, backend, bake_size, timeout,
              sr_mode="AUTO", extras=None):
    job = {
        "schema_version": JOB_SCHEMA_VERSION,
        "tool_version": __version__,
        "input": os.path.abspath(input_path),
        "out_dir": os.path.abspath(out_dir),
        "target_faces": int(target_faces),
        "backend": str(backend),
        "sr_mode": str(sr_mode),
        "bake_size": int(bake_size),
        "bake_gpu": False,
        "bake_pbr": False,
        "timeout": float(timeout),
        "addon_module": ADDON_MODULE,
        "expected_addon_version": EXPECTED_ADDON_VERSION,
    }
    if extras:
        job.update(extras)
    return job


def _normalise_backend(backend, sr_mode):
    """Map the obsolete add-on modes onto ``smartremesh`` + that mode."""

    value = str(backend)
    if value in LEGACY_BACKENDS:
        return "smartremesh", value
    return value, sr_mode


def _resolve_engine(path, expected_sha):
    """Return ``(info, error_code, message)`` for the open backend engine.

    ``info`` carries the absolute path, the measured sha256 and whether the
    hash was pinned. The default (no ``--engine``) path is looked up in the
    fetch-engine cache and verified against the ``engine.json`` written by
    ``fetch-engine``; a manual ``--engine`` without ``--engine-sha256`` is
    recorded as unpinned.
    """

    if expected_sha is not None and not str(expected_sha).strip():
        return None, "ENGINE_HASH_INVALID", (
            "--engine-sha256 is empty; pass a 64-character hex digest "
            "or omit the option"
        )

    if path is None:
        candidate = engine_pins.installed_engine_path()
        if not os.path.isfile(candidate):
            return None, "ENGINE_MISSING", (
                "Instant Meshes is not installed in the fetch-engine cache; "
                "run `python -m dayz_auto_remesh fetch-engine` or pass --engine"
            )
        metadata = engine_pins.read_engine_json(candidate)
        if metadata is None:
            return None, "ENGINE_MISSING", (
                "the fetch-engine cache has no engine.json; re-run "
                "`python -m dayz_auto_remesh fetch-engine`"
            )
        expected = metadata.get("binary_sha256")
        if not expected:
            return None, "ENGINE_MISSING", (
                "the fetch-engine cache engine.json has no binary_sha256; "
                "re-run `python -m dayz_auto_remesh fetch-engine`"
            )
        pinned = True
        if expected_sha:
            explicit = str(expected_sha).lower()
            if explicit != str(expected).lower():
                return None, "ENGINE_HASH_MISMATCH", (
                    "--engine-sha256 %s does not match the fetched engine "
                    "recorded in engine.json (%s)" % (expected_sha, expected)
                )
    else:
        candidate = os.path.abspath(path)
        if not os.path.isfile(candidate):
            return None, "ENGINE_MISSING", (
                "engine executable does not exist: %s" % (candidate,)
            )
        expected = expected_sha
        pinned = bool(expected_sha)

    try:
        actual = engine_pins.sha256_file(candidate)
    except OSError as error:
        return None, "ENGINE_MISSING", (
            "cannot read the engine executable: %s" % (error,)
        )
    if expected and actual.lower() != str(expected).lower():
        return None, "ENGINE_HASH_MISMATCH", (
            "engine sha256 %s does not match the pinned %s"
            % (actual, expected)
        )
    return {
        "engine": candidate,
        "engine_sha256": actual,
        "engine_pinned": pinned,
        "engine_name": "Instant Meshes",
    }, None, None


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
    """Write JSON atomically through an exclusive sibling temp file.

    The temp file is created with ``O_EXCL`` and only then moved over ``path``
    with ``os.replace``. A hard link at ``path`` is therefore unlinked at the
    directory-entry level; the other link (possibly the input file) keeps its
    own inode and data.
    """

    directory = os.path.dirname(os.path.abspath(path))
    if directory:
        os.makedirs(directory, exist_ok=True)
    handle, temporary = tempfile.mkstemp(
        prefix=".%s." % (os.path.basename(path),),
        suffix=".tmp",
        dir=directory or None,
    )
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as stream:
            json.dump(value, stream, indent=1, sort_keys=True, default=str)
            stream.write("\n")
        os.replace(temporary, path)
    except BaseException:
        try:
            os.unlink(temporary)
        except OSError:
            pass
        raise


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


def _create_kill_on_close_job():
    """Create a kill-on-close Job Object before launch; return it or ``None``.

    ``None`` means the Job Object could not be built: the Windows launch
    then uses ``taskkill /T`` as a best-effort fallback, which can miss a
    descendant that leaves the tree. This is not a hard failure.
    """

    if os.name != "nt":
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
        return (kernel32, job)
    except Exception:
        return None


@contextlib.contextmanager
def _defer_interrupts():
    """Hold SIGINT (and SIGBREAK) until the child is launched and contained.

    A KeyboardInterrupt delivered inside ``Popen`` or between process creation
    and Job Object assignment would leave the child alive and unowned. The
    signal is recorded here and re-raised as ``KeyboardInterrupt`` on exit,
    when the caller's cleanup (``except BaseException``) can reap the child.
    Off the main thread signals cannot be hooked and this does nothing.
    """
    names = ("SIGINT", "SIGBREAK")
    previous = {}
    pending = []

    def _hold(signum, frame):
        pending.append(signum)

    try:
        for name in names:
            signum = getattr(signal, name, None)
            if signum is not None:
                previous[signum] = signal.signal(signum, _hold)
    except ValueError:
        pass
    try:
        yield
    finally:
        for signum, handler in previous.items():
            try:
                signal.signal(signum, handler)
            except (ValueError, OSError, TypeError):
                pass
    if pending:
        raise KeyboardInterrupt()



def _assign_process_to_job(job_object, process):
    """Assign an already-suspended ``process`` to the job; return success."""

    if not job_object or process is None:
        return False
    kernel32, job = job_object
    try:
        assigned = kernel32.AssignProcessToJobObject(
            job, int(process._handle)
        )
    except Exception:
        return False
    return bool(assigned)


def _resume_primary_thread(process):
    """Resume ``process`` through a Toolhelp32 snapshot (ntdll fallback)."""

    try:
        import ctypes
        from ctypes import wintypes
    except Exception:
        return False

    class ThreadEntry32(ctypes.Structure):
        _fields_ = [
            ("dwSize", wintypes.DWORD),
            ("cntUsage", wintypes.DWORD),
            ("th32ThreadID", wintypes.DWORD),
            ("th32OwnerProcessID", wintypes.DWORD),
            ("tpBasePri", ctypes.c_long),
            ("tpDeltaPri", ctypes.c_long),
            ("dwFlags", wintypes.DWORD),
        ]

    try:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        kernel32.CreateToolhelp32Snapshot.argtypes = [
            wintypes.DWORD,
            wintypes.DWORD,
        ]
        kernel32.Thread32First.restype = wintypes.BOOL
        kernel32.Thread32First.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ThreadEntry32),
        ]
        kernel32.Thread32Next.restype = wintypes.BOOL
        kernel32.Thread32Next.argtypes = [
            wintypes.HANDLE,
            ctypes.POINTER(ThreadEntry32),
        ]
        kernel32.OpenThread.restype = wintypes.HANDLE
        kernel32.OpenThread.argtypes = [
            wintypes.DWORD,
            wintypes.BOOL,
            wintypes.DWORD,
        ]
        kernel32.ResumeThread.restype = wintypes.DWORD
        kernel32.ResumeThread.argtypes = [wintypes.HANDLE]
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle.argtypes = [wintypes.HANDLE]

        snapshot = kernel32.CreateToolhelp32Snapshot(_TH32CS_SNAPTHREAD, 0)
        if not snapshot:
            return False
        resumed = False
        try:
            entry = ThreadEntry32()
            entry.dwSize = ctypes.sizeof(ThreadEntry32)
            found = kernel32.Thread32First(snapshot, ctypes.byref(entry))
            while found:
                if int(entry.th32OwnerProcessID) == int(process.pid):
                    thread = kernel32.OpenThread(
                        _THREAD_SUSPEND_RESUME, False, entry.th32ThreadID
                    )
                    if thread:
                        try:
                            if kernel32.ResumeThread(thread) != 0xFFFFFFFF:
                                resumed = True
                        finally:
                            kernel32.CloseHandle(thread)
                found = kernel32.Thread32Next(
                    snapshot, ctypes.byref(entry)
                )
        finally:
            kernel32.CloseHandle(snapshot)
        return resumed
    except Exception:
        return False


def _resume_process(process):
    """Resume a ``CREATE_SUSPENDED`` process; ``ntdll`` first, threads second."""

    if process is None:
        return False
    try:
        handle = int(process._handle)
    except (AttributeError, TypeError, ValueError):
        return False
    try:
        import ctypes
        from ctypes import wintypes

        ntdll = ctypes.WinDLL("ntdll", use_last_error=True)
        ntdll.NtResumeProcess.restype = ctypes.c_long
        ntdll.NtResumeProcess.argtypes = [wintypes.HANDLE]
        if ntdll.NtResumeProcess(handle) == 0:
            return True
    except Exception:
        pass
    return _resume_primary_thread(process)


def _abort_suspended(process, job_object):
    """Kill a never-run process and close its job; never leave it suspended."""

    if process is not None:
        try:
            process.kill()
        except OSError:
            pass
        try:
            process.wait(timeout=30)
        except (subprocess.TimeoutExpired, OSError):
            pass
    _close_job_object(job_object)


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
    # Instant Meshes starts its own session; killpg of Blender's group
    # does not reach it. Walk descendants (psutil, or /proc / ps).
    if process is not None:
        from . import proctree
        proctree.kill_escaped_descendants(process.pid)


def _contain_tree(process, job_object):
    """Best-effort containment on every exit path, including KeyboardInterrupt."""

    _kill_tree(process, job_object)


def _popen_kwargs(creationflags=0):
    if os.name == "nt":
        if creationflags:
            return {"creationflags": creationflags}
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


def _same_file(left, right):
    """Return whether two existing paths name the same file, hard links included."""

    try:
        left_stat = os.stat(left)
        right_stat = os.stat(right)
    except OSError:
        return False
    left_inode = getattr(left_stat, "st_ino", 0)
    right_inode = getattr(right_stat, "st_ino", 0)
    if (
        left_inode
        and right_inode
        and left_stat.st_dev == right_stat.st_dev
        and left_inode == right_inode
    ):
        return True
    try:
        return os.path.samefile(left, right)
    except OSError:
        return False


def _existing_bake_images(out_dir):
    try:
        names = os.listdir(out_dir)
    except OSError:
        return []
    return [
        os.path.join(out_dir, name)
        for name in names
        if name.startswith("bake_") and name.lower().endswith(".png")
    ]


def _destination_files(out_dir):
    return [
        os.path.join(out_dir, name) for name in OUTPUT_FILES
    ] + _existing_bake_images(out_dir)


def _input_output_conflict(input_path, out_dir):
    """Return a message when the input path is also an output, else ``None``.

    A hard link shares the inode without sharing the path, so the realpath
    checks alone would miss ``out/job.json`` -> ``input``; every destination
    that already exists is therefore also compared by device and inode.
    """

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
    for destination in _destination_files(out_real):
        if _same_file(input_real, destination):
            return "input file is the same file as output %s" % (
                os.path.basename(destination),
            )
    return None


def run_job(blender, input_path, out_dir, target_faces=5000,
            backend="smartremesh", bake_size=0, profile_dir=None,
            timeout=900, driver=None, base_env=None, sr_mode="AUTO",
            engine=None, engine_sha256=None, engine_timeout=120,
            crease_candidates=None, uv="auto", solid="auto",
            engine_budget=600, holes_max_sides=200):
    """Run one headless remesh job and return the process exit code."""

    backend, sr_mode = _normalise_backend(backend, sr_mode)
    out_dir = os.path.abspath(out_dir)
    try:
        os.makedirs(out_dir, exist_ok=True)
    except OSError:
        return 2

    if crease_candidates is None:
        crease_candidates = [30, 45, 60]
    elif isinstance(crease_candidates, str):
        crease_candidates = [
            int(part.strip()) for part in crease_candidates.split(",")
            if part.strip()
        ]
    extras = None
    if backend == "open":
        extras = {
            "engine_timeout": float(engine_timeout),
            "crease_candidates": [int(value) for value in crease_candidates],
            "uv": str(uv),
            "solid": str(solid),
            "engine_budget": float(engine_budget),
            "holes_max_sides": int(holes_max_sides),
        }

    job = _make_job(
        input_path, out_dir, target_faces, backend, bake_size, timeout,
        sr_mode, extras,
    )
    result_path = os.path.join(out_dir, "result.json")

    conflict = _input_output_conflict(job["input"], out_dir)
    if conflict is not None:
        if _same_path(job["input"], result_path) or _same_file(
            job["input"], result_path
        ):
            # Writing the error result would itself be the output entry that
            # shares the input's inode; reject without touching anything.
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
    if job["backend"] == "smartremesh" and job["sr_mode"] not in SR_MODES:
        return _fail(
            job, result_path, "sr-mode must be one of %s" % (SR_MODES,)
        )
    if job["bake_size"] not in BAKE_SIZES:
        return _fail(
            job, result_path, "bake size must be one of %s" % (BAKE_SIZES,)
        )
    if job["timeout"] <= 0:
        return _fail(job, result_path, "timeout must be positive")
    if job["backend"] == "open":
        if job["engine_timeout"] <= 0:
            return _fail(job, result_path, "engine-timeout must be positive")
        if job["engine_budget"] <= 0:
            return _fail(job, result_path, "engine-budget must be positive")
        if not job["crease_candidates"]:
            return _fail(job, result_path, "crease-candidates is empty")
        if any(value < 0 for value in job["crease_candidates"]):
            return _fail(
                job, result_path, "crease candidates must be non-negative"
            )
        if job["uv"] not in UV_MODES:
            return _fail(
                job, result_path, "uv must be one of %s" % (UV_MODES,)
            )
        if job["solid"] not in SOLID_MODES:
            return _fail(
                job, result_path, "solid must be one of %s" % (SOLID_MODES,)
            )
        if job["holes_max_sides"] < 0:
            return _fail(
                job, result_path, "holes-max-sides must be non-negative"
            )
    if not os.path.isfile(job["input"]):
        return _fail(job, result_path, "input file does not exist")

    if job["backend"] == "open":
        engine_info, code, message = _resolve_engine(
            engine, engine_sha256
        )
        if engine_info is None:
            return _fail(
                job, result_path, message, code=code, exit_code=5
            )
        job.update({
            key: value for key, value in engine_info.items()
            if key != "engine_name"
        })
        job["engine_name"] = engine_info["engine_name"]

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
        try:
            os.unlink(log_path)
        except FileNotFoundError:
            pass
        log = open(log_path, "xb")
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
    containment = "process-group" if os.name != "nt" else "taskkill-fallback"
    try:
        with log:
            suspended = False
            if os.name == "nt":
                job_object = _create_kill_on_close_job()
                if job_object is not None:
                    suspended = True
                    containment = "job-object"
            with _defer_interrupts():
                try:
                    process = subprocess.Popen(
                        command,
                        stdout=log,
                        stderr=subprocess.STDOUT,
                        env=env,
                        **_popen_kwargs(
                            _CREATE_SUSPENDED if suspended else 0
                        )
                    )
                except OSError as error:
                    result = _base_result(job)
                    result["status"] = "error"
                    result["containment"] = containment
                    result["error"] = {
                        "type": "BlenderError",
                        "code": "BLENDER_LAUNCH_FAILED",
                        "message": str(error),
                    }
                    _safe_write_json(result_path, result)
                    return 4

                if suspended:
                    assigned = _assign_process_to_job(job_object, process)
                    resumed = assigned and _resume_process(process)
                    if not (assigned and resumed):
                        _abort_suspended(process, job_object)
                        job_object = None
                        result = _base_result(job)
                        result["status"] = "error"
                        result["containment"] = containment
                        result["error"] = {
                            "type": "BlenderError",
                            "code": "BLENDER_LAUNCH_FAILED",
                            "message": (
                                "cannot contain the Blender process in a Job "
                                "Object (assign=%r resume=%r)"
                                % (assigned, resumed)
                            ),
                        }
                        _safe_write_json(result_path, result)
                        return 4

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
    except BaseException:
        # An unexpected exit (KeyboardInterrupt included) must not leave the
        # child or its descendants running: kill the whole tree (job, process
        # group or taskkill /T), then the direct handle as a last resort.
        if process is not None:
            try:
                _kill_tree(process, job_object)
            except Exception:
                pass
            try:
                process.kill()
            except OSError:
                pass
        raise
    finally:
        if process is not None:
            try:
                if process.poll() is None:
                    process.kill()
            except OSError:
                pass
        _close_job_object(job_object)

    loaded = _load_json(result_path)

    if timed_out:
        result = loaded or _base_result(job)
        result["status"] = "timeout"
        result["containment"] = containment
        result["timeout_seconds"] = job["timeout"]
        if process is not None:
            result["blender_pid"] = process.pid
        result.setdefault("files", {})["blender_log"] = log_path
        _safe_write_json(result_path, result)
        return 3

    returncode = process.returncode
    if returncode == 0 and loaded is not None and loaded.get("status") == "ok":
        loaded["containment"] = containment
        _safe_write_json(result_path, loaded)
        return 0

    result = loaded if loaded is not None else _base_result(job)
    result["status"] = "error"
    result["containment"] = containment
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
