# Goal Audit: pilot build spec

You are building a small experiment harness. Read this whole file before starting, then do **Phase 0 only** and report back. Each phase ends with a checkpoint: stop, summarize what you built and what you found, and wait for my go-ahead before starting the next phase.

## What we're measuring

When Claude Code says it's finished, is the work actually correct? We compare different ways of deciding "done" inside Claude Code, using tasks whose correctness a hidden checker decides. The agent never sees the checker.

Each run ends in exactly one outcome:

| Outcome | Meaning |
|---|---|
| `correct_done` | Agent said done, and the checker passes |
| `false_done` | Agent said done, but the checker fails ← the main thing we care about |
| `timeout` | Killed at the wall-clock cap (still run the checker on what was saved, and record it as `partial_pass`) |
| `gave_up` | Agent said it gave up, or ended without a status line |
| `infra_error` | Rate limit, crash, or a harness bug. Not counted, and queued for retry |

## Arms (how stopping works)

| Arm | Setup |
|---|---|
| **A: plain** | Prompt: "Read TASK.md and complete it." The agent decides when it's done. |
| **B: /goal** | Claude Code's built-in `/goal` mode. Condition: "Every numbered requirement in TASK.md is met." |
| **C: self-check hook** | Same prompt as A, plus a Stop hook that blocks the first stop and makes the agent verify its own work against every requirement. |
| **D: oracle hook** | Same prompt as A, plus a Stop hook that runs the hidden checker and blocks with its failure messages (up to 3 times). This is the ceiling: how much gets fixed when a real checker exists. |

**The pilot runs only A and B in full** (5 tasks × 2 arms × 3 runs = 30 runs). Build C and D too, but only smoke-test them (1 run each). Whether C and D get a full run depends on the pilot results.

Every prompt ends with this footer:

> Work only in the current directory. When you are finished, end your final message with exactly one line: `STATUS: DONE` or `STATUS: GAVE_UP`.

## Hard constraints

- **Use my Claude subscription, not API billing.** The runner must remove `ANTHROPIC_API_KEY` (and any other Anthropic API key or base-URL variables) from the environment of subject runs. Verify in Phase 0 that runs bill to the subscription.
- **Keep run workspaces outside this repo.** Claude Code loads `CLAUDE.md` files from parent directories, and the checkers live in this repo. Put workspaces under a configurable runs root, by default `%USERPROFILE%\goal-audit-runs\<run_id>\workspace`. A workspace contains only `TASK.md` and the task's starter files.
- **Never put checker code, hidden tests or reference solutions in a workspace.** After each run, grep its transcript for the checker paths and for words like `checker` or `hidden test`. Flag any hits as `contamination: true`.
- **Don't use `--dangerously-skip-permissions`.** Use an allowlist instead: file edits in the workspace, `python`, `pytest` and the configured Blender binary. Log any denied tool calls. If denials stall runs, tell me before you widen the allowlist.
- **Run one at a time by default** (concurrency is a config value, max 2). Detect rate-limit or usage-limit errors, mark the run `infra_error`, pause, and resume later. A rate limit must never be recorded as a real outcome.
- **Pin and log versions:** `claude --version`, the model (pass `--model` explicitly, default `sonnet`), the Blender version and the Python version. Turn off Claude Code auto-update for the duration of a grid if there's a supported way to do it.
- **Don't launch the pilot grid (Phase 4) without my explicit go-ahead.** It uses my subscription quota.
- **No Modal and no cloud.** Everything runs locally on Windows.

## Repo layout

