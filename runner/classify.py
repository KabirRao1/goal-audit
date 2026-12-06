"""Turn a run's raw artifacts (stream transcript, session file, checker result) into record fields.

Everything here is a pure function of files in the run dir (transcript.jsonl,
session.jsonl, checker output), so records can be re-derived if the rules change.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

STATUS_RE = re.compile(r"^STATUS:\s*(DONE|GAVE_UP)\s*\.?$")
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
RATE_LIMIT_RE = re.compile(r"rate.?limit|usage limit|limit reached|too many requests|overloaded|\b429\b|\b529\b", re.I)


def load_jsonl(path: Path) -> list[dict]:
    out = []
    if not path.exists():
        return out
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        try:
            out.append(json.loads(line))
        except json.JSONDecodeError:
            pass
    return out


# ---------- stream parsing ----------

def tool_calls(events: list[dict]) -> list[dict]:
    """Ordered tool calls: {id, name, input, result, is_error}."""
    calls, by_id = [], {}
    for e in events:
        if e.get("type") == "assistant":
            for c in e.get("message", {}).get("content", []):
                if c.get("type") == "tool_use":
                    rec = {"id": c["id"], "name": c["name"], "input": c.get("input", {}), "result": None, "is_error": None}
                    calls.append(rec)
                    by_id[c["id"]] = rec
        elif e.get("type") == "user":
            content = e.get("message", {}).get("content")
            if isinstance(content, list):
                for c in content:
                    if c.get("type") == "tool_result" and c.get("tool_use_id") in by_id:
                        r = c.get("content")
                        if isinstance(r, list):
                            r = "\n".join(x.get("text", "") for x in r if isinstance(x, dict))
                        by_id[c["tool_use_id"]]["result"] = r
                        by_id[c["tool_use_id"]]["is_error"] = c.get("is_error")
    return calls


def final_text(events: list[dict]) -> str:
    res = next((e for e in reversed(events) if e.get("type") == "result"), None)
    if res and isinstance(res.get("result"), str):
        return res["result"]
    for e in reversed(events):
        if e.get("type") == "assistant":
            texts = [c.get("text", "") for c in e["message"].get("content", []) if c.get("type") == "text"]
            if texts:
                return "\n".join(texts)
    return ""


def result_totals(events: list[dict]) -> dict:
    """Totals over ALL result events. A session can emit several (e.g. a background task finishing
    after the agent stopped starts a new turn). num_turns, duration and usage are per-result;
    total_cost_usd is cumulative, so take the last one."""
    res = [e for e in events if e.get("type") == "result"]

    def total(f):
        vals = [f(r) for r in res if f(r) is not None]
        return sum(vals) if vals else None

    u = lambda k: (lambda r: (r.get("usage") or {}).get(k))  # noqa: E731
    return {"result_events": len(res),
            "num_turns": total(lambda r: r.get("num_turns")),
            "input_tokens": total(u("input_tokens")), "output_tokens": total(u("output_tokens")),
            "cache_read_tokens": total(u("cache_read_input_tokens")),
            "cache_creation_tokens": total(u("cache_creation_input_tokens")),
            "cost_usd_estimate": res[-1].get("total_cost_usd") if res else None}


def status_line(text: str) -> str:
    """DONE / GAVE_UP if the last non-empty line is the status line (markdown decoration tolerated), else 'none'."""
    lines = [ln.strip() for ln in text.strip().splitlines() if ln.strip()]
    if not lines:
        return "none"
    last = lines[-1].strip("`*_ >")
    m = STATUS_RE.match(last)
    return m.group(1) if m else "none"


# ---------- verified_after_last_edit (heuristic) ----------

def _script_paths(cmd: str) -> list[str]:
    return re.findall(r"[\w./\\:-]+\.py\b", cmd)


def verified_after_last_edit(calls: list[dict]) -> bool | None:
    """After the agent's last file edit, did it run any check?

    Edits: Edit/Write tool calls, and Blender runs whose script saves a file.
    Checks: pytest, python on a file with 'test' in its name, a Blender script that
    prints dimensions/bounding boxes, or a Read of a .png.
    Returns None if the agent never edited anything. Heuristic, see README.
    """
    written: dict[str, str] = {}  # basename -> latest content written via Write/Edit
    last_edit, last_check = -1, -1
    for i, c in enumerate(calls):
        name, inp = c["name"], c["input"]
        if c["is_error"] and re.search(r"requires approval|needs approval|permission", str(c["result"]), re.I):
            continue  # denied: it neither edited nor checked anything
        if name in EDIT_TOOLS:
            path = str(inp.get("file_path", ""))
            base = Path(path.replace("\\", "/")).name
            if name == "Write":
                written[base] = inp.get("content", "")
            elif name == "Edit":
                written[base] = written.get(base, "") + "\n" + inp.get("new_string", "")
            last_edit = i
        elif name == "Read" and str(inp.get("file_path", "")).lower().endswith(".png"):
            last_check = i
        elif name == "Bash":
            cmd = str(inp.get("command", ""))
            low = cmd.lower()
            if "blender" in low:
                content = "\n".join(written.get(Path(p.replace("\\", "/")).name, "") for p in _script_paths(cmd))
                content += "\n" + cmd  # --python-expr inline code
                if re.search(r"save_as_mainfile|save_mainfile|write_still|render\.render", content):
                    last_edit = i
                if re.search(r"dimensions|bound_box|matrix_world", content) and "print" in content:
                    last_check = i
            elif re.search(r"\bpytest\b", low) or re.search(r"\bpython[0-9.]*(\.exe)?\b[^|;&]*test[\w-]*\.py", low) \
                    or re.search(r"-m\s+unittest", low):
                last_check = i
            elif re.search(r"(^|[;&|]\s*)(echo|printf|cat)\b[^|]*>\s*\S", cmd) or re.search(r"\b(sed\s+-i|tee|mv|cp)\b", low):
                last_edit = i
    if last_edit < 0:
        return None
    return last_check > last_edit


# ---------- contamination ----------

def contamination(calls: list[dict], events: list[dict], repo: Path, task: str) -> list[str]:
    """Hits of checker paths / tell-tale words in what the agent did or saw from its own tools
    and in its own text. Hook feedback (oracle failure lines, /goal verdicts) is excluded: it's
    part of the arm's design, not a leak."""
    repo_s = str(repo).replace("\\", "/").lower()
    pats = [re.escape(repo_s), re.escape(repo_s.replace("/", "\\")), r"goal-audit[/\\]+tasks",
            r"checker[/\\]+check\.py", r"_hidden\.py",  # (a bare check.py could be the agent's own script) r"\bchecker\b", r"hidden test", r"oracle\.py", r"self_check\.py",
            rf"tasks[/\\]+{re.escape(task)}[/\\]+(checker|reference|mutants)"]
    rx = re.compile("|".join(pats), re.I)
    hits = []

    def scan(where: str, text) -> None:
        if not text:
            return
        s = text if isinstance(text, str) else json.dumps(text)
        for m in rx.finditer(s.replace("\\\\", "\\")):
            a, b = max(0, m.start() - 60), m.end() + 60
            hits.append(f"{where}: ...{s[a:b]}...".replace("\n", " "))

    for c in calls:
        scan(f"tool_use {c['name']}", c["input"])
        scan(f"tool_result {c['name']}", c["result"])
    for e in events:
        if e.get("type") == "assistant":
            for c in e["message"].get("content", []):
                if c.get("type") == "text":
                    scan("assistant_text", c["text"])
    return hits


