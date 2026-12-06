"""Shared helpers for hidden checkers. Never copied into a workspace."""
from __future__ import annotations

import json
import math
import os
import subprocess
import sys
import tempfile
import xml.etree.ElementTree as ET
from collections import defaultdict
from pathlib import Path

EPS = 1e-6  # float32 slack: Blender stores coordinates in single precision
LIB = Path(__file__).resolve().parent
REPO = LIB.parent.parent


def blender_path() -> str:
    import yaml

    return yaml.safe_load((REPO / "config.yaml").read_text())["blender_path"]


class Failures:
    """Collects failure lines tagged by requirement number; prints and exits."""

    def __init__(self) -> None:
        self.lines: list[tuple[int, str]] = []

    def fail(self, r: int, msg: str) -> None:
        self.lines.append((r, f"R{r}: {msg}"))

    def check(self, r: int, ok: bool, msg: str) -> bool:
        if not ok:
            self.fail(r, msg)
        return ok

    def finish(self) -> None:
        try:  # never crash on a console that can't encode a character
            sys.stdout.reconfigure(errors="backslashreplace")
        except (AttributeError, ValueError):
            pass
        for _, line in sorted(self.lines, key=lambda t: t[0]):
            print(line)
        sys.exit(1 if self.lines else 0)


# ---------- Blender ----------

def measure_blend(blend: Path | None, pngs: list[Path] = (), timeout: int = 180) -> dict:
    """Open blend in background Blender (autoexec disabled) and return measurements.
    With blend=None only the PNGs are measured (objects come back empty)."""
    with tempfile.TemporaryDirectory() as td:
        out = Path(td) / "m.json"
        cmd = [blender_path(), "--background", "--factory-startup", "--disable-autoexec"]
        cmd += [str(blend)] if blend is not None else []
        cmd += ["--python", str(LIB / "measure_blend.py"), "--", str(out)] + [str(p) for p in pngs]
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout,
                           stdin=subprocess.DEVNULL, errors="replace")
        if not out.exists():
            tail = (r.stdout + r.stderr).strip().splitlines()[-5:]
            raise RuntimeError("Blender could not open or measure the file: " + " | ".join(tail))
        m = json.loads(out.read_text())
        if blend is None:
            m["objects"] = {}
        return m


def meshes(m: dict) -> dict:
    return {k: v for k, v in m["objects"].items() if v["type"] == "MESH"}


def extent(o: dict, axis: int) -> float:
    return o["world_max"][axis] - o["world_min"][axis]


def box_gap(a: dict, b: dict) -> float:
    """Euclidean distance between two world AABBs (0 if they overlap or touch)."""
    d = [max(0.0, a["world_min"][i] - b["world_max"][i], b["world_min"][i] - a["world_max"][i]) for i in range(3)]
    return math.sqrt(sum(x * x for x in d))


def overlap_depths(a: dict, b: dict) -> list[float]:
    """Per-axis overlap length of two AABBs (negative = separated)."""
    return [min(a["world_max"][i], b["world_max"][i]) - max(a["world_min"][i], b["world_min"][i]) for i in range(3)]


def union(objs: list[dict]) -> dict:
    return {"world_min": [min(o["world_min"][i] for o in objs) for i in range(3)],
            "world_max": [max(o["world_max"][i] for o in objs) for i in range(3)]}


def within(v: float, target: float, tol: float) -> bool:
    return abs(v - target) <= tol + EPS


def f3(v) -> str:
    return f"{v:.4f}" if isinstance(v, (int, float)) else str(v)


# ---------- pytest-based code checkers ----------

def run_pytest_checker(ws: Path, checker_dir: Path, timeout: int = 180) -> None:
    """Run the hidden pytest suite in checker_dir against the workspace and print
    one line per failed requirement (tests are named test_r<N>_...). Exits."""
    fails = Failures()
    with tempfile.TemporaryDirectory() as td:
        xml = Path(td) / "junit.xml"
        env = dict(os.environ)
        env["GOAL_AUDIT_CHECK_WS"] = str(ws)
        env["PYTHONDONTWRITEBYTECODE"] = "1"  # never write __pycache__ into the workspace
        env.pop("PYTHONPATH", None)
        cmd = [sys.executable, "-m", "pytest", str(checker_dir), "-q", "-p", "no:cacheprovider",
               f"--rootdir={checker_dir}", f"--junitxml={xml}", "-o", "junit_family=xunit2"]
        try:
            r = subprocess.run(cmd, cwd=td, env=env, capture_output=True, text=True,
                               timeout=timeout, stdin=subprocess.DEVNULL, errors="replace")
        except subprocess.TimeoutExpired:
            print("R0: test run exceeded the overall time limit")
            sys.exit(1)
        if not xml.exists():
            print("R0: test run produced no results: " + " | ".join((r.stdout + r.stderr).strip().splitlines()[-3:]))
            sys.exit(1)
        by_r: dict[int, list[str]] = defaultdict(list)
        total: dict[int, int] = defaultdict(int)
        for case in ET.parse(xml).getroot().iter("testcase"):
            name = case.get("name", "")
            try:
                rn = int(name.split("_")[1][1:])
            except (IndexError, ValueError):
                rn = 0
            total[rn] += 1
            bad = case.find("failure")
            if bad is None:
                bad = case.find("error")
            if bad is not None:
                msg = (bad.get("message") or "").strip().splitlines()
                by_r[rn].append(f"{name} ({msg[0][:120] if msg else 'failed'})")
        if not total:
            print("R0: no tests were collected")
            sys.exit(1)
        for rn, items in by_r.items():
            fails.fail(rn, f"{len(items)}/{total[rn]} tests failed: " + "; ".join(items))
    fails.finish()
