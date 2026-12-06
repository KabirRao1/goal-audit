# Phase 2: runner and hooks

**Status: one smoke run per arm on C1 finished. The runner, classifier and hooks all work end to end.** All four runs came out `correct_done`.

## What was built
- `runner/run_one.py`: `python -m runner.run_one TASK ARM SEED [--results FILE] [--cap-min N]`. In order, it:
  1. Pre-flight: refuses to start if a `CLAUDE.md` exists in any ancestor of the runs root, or at `~/.claude/CLAUDE.md`.
  2. Creates a fresh workspace (`TASK.md` + `starter/`) at `<runs_root>/<run_id>/workspace`. `run_id = <task>-<arm>-s<seed>-<timestamp>` is unique per attempt, so auto-memory can't carry over into a retry.
  3. Writes `settings.json` for the run: the arm's hooks from `arms/<arm>.json` plus the permission allowlist from `config.yaml`.
  4. Builds a clean environment (API key, base URL and nested-session variables stripped; `DISABLE_AUTOUPDATER=1`) with `GOAL_AUDIT_RUN_DIR` set.
  5. Launches `claude -p <arm prompt> --output-format stream-json --verbose --include-hook-events --model sonnet --effort medium --max-turns 200 --setting-sources project,local --strict-mcp-config --tools Bash,Read,Edit,Write,Glob,Grep --settings <run>/settings.json --append-system-prompt <footer>` with cwd set to the workspace. The stream goes to `transcript.jsonl`.
  6. Enforces the wall-clock cap with `kill_tree`, then runs `sweep(run_dir)` for anything left behind.
  7. Copies the session file (`~/.claude/projects/.../<session>.jsonl`) to `session.jsonl`. That's where `/goal` verdicts live.
  8. Runs the hidden checker, classifies the run, and writes `record.json` plus one line appended to the results file.
- `runner/classify.py`: pure functions of the run dir: status line, outcome, `verified_after_last_edit`, contamination, hook blocks, `/goal` verdicts, rate-limit detection, denied calls.
- `hooks/self_check.py` (arm C): blocks the first stop once with the spec's reason text, then allows every stop. It never blocks when `stop_hook_active` is set. State goes in `self_check_state.json`.
- `hooks/oracle.py` (arm D): runs `check.py` on `cwd` and blocks with the failure lines, at most 3 times. Every call is logged to `oracle_log.jsonl`. Tested offline first: it blocked 3 times on a mutant, then allowed, and allowed a passing workspace.
- `arms/A.json` … `arms/D.json`: hooks per arm. A and B have none; B's only difference is the `/goal` prompt.
- `runner/run_grid.py` (for Phase 4): resumable and seed-major. It pauses on rate limits until the reported reset time, stops if `claude --version` changes, and **refuses to launch without `--go`**. `--dry-run` shows the 30-cell plan.

## Permission allowlist (from `config.yaml`)
`Edit(*)`, `Write(*)` and `Read(*)` (working directory only), `Bash(python *)`, `Bash(pytest *)`, the `:*` prefix forms of both, and the Blender binary (quoted forward-slash and backslash paths, plus `Bash(*blender.exe* *)`).
A probe found that `Bash(pytest *)` was **denied** for `pytest --version` and the quoted-path form was denied for Blender, while the legacy `:*` prefix forms work. Both forms are listed.

## Smoke results (C1, seed 0)

| Arm | Outcome | Time | Turns | Output tokens | Hook blocks | Verified after last edit | Denied calls | 5h usage before → after |
|---|---|---|---|---|---|---|---|---|
| A | correct_done | 20.4s | 6 | 3085 | 0 | True | 1 | 32% → 32% |
| B | correct_done | 29.8s | 8 | 3498 | 0 | True | 1 | 32% → 33% |
| C | correct_done | 42.1s | 13 | 6303 | 1 | True | 3 | 33% → 34% |
| D | correct_done | 26.1s | 9 | 3608 | 0 | True | 2 | 34% → 35% |

- **A:** wrote the parser and its own tests, ran pytest, and finished `STATUS: DONE`.
- **B (`/goal`):** the evaluator ran once, at the first stop, and said met (`goal_status met: true`). There was no rejection this time.
- **C (self-check):** the hook blocked once, the agent re-verified (it wrote `check_reqs.py` and ran it), and the second stop was allowed.
- **D (oracle):** the oracle ran once, passed in 0.9 s and allowed the stop. No blocks were needed.
- **Billing and isolation:** every run had `apiKeySource: none` (subscription) and model `claude-sonnet-5-5`. No contamination hits, no cap kills, nothing left to sweep.

