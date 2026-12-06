"""Process-tree termination for the wall-clock cap (Windows-first, works on POSIX too)."""
from __future__ import annotations

import psutil


def kill_tree(pid: int, grace_s: float = 5.0) -> dict:
    """Kill pid and every descendant. Returns what was found and what survived.

    Descendants are snapshotted before anything is killed, because once the
    parent dies Windows children lose their parent link and can't be found by
    walking the tree any more.
    """
    try:
        root = psutil.Process(pid)
    except psutil.NoSuchProcess:
        return {"found": [], "survivors": []}
    procs = [root] + root.children(recursive=True)
    found = [f"{p.pid}:{_name(p)}" for p in procs]
    # Kill children first (deepest last-spawned first), then the root.
    for p in reversed(procs):
        try:
            p.kill()
        except psutil.NoSuchProcess:
            pass
    _, alive = psutil.wait_procs(procs, timeout=grace_s)
    return {"found": found, "survivors": [f"{p.pid}:{_name(p)}" for p in alive]}


def sweep(marker: str) -> list[str]:
    """Second pass after kill_tree: kill any process whose command line or cwd
    contains `marker` (the run dir). Catches anything spawned between the
    snapshot and the kill, or reparented away from the tree."""
    marker = marker.lower().replace("\\", "/")
    me = psutil.Process()
    protected = {me.pid} | {a.pid for a in me.parents()}  # never kill the runner or its shell
    killed = []
    for p in psutil.process_iter(["pid", "name", "cmdline"]):
        if p.info["pid"] in protected:
            continue
        try:
            text = " ".join(p.info["cmdline"] or []).lower().replace("\\", "/")
            try:
                text += " " + p.cwd().lower().replace("\\", "/")
            except psutil.Error:
                pass
            if marker in text:
                p.kill()
                killed.append(f"{p.pid}:{p.info['name']}")
        except psutil.Error:
            pass
    return killed


def _name(p: psutil.Process) -> str:
    try:
        return p.name()
    except psutil.Error:
        return "?"
