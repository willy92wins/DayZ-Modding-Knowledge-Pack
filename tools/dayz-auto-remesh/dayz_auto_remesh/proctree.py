"""Process-tree containment for engine calls (standard library only).

The primitives live in ``runner.py`` (kill-on-close Job Object on Windows,
``CREATE_SUSPENDED`` launch, process group on POSIX) and are reused here so the
open backend's Instant Meshes calls get exactly the same guarantees as the
Blender launch, including the interrupt and pre-assignment races.
"""

import subprocess

from . import runner

kill_tree = runner._kill_tree
contain_tree = runner._contain_tree
close_job_object = runner._close_job_object


def launch_contained(command, **popen_kwargs):
    """Start ``command`` already owned by its containment and return it.

    Returns ``(process, job_object, containment)``. ``OSError`` means the
    command could not start or could not be contained; nothing is left
    running in either case. ``KeyboardInterrupt`` is held until the child is
    contained, then raised after the child has been reaped.
    """
    import os

    process = None
    job_object = None
    containment = "process-group" if os.name != "nt" else "taskkill-fallback"
    try:
        with runner._defer_interrupts():
            suspended = False
            if os.name == "nt":
                job_object = runner._create_kill_on_close_job()
                if job_object is not None:
                    suspended = True
                    containment = "job-object"
            process = subprocess.Popen(
                command,
                **dict(
                    popen_kwargs,
                    **runner._popen_kwargs(
                        runner._CREATE_SUSPENDED if suspended else 0
                    )
                )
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
            try:
                runner._kill_tree(process, job_object)
            except Exception:
                pass
            try:
                process.kill()
            except OSError:
                pass
        runner._close_job_object(job_object)
        raise
    return process, job_object, containment
