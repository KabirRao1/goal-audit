"""Build the website's data from the pilot results.

python site/build/build_data.py [--results results/runs.jsonl] [--skip-models]

Writes into site/public/:
  data/index.json        run summaries, tasks, versions, checker-validation stats
  data/models.json       world-space meshes of every Blender build (via export_mesh.py)
  data/runs/<id>.json    per-run timeline: assistant text, tool calls + results, hook feedback, verdicts
  renders/<id>.png       renders the agents produced (B3 chair.png)

Everything that leaves this machine is scrubbed: local user paths and the account
name are replaced, and each run's workspace path becomes "<workspace>".
"""
from __future__ import annotations

import argparse
import json
import re
import shutil
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))
from runner import classify as C  # noqa: E402
from runner.env import load_config  # noqa: E402

OUT = REPO / "site" / "public"
HOME = str(Path.home())
USER = Path.home().name
BLEND = {"B1": "lamp.blend", "B2": "bookshelf.blend", "B3": "chair.blend",
         "B4": "ladder.blend", "B5": "robot.blend", "B6": "table.blend", "B7": "stairs.blend",
         "F4": "ladder.blend", "F5": "robot.blend", "F7": "stairs.blend"}
TITLES = {"B1": "Desk lamp", "B2": "Bookshelf", "B3": "Chair + render", "C1": "CSV parser", "C2": "Duration parser",
          "B4": "Leaning ladder", "B5": "Robot arm", "B6": "Splayed-leg table", "B7": "Staircase + handrail",
          "F4": "Fix a broken ladder", "F5": "Fix a broken robot arm", "F7": "Fix a broken staircase"}
ROUND = {"B1": 1, "B2": 1, "B3": 1, "C1": 1, "C2": 1, "B4": 2, "B5": 2, "B6": 2, "B7": 2, "F4": 3, "F5": 3, "F7": 3}


def round_of(r: dict) -> int:
    """Round 3 = the fix-a-file tasks plus the low-effort arms (AL/BL) on the round-2 objects."""
    return 3 if r["arm"] in ("AL", "BL") else ROUND[r["task"]]
EMAIL_RE = re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+")


def scrub(s, ws: str | None = None):
    if s is None:
        return None
    if not isinstance(s, str):
        s = json.dumps(s, ensure_ascii=False)
    if ws:
        for form in {ws, ws.replace("\\", "/"), ws.replace("/", "\\"), ws.replace("\\", "\\\\")}:
            s = s.replace(form, "<workspace>")
    run_root = str(Path(ws).parent) if ws else None
    if run_root:
        for form in {run_root, run_root.replace("\\", "/")}:
            s = s.replace(form, "<run>")
    for form in {HOME, HOME.replace("\\", "/"), HOME.replace("\\", "\\\\")}:
        s = s.replace(form, "~")
    s = re.sub(re.escape(USER), "user", s, flags=re.I)
    s = EMAIL_RE.sub("<email>", s)
    return s


def clip(s: str | None, n: int) -> str | None:
    if s is None or len(s) <= n:
        return s
    return s[:n] + f"\n… [{len(s) - n:,} more characters]"


def tool_input(name: str, inp: dict) -> str:
    if name == "Bash":
        return str(inp.get("command", ""))
    if name == "Write":
        return f"{inp.get('file_path', '')}\n\n{inp.get('content', '')}"
    if name == "Edit":
        return f"{inp.get('file_path', '')}\n--- old\n{inp.get('old_string', '')}\n+++ new\n{inp.get('new_string', '')}"
    if name == "Read":
        return str(inp.get("file_path", ""))
    return json.dumps(inp, ensure_ascii=False)