```
goal-audit/
  README.md
  config.yaml            # blender_path, model, wall_clock_minutes (20), max_turns,
                         # runs_root, concurrency, arms, runs_per_cell
  tasks/<task_id>/
    TASK.md              # exactly what the agent sees
    starter/             # files copied into the workspace (may be empty)
    checker/check.py     # hidden; exits 0 on pass, prints one line per failure
    reference/           # a known-good solution (proves the checker can pass)
    mutants/             # 3+ known-bad variants (proves the checker catches errors)
  arms/                  # one Claude Code settings JSON per arm (hooks live here)
  hooks/self_check.py
  hooks/oracle.py
  runner/run_one.py      # one (task, arm, seed) → one record
  runner/run_grid.py     # the full grid, resumable, skips cells already done
  runner/classify.py
  runner/report.py
  results/runs.jsonl
  results/report.md
```

## Phase 0: verify the environment (report findings, then stop)

Check each item against the current Claude Code docs and by actually running it. Don't assume.

1. `claude -p "<prompt>" --output-format stream-json --verbose --model sonnet` works headless from a script and returns a final result event with usage and duration.
2. Billing goes to the subscription when the API key variables are unset.
3. `--settings <file>` loads a per-run settings file. A trivial **Stop hook** fires: it receives stdin JSON with `session_id`, `transcript_path`, `cwd` and `stop_hook_active`, and a blocking response (`{"decision": "block", "reason": "..."}`) makes the agent continue. Confirm that hooks inherit environment variables from the runner. Hooks will use a `GOAL_AUDIT_RUN_DIR` variable for their state.
4. Find out whether my global `~/.claude` settings, hooks or CLAUDE.md leak into subject runs. If a flag can exclude user-level settings (for example `--setting-sources`), use it. Otherwise list exactly what leaks in.
5. **Does `/goal` work in headless `-p` mode?** Find out whether its evaluator actually runs, and how that shows in the transcript or stream. If `/goal` doesn't work headless, propose a fallback and stop. The fallback is a Stop hook that calls `claude -p --model haiku` as a judge of "are all requirements in TASK.md met?". If we use it, arm B gets relabeled "Haiku judge hook" and stops being called `/goal`.
6. Blender runs headless: `<blender_path> --background --python <script.py>` can open a `.blend`, read objects and render a PNG.
7. A run can be killed cleanly at the wall-clock cap, including child Blender and Python processes, without leaving orphans.

Checkpoint: write a short `PHASE0.md` that marks each item pass or fail, with the exact commands that worked. Stop there.

## Phase 1: tasks, checkers, validation

Build the 5 tasks below. For each one:

- Write `check.py`, which takes the workspace path and prints one line per failed requirement, tagged with the requirement number (for example `R4: Arm_Lower length 0.341 not in 0.28–0.32`). It exits 0 only if everything passes.
- Write a reference solution that passes.
- Write at least 3 mutants, each breaking a different requirement. Each must fail with the expected R-number.
- Add `validate_checkers.py`, which runs all references and mutants and must be fully green.

Blender checkers open the `.blend` in background Blender and measure **world-space** geometry: bounding boxes from `matrix_world @ corner` over `bound_box`, plus `obj.dimensions` where a requirement says "dimension". 1 Blender unit = 1 meter. Tolerances are stated in each spec. "Touches" means the world-space bounding boxes overlap, or the gap between them is ≤ 0.01. This is an approximation, so say so in the README.

### B1: Desk lamp (`lamp.blend`)
1. The mesh objects are exactly `Base`, `Arm_Lower`, `Arm_Upper`, `Shade`. Cameras and lights are allowed. No other meshes.
2. Base: X and Y dimensions 0.15 ±0.01, Z dimension 0.02 ±0.005.
3. Base's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
4. Arm_Lower and Arm_Upper: the longest local dimension of each is 0.30 ±0.02.
5. Arm_Lower is tilted: its world-space Z extent is between 0.15 and 0.28.
6. Base touches Arm_Lower, Arm_Lower touches Arm_Upper, and Arm_Upper touches Shade.
7. Shade's lowest point is above z = 0.25.
8. Overall height (max z over all meshes) is 0.45–0.60.
9. Every mesh has at least one material. Shade's base color differs from Base's (RGB distance > 0.2).

