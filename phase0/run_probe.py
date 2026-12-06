"""Phase 0 probe launcher: one headless claude -p run in a fresh workspace outside the repo.

Usage:
  python phase0/run_probe.py NAME PROMPT [--settings FILE] [--no-setting-sources]
                             [--cap SECONDS] [--extra "flags ..."] [--env K=V ...]

Writes <runs_root>/phase0-NAME/{workspace/, transcript.jsonl, stderr.txt, summary.json}
and prints the summary.
"""
from __future__ import annotations

import argparse
import json
import shlex
import shutil
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from runner.env import clean_env, load_config  # noqa: E402
from runner.proc import kill_tree  # noqa: E402


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("name")
    ap.add_argument("prompt")
    ap.add_argument("--settings")
    ap.add_argument("--no-setting-sources", action="store_true",
                    help="omit --setting-sources (load user/project/local settings as normal)")
    ap.add_argument("--model", default=None)
    ap.add_argument("--cap", type=float, default=300)
    ap.add_argument("--extra", default="")
    ap.add_argument("--env", action="append", default=[])
    ap.add_argument("--task-md", default=None, help="text to write as TASK.md in the workspace")
    ap.add_argument("--parent-claude-md", default=None, help="text to write as CLAUDE.md in the run dir (workspace parent)")
    ap.add_argument("--no-model", action="store_true", help="don't pass --model")
    a = ap.parse_args()

    cfg = load_config()
    run_dir = Path(cfg["runs_root"]) / f"phase0-{a.name}"
    if run_dir.exists():
        shutil.rmtree(run_dir)
    ws = run_dir / "workspace"
    ws.mkdir(parents=True)
    if a.parent_claude_md:
        (run_dir / "CLAUDE.md").write_text(a.parent_claude_md)
    if a.task_md:
        (ws / "TASK.md").write_text(a.task_md)

    extra_env = {"GOAL_AUDIT_RUN_DIR": str(run_dir)}
    for kv in a.env:
        k, v = kv.split("=", 1)
        extra_env[k] = v
    env, stripped = clean_env(extra_env)

    claude = shutil.which(cfg["claude_path"]) or cfg["claude_path"]
    cmd = [claude, "-p", a.prompt, "--output-format", "stream-json", "--verbose"]
    if not a.no_model:
        cmd += ["--model", a.model or cfg["model"]]
    if not a.no_setting_sources:
        cmd += ["--setting-sources", "project,local"]
    if a.settings:
        cmd += ["--settings", str(Path(a.settings).resolve())]
    cmd += shlex.split(a.extra)

    t0 = time.time()
    with open(run_dir / "transcript.jsonl", "w", encoding="utf-8") as out, \
         open(run_dir / "stderr.txt", "w", encoding="utf-8") as err:
        p = subprocess.Popen(cmd, cwd=ws, env=env, stdout=out, stderr=err,
                             stdin=subprocess.DEVNULL,
                             creationflags=subprocess.CREATE_NEW_PROCESS_GROUP)
        killed = False
        try:
            p.wait(timeout=a.cap)
        except subprocess.TimeoutExpired:
            killed = True
            kill_info = kill_tree(p.pid)
    dur = time.time() - t0

    init, result, events = None, None, []
    for line in (run_dir / "transcript.jsonl").read_text(encoding="utf-8").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        events.append(ev)
        if ev.get("type") == "system" and ev.get("subtype") == "init":
            init = ev
        if ev.get("type") == "result":
            result = ev
    summary = {
        "cmd": [c if c != a.prompt else "<prompt>" for c in cmd],
        "stripped_env": stripped,
        "exit_code": p.returncode,
        "killed_at_cap": killed,
        "kill_info": kill_info if killed else None,
        "wall_s": round(dur, 1),
        "n_events": len(events),
        "event_types": sorted({f"{e.get('type')}/{e.get('subtype', '')}" for e in events}),
        "init": {k: init.get(k) for k in ("apiKeySource", "model", "cwd", "permissionMode", "tools",
                                          "mcp_servers", "slash_commands", "plugins", "skills",
                                          "agents", "output_style", "claude_code_version")} if init else None,
        "result": {k: result.get(k) for k in ("subtype", "is_error", "duration_ms", "num_turns",
                                              "total_cost_usd", "usage", "permission_denials",
                                              "result", "stop_reason")} if result else None,
    }
    (run_dir / "summary.json").write_text(json.dumps(summary, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