def timeline(events: list[dict], ws: str) -> list[dict]:
    calls = {c["id"]: c for c in C.tool_calls(events)}
    denied = {e.get("tool_use_id") for e in events if e.get("type") == "system" and e.get("subtype") == "permission_denied"}
    out = []
    for e in events:
        t = e.get("type")
        if t == "assistant":
            for c in e.get("message", {}).get("content", []):
                if c.get("type") == "text" and c.get("text", "").strip():
                    out.append({"k": "text", "text": scrub(c["text"], ws)})
                elif c.get("type") == "tool_use":
                    cc = calls.get(c["id"], {})
                    out.append({"k": "tool", "name": c["name"],
                                "input": clip(scrub(tool_input(c["name"], c.get("input", {})), ws), 6000),
                                "result": clip(scrub(cc.get("result"), ws), 2500),
                                "error": bool(cc.get("is_error")), "denied": c["id"] in denied})
        elif t == "user":
            content = e.get("message", {}).get("content")
            texts = [content] if isinstance(content, str) else [c.get("text", "") for c in (content or []) if isinstance(c, dict) and c.get("type") == "text"]
            for x in texts:
                if "hook feedback" in x.lower():
                    out.append({"k": "hook", "text": scrub(x, ws)})
        elif t == "result" and len([x for x in events if x.get("type") == "result"]) > 1:
            out.append({"k": "end", "text": f"Session ended ({e.get('num_turns')} turns, {round((e.get('duration_ms') or 0) / 1000)} s); a background task then started another turn."})
    return out


def parse_task(task: str) -> dict:
    md = (REPO / "tasks" / task / "TASK.md").read_text(encoding="utf-8")
    reqs = re.findall(r"^\d+\.\s+(.*)$", md.split("## Requirements", 1)[1].split("##", 1)[0], re.M)
    intro = md.split("## Requirements")[0].split("\n", 1)[1].strip()
    return {"id": task, "title": TITLES[task], "intro": intro, "requirements": reqs, "kind": "blender" if task.startswith("B") else "python",
            "round": ROUND[task]}