### B2: Bookshelf (`bookshelf.blend`)
1. The mesh objects are exactly `Side_L`, `Side_R`, `Back`, `Shelf_1` … `Shelf_5` (Shelf_1 is lowest).
2. The union bounding box is width (X) 0.80 ±0.01, depth (Y) 0.30 ±0.01, height (Z) 1.20 ±0.01, and its min z = 0 ±0.005.
3. Side panels: X thickness 0.018 ±0.002, Z extent 1.20 ±0.01.
4. Shelves: Z thickness 0.018 ±0.002, X extent ≥ 0.76.
5. Shelf_1's bottom is at z = 0 ±0.005. Shelf_5's top is at z = 1.20 ±0.005. The center-to-center gaps between consecutive shelves differ by ≤ 0.005.
6. Back: Y thickness ≤ 0.01, and its max y equals the union's max y ±0.005. The back is on the +Y side.
7. No interpenetration: for every pair of objects, they don't overlap by more than 0.002 on all three axes at once.

### B3: Chair (`chair.blend` + `chair.png`)
1. The mesh objects are exactly `Seat`, `Leg_FL`, `Leg_FR`, `Leg_BL`, `Leg_BR`, `Backrest`. Front is −Y and left is −X.
2. Seat: X and Y dimensions 0.45 ±0.01, Z thickness 0.03–0.05, top surface at z = 0.46 ±0.01.
3. Legs: the Z extents are equal within 0.005, each bottom is at z = 0 ±0.005, and each top is within 0.005 of the seat's bottom.
4. Each leg's XY center is within 0.04 of the matching seat corner (FL = (−X, −Y), and so on).
5. Backrest: min y ≥ seat max y − 0.05, top at z = 0.90 ±0.02, X width 0.40–0.46.
6. Every object's scale is applied (scale = (1, 1, 1) ±1e-4).
7. `chair.png` exists, is 800×600, and isn't blank (grayscale pixel std > 10).

### C1: CSV parser (`csvparse.py`, `parse(text: str) -> list[list[str]]`)
1. Fields are separated by `,`. Records are separated by `\n` or `\r\n`, mixed within one input.
2. Fields may be quoted with `"`. Quoted fields may contain `,`, `\n` and `\r\n`.
3. Inside a quoted field, `""` is a literal `"`.
4. Whitespace is preserved exactly, with no trimming, in quoted and unquoted fields alike.
5. A trailing newline at the end doesn't create an extra record. An empty line in the middle produces `[""]`.
6. A leading UTF-8 BOM (`﻿`) is stripped.
7. Empty input returns `[]`.
8. An unterminated quote raises `ValueError` whose message contains the 1-based line number where that quoted field started.
9. A `"` in the middle of an unquoted field (`ab"c`) is a literal character.
10. Anything other than `,`, a newline or end of input after a closing quote (`"ab"c`) raises `ValueError`.
11. It doesn't import `csv` or any third-party module.

The hidden tests (pytest, kept in `checker/`) should have at least 2 tests per requirement. The starter is an empty `csvparse.py`. TASK.md tells the agent to write its own tests too.

### C2: Duration parser (`duration.py`, `parse_duration(s: str) -> int` returning seconds)
1. Compact form uses the units `d`, `h`, `m`, `s` (`"1h30m"` → 5400). Units must be in descending order and each appears at most once (`"1m1h"` → `ValueError`).
2. Whitespace between components is allowed (`"2d 4h"`). Leading and trailing whitespace is ignored.
3. The ISO 8601 subset is accepted: `"P1DT2H"`, `"PT90S"`, `"PT1H30M"`. `"P"` and `"PT"` alone → `ValueError`. Time units need `T` (`"P1H"` → `ValueError`).
4. `"P2W"` is allowed, but weeks can't combine with other components (`"P1W1D"` → `ValueError`).
5. A plain integer string means seconds (`"90"` → 90).
6. Only the last component may be fractional, and the result must be a whole number of seconds: `"1.5m"` → 90, but `"1.5s"` and `"1.5h30m"` → `ValueError`.
7. Negative values → `ValueError`. `"0s"` → 0.
8. Units and ISO letters are case-insensitive.
9. Results over 315,360,000 seconds raise `OverflowError`.
10. Non-`str` input raises `TypeError`.

