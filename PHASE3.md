# Phase 3: classify and report

**Status: `runner/report.py` is done and tested.** It was tested on the 4 real smoke runs (`results/smoke_report.md`) and on a 31-record synthetic set that covers every outcome type.

```
python -m runner.report                                  # results/runs.jsonl -> results/report.md
python -m runner.report --results results/smoke_runs.jsonl --out results/smoke_report.md --title "..."
```

## What `results/report.md` contains
1. **Versions:** Claude Code, model ID, effort, Blender and Python versions. There's a warning if a grid mixes versions.
2. **A "read this first" note:** at n ≈ 15 per arm the intervals are wide, and this is a go/no-go pilot, not a result.
3. **Outcomes per arm:** counts for correct_done, false_done, timeout, gave_up and infra_error, plus valid runs. For timeouts, how many had a `partial_pass`.
4. **False-done rate, both definitions, with Wilson 95% intervals:**
   - trust in "done" = false_done / (correct_done + false_done)
   - per run = false_done / all valid runs

   The Wilson implementation matches known values: 0/15 → 0–20.4% and 3/15 → 7.0–45.2%.
5. **Task × arm table:** one icon per seed (✅ ❌ ⏱ 🏳).
6. **Medians per arm:** duration, turns, output tokens, input + cache-read tokens, plus total hook blocks.
7. **`verified_after_last_edit` rate split by outcome**, with Wilson intervals and a note that it's a heuristic.
8. **The /goal evaluator (arm B):** the number of "not met yet" rejections, and **how often the evaluator said met while the hidden checker failed**. That's a direct measure of the evaluator's false accepts.
9. **Data quality:** contamination flags with the matching text, the most common denied calls, and the infra_error records.
10. **Usage windows:** runs grouped by five-hour window (by reset time), with utilization first → last and an estimate of runs per 100%. This is what Phase 4 asks to track. Other use of the subscription inflates utilization, so the estimate is conservative.
11. **The decision rule**, as written in the spec, **plus a line applying it to the data** (for example, "arm A is under 10%, so the tasks look too easy").
12. **Every false_done run, not truncated:** run ID, task, arm, seed, time, turns, hook blocks, verified flag, all checker failure lines, the /goal verdicts (arm B), and the agent's last 15 lines of text.

## Counting rules
- If a cell (task, arm, seed) was retried, **only the latest valid record counts**. infra_error records are excluded from every rate and listed separately.
- Records written before the five-hour reset time was added (the smoke runs) have it backfilled from their saved transcripts.

## Changes to Phase 2 code
- `runner/classify.py` and `runner/run_one.py`: records now include `five_hour_resets_at`, for the usage-window table.
