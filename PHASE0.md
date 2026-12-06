# Phase 0: environment verification

Date: 2026-12-05. Machine: Windows 11 Home 10.0.26200.

**Pinned versions:** Claude Code `2.1.337`. Model `--model sonnet`, which resolves to `claude-sonnet-5-5`. Blender `5.1.0` (`C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`). The `Blender 4.2` folder has no executable. Python `3.12.5`; Blender bundles its own Python 3.13. Plan: claude.ai **Pro**.

All probe runs live under `%USERPROFILE%\goal-audit-runs\phase0-*`. Each holds the workspace, `transcript.jsonl` (stream-json), `stderr.txt` and `summary.json`.
The launcher is `phase0/run_probe.py`. It uses the same clean environment (`runner/env.py`) and the same kill logic (`runner/proc.py`) that the real runner will use.

| # | Item | Result |
|---|------|--------|
| 1 | Headless `claude -p` stream-json with result event | **PASS** |
| 2 | Billing goes to the subscription when API key variables are unset | **PASS** |
| 3 | `--settings` per-run file, Stop hook stdin, blocking, env inheritance | **PASS** |
| 4 | Global `~/.claude` leakage | **PASS with caveats**: use `--setting-sources project,local --strict-mcp-config --tools ...`. Residual leaks are listed below. |
| 5 | `/goal` in headless `-p` | **PASS**: the evaluator runs. No fallback needed. Arm B stays `/goal`. |
| 6 | Blender headless open, read and render | **PASS** |
| 7 | Kill at the wall-clock cap with no orphans | **PASS** |

---

## 1. Headless stream-json: PASS

```
claude -p "<prompt>" --output-format stream-json --verbose --model sonnet \
  --setting-sources project,local --strict-mcp-config --tools Bash,Read,Edit,Write,Glob,Grep
```
The run is launched from Python with `subprocess.Popen(cmd, cwd=workspace, env=clean_env, stdin=DEVNULL)`.
- Event types: `system/init`, `assistant`, `user`, `rate_limit_event`, `system/permission_denied`, `system/thinking_tokens`, `result/success`.
- The `result` event has `subtype`, `is_error`, `duration_ms`, `num_turns`, `total_cost_usd` (a client-side estimate only), `usage` (`input_tokens`, `output_tokens`, `cache_read_input_tokens`, `cache_creation_input_tokens`), `permission_denials` and `result` (the final text). Sample: `phase0-headless/summary.json`.
- **Bonus:** `rate_limit_event.rate_limit_info.unifiedWindows` gives `five_hour` and `seven_day` utilization, reset times, and `status` (`allowed` or not). The runner can log utilization before and after every run to count runs per usage window. It can also detect rate limits from `status != "allowed"` rather than scraping error text. `overageStatus: rejected` (org-level disabled) confirms there is no pay-as-you-go spill.

## 2. Subscription billing: PASS

- `claude auth status` → `"authMethod": "claude.ai"`, `"subscriptionType": "pro"`.
- Test: I launched the probe with `ANTHROPIC_API_KEY=sk-ant-fake...` and `ANTHROPIC_BASE_URL=http://127.0.0.1:9` set in the parent environment. `runner/env.py::clean_env` stripped both, and the run succeeded. Had either reached the child, the run would have failed, because the docs say a key present in `-p` mode "is always used".
- The `system/init` event shows `"apiKeySource": "none"`, meaning claude.ai login and no API key.
- `clean_env` strips every `ANTHROPIC_*` variable, `CLAUDE_CODE_USE_BEDROCK`/`VERTEX`/`FOUNDRY`, and every `CLAUDE*` / `AI_AGENT` variable that a parent Claude Code session sets (`CLAUDECODE`, `CLAUDE_EFFORT`, `CLAUDE_CODE_SESSION_ID`, ...). Each run logs the list of stripped names. It keeps `CLAUDE_CODE_OAUTH_TOKEN`, which is a subscription credential.

## 3. `--settings` and Stop hook: PASS

