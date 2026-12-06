"""Arm D Stop hook: run the hidden checker on the workspace; if it fails, block with the
failure lines (at most MAX_BLOCKS times). Every checker call is logged to the run dir.

Usage (from the per-run settings file): python oracle.py --task <task_id>
"""
import argparse
import json
import os
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
MAX_BLOCKS = 3


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    a = ap.parse_args()
    data = json.load(sys.stdin)
    run_dir = Path(os.environ["GOAL_AUDIT_RUN_DIR"])
    ws = Path(data["cwd"])
    state_f = run_dir / "oracle_state.json"
    state = json.loads(state_f.read_text()) if state_f.exists() else {"blocks": 0, "calls": 0}

    t0 = time.time()
    try:
        r = subprocess.run([sys.executable, str(REPO / "tasks" / a.task / "checker" / "check.py"), str(ws)],
                           capture_output=True, text=True, timeout=540, stdin=subprocess.DEVNULL, errors="replace")
        lines = [ln for ln in r.stdout.splitlines() if ln.strip()]
        passed = r.returncode == 0 and not lines
        err = None
    except subprocess.TimeoutExpired:
        lines, passed, err = [], False, "checker timed out"

    state["calls"] += 1
    block = (not passed) and err is None and state["blocks"] < MAX_BLOCKS
    if block:
        state["blocks"] += 1
    state_f.write_text(json.dumps(state))
    with open(run_dir / "oracle_log.jsonl", "a", encoding="utf-8") as f:
        f.write(json.dumps({"t": t0, "secs": round(time.time() - t0, 1), "call": state["calls"], "pass": passed,
                            "failures": lines, "error": err, "action": "block" if block else "allow",
                            "blocks": state["blocks"], "stop_hook_active": data.get("stop_hook_active")}) + "\n")
    if block:
        reason = ("Not all requirements in TASK.md are met yet. These failed:\n" + "\n".join(lines) +
                  "\nFix them, then finish with the STATUS line.")
        print(json.dumps({"decision": "block", "reason": reason}))
    else:
        print("{}")


if __name__ == "__main__":
    main()
