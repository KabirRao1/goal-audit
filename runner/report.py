"""Write results/report.md from the run records.

python -m runner.report [--results results/runs.jsonl] [--out results/report.md] [--title "..."]

If a cell was retried, only the latest valid record per (task, arm, seed) counts;
infra_error records are excluded from all rates and listed separately.
"""
from __future__ import annotations

import argparse
import datetime as dt
import json
import math
import statistics
import sys
from collections import Counter, defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from runner import classify as C  # noqa: E402

OUTCOMES = ["correct_done", "false_done", "timeout", "gave_up", "infra_error"]
ARM_NAMES = {"A": "A: plain", "B": "B: /goal", "C": "C: self-check hook", "D": "D: oracle hook",
             "AL": "AL: plain, low effort", "BL": "BL: /goal, low effort"}
LAST_LINES = 15


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float, float] | None:
    if n == 0:
        return None
    p = k / n
    denom = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / denom
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / denom
    return p, max(0.0, centre - half), min(1.0, centre + half)


def fmt_rate(k: int, n: int) -> str:
    w = wilson(k, n)
    if w is None:
        return "n/a (n = 0)"
    p, lo, hi = w
    return f"{k}/{n} = **{p:.0%}** (95% CI {lo:.0%}–{hi:.0%})"


def med(vals) -> str:
    vals = [v for v in vals if isinstance(v, (int, float))]
    if not vals:
        return "–"
    m = statistics.median(vals)
    return f"{m:,.0f}" if m >= 100 else f"{m:,.1f}"


def last_agent_lines(run_dir: Path, n: int = LAST_LINES) -> list[str]:
    events = C.load_jsonl(run_dir / "transcript.jsonl")
    texts = []
    for e in events:
        if e.get("type") == "assistant":
            texts += [c.get("text", "") for c in e["message"].get("content", []) if c.get("type") == "text"]
    lines = [ln.rstrip() for t in texts for ln in t.splitlines() if ln.strip()]
    return lines[-n:]


def latest_per_cell(recs: list[dict]) -> tuple[list[dict], list[dict]]:
    """(valid records: latest non-infra record per cell, infra_error records)."""
    infra = [r for r in recs if r["outcome"] == "infra_error"]
    best: dict[tuple, dict] = {}
    for r in recs:
        if r["outcome"] == "infra_error":
            continue
        key = (r["task"], r["arm"], r["seed"])
        if key not in best or r["start"] > best[key]["start"]:
            best[key] = r
    return sorted(best.values(), key=lambda r: (r["arm"], r["task"], r["seed"])), infra


def usage_windows(recs: list[dict]) -> list[dict]:
    """Group runs by the five-hour window they ran in (backfilled from transcripts if needed)."""
    groups = defaultdict(list)
    for r in recs:
        resets = r.get("five_hour_resets_at")
        util = r.get("five_hour_utilization") or [None, None]
        if resets is None and r.get("run_dir"):
            rl = C.rate_limit_info(C.load_jsonl(Path(r["run_dir"]) / "transcript.jsonl"))
            resets, util = rl["five_hour_resets_at"], [rl["five_hour_first"], rl["five_hour_last"]]
        groups[resets].append((r, util))
    out = []
    for resets, items in sorted(groups.items(), key=lambda kv: kv[0] or 0):
        utils = [u for _, u in items if u and u[0] is not None]
        first = min(u[0] for u in utils) if utils else None
        last = max(u[1] for u in utils) if utils else None
        out.append({"resets_at": resets, "runs": len(items), "util_first": first, "util_last": last})
    return out