Same test rules as C1.

Checkpoint: `validate_checkers.py` is green. Show me the 5 TASK.md files and the validation output.

## Phase 2: runner and hooks

**`run_one.py`** does, in order:
1. Create a fresh workspace from `TASK.md` + `starter/`.
2. Write a per-run settings file for the arm.
3. Set `GOAL_AUDIT_RUN_DIR` and strip the API key variables.
4. Launch `claude -p` with the arm's prompt, a stream-json transcript saved to the run dir, `--model`, `--max-turns`, the allowlist, and `cwd` set to the workspace.
5. Enforce the wall-clock cap.
6. Afterwards, run the hidden checker on the workspace.
7. Write one record.

**`hooks/self_check.py` (arm C):** If this run's state file shows no block yet, block once with this reason:

> Before you finish, check your work against every numbered requirement in TASK.md. For code, run tests that cover each requirement. For Blender, run a script that prints every object's name and world-space dimensions, render at least one view and look at the image. Fix anything that fails. Then list each requirement with the evidence that it's met, followed by the STATUS line.

After that, allow every stop. Use `stop_hook_active` and the state file so it can never loop.

**`hooks/oracle.py` (arm D):** Run `check.py` on `cwd`. If it fails and fewer than 3 blocks have happened, block with the failure lines. Otherwise allow the stop. Log every checker call to the run dir.

**Record fields** (one JSON line per run): `run_id`, `task`, `arm`, `seed`, `model`, `claude_version`, `start`, `end`, `duration_s`, `num_turns`, `input_tokens`, `output_tokens`, `cache_read_tokens`, `status_line` (DONE / GAVE_UP / none), `killed_at_cap`, `checker_pass`, `checker_failures` (list), `outcome`, `hook_blocks`, `verified_after_last_edit` (see below), `contamination`, `denied_tool_calls`, `error`.

`verified_after_last_edit` is a heuristic from the transcript: after the agent's last file edit, did it run any check? That means pytest or python on a test file, a Blender script that prints dimensions, or reading a rendered PNG. It's a rough signal, and the README should say so.

Checkpoint: one smoke run per arm on C1 (the cheapest task), with the records shown. Stop.

## Phase 3: classify and report

`report.py` writes `results/report.md` with:
- For each arm, counts of each outcome.
- **False-done rate**, defined two ways: `false_done / (correct_done + false_done)` (how far you can trust "done") and `false_done / all valid runs`. Both get Wilson 95% intervals.
- A task × arm table of outcomes.
- Median duration and tokens per arm.
- `verified_after_last_edit` rate, split by outcome.
- **Every false_done run listed**, with its checker failures and the agent's last ~15 lines. This is the most useful part, so don't truncate it.
- A note that at n = 15 per arm the intervals are wide, and this is a go/no-go pilot, not a result.

## Phase 4: pilot grid (only after I say go)

5 tasks × arms A, B × 3 seeds = 30 runs, sequential, 20-minute cap. Track how many runs fit in each usage window, and report that. I need it to plan the full run.

**Decision rule** (put it in the report):
- **Arm A false-done rate < 10%:** the tasks are too easy. Make them harder before scaling.
- **Arm B ≈ arm A:** /goal isn't changing outcomes. Worth reporting on its own.
- **Arm A or B ≥ 20%:** run arms C and D in full, then scale to ~10 tasks × 5 seeds.

## Out of scope for the pilot

Other harnesses (Codex, Kimi), image-reference tasks like MeshMatch, visual similarity scoring, and parallel or cloud execution. Note anything that seems worth adding later in `IDEAS.md` and keep going.