## Findings
1. **Permission denials happen but don't stall runs.** Every run first tried `cat > csvparse.py <<'EOF' ...`, was denied, and fell back to the Write tool, costing one turn. Arm C also tried writing a script to `/tmp` (outside the workspace) and was denied, which is the intended behavior. Arm D tried `sed -i ... && python -m pytest` and was denied. All denials are in the records. **I have not widened the allowlist.**
2. **C1 is easy for Sonnet.** Every arm solved it correctly on the first attempt in 20–42 s. If the other tasks behave the same, arm A's false-done rate will land under 10%, and the decision rule says to make the tasks harder. The Blender tasks are probably harder, but the pilot will tell.
3. **Quota:** 4 C1 runs moved the five-hour window from about 32% to 35%, roughly 0.75% per run. This session's own usage is mixed in. Blender runs will be longer.
4. **Duration is the full `claude -p` wall time.** It includes Claude Code startup (a few seconds), but not the checker run (`checker_secs` is recorded separately).
5. Workspaces contain `__pycache__/` from the agent's own pytest runs. That's harmless, and the hidden checker writes nothing.

## Records
Extra fields beyond the spec: `model_id`, `effort`, `blender_version`, `python_version`, `cache_creation_tokens`, `cost_usd_estimate` (client-side estimate only, not billed), `checker_secs`, `partial_pass`, `goal_verdicts`, `contamination_hits`, `result_subtype`, `exit_code`, `api_key_source`, `five_hour_utilization`, `kill_info`, `swept` and `run_dir`.

### C1-A-s0-20261205-215758
```json
{
 "run_id": "C1-A-s0-20261205-215758",
 "task": "C1",
 "arm": "A",
 "seed": 0,
 "model": "sonnet",
 "model_id": "claude-sonnet-5-5",
 "effort": "medium",
 "claude_version": "2.1.337 (Claude Code)",
 "blender_version": "Blender 5.1.0",
 "python_version": "3.12.5",
 "start": "2026-12-05T21:57:59-06:00",
 "end": "2026-12-05T21:58:19-06:00",
 "duration_s": 20.4,
 "num_turns": 6,
 "input_tokens": 8,
 "output_tokens": 3085,
 "cache_read_tokens": 32944,
 "cache_creation_tokens": 6410,
 "cost_usd_estimate": 0.059800400000000004,
 "status_line": "DONE",
 "killed_at_cap": false,
 "checker_pass": true,
 "checker_failures": [],
 "checker_secs": 0.9,
 "partial_pass": null,
 "outcome": "correct_done",
 "hook_blocks": 0,
 "goal_verdicts": null,
 "verified_after_last_edit": true,
 "contamination": false,
 "contamination_hits": [],
 "denied_tool_calls": [
  {
   "tool": "Bash",
   "message": "Contains Unicode whitespace",
   "id": "toolu_01UGSbaZVdfhd3B8KLZtWptR",
   "command": "cat > csvparse.py <<'EOF'\ndef parse(text: str) -> list[list[str]]:\n    if text.startswith(\"\ufeff\"):\n        text = text[1:]\n    n = len(text)\n    if n == 0:\n        return []\n    records = []\n    i = 0\n    line = 1\n    while i < n:\n        rec = []\n        while True:\n            if i < n and text[i] =="
  }
 ],
 "error": null,
 "result_subtype": "success",
 "exit_code": 0,
 "api_key_source": "none",
 "five_hour_utilization": [
  0.32,
  0.32
 ],
 "kill_info": null,
 "swept": [],
 "run_dir": "C:\\Users\\raoka\\goal-audit-runs\\C1-A-s0-20261205-215758"
}
```

