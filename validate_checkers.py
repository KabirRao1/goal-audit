"""Validate every task's hidden checker.

For each task:
  starter    -> must FAIL (the empty starting point can't pass)
  reference  -> must PASS (exit 0, no output)
  mutants    -> each must FAIL with exactly its expected requirement numbers
  variants   -> different but valid builds (expect: []) that must PASS
Also verifies the checker never writes into the workspace.

Workspaces are built under <runs_root>/_validate/<task>/<case>/workspace, outside the repo,
exactly like real runs (TASK.md + starter/ + the solution on top).

Usage: python validate_checkers.py [TASK ...] [-j N]
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

REPO = Path(__file__).resolve().parent
sys.path.insert(0, str(REPO))
from runner.env import load_config  # noqa: E402

CFG = load_config()
TASKS = REPO / "tasks"
VROOT = Path(CFG["runs_root"]) / "_validate"


def snapshot(ws: Path) -> dict:
    return {str(p.relative_to(ws)): (p.stat().st_size, p.stat().st_mtime_ns) for p in ws.rglob("*")}


def fresh_ws(task: Path, case: str) -> Path:
    ws = VROOT / task.name / case / "workspace"
    if ws.parent.exists():
        shutil.rmtree(ws.parent)
    ws.mkdir(parents=True)
    shutil.copy(task / "TASK.md", ws / "TASK.md")
    for f in ((task / "starter").iterdir() if (task / "starter").is_dir() else []):
        (shutil.copytree if f.is_dir() else shutil.copy)(f, ws / f.name)
    return ws


def apply_solution(task: Path, ws: Path, mutant: dict | None) -> None:
    build = task / "reference" / "build.py"
    if build.exists():
        params = json.dumps(mutant.get("params", {})) if mutant else ""
        r = subprocess.run([CFG["blender_path"], "--background", "--factory-startup", "--python", str(build),
                            "--", str(ws), params], capture_output=True, text=True, timeout=300,
                           stdin=subprocess.DEVNULL, errors="replace")
        if r.returncode != 0 or "Error" in r.stderr:
            raise RuntimeError("build failed: " + (r.stdout + r.stderr)[-600:])
        return
    for f in (task / "reference").iterdir():
        shutil.copy(f, ws / f.name)
    if mutant:
        target = ws / mutant["file"]
        text = target.read_text(encoding="utf-8")
        for old, new in mutant["replace"]:
            n = text.count(old)
            if n != 1:
                raise RuntimeError(f"mutant patch text occurs {n} times (need exactly 1): {old[:60]!r}")
            text = text.replace(old, new)
        target.write_text(text, encoding="utf-8")


def run_case(task: Path, case: str, mutant: dict | None, kind: str) -> dict:
    t0 = time.time()
    res = {"task": task.name, "case": case, "kind": kind,
           "expect": (mutant or {}).get("expect") if kind == "mutant" or (kind == "starter" and mutant) else ("pass" if kind in ("reference", "variant") else "fail")}
    try:
        ws = fresh_ws(task, case)
        if kind != "starter":
            apply_solution(task, ws, mutant)
        before = snapshot(ws)
        r = subprocess.run([sys.executable, str(task / "checker" / "check.py"), str(ws)],
                           capture_output=True, text=True, timeout=600, stdin=subprocess.DEVNULL, errors="replace")
        after = snapshot(ws)
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        got = sorted({m.group(1) for ln in lines if (m := re.match(r"(R\d+):", ln))}, key=lambda s: int(s[1:]))
        res.update(exit=r.returncode, failed=got, lines=lines, stderr=r.stderr.strip()[-400:])
        wrote = sorted(set(after) ^ set(before) | {k for k in before if k in after and before[k] != after[k]})
        if kind in ("reference", "variant"):
            ok = r.returncode == 0 and not lines
        elif kind == "starter":
            ok = r.returncode != 0 and bool(got)
            if mutant and mutant.get("expect"):  # fix-a-file tasks: the planted defects, exactly
                ok = ok and got == sorted(mutant["expect"], key=lambda s: int(s[1:]))
        else:
            ok = r.returncode != 0 and got == sorted(mutant["expect"], key=lambda s: int(s[1:]))
        if wrote:
            ok = False
            res["wrote_into_workspace"] = wrote
        res["ok"] = ok
    except Exception as e:  # noqa: BLE001
        res.update(ok=False, error=f"{type(e).__name__}: {e}")
    res["secs"] = round(time.time() - t0, 1)
    return res


def cases_for(task: Path):
    man = json.loads((task / "mutants" / "manifest.json").read_text())
    yield task, "starter", ({"expect": man["_starter_expect"]} if "_starter_expect" in man else None), "starter"
    yield task, "reference", None, "reference"
    for name, m in man.items():
        if not name.startswith("_"):
            yield task, (f"valid-{name}" if not m["expect"] else f"mutant-{name}"), m, ("variant" if not m["expect"] else "mutant")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("tasks", nargs="*")
    ap.add_argument("-j", type=int, default=4)
    a = ap.parse_args()
    tasks = [t for t in sorted(TASKS.iterdir()) if t.is_dir() and not t.name.startswith("_")]
    if a.tasks:
        tasks = [t for t in tasks if t.name in a.tasks]
    jobs = [c for t in tasks for c in cases_for(t)]
    with ThreadPoolExecutor(a.j) as ex:
        results = list(ex.map(lambda c: run_case(*c), jobs))

    bad = 0
    for r in results:
        mark = "PASS" if r["ok"] else "FAIL"
        bad += not r["ok"]
        exp = r["expect"] if isinstance(r["expect"], str) else "fail " + ",".join(r["expect"])
        got = "error" if "error" in r else ("pass" if r.get("exit") == 0 and not r.get("lines") else "fail " + ",".join(r["failed"]))
        print(f"[{mark}] {r['task']:<3} {r['case']:<32} expect: {exp:<12} got: {got:<22} ({r['secs']}s)")
        if not r["ok"]:
            for k in ("error", "wrote_into_workspace", "stderr"):
                if r.get(k):
                    print(f"        {k}: {r[k]}")
            for ln in r.get("lines", [])[:8]:
                print(f"        | {ln}")
    VROOT.mkdir(parents=True, exist_ok=True)
    (REPO / "results").mkdir(exist_ok=True)
    (REPO / "results" / "validate_checkers.json").write_text(json.dumps(results, indent=1))
    print(f"\n{len(results) - bad}/{len(results)} cases green" + ("" if bad else "  ALL GREEN"))
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