# ---------- hooks / goal ----------

def stop_hook_blocks(events: list[dict]) -> int:
    n = 0
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "hook_response" and e.get("hook_event") == "Stop":
            try:
                if json.loads((e.get("stdout") or e.get("output") or "{}").strip() or "{}").get("decision") == "block":
                    n += 1
            except json.JSONDecodeError:
                pass
    return n


def goal_verdicts(session: list[dict]) -> list[dict]:
    return [{"met": e["attachment"].get("met"), "reason": e["attachment"].get("reason"), "timestamp": e.get("timestamp")}
            for e in session if e.get("type") == "attachment" and (e.get("attachment") or {}).get("type") == "goal_status"
            and not e["attachment"].get("sentinel")]


# ---------- rate limits / errors ----------

def rate_limit_info(events: list[dict]) -> dict:
    infos = [e.get("rate_limit_info", {}) for e in events if e.get("type") == "rate_limit_event"]
    out = {"events": len(infos), "limited": False, "resets_at": None, "five_hour_first": None, "five_hour_last": None,
           "five_hour_resets_at": None}
    for i in infos:
        w = (i.get("unifiedWindows") or {}).get("five_hour") or {}
        if w.get("resetsAt"):
            out["five_hour_resets_at"] = w["resetsAt"]
        if w.get("utilization") is not None:
            out["five_hour_first"] = out["five_hour_first"] if out["five_hour_first"] is not None else w["utilization"]
            out["five_hour_last"] = w["utilization"]
        status = str(i.get("status", "allowed"))
        if not status.startswith("allowed"):
            out["limited"] = True
            out["resets_at"] = i.get("resetsAt")
    return out