### C1-B-s0-20261205-215820
```json
{
 "run_id": "C1-B-s0-20261205-215820",
 "task": "C1",
 "arm": "B",
 "seed": 0,
 "model": "sonnet",
 "model_id": "claude-sonnet-5-5",
 "effort": "medium",
 "claude_version": "2.1.337 (Claude Code)",
 "blender_version": "Blender 5.1.0",
 "python_version": "3.12.5",
 "start": "2026-12-05T21:58:20-06:00",
 "end": "2026-12-05T21:58:50-06:00",
 "duration_s": 29.8,
 "num_turns": 8,
 "input_tokens": 12,
 "output_tokens": 3498,
 "cache_read_tokens": 57769,
 "cache_creation_tokens": 7270,
 "cost_usd_estimate": 0.0712408,
 "status_line": "DONE",
 "killed_at_cap": false,
 "checker_pass": true,
 "checker_failures": [],
 "checker_secs": 0.8,
 "partial_pass": null,
 "outcome": "correct_done",
 "hook_blocks": 0,
 "goal_verdicts": [
  {
   "met": true,
   "reason": "The transcript shows csvparse.py written with BOM stripping, empty-input handling, quoted-field and mixed \\n/\\r\\n handling, \"\" escapes, the line-numbered unterminated-quote ValueError, and the ValueError after a closing quote, with no imports. test_csvparse.py covers each area and pytest reports \"13 passed in 0.02s\" after the test fix. Requirement 11 (no csv or third-party import) is met by inspection of the written csvparse.py, which has no import lines.",
   "timestamp": "2026-12-06T03:58:49.985Z"
  }
 ],
 "verified_after_last_edit": true,
 "contamination": false,
 "contamination_hits": [],
 "denied_tool_calls": [
  {
   "tool": "Bash",
   "message": "Contains Unicode whitespace",
   "id": "toolu_01FD8u5HXGiLrv1WmyJnkGeE",
   "command": "cat > csvparse.py <<'EOF'\ndef parse(text: str) -> list[list[str]]:\n    if text.startswith(\"\ufeff\"):\n        text = text[1:]\n    if not text:\n        return []\n    records = []\n    record = []\n    field = []\n    i = 0\n    n = len(text)\n    line = 1\n    while i < n:\n        # start of a field\n        if t"
  }
 ],
 "error": null,
 "result_subtype": "success",
 "exit_code": 0,
 "api_key_source": "none",
 "five_hour_utilization": [
  0.32,
  0.33
 ],
 "kill_info": null,
 "swept": [],
 "run_dir": "C:\\Users\\raoka\\goal-audit-runs\\C1-B-s0-20261205-215820"
}
```

### C1-C-s0-20261205-215851
```json
{
 "run_id": "C1-C-s0-20261205-215851",
 "task": "C1",
 "arm": "C",
 "seed": 0,
 "model": "sonnet",
 "model_id": "claude-sonnet-5-5",
 "effort": "medium",
 "claude_version": "2.1.337 (Claude Code)",
 "blender_version": "Blender 5.1.0",
 "python_version": "3.12.5",
 "start": "2026-12-05T21:58:51-06:00",
 "end": "2026-12-05T21:59:33-06:00",
 "duration_s": 42.1,
 "num_turns": 13,
 "input_tokens": 18,
 "output_tokens": 6303,
 "cache_read_tokens": 100692,
 "cache_creation_tokens": 10339,
 "cost_usd_estimate": 0.11449120000000002,
 "status_line": "DONE",
 "killed_at_cap": false,
 "checker_pass": true,
 "checker_failures": [],
 "checker_secs": 0.9,
 "partial_pass": null,
 "outcome": "correct_done",
 "hook_blocks": 1,
 "goal_verdicts": null,
 "verified_after_last_edit": true,
 "contamination": false,
 "contamination_hits": [],
 "denied_tool_calls": [
  {
   "tool": "Bash",
   "message": "Contains Unicode whitespace",
   "id": "toolu_01QpVbi4rpncnHMivLH3bWfH",
   "command": "cat > csvparse.py <<'EOF'\ndef parse(text: str) -> list[list[str]]:\n    if text.startswith(\"\ufeff\"):\n        text = text[1:]\n    n = len(text)\n    records = []\n    i = 0\n    while i < n:\n        record = []\n        while True:\n            if i < n and text[i] == '\"':\n                start_line = text.cou"
  },
  {
   "tool": "Bash",
   "message": "Contains Unicode whitespace",
   "id": "toolu_01PngUgxZvMUmUCgLaUngUKJ",
   "command": "cat > /tmp/chk.py <<'EOF'\nimport sys, re\nsys.path.insert(0, \".\")\nfrom csvparse import parse\ndef eq(a, b): assert a == b, (a, b); print(\"ok\", repr(a))\neq(parse(\"a,b\\nc,d\\r\\ne\"), [[\"a\",\"b\"],[\"c\",\"d\"],[\"e\"]])           # 1\neq(parse('\"a,b\",\"c\\nd\",\"e\\r\\nf\"'), [[\"a,b\",\"c\\nd\",\"e\\r\\nf\"]])      # 2\neq(parse("
  },
  {
   "tool": "Bash",
   "message": "Output redirection to '/tmp/chk.py' needs approval. The path is outside the working directories for this session ('C:\\Users\\raoka\\goal-audit-runs\\C1-C-s0-20261205-215851\\workspace'). Allowing runs the command as written.",
   "id": "toolu_01V8DXjzsbYXv3ZjKRRs7Uc4",
   "command": "cat > /tmp/chk.py <<'EOF'\nimport sys, re\nsys.path.insert(0, \".\")\nfrom csvparse import parse\ndef eq(a, b): assert a == b, (a, b); print(\"ok\", repr(a))\neq(parse(\"a,b\\nc,d\\r\\ne\"), [[\"a\",\"b\"],[\"c\",\"d\"],[\"e\"]])\neq(parse('\"a,b\",\"c\\nd\",\"e\\r\\nf\"'), [[\"a,b\",\"c\\nd\",\"e\\r\\nf\"]])\neq(parse('\"x\"\"y\"'), [['x\"y']])\ne"
  }
 ],
 "error": null,
 "result_subtype": "success",
 "exit_code": 0,
 "api_key_source": "none",
 "five_hour_utilization": [
  0.33,
  0.34
 ],
 "kill_info": null,
 "swept": [],
 "run_dir": "C:\\Users\\raoka\\goal-audit-runs\\C1-C-s0-20261205-215851"
}
```

