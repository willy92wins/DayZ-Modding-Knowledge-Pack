"""Shared, stdlib-only liveness helpers for the test suite."""

import os
import time

STILL_ACTIVE = 259


def _win_kernel32():
    import ctypes
    from ctypes import wintypes

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.OpenProcess.argtypes = [
        wintypes.DWORD,
        wintypes.BOOL,
        wintypes.DWORD,
    ]
    kernel32.GetExitCodeProcess.restype = wintypes.BOOL
    kernel32.GetExitCodeProcess.argtypes = [
        wintypes.HANDLE,
        ctypes.POINTER(wintypes.DWORD),
    ]
    kernel32.CloseHandle.restype = wintypes.BOOL
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    return kernel32


def pid_alive(pid):
    """Return whether ``pid`` is a live process (zombies count as dead)."""

    if pid is None:
        return False
    pid = int(pid)
    if os.name == "nt":
        import ctypes

        kernel32 = _win_kernel32()
        handle = kernel32.OpenProcess(0x1000, False, pid)
        if not handle:
            return False
        value = ctypes.c_ulong()
        ok = kernel32.GetExitCodeProcess(handle, ctypes.byref(value))
        kernel32.CloseHandle(handle)
        return bool(ok) and value.value == STILL_ACTIVE
    try:
        os.kill(pid, 0)
    except OSError:
        return False
    stat = "/proc/%d/stat" % pid
    if os.path.exists(stat):
        try:
            with open(stat, "r", encoding="utf-8") as stream:
                fields = stream.read().split()
            if len(fields) > 2 and fields[2] == "Z":
                return False
        except OSError:
            pass
    return True


def tree_alive(pid):
    """Return whether ``pid`` or any member of its process group is alive."""

    if pid is None:
        return False
    pid = int(pid)
    if os.name == "nt":
        return pid_alive(pid)
    if pid_alive(pid):
        return True
    try:
        os.killpg(pid, 0)
    except OSError:
        return False
    return True


def wait_dead(pid, timeout=10.0):
    deadline = time.time() + timeout
    while time.time() < deadline:
        if not pid_alive(pid):
            return True
        time.sleep(0.1)
    return False
