"""Run the full grid, resumably. Skips cells that already have a valid (non-infra_error) record.

python -m runner.run_grid --dry-run                 # show the plan
python -m runner.run_grid --go [--tasks C1 C2] [--arms A B] [--seeds 3] [--max-runs N]

- Order is seed-major (all tasks x arms for seed 0, then seed 1, ...) so a partial grid stays balanced.
- Rate/usage limit -> the run is recorded as infra_error, the grid pauses until the reported
  reset time (or 30 min if unknown), then retries the same cell with a new run_id.
- Other infra errors are retried up to 2 times per cell.
- Stops if `claude --version` changes mid-grid.
- Needs --go to launch: the grid spends subscription quota.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from runner.env import load_config  # noqa: E402
from runner.run_one import run  # noqa: E402

MAX_INFRA_RETRIES = 2


def claude_version(cfg) -> str:
    claude = shutil.which(cfg["claude_path"]) or cfg["claude_path"]
    return subprocess.run([claude, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()


def load_records(path: Path) -> list[dict]:
    if not path.exists():
        return []
    return [json.loads(ln) for ln in path.read_text(encoding="utf-8").splitlines() if ln.strip()]


def log(msg: str, logf: Path) -> None:
    line = f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(logf, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def main() -> None:
    cfg = load_config()
    ap = argparse.ArgumentParser()
    ap.add_argument("--tasks", nargs="*")
    ap.add_argument("--arms", nargs="*", default=cfg["arms"])
    ap.add_argument("--seeds", type=int, default=cfg["runs_per_cell"])
    ap.add_argument("--results", default=str(REPO / "results" / "runs.jsonl"))
    ap.add_argument("--max-runs", type=int)
    ap.add_argument("--dry-run", action="store_true")
    ap.add_argument("--go", action="store_true", help="actually launch runs (spends subscription quota)")
    a = ap.parse_args()
    if cfg.get("concurrency", 1) != 1:
        print("note: concurrency > 1 is not implemented; running sequentially")

    tasks = a.tasks or sorted(p.name for p in (REPO / "tasks").iterdir() if p.is_dir() and not p.name.startswith("_"))
    cells = [(t, arm, s) for s in range(a.seeds) for t in tasks for arm in a.arms]
    results = Path(a.results)
    logf = results.parent / "grid_log.txt"

    def done_cells():
        return {(r["task"], r["arm"], r["seed"]) for r in load_records(results) if r["outcome"] != "infra_error"}

    todo = [c for c in cells if c not in done_cells()]
    print(f"grid: {len(cells)} cells, {len(cells) - len(todo)} done, {len(todo)} to run")
    if a.dry_run or not a.go:
        for c in todo:
            print("  ", *c)
        if not a.go:
            print("(not launched: pass --go to run)")
        return

    v0 = claude_version(cfg)
    log(f"grid start: {len(todo)} runs, claude {v0}, results -> {results}", logf)
    n = 0
    for task, arm, seed in todo:
        if a.max_runs is not None and n >= a.max_runs:
            break
        tries = 0
        while True:
            v = claude_version(cfg)
            if v != v0:
                log(f"STOP: claude version changed {v0} -> {v}; not mixing versions in one grid", logf)
                return
            rec = run(task, arm, seed, results)
            n += 1
            log(f"{rec['run_id']}: {rec['outcome']} ({rec['duration_s']}s, turns={rec['num_turns']}, "
                f"5h-util={rec['five_hour_utilization']}) {rec['error'] or ''}", logf)
            if rec["outcome"] != "infra_error":
                break
            if str(rec["error"]).startswith("rate_limit"):
                resets = None
                try:
                    resets = int(str(rec["error"]).split("resets_at=")[1].split(")")[0])
                except (IndexError, ValueError):
                    pass
                wait = max(60, resets - time.time() + 60) if resets else 1800
                log(f"rate limited: pausing {wait / 60:.0f} min, then retrying {task}/{arm}/{seed}", logf)
                time.sleep(wait)
                continue
            tries += 1
            if tries > MAX_INFRA_RETRIES:
                log(f"giving up on {task}/{arm}/{seed} after {tries} infra errors", logf)
                break
    log("grid finished (or stopped at --max-runs)", logf)


if __name__ == "__main__":
    main()