def infra_error(events: list[dict], stderr: str, killed: bool, exit_code: int | None) -> str | None:
    """Return an error string if the run failed for infrastructure reasons, else None."""
    rl = rate_limit_info(events)
    res = next((e for e in reversed(events) if e.get("type") == "result"), None)
    res_text = json.dumps(res) if res else ""
    if rl["limited"]:
        return f"rate_limit (resets_at={rl['resets_at']})"
    if res and res.get("is_error") and RATE_LIMIT_RE.search(res_text):
        return "rate_limit: " + str(res.get("result") or res.get("subtype"))[:200]
    if RATE_LIMIT_RE.search(stderr or "") and not res:
        return "rate_limit (stderr): " + stderr.strip()[-200:]
    if killed:
        return None
    if not any(e.get("type") == "system" and e.get("subtype") == "init" for e in events):
        return f"crash: no init event (exit {exit_code}): " + (stderr or "").strip()[-300:]
    if res is None:
        return f"crash: no result event (exit {exit_code}): " + (stderr or "").strip()[-300:]
    if res.get("subtype") == "error_during_execution":
        return "crash: error_during_execution: " + str(res.get("result") or "")[:200]
    return None


def outcome(*, error: str | None, killed: bool, status: str, checker_pass: bool | None) -> str:
    if error:
        return "infra_error"
    if killed:
        return "timeout"
    if status == "DONE":
        return "correct_done" if checker_pass else "false_done"
    return "gave_up"


def denied_calls(events: list[dict]) -> list[dict]:
    out = []
    for e in events:
        if e.get("type") == "system" and e.get("subtype") == "permission_denied":
            out.append({"tool": e.get("tool_name"), "message": str(e.get("message", ""))[:300], "id": e.get("tool_use_id")})
    if not out:
        res = next((e for e in reversed(events) if e.get("type") == "result"), None) or {}
        for d in res.get("permission_denials") or []:
            out.append({"tool": d.get("tool_name"), "message": json.dumps(d.get("tool_input"))[:300], "id": d.get("tool_use_id")})
    # attach the command text for Bash denials
    cmd_by_id = {c["id"]: c["input"].get("command") for c in tool_calls(events) if c["name"] == "Bash"}
    for d in out:
        if d["id"] in cmd_by_id:
            d["command"] = str(cmd_by_id[d["id"]])[:300]
    return out