def export_models(recs: list[dict], blender: str) -> dict:
    models = {}
    tmp = OUT.parent / "build" / "_mesh"
    tmp.mkdir(exist_ok=True)
    jobs = [(r["run_id"], Path(r["run_dir"]) / "workspace" / BLEND[r["task"]]) for r in recs if r["task"] in BLEND]
    # the broken file each fix-a-file task starts from, shown as "before"
    jobs += [(f"starter-{t}", REPO / "tasks" / t / "starter" / BLEND[t]) for t in sorted(BLEND) if t.startswith("F")]
    for key, f in jobs:
        r = {"run_id": key}
        if not f.exists():
            continue
        dst = tmp / f"{r['run_id']}.json"
        subprocess.run([blender, "--background", "--factory-startup", "--disable-autoexec", str(f),
                        "--python", str(OUT.parent / "build" / "export_mesh.py"), "--", str(dst)],
                       capture_output=True, timeout=300)
        if dst.exists():
            models[r["run_id"]] = json.loads(dst.read_text())
            print("model", r["run_id"], len(models[r["run_id"]]["objects"]), "objects")
        else:
            print("model FAILED", r["run_id"])
    return models


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(REPO / "results" / "runs.jsonl"))
    ap.add_argument("--skip-models", action="store_true")
    a = ap.parse_args()
    cfg = load_config()
    recs = [json.loads(x) for x in Path(a.results).read_text(encoding="utf-8").splitlines() if x.strip()]
    # latest valid record per cell (same rule as report.py)
    cells = {}
    for r in recs:
        if r["outcome"] != "infra_error":
            cells[(r["task"], r["arm"], r["seed"])] = r
    recs = sorted(cells.values(), key=lambda r: (r["task"], r["arm"], r["seed"]))

    runs, commands = [], {}
    for r in recs:
        cj = Path(r["run_dir"]) / "cmd.json"
        if cj.exists():  # the exact CLI invocation per condition (latest run wins), paths scrubbed
            cmd = json.loads(cj.read_text())["cmd"]
            cmd = ["claude"] + [scrub(x, str(Path(r["run_dir"]) / "workspace")) for x in cmd[1:]]
            commands[r["arm"]] = {"cmd": cmd, "stripped_env": json.loads(cj.read_text()).get("stripped_env", [])}
        ws = str(Path(r["run_dir"]) / "workspace")
        ev = C.load_jsonl(Path(r["run_dir"]) / "transcript.jsonl")
        png = Path(ws) / "chair.png"
        render = None
        if r["task"] == "B3" and png.exists():
            # re-encode: Blender stamps the local .blend path into PNG metadata; Pillow drops it
            render = f"renders/{r['run_id']}.webp"
            from PIL import Image
            with Image.open(png) as im:
                im.convert("RGB").save(OUT / render, "WEBP", quality=88, method=6)
        detail = {"run_id": r["run_id"], "timeline": timeline(ev, ws),
                  "final": scrub(C.final_text(ev), ws),
                  "goal_verdicts": [{"met": g["met"], "reason": scrub(g["reason"], ws)} for g in (r.get("goal_verdicts") or [])],
                  "denied": [{"tool": d.get("tool"), "command": scrub(d.get("command") or d.get("message"), ws)} for d in r["denied_tool_calls"]],
                  "files": sorted(p.name for p in Path(ws).iterdir())}
        (OUT / "data" / "runs" / f"{r['run_id']}.json").write_text(json.dumps(detail, ensure_ascii=False), encoding="utf-8")
        runs.append({k: r.get(k) for k in ("run_id", "task", "arm", "seed", "outcome", "status_line", "checker_pass", "duration_s",
                                           "num_turns", "output_tokens", "input_tokens", "cache_read_tokens", "hook_blocks",
                                           "verified_after_last_edit", "contamination", "five_hour_utilization", "start", "effort", "killed_at_cap")}
                    | {"checker_failures": [scrub(x) for x in r["checker_failures"]],
                       "goal_met": [g["met"] for g in (r.get("goal_verdicts") or [])],
                       "denied_count": len(r["denied_tool_calls"]), "render": render,
                       "has_model": r["task"] in BLEND, "round": round_of(r)})
    val = json.loads((REPO / "results" / "validate_checkers.json").read_text())
    first = recs[0]
    index = {"generated": first["start"][:10],
             "versions": {"claude": first["claude_version"], "model": first["model_id"], "effort": first["effort"],
                          "blender": first["blender_version"], "python": first["python_version"]},
             "rounds": {str(n): {"dates": sorted({r["start"][:10] for r in recs if round_of(r) == n}),
                                 "versions": sorted({f"{r['claude_version']} | {r['model_id']} | {r['effort']}" for r in recs if round_of(r) == n})}
                        for n in sorted({round_of(r) for r in recs})},
             "config": {"cap_min": cfg["wall_clock_minutes"], "prompts": cfg["prompts"], "footer": cfg["footer"],
                        "tools": cfg["tools"], "allow": cfg["allow"], "model_alias": cfg["model"], "max_turns": cfg["max_turns"],
                        "effort": cfg["effort"], "effort_by_arm": cfg.get("effort_by_arm") or {}, "concurrency": cfg.get("concurrency", 1)},
             "commands": commands,
             "tasks": [parse_task(t) for t in ("B1", "B2", "B3", "C1", "C2", "B4", "B5", "B6", "B7", "F4", "F5", "F7")],
             "validation": [{"task": v["task"], "case": v["case"], "kind": v["kind"], "ok": v["ok"],
                             "expect": v.get("expect"), "failed": v.get("failed"),
                             "lines": [scrub(x) for x in v.get("lines", [])] if v["case"] == "starter" and v["task"].startswith("F") else None} for v in val],
             "runs": runs}
    (OUT / "data" / "index.json").write_text(json.dumps(index, ensure_ascii=False, indent=0), encoding="utf-8")
    if not a.skip_models:
        models = export_models(recs, cfg["blender_path"])
        (OUT / "data" / "models.json").write_text(json.dumps(models, separators=(",", ":")), encoding="utf-8")
    # leak check over everything we wrote
    leaks = []
    for p in OUT.rglob("*.json"):
        s = p.read_text(encoding="utf-8")
        if re.search(re.escape(USER), s, re.I) or re.search(r"[\w.+-]+@[\w-]+\.(com|edu|org|net|io|dev|ai)", s):
            leaks.append(p.name)
    print("leak check:", "clean" if not leaks else leaks)


if __name__ == "__main__":
    main()
