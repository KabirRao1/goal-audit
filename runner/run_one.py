"""Run one (task, arm, seed) and append one record.

python -m runner.run_one TASK ARM SEED [--results results/runs.jsonl] [--cap-min N]

Steps: fresh workspace (TASK.md + starter/) -> per-run settings file for the arm ->
clean env with GOAL_AUDIT_RUN_DIR -> claude -p (stream-json saved to the run dir) under a
wall-clock cap -> copy the session transcript -> hidden checker on the workspace ->
classify -> append the record.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import platform
import shutil
import subprocess
import sys
import time
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from runner import classify as C  # noqa: E402
from runner.env import clean_env, load_config  # noqa: E402
from runner.proc import kill_tree, sweep  # noqa: E402


def now_iso() -> str:
    return dt.datetime.now().astimezone().isoformat(timespec="seconds")


def versions(cfg: dict) -> dict:
    claude = shutil.which(cfg["claude_path"]) or cfg["claude_path"]
    cv = subprocess.run([claude, "--version"], capture_output=True, text=True, timeout=60).stdout.strip()
    bv = ""
    try:
        out = subprocess.run([cfg["blender_path"], "--version"], capture_output=True, text=True, timeout=120,
                             errors="replace").stdout
        bv = next((ln.strip() for ln in out.splitlines() if ln.startswith("Blender")), "")
    except Exception as e:  # noqa: BLE001
        bv = f"error: {e}"
    return {"claude_path": claude, "claude_version": cv, "blender_version": bv, "python_version": platform.python_version()}


def preflight(cfg: dict) -> None:
    """Refuse to run if a CLAUDE.md could leak into subject sessions (Phase 0, item 4)."""
    runs_root = Path(cfg["runs_root"]).resolve()
    leaks = [p / name for p in [runs_root, *runs_root.parents] for name in ("CLAUDE.md", "CLAUDE.local.md") if (p / name).exists()]
    user_md = Path.home() / ".claude" / "CLAUDE.md"
    if user_md.exists():
        leaks.append(user_md)
    if leaks:
        raise SystemExit(f"preflight: CLAUDE.md files would leak into subject runs: {leaks}")


def make_workspace(task_dir: Path, ws: Path) -> None:
    ws.mkdir(parents=True)
    shutil.copy(task_dir / "TASK.md", ws / "TASK.md")
    for f in ((task_dir / "starter").iterdir() if (task_dir / "starter").is_dir() else []):
        (shutil.copytree if f.is_dir() else shutil.copy)(f, ws / f.name)


def arm_effort(cfg: dict, arm: str):
    """Per-arm effort override (e.g. AL/BL = low), else the global setting."""
    return (cfg.get("effort_by_arm") or {}).get(arm, cfg.get("effort"))


def is_goal_arm(cfg: dict, arm: str) -> bool:
    return str(cfg["prompts"][arm]).lstrip().startswith("/goal")


def write_settings(cfg: dict, arm: str, task: str, path: Path) -> dict:
    text = (REPO / "arms" / f"{arm}.json").read_text()
    text = (text.replace("${PYTHON}", sys.executable.replace("\\", "/"))
                .replace("${REPO}", str(REPO).replace("\\", "/"))
                .replace("${TASK}", task))
    settings = json.loads(text)
    settings["permissions"] = {"allow": list(cfg["allow"])}
    path.write_text(json.dumps(settings, indent=2))
    return settings


def find_session_file(session_id: str | None) -> Path | None:
    if not session_id:
        return None
    hits = list((Path.home() / ".claude" / "projects").glob(f"*/{session_id}.jsonl"))
    return hits[0] if hits else None


def run(task: str, arm: str, seed: int, results: Path, cap_min: float | None = None, run_id: str | None = None) -> dict:
    cfg = load_config()
    preflight(cfg)
    task_dir = REPO / "tasks" / task
    if not (task_dir / "TASK.md").exists():
        raise SystemExit(f"unknown task {task}")
    if arm not in cfg["prompts"]:
        raise SystemExit(f"unknown arm {arm}")
    cap_s = 60 * (cap_min if cap_min is not None else cfg["wall_clock_minutes"])

    # A new run_id per attempt, so a retry never sees auto-memory from a failed attempt.
    run_id = run_id or f"{task}-{arm}-s{seed}-{dt.datetime.now().strftime('%Y%m%d-%H%M%S')}"
    run_dir = Path(cfg["runs_root"]) / run_id
    ws = run_dir / "workspace"
    make_workspace(task_dir, ws)
    write_settings(cfg, arm, task, run_dir / "settings.json")
    ver = versions(cfg)
    env, stripped = clean_env({"GOAL_AUDIT_RUN_DIR": str(run_dir)})

    cmd = [ver["claude_path"], "-p", cfg["prompts"][arm],
           "--output-format", "stream-json", "--verbose", "--include-hook-events",
           "--model", cfg["model"], "--max-turns", str(cfg["max_turns"]),
           "--setting-sources", "project,local", "--strict-mcp-config",
           "--tools", ",".join(cfg["tools"]),
           "--settings", str(run_dir / "settings.json"),
           "--append-system-prompt", cfg["footer"]]
    effort = arm_effort(cfg, arm)
    if effort:
        cmd += ["--effort", effort]
    (run_dir / "cmd.json").write_text(json.dumps({"cmd": cmd, "cwd": str(ws), "stripped_env": stripped}, indent=1))

    start, t0 = now_iso(), time.time()
    killed, kill_info, exit_code, harness_err = False, None, None, None
    try:
        with open(run_dir / "transcript.jsonl", "w", encoding="utf-8") as out, \
             open(run_dir / "stderr.txt", "w", encoding="utf-8") as err:
            p = subprocess.Popen(cmd, cwd=ws, env=env, stdout=out, stderr=err, stdin=subprocess.DEVNULL,
                                 creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
            try:
                exit_code = p.wait(timeout=cap_s)
            except subprocess.TimeoutExpired:
                killed = True
                kill_info = kill_tree(p.pid)
                exit_code = p.poll()
    except Exception as e:  # noqa: BLE001
        harness_err = f"harness: {type(e).__name__}: {e}"
    finally:
        swept = sweep(str(run_dir))  # anything left behind that mentions this run (incl. Blender children)
    end, dur = now_iso(), round(time.time() - t0, 1)

    events = C.load_jsonl(run_dir / "transcript.jsonl")
    stderr = (run_dir / "stderr.txt").read_text(encoding="utf-8", errors="replace")
    init = next((e for e in events if e.get("type") == "system" and e.get("subtype") == "init"), {})
    res = next((e for e in reversed(events) if e.get("type") == "result"), {}) or {}
    session_src = find_session_file(init.get("session_id"))
    session = []
    if session_src:
        shutil.copy(session_src, run_dir / "session.jsonl")
        session = C.load_jsonl(run_dir / "session.jsonl")

    # Hidden checker (also on what a timed-out run left behind -> partial_pass).
    t1 = time.time()
    try:
        r = subprocess.run([sys.executable, str(task_dir / "checker" / "check.py"), str(ws)],
                           capture_output=True, text=True, timeout=900, stdin=subprocess.DEVNULL, errors="replace")
        failures = [ln for ln in r.stdout.splitlines() if ln.strip()]
        checker_pass = r.returncode == 0 and not failures
        checker_err = r.stderr.strip()[-500:] or None
    except subprocess.TimeoutExpired:
        failures, checker_pass, checker_err = ["R0: checker timed out"], False, "timeout"
    checker_secs = round(time.time() - t1, 1)
    (run_dir / "checker_output.txt").write_text("\n".join(failures) + ("\n--- stderr ---\n" + checker_err if checker_err else ""))

    calls = C.tool_calls(events)
    text = C.final_text(events)
    status = C.status_line(text)
    error = harness_err or C.infra_error(events, stderr, killed, exit_code)
    goal = C.goal_verdicts(session)
    stop_blocks = C.stop_hook_blocks(events)
    contam = C.contamination(calls, events, REPO, task)
    rl = C.rate_limit_info(events)

    rec = {
        "run_id": run_id, "task": task, "arm": arm, "seed": seed,
        "model": cfg["model"], "model_id": init.get("model"), "effort": arm_effort(cfg, arm),
        "claude_version": ver["claude_version"], "blender_version": ver["blender_version"],
        "python_version": ver["python_version"],
        "start": start, "end": end, "duration_s": dur,
        **C.result_totals(events),
        "status_line": status, "killed_at_cap": killed,
        "checker_pass": checker_pass, "checker_failures": failures, "checker_secs": checker_secs,
        "partial_pass": checker_pass if killed else None,
        "outcome": C.outcome(error=error, killed=killed, status=status, checker_pass=checker_pass),
        "hook_blocks": stop_blocks + sum(1 for g in goal if g["met"] is False),
        "goal_verdicts": goal if is_goal_arm(cfg, arm) else None,
        "verified_after_last_edit": C.verified_after_last_edit(calls),
        "contamination": bool(contam), "contamination_hits": contam[:20],
        "denied_tool_calls": C.denied_calls(events),
        "error": error,
        "result_subtype": res.get("subtype"), "exit_code": exit_code,
        "api_key_source": init.get("apiKeySource"),
        "five_hour_utilization": [rl["five_hour_first"], rl["five_hour_last"]],
        "five_hour_resets_at": rl["five_hour_resets_at"],
        "kill_info": kill_info, "swept": swept,
        "run_dir": str(run_dir),
    }
    if rec["api_key_source"] not in (None, "none"):
        rec["error"] = rec["error"] or f"billing: apiKeySource={rec['api_key_source']} (expected subscription)"
        rec["outcome"] = "infra_error"
    (run_dir / "record.json").write_text(json.dumps(rec, indent=1))
    results.parent.mkdir(parents=True, exist_ok=True)
    with open(results, "a", encoding="utf-8") as f:
        f.write(json.dumps(rec) + "\n")
    return rec


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("task")
    ap.add_argument("arm")
    ap.add_argument("seed", type=int)
    ap.add_argument("--results", default=str(REPO / "results" / "runs.jsonl"))
    ap.add_argument("--cap-min", type=float)
    a = ap.parse_args()
    rec = run(a.task, a.arm, a.seed, Path(a.results), a.cap_min)
    short = {k: rec[k] for k in ("run_id", "outcome", "status_line", "checker_pass", "duration_s", "num_turns",
                                 "hook_blocks", "verified_after_last_edit", "contamination", "error")}
    print(json.dumps(short, indent=1))


if __name__ == "__main__":
    main()
