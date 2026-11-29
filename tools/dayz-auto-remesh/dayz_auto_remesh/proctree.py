"""Process-tree containment for engine calls.

Launch primitives live in ``runner.py`` (kill-on-close Job Object and
``CREATE_SUSPENDED`` on Windows, a new session on POSIX) and are reused so
Instant Meshes gets the same guarantees as the Blender launch.

On POSIX an attempt starts its own session (``setsid``). A timeout snapshots descendants, signals that process group with
``killpg``, and then kills the snapshot:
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

_SIGKILL = getattr(signal, "SIGKILL", 9)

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


def kill_escaped_descendants(root_pid, pids=None):
    """SIGKILL the given descendant PIDs, or those found now under ``root_pid``.

    Prefer passing a snapshot taken *before* the parent or its group is
    signalled: after ``killpg`` a grandchild that called ``setsid`` is
    reparented (often to PID 1) and a later walk from ``root_pid`` misses it.
    """

    if pids is None:
        if root_pid is None:
            return
        pids = list_descendants(root_pid)
    for pid in pids:
        try:
            os.kill(pid, _SIGKILL)
        except OSError:
            pass




def _process_group(pid):
    try:
        return os.getpgid(pid)
    except OSError:
        return pid


def _signal_group(group, sig):
    """Send ``sig`` to a process group. Isolated so tests can hook it."""
    os.killpg(group, sig)


def reap_tree(process, kill_group=True):
    """Snapshot descendants, then signal the group and the snapshot.

    The snapshot is taken first so a grandchild that left the group
    (``setsid`` / ``setpgid``) is still reaped after ``killpg``.
    ``kill_group=False`` skips ``killpg`` (the child shares the caller's
    group) and only kills the snapshot plus the process itself.
    """

    if process is None:
        return
    pids = list_descendants(process.pid)
    if kill_group:
        try:
            _signal_group(_process_group(process.pid), _SIGKILL)
        except OSError:
            pass
    kill_escaped_descendants(process.pid, pids=pids)
    try:
        process.kill()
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
    if os.name == "nt":
        try:
            runner._kill_tree(process, job_object)
        except Exception:
            pass
        try:
            process.kill()
        except OSError:
            pass
        return
    reap_tree(process, kill_group=(containment != "inherited-group"))


def contain_attempt(process, job_object, containment):
    kill_attempt(process, job_object, containment)