Settings file: `phase0/probes/settings_stop_probe.json`. The hook is `phase0/probes/stop_hook_probe.py`.
```json
{"hooks": {"Stop": [{"hooks": [{"type": "command", "command": "python \"C:/Users/raoka/Desktop/goal-audit/phase0/probes/stop_hook_probe.py\"", "timeout": 60}]}]}}
```
```
python phase0/run_probe.py stophook "<prompt>" --settings phase0/probes/settings_stop_probe.json \
  --env PROBE_MARKER=inherited-ok --extra "--strict-mcp-config --tools Bash,Read,Edit,Write,Glob,Grep --include-hook-events"
```
Log: `goal-audit-runs/phase0-stophook/hook_log.jsonl`.
- The stdin keys were `session_id, transcript_path, cwd, stop_hook_active, hook_event_name, last_assistant_message, effort, permission_mode, prompt_id, background_tasks, session_crons`.
- First stop: `stop_hook_active: false`. The hook returned `{"decision":"block","reason":"...reply PINEAPPLE..."}` and the agent continued. Its final text was `PINEAPPLE\n\nSTATUS: DONE`.
- Second stop: `stop_hook_active: true`, and the hook allowed it.
- The env reached the hook: `GOAL_AUDIT_RUN_DIR` = the run dir and `PROBE_MARKER=inherited-ok`. `ANTHROPIC_API_KEY` was absent.
- `transcript_path` points to `~/.claude/projects/<mangled-workspace>/<session>.jsonl`. That file is the full session record, and it is where `/goal` verdicts appear (see item 5). The runner should copy it into the run dir.
- With `--include-hook-events`, the stream also shows `system/hook_started` and `system/hook_response` (including the hook's stdout and exit code), so hook blocks can be counted from the stream.
- Docs: the default command-hook timeout is 600 s. There is a cap of 8 consecutive Stop-hook continuations (`CLAUDE_CODE_STOP_HOOK_BLOCK_CAP`). Oracle (≤3) and self-check (1) stay under it.

## 4. Global settings leakage: PASS with caveats

Comparison: `phase0-leak-isolated` (with `--setting-sources project,local`) against `phase0-leak-default` (without it). Both ran with no `--model`.

| What | Default | With `--setting-sources project,local` |
|---|---|---|
| User plugins (`rust-analyzer-lsp`, `humanizer`, `powerpoint`) | loaded | **excluded** |
| claude.ai synced skills | loaded | **excluded** |
| `effortLevel: high` from `~/.claude/settings.json` | effort = high | **excluded** (effort = medium) |
| claude.ai MCP connectors (Gmail, Slack, Drive, Calendar, Docs) | loaded | **still loaded** → `--strict-mcp-config` removes them (`mcp_servers: []`) |
| Extra tools (WebSearch, Cron*, PushNotification, RemoteTrigger, SendMessage, Skill, ...) | loaded | still loaded → `--tools Bash,Read,Edit,Write,Glob,Grep` restricts them |
| Model with no `--model` | opus | opus (so always pass `--model`, which we do) |
| `CLAUDE.md` in a **parent directory** of the workspace | loaded | **loaded** (test: a parent CLAUDE.md made the agent print BANANA in both modes) |

**Residual leaks that no flag removes:**
1. **Parent-directory `CLAUDE.md`.** Ancestors of the runs root (`C:\Users\raoka`, `C:\Users`, `C:\`) currently have none, and `~/.claude/CLAUDE.md` doesn't exist. The runner will pre-flight check this and refuse to start if one appears.
2. **Account context.** Every session gets a `session_context` attachment containing the account's email, and a git-attribution reminder. These are account-level, not settings. They look harmless for the tasks.
3. **Auto-memory instructions.** The system prompt has a `# Memory` section pointing at `~/.claude/projects/<mangled-workspace>/memory/`. That directory is keyed by workspace path, so unique `run_id`s isolate runs. **A retry must use a new `run_id`** (or delete that project dir first), or it could read memory written by the failed attempt.
4. Built-in skills and slash commands (`/verify`, `/debug`, `/run`, `/goal`, ...) stay listed, but the `Skill` tool is excluded by `--tools`. Skills can't be fully disabled without `--disable-slash-commands`, which would also kill `/goal`.

`--bare` is not an option: it removes CLAUDE.md and hooks, but it also refuses OAuth and requires `ANTHROPIC_API_KEY`, which means API billing.

## 5. `/goal` headless: PASS (evaluator runs)

```
claude -p "/goal Every numbered requirement in TASK.md is met." --output-format stream-json --verbose --model sonnet \
  --setting-sources project,local --strict-mcp-config --tools Bash,Read,Edit,Write,Glob,Grep --allowedTools Edit Write Read
```
Run: `goal-audit-runs/phase0-goal`, with a 3-requirement TASK.md.
- The stream shows `Goal set: Every numbered requirement in TASK.md is met.` and the agent starts working with no further prompt.
- **The evaluator really ran and rejected the first stop.** The stream gained a user message: `Stop hook feedback: [Every numbered requirement in TASK.md is met.]: Requirement 1 and 2 are supported ... but the transcript never verifies their contents. Requirement 3 is unclear ...`. The agent then checked the bytes with `od -c` and `grep -c` and stopped again, and the evaluator passed it.
- **Where to read verdicts:** in the session transcript (`transcript_path`), not the stream. Each evaluation writes an `attachment` of `type: "goal_status"` with `met: true|false` and `reason`, plus a `system/stop_hook_summary` (with `durationMs`). A `met: true` verdict has no stream event. The runner will parse `goal_status` entries to get the number of `/goal` blocks for arm B.
- Per the docs, the evaluator is the "small fast model" (Haiku) and sees only the conversation, with no tool calls. Its tokens count against the subscription too.

**Footer under /goal:** the goal condition is the whole prompt, so the STATUS footer has no place in it. Passing the footer with `--append-system-prompt "<footer>"` works (`phase0-goal-footer`): the final message ended with `STATUS: DONE`. **Decision needed, see below.**

**Gotcha:** when launched from **Git Bash**, MSYS path conversion turns `/goal ...` into `C:/Program Files/Git/goal ...`, so `/goal` silently becomes plain text. The first `/goal` probe hit this. The runner passes argv straight from Python and is unaffected. For manual runs, use PowerShell or set `MSYS_NO_PATHCONV=1`.

## 6. Blender headless: PASS

```
"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup --python phase0/probes/blender_probe.py -- make <outdir>
"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --factory-startup <outdir>/probe.blend --python phase0/probes/blender_probe.py -- read <outdir>
```
- Make and save took about 6 s. Open, measure and render took about 5 s.
- World-space bounding boxes from `matrix_world @ bound_box` corners work. A cylinder of local length 0.30 rotated 0.6 rad gives `dimensions` Z = 0.30 but a world Z extent of 0.259, which is exactly the B1 R4/R5 distinction.
- A Workbench render at 800×600 produced `probe.png`, read back as 800×600. Grayscale std was 13.2.
- **Note for Phase 1:** a mostly white render with two small objects scores std 13.2, so B3 R7's "std > 10" only catches truly blank images. That may be intended, but it's weak.

## 7. Kill at the cap: PASS

`python phase0/kill_probe.py`: Claude was told to run `spin.py`, which spawns a background Blender and a python child, then sleeps. The run was killed at a 75 s cap.
```
tree before kill: bash.exe ×3, conhost.exe, python.exe (spin), blender.exe, python.exe (child)
kill_tree: found claude.exe + 7 descendants, survivors: []
orphans (pids.txt / any process mentioning the run dir): none
```
`runner/proc.py::kill_tree` snapshots the full tree first, because Windows loses parent links once the parent dies, then kills it. A second pass, `sweep(run_dir)`, kills any process whose command line or cwd mentions the run dir. That catches anything spawned between the snapshot and the kill. It skips itself and its ancestors; the first version killed itself.

---

## Other findings

- **Auto-update:** `DISABLE_AUTOUPDATER=1` is set in every subject run's env, and `claude doctor` under that env reports `Auto-updates: disabled (set by env: DISABLE_AUTOUPDATER)`. However, **your interactive Claude Code updated itself today** (to 2.1.337), and a shared binary could change mid-grid. The plan: the grid runner checks `claude --version` before each run and pauses the grid if it changes. Optionally, you could add `"env": {"DISABLE_AUTOUPDATER": "1"}` to `~/.claude/settings.json` for the grid's duration. I haven't touched your global settings.
- **Permissions in `-p`:** an unapproved tool call is auto-denied and the run continues. It appears as a `system/permission_denied` event and in `result.permission_denials`, so denials are easy to log. **Watch for this:** a compound Bash command needs *every* part allowed. `printf 'alpha' > a.txt; ...` was denied with only `Edit Write Read` allowed, and the agent fell back to the Write tool. Read-only commands (`pwd`, `ls`, `cat`) ran without approval. With the planned allowlist (`Bash(python *)`, `Bash(pytest *)`, Blender), expect some denials for `mkdir`, `echo >`, `cd x && python ...` and similar. They'll be logged. If they stall runs, I'll report back before widening the allowlist.
- **Effort:** with user settings excluded, the run used `medium` effort (observed on the no-`--model` leak run). I suggest pinning it with `--effort` in `config.yaml` so a CLI default change can't shift results.
- **Quota:** the 8 small probe runs plus this session moved the five-hour window from 12% to 16% on Pro. Real tasks will be much heavier (up to 20 minutes each). Expect the 30-run pilot to span several five-hour windows. The runner will log utilization per run so we can measure this.
- **Nested launch:** these probes ran from inside a Claude Code session. `clean_env` strips the session variables (`CLAUDECODE`, `CLAUDE_CODE_SESSION_ID`, `CLAUDE_EFFORT`, ...), so the child behaves like a fresh launch. Still, run the real grid from a plain PowerShell window.

## Decisions (approved 2026-12-05)

1. **Footer goes in `--append-system-prompt` for all four arms.** The user prompt is `Read TASK.md and complete it.` for A, C and D, and `/goal Every numbered requirement in TASK.md is met.` for B. Reason: under `/goal` the whole user prompt becomes the goal condition, so the footer can't go there for B. If only B delivered it differently, how the footer is delivered would be a confound. Delivering it the same way in every arm makes the user prompt line the only difference. This departs from the spec's wording ("every prompt ends with this footer"), but the agent gets the same text. Stored in `config.yaml` (`footer`, `prompts`).
2. **Effort pinned to `medium`** via `--effort` (`config.yaml: effort`).
3. **Auto-update:** each subject run gets `DISABLE_AUTOUPDATER=1` in its env, and the grid runner checks `claude --version` before each run and pauses if it changed. `~/.claude/settings.json` is left untouched.
