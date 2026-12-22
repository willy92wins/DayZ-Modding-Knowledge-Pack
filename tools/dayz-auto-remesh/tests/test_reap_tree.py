"""Sol re-review P1: descendants must be snapshotted before killpg."""

import os

from dayz_auto_remesh import proctree


class _FakeProcess:
    def __init__(self, pid):
        self.pid = pid
        self.killed = False

    def kill(self):
        self.killed = True


def test_reap_tree_snapshots_descendants_before_killpg(monkeypatch):
    calls = []

    monkeypatch.setattr(
        proctree, "list_descendants",
        lambda pid: calls.append(("list", pid)) or [200, 201],
    )
    monkeypatch.setattr(
        proctree, "_process_group",
        lambda pid: calls.append(("getpgid", pid)) or 100,
    )
    monkeypatch.setattr(
        proctree, "_signal_group",
        lambda group, sig: calls.append(("killpg", group, sig)),
    )
    monkeypatch.setattr(
        proctree.os, "kill",
        lambda pid, sig: calls.append(("kill", pid, sig)),
    )

    process = _FakeProcess(100)
    proctree.reap_tree(process, kill_group=True)

    kinds = [item[0] for item in calls]
    assert kinds[0] == "list"
    assert "killpg" in kinds
    assert kinds.index("list") < kinds.index("killpg")
    sig = getattr(__import__("signal"), "SIGKILL", 9)
    assert ("kill", 200, sig) in calls
    assert ("kill", 201, sig) in calls
    assert process.killed is True


def test_reap_tree_without_killpg_still_kills_the_snapshot(monkeypatch):
    calls = []
    monkeypatch.setattr(
        proctree, "list_descendants",
        lambda pid: calls.append(("list", pid)) or [200],
    )
    monkeypatch.setattr(
        proctree, "_signal_group",
        lambda group, sig: calls.append(("killpg", group)),
    )
    monkeypatch.setattr(
        proctree.os, "kill",
        lambda pid, sig: calls.append(("kill", pid)),
    )

    process = _FakeProcess(100)
    proctree.reap_tree(process, kill_group=False)

    assert [item[0] for item in calls] == ["list", "kill"]
    assert calls[1] == ("kill", 200)
    assert process.killed is True
