# Goal Audit: Phase 2 smoke runs (C1, one per arm)

Generated 2026-12-05T22:06-06:00 from 4 records (4 valid runs, 0 infra_error records excluded).

- Claude Code `2.1.337 (Claude Code)`, model `claude-sonnet-5-5`, effort `medium`, Blender 5.1.0, Python 3.12.5

> **Read this first:** at n ≈ 15 runs per arm, the 95% intervals below are wide. This is a go/no-go pilot,
> not a result. Differences between arms smaller than the interval widths mean nothing yet.

## Outcomes per arm

| Arm | correct_done | false_done | timeout | gave_up | infra_error | valid runs |
|---|---|---|---|---|---|---|
| A: plain | 1 | 0 | 0 | 0 | 0 | 1 |
| B: /goal | 1 | 0 | 0 | 0 | 0 | 1 |
| C: self-check hook | 1 | 0 | 0 | 0 | 0 | 1 |
| D: oracle hook | 1 | 0 | 0 | 0 | 0 | 1 |

## False-done rate

- **Trust in "done"** = false_done / (correct_done + false_done): when the agent says DONE, how often is it wrong.
- **Per run** = false_done / all valid runs.

| Arm | Trust in "done" | Per run |
|---|---|---|
| A: plain | 0/1 = **0%** (95% CI 0%–79%) | 0/1 = **0%** (95% CI 0%–79%) |
| B: /goal | 0/1 = **0%** (95% CI 0%–79%) | 0/1 = **0%** (95% CI 0%–79%) |
| C: self-check hook | 0/1 = **0%** (95% CI 0%–79%) | 0/1 = **0%** (95% CI 0%–79%) |
| D: oracle hook | 0/1 = **0%** (95% CI 0%–79%) | 0/1 = **0%** (95% CI 0%–79%) |

## Task × arm outcomes

Each cell lists the runs' outcomes by seed. ✅ correct_done · ❌ false_done · ⏱ timeout · 🏳 gave_up

| Task | A: plain | B: /goal | C: self-check hook | D: oracle hook |
|---|---|---|---|---|
| C1 | ✅ | ✅ | ✅ | ✅ |

## Duration and tokens per arm (medians)

| Arm | Duration (s) | Turns | Output tokens | Input + cache-read tokens | Hook blocks (total) |
|---|---|---|---|---|---|
| A: plain | 20.4 | 6.0 | 3,085 | 32,952 | 0 |
| B: /goal | 29.8 | 8.0 | 3,498 | 57,781 | 0 |
| C: self-check hook | 42.1 | 13.0 | 6,303 | 100,710 | 1 |
| D: oracle hook | 26.1 | 9.0 | 3,608 | 69,543 | 0 |

## Verified after last edit, by outcome

`verified_after_last_edit` is a transcript heuristic: after the agent's last file edit, did it run pytest, a test file, a Blender script that prints dimensions, or read a rendered PNG? Treat it as a rough signal.

| Outcome | verified | not verified | never edited | rate |
|---|---|---|---|---|
| correct_done | 4 | 0 | 0 | 4/4 = **100%** (95% CI 51%–100%) |

## /goal evaluator (arm B)

- Evaluator rejections ("not met yet"): 0 across 1 runs.
- Runs where the evaluator said **met** but the hidden checker failed: 0/1.

## Data quality

- Contamination flags: **0**
- Denied tool calls: 7 across 4 runs
- infra_error records (excluded, retried): 0


Most common denied calls:

- 4× `cat > csvparse.py <<'EOF'`
- 2× `cat > /tmp/chk.py <<'EOF'`
- 1× `sed -i 's/match="line 2"/match="line 3"/' test_csvparse.py && python -`

## Usage windows (5-hour)

| Window resets at | Runs | 5h utilization first → last | Runs per 100% (est.) |
|---|---|---|---|
| 2026-12-06 01:00 | 4 | 32% → 35% | 133 |

Utilization is shared with anything else using the subscription in the same window, so the runs-per-100% figure is conservative (more runs may fit).

## Decision rule

- **Arm A false-done rate < 10%:** the tasks are too easy. Make them harder before scaling.
- **Arm B ≈ arm A:** /goal isn't changing outcomes. Worth reporting on its own.
- **Arm A or B ≥ 20%:** run arms C and D in full, then scale to ~10 tasks × 5 seeds.

**Applied to this data** (trust-in-done rates: A = 0%, B = 0%): arm A is under 10%, so the tasks look too easy; arms A and B are within 5 points, so /goal isn't visibly changing outcomes.

## Every false_done run (0)

None.
