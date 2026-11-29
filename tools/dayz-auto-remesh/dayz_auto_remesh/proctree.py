"""Process-tree containment for engine calls.

Launch primitives live in ``runner.py`` (kill-on-close Job Object and
``CREATE_SUSPENDED`` on Windows, a new session on POSIX) and are reused so
Instant Meshes gets the same guarantees as the Blender launch.

On POSIX an attempt starts its own session (``setsid``). A timeout signals
that process group with ``killpg`` and then walks remaining descendants:
those that left the group (``setpgid`` / a nested ``setsid``) are found with
``psutil`` when it is installed, otherwise by walking ``/proc`` (Linux) or
parsing ``ps -axo pid=,ppid=`` (other POSIX). If that inventory is
unavailable, only the process group is signalled and an escaped grandchild
may survive; install ``psutil`` for the full walk. On Windows the Job Object
or ``taskkill /T`` already covers the tree.
"""

import os
import signal
import subprocess

from . import runner

kill_tree = runner._kill_tree
contain_tree = runner._contain_tree
close_job_object = runner._close_job_object


def list_descendants(root_pid):
    """Return descendant PIDs of ``root_pid`` (not including the root)."""

    try:
        import psutil
    except ImportError:
        psutil = None
    if psutil is not None:
        try:
            return [child.pid for child in psutil.Process(root_pid).children(recursive=True)]
        except (psutil.Error, OSError):
            pass
    return _list_descendants_stdlib(root_pid)


def _list_descendants_stdlib(root_pid):
    table = {}
    if os.path.isdir("/proc"):
        try:
            names = os.listdir("/proc")
        except OSError:
            return []
        for name in names:
            if not name.isdigit():
                continue
            pid = int(name)
            try:
                with open("/proc/%d/stat" % pid, "r", encoding="ascii", errors="replace") as stream:
                    stat = stream.read()
                close = stat.rfind(")")
                ppid = int(stat[close + 1:].split()[1])
            except (OSError, ValueError, IndexError):
                continue
            table.setdefault(ppid, []).append(pid)
    else:
        try:
            output = subprocess.check_output(
                ["ps", "-axo", "pid=,ppid="],
                text=True,
                stderr=subprocess.DEVNULL,
            )
        except (OSError, subprocess.CalledProcessError):
            return []
        for line in output.splitlines():
            parts = line.split()
            if len(parts) < 2:
                continue
            try:
                pid, ppid = int(parts[0]), int(parts[1])
            except ValueError:
                continue
            table.setdefault(ppid, []).append(pid)
    found = []
    stack = list(table.get(root_pid, []))
    seen = set()
    while stack:
        pid = stack.pop()
        if pid in seen:
            continue
        seen.add(pid)
        found.append(pid)
        stack.extend(table.get(pid, []))
    return found


def kill_escaped_descendants(root_pid):
    """SIGKILL any still-living descendant of ``root_pid``."""

    if root_pid is None:
        return
    for pid in list_descendants(root_pid):
        try:
            os.kill(pid, signal.SIGKILL)
        except OSError:
            pass


def launch_contained(command, share_group=False, **popen_kwargs):
    """Start ``command`` already owned by its containment and return it.

    Returns ``(process, job_object, containment)``. ``OSError`` means the
    command could not start or could not be contained; nothing is left
    running in either case. ``KeyboardInterrupt`` is held until the child is
    contained, then raised after the child has been reaped.

    The default POSIX path starts a new session so :func:`kill_attempt` can
    ``killpg`` that group without touching the caller (Blender).
    ``share_group=True`` keeps the child in the caller's group so a timeout
    of the caller also reaps it; :func:`kill_attempt` then must not
    ``killpg`` that group (it would kill Blender) and walks the child's
    descendants instead. On Windows the Job Object is always used.
    """

    process = None
    job_object = None
    containment = "process-group" if os.name != "nt" else "taskkill-fallback"
    if share_group and os.name != "nt":
        containment = "inherited-group"
    try:
        with runner._defer_interrupts():
            suspended = False
            if os.name == "nt":
                job_object = runner._create_kill_on_close_job()
                if job_object is not None:
                    suspended = True
                    containment = "job-object"
            extra = (
                {}
                if containment == "inherited-group"
                else runner._popen_kwargs(
                    runner._CREATE_SUSPENDED if suspended else 0
                )
            )
            process = subprocess.Popen(
                command, **dict(popen_kwargs, **extra)
            )
            if suspended:
                assigned = runner._assign_process_to_job(job_object, process)
                resumed = assigned and runner._resume_process(process)
                if not (assigned and resumed):
                    runner._abort_suspended(process, job_object)
                    job_object = None
                    process = None
                    raise OSError(
                        "cannot contain the process in a Job Object "
                        "(assign=%r resume=%r)" % (assigned, resumed)
                    )
    except BaseException:
        if process is not None:
            kill_attempt(process, job_object, containment)
        runner._close_job_object(job_object)
        raise
    return process, job_object, containment


def kill_attempt(process, job_object, containment):
    """Stop one launched process and every descendant it created."""

    if process is None:
        return
    if containment == "inherited-group":
        kill_escaped_descendants(process.pid)
        try:
            process.kill()
        except OSError:
            pass
        return
    try:
        runner._kill_tree(process, job_object)
    except Exception:
        pass
    if os.name != "nt":
        kill_escaped_descendants(process.pid)
    try:
        process.kill()
    except OSError:
        pass


def contain_attempt(process, job_object, containment):
    if containment == "inherited-group":
        kill_attempt(process, job_object, containment)
        return
    runner._contain_tree(process, job_object)
    if os.name != "nt" and process is not None:
        kill_escaped_descendants(process.pid)
