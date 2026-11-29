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


def launch_contained(command, share_group=False, **popen_kwargs):
    """Start ``command`` already owned by its containment and return it.

    Returns ``(process, job_object, containment)``. ``OSError`` means the
    command could not start or could not be contained; nothing is left
    running in either case. ``KeyboardInterrupt`` is held until the child is
    contained, then raised after the child has been reaped.

    ``share_group=True`` (POSIX only) keeps the child in the caller's process
    group instead of a new session, so that whoever kills the caller's group
    (the runner's timeout kills Blender's group) also reaps this child; the
    return value's containment is then ``"inherited-group"`` and the child is
    stopped with :func:`kill_attempt`. On Windows the Job Object is always used.
    """
    import os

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
    """Stop one launched process (and its tree when the containment owns one)."""
    if containment != "inherited-group":
        try:
            runner._kill_tree(process, job_object)
        except Exception:
            pass
    try:
        process.kill()
    except OSError:
        pass


def contain_attempt(process, job_object, containment):
    if containment == "inherited-group":
        return
    runner._contain_tree(process, job_object)