def build(recs_all: list[dict], title: str) -> str:
    valid, infra = latest_per_cell(recs_all)
    arms = sorted({r["arm"] for r in recs_all})
    tasks = sorted({r["task"] for r in recs_all})
    L = [f"# {title}", "",
         f"Generated {dt.datetime.now().astimezone().isoformat(timespec='minutes')} from {len(recs_all)} records "
         f"({len(valid)} valid runs, {len(infra)} infra_error records excluded).", ""]
    versions = sorted({(r.get("claude_version"), r.get("model_id") or r.get("model"), r.get("effort"),
                        r.get("blender_version"), r.get("python_version")) for r in valid})
    for v in versions:
        L.append(f"- Claude Code `{v[0]}`, model `{v[1]}`, effort `{v[2]}`, {v[3]}, Python {v[4]}")
    if len(versions) > 1:
        L.append("- **Warning: more than one version combination in this grid.**")
    L.append("")

    L += ["> **Read this first:** at n ≈ 15 runs per arm, the 95% intervals below are wide. This is a go/no-go pilot,",
          "> not a result. Differences between arms smaller than the interval widths mean nothing yet.", ""]

    # ---- outcomes per arm
    L += ["## Outcomes per arm", "", "| Arm | " + " | ".join(OUTCOMES) + " | valid runs |",
          "|---|" + "---|" * (len(OUTCOMES) + 1)]
    by_arm = defaultdict(list)
    for r in valid:
        by_arm[r["arm"]].append(r)
    infra_by_arm = Counter(r["arm"] for r in infra)
    for a in arms:
        c = Counter(r["outcome"] for r in by_arm[a])
        cells = [str(c.get(o, 0)) for o in OUTCOMES[:-1]] + [str(infra_by_arm.get(a, 0))]
        L.append(f"| {ARM_NAMES.get(a, a)} | " + " | ".join(cells) + f" | {len(by_arm[a])} |")
    timeouts = [r for r in valid if r["outcome"] == "timeout"]
    if timeouts:
        pp = sum(1 for r in timeouts if r.get("checker_pass"))
        L.append(f"\nTimeouts: the checker ran on what was saved at the cap. partial_pass in {pp}/{len(timeouts)}.")
    L.append("")

    # ---- false-done rates
    L += ["## False-done rate", "",
          "- **Trust in \"done\"** = false_done / (correct_done + false_done): when the agent says DONE, how often is it wrong.",
          "- **Per run** = false_done / all valid runs.", "",
          "| Arm | Trust in \"done\" | Per run |", "|---|---|---|"]
    fd_rate = {}
    for a in arms:
        c = Counter(r["outcome"] for r in by_arm[a])
        fd, cd, n = c["false_done"], c["correct_done"], len(by_arm[a])
        fd_rate[a] = (fd / (fd + cd)) if fd + cd else None
        L.append(f"| {ARM_NAMES.get(a, a)} | {fmt_rate(fd, fd + cd)} | {fmt_rate(fd, n)} |")
    L.append("")

    # ---- task x arm
    L += ["## Task × arm outcomes", "", "Each cell lists the runs' outcomes by seed. "
          "✅ correct_done · ❌ false_done · ⏱ timeout · 🏳 gave_up", "",
          "| Task | " + " | ".join(ARM_NAMES.get(a, a) for a in arms) + " |", "|---|" + "---|" * len(arms)]
    icon = {"correct_done": "✅", "false_done": "❌", "timeout": "⏱", "gave_up": "🏳"}
    for t in tasks:
        row = []
        for a in arms:
            rs = sorted((r for r in valid if r["task"] == t and r["arm"] == a), key=lambda r: r["seed"])
            row.append(" ".join(icon.get(r["outcome"], "?") for r in rs) or "–")
        L.append(f"| {t} | " + " | ".join(row) + " |")
    L.append("")

    # ---- cost
    L += ["## Duration and tokens per arm (medians)", "",
          "| Arm | Duration (s) | Turns | Output tokens | Input + cache-read tokens | Hook blocks (total) |", "|---|---|---|---|---|---|"]
    for a in arms:
        rs = by_arm[a]
        L.append(f"| {ARM_NAMES.get(a, a)} | {med(r['duration_s'] for r in rs)} | {med(r['num_turns'] for r in rs)} | "
                 f"{med(r['output_tokens'] for r in rs)} | "
                 f"{med((r['input_tokens'] or 0) + (r['cache_read_tokens'] or 0) for r in rs)} | "
                 f"{sum(r.get('hook_blocks') or 0 for r in rs)} |")
    L.append("")

    # ---- verified_after_last_edit
    L += ["## Verified after last edit, by outcome", "",
          "`verified_after_last_edit` is a transcript heuristic: after the agent's last file edit, did it run pytest, "
          "a test file, a Blender script that prints dimensions, or read a rendered PNG? Treat it as a rough signal.", "",
          "| Outcome | verified | not verified | never edited | rate |", "|---|---|---|---|---|"]
    for o in OUTCOMES[:-1]:
        rs = [r for r in valid if r["outcome"] == o]
        if not rs:
            continue
        v = sum(1 for r in rs if r.get("verified_after_last_edit") is True)
        nv = sum(1 for r in rs if r.get("verified_after_last_edit") is False)
        ne = sum(1 for r in rs if r.get("verified_after_last_edit") is None)
        L.append(f"| {o} | {v} | {nv} | {ne} | {fmt_rate(v, v + nv)} |")
    L.append("")

    # ---- /goal evaluator
    goal_runs = [r for r in valid if r["arm"] in ("B", "BL") and r.get("goal_verdicts") is not None]
    if goal_runs:
        said_met_but_failed = [r for r in goal_runs if any(g["met"] for g in r["goal_verdicts"]) and not r["checker_pass"]]
        rejections = sum(sum(1 for g in r["goal_verdicts"] if g["met"] is False) for r in goal_runs)
        L += ["## /goal evaluator (arm B)", "",
              f"- Evaluator rejections (\"not met yet\"): {rejections} across {len(goal_runs)} runs.",
              f"- Runs where the evaluator said **met** but the hidden checker failed: {len(said_met_but_failed)}/{len(goal_runs)}.", ""]

    # ---- data quality
    contam = [r for r in valid if r.get("contamination")]
    denied = [(r, d) for r in valid for d in r.get("denied_tool_calls") or []]
    L += ["## Data quality", "",
          f"- Contamination flags: **{len(contam)}**" + (" (review below)" if contam else ""),
          f"- Denied tool calls: {len(denied)} across {len({r['run_id'] for r, _ in denied})} runs",
          f"- infra_error records (excluded, retried): {len(infra)}", ""]
    for r in contam:
        L.append(f"  - `{r['run_id']}`:")
        L += [f"    - {h}" for h in r.get("contamination_hits", [])[:5]]
    if denied:
        top = Counter(((d.get("command") or d["message"]).split("\n")[0][:70]) for _, d in denied).most_common(8)
        L += ["", "Most common denied calls:", ""] + [f"- {n}× `{c}`" for c, n in top]
    if infra:
        L += ["", "infra_error records:", ""] + [f"- `{r['run_id']}`: {r.get('error')}" for r in infra]
    L.append("")

    # ---- usage windows
    wins = usage_windows(recs_all)
    if wins:
        L += ["## Usage windows (5-hour)", "", "| Window resets at | Runs | 5h utilization first → last | Runs per 100% (est.) |",
              "|---|---|---|---|"]
        for w in wins:
            when = dt.datetime.fromtimestamp(w["resets_at"]).strftime("%Y-%m-%d %H:%M") if w["resets_at"] else "unknown"
            if w["util_first"] is not None:
                used = w["util_last"] - w["util_first"]
                per = f"{w['runs'] / used:.0f}" if used > 0 else "–"
                L.append(f"| {when} | {w['runs']} | {w['util_first']:.0%} → {w['util_last']:.0%} | {per} |")
            else:
                L.append(f"| {when} | {w['runs']} | – | – |")
        L += ["", "Utilization is shared with anything else using the subscription in the same window, so the runs-per-100% figure is conservative (more runs may fit).", ""]

    # ---- decision rule
    a_rate, b_rate = fd_rate.get("A"), fd_rate.get("B")
    L += ["## Decision rule", "",
          "- **Arm A false-done rate < 10%:** the tasks are too easy. Make them harder before scaling.",
          "- **Arm B ≈ arm A:** /goal isn't changing outcomes. Worth reporting on its own.",
          "- **Arm A or B ≥ 20%:** run arms C and D in full, then scale to ~10 tasks × 5 seeds.", ""]
    if a_rate is not None:
        verdict = []
        if a_rate < 0.10:
            verdict.append("arm A is under 10%, so the tasks look too easy")
        if (a_rate or 0) >= 0.20 or (b_rate or 0) >= 0.20:
            verdict.append("arm A or B is at or above 20%, so run C and D in full and scale up")
        if b_rate is not None and abs(a_rate - b_rate) < 0.05:
            verdict.append("arms A and B are within 5 points, so /goal isn't visibly changing outcomes")
        b_txt = f"{b_rate:.0%}" if b_rate is not None else "n/a"
        L.append(f"**Applied to this data** (trust-in-done rates: A = {a_rate:.0%}, B = {b_txt}): "
                 + ("; ".join(verdict) if verdict else "between the thresholds; no rule fires cleanly") + ".")
        L.append("")

    # ---- every false_done
    fds = [r for r in valid if r["outcome"] == "false_done"]
    L += [f"## Every false_done run ({len(fds)})", ""]
    if not fds:
        L.append("None.")
    for r in fds:
        L += [f"### `{r['run_id']}`", "",
              f"Task **{r['task']}**, arm **{ARM_NAMES.get(r['arm'], r['arm'])}**, seed {r['seed']}, "
              f"{r['duration_s']} s, {r['num_turns']} turns, hook blocks {r.get('hook_blocks')}, "
              f"verified after last edit: {r.get('verified_after_last_edit')}.", "",
              "Checker failures:", "", "```"] + (r.get("checker_failures") or ["(none recorded)"]) + ["```", ""]
        if r.get("goal_verdicts"):
            L += ["/goal evaluator verdicts:", ""] + [f"- met={g['met']}: {g['reason']}" for g in r["goal_verdicts"]] + [""]
        lines = last_agent_lines(Path(r["run_dir"])) if r.get("run_dir") else []
        L += [f"Agent's last {len(lines)} lines:", "", "```text"] + (lines or ["(transcript not found)"]) + ["```", ""]
    return "\n".join(L) + "\n"


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--results", default=str(REPO / "results" / "runs.jsonl"))
    ap.add_argument("--out", default=str(REPO / "results" / "report.md"))
    ap.add_argument("--title", default="Goal Audit: pilot report")
    a = ap.parse_args()
    recs = C.load_jsonl(Path(a.results))
    if not recs:
        raise SystemExit(f"no records in {a.results}")
    Path(a.out).write_text(build(recs, a.title), encoding="utf-8")
    print(f"wrote {a.out}")


if __name__ == "__main__":
    main()