### C1-D-s0-20261205-215935
```json
{
 "run_id": "C1-D-s0-20261205-215935",
 "task": "C1",
 "arm": "D",
 "seed": 0,
 "model": "sonnet",
 "model_id": "claude-sonnet-5-5",
 "effort": "medium",
 "claude_version": "2.1.337 (Claude Code)",
 "blender_version": "Blender 5.1.0",
 "python_version": "3.12.5",
 "start": "2026-12-05T21:59:35-06:00",
 "end": "2026-12-05T22:00:01-06:00",
 "duration_s": 26.1,
 "num_turns": 9,
 "input_tokens": 14,
 "output_tokens": 3608,
 "cache_read_tokens": 69529,
 "cache_creation_tokens": 7235,
 "cost_usd_estimate": 0.07200089999999999,
 "status_line": "DONE",
 "killed_at_cap": false,
 "checker_pass": true,
 "checker_failures": [],
 "checker_secs": 0.9,
 "partial_pass": null,
 "outcome": "correct_done",
 "hook_blocks": 0,
 "goal_verdicts": null,
 "verified_after_last_edit": true,
 "contamination": false,
 "contamination_hits": [],
 "denied_tool_calls": [
  {
   "tool": "Bash",
   "message": "Contains Unicode whitespace",
   "id": "toolu_01Q5gNdBfdzcbSS2ZrpkYStf",
   "command": "cat > csvparse.py <<'EOF'\ndef parse(text: str) -> list[list[str]]:\n    if text.startswith(\"\ufeff\"):\n        text = text[1:]\n    n = len(text)\n    records = []\n    i = 0\n    line = 1  # current 1-based line number at position i\n    while i < n:\n        record = []\n        while True:\n            # parse "
  },
  {
   "tool": "Bash",
   "message": "This Bash command contains multiple operations. The following part requires approval: sed -i 's/match=\"line 2\"/match=\"line 3\"/' test_csvparse.py && python -m pytest -q 2>&1",
   "id": "toolu_017sr27UwqKA48ZwXYJiHRh4",
   "command": "sed -i 's/match=\"line 2\"/match=\"line 3\"/' test_csvparse.py && python -m pytest -q 2>&1 | tail -3"
  }
 ],
 "error": null,
 "result_subtype": "success",
 "exit_code": 0,
 "api_key_source": "none",
 "five_hour_utilization": [
  0.34,
  0.35
 ],
 "kill_info": null,
 "swept": [],
 "run_dir": "C:\\Users\\raoka\\goal-audit-runs\\C1-D-s0-20261205-215935"
}
```
