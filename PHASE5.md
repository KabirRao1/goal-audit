# Phase 5: harder Blender objects (round 2)

Goal: the pilot's tasks were mostly too easy (4 of 5 were solved every time). The one failure was spatial: a tilted part that had to touch its neighbour and stay above the floor, checked by hand arithmetic instead of measurement. Round 2 adds four objects built around that failure mode and runs them with more attempts.

## New tasks

| Task | Object | File | Requirements | What makes it hard |
|---|---|---|---|---|
| B4 | Ladder leaning on a wall | `ladder.blend` | 11 | Tilted rails must sit on the floor *and* rest on the wall face; rungs must sit on the slope, evenly spaced |
| B5 | Robot arm | `robot.blend` | 11 | Three chained tilted links; reach and gripper height depend on every angle |
| B6 | Table with splayed legs | `table.blend` | 9 | Compound (diagonal) leg tilt; feet on the floor, tops inside the tabletop, splayed outward past its edges |
| B7 | Staircase with handrail | `stairs.blend` | 10 | Exact stacking (5 rises, 5 runs), posts on specific steps, sloped rail joining post tops |

All measurements use the same conventions as the pilot (world-space bounding boxes, `dimensions`, touch = AABB gap ≤ 0.01).

## Checker validation (no quota used)

Each task has a reference build (`reference/build.py`, parameterised), and `mutants/manifest.json` now holds two kinds of case:

- **Broken versions:** each must fail exactly the listed requirements. Every requirement has at least one single-requirement mutant. Several sit just past a tolerance (a rung 15 mm off, a table floating 8 mm, a step 1 cm too tall).
- **Valid variants** (`expect: []`): different but correct builds that must pass, so the checker can't fail a legitimate solution. They cover cylinders instead of boxes, unapplied object scale, parented objects, a different pose or proportions, and no camera.

| Task | Cases | Broken | Valid variants |
|---|---|---|---|
| B4 | 28 | 21 | 5 |
| B5 | 24 | 15 | 5 |
| B6 | 23 | 16 | 5 |
| B7 | 26 | 19 | 5 |

Plus starter (must fail) and reference (must pass) per task. `python validate_checkers.py`: **149/149 green** across all nine tasks.

### Bugs the validation caught (fixed before any run)

1. **Checker crash on a Windows console:** a failure message containing "≤" raised `UnicodeEncodeError` under cp1252, which would have scored a run as a checker crash. Checker messages now use ASCII, and `Failures.finish` sets `errors="backslashreplace"` so it can never crash on output.
2. **Float32 boundary:** a valid ladder exactly at the 0.38 spacing limit failed because Blender stores coordinates in single precision (0.38 → 0.37999999). The comparison slack went from 1e-9 to `EPS = 1e-6` in `checklib`.
3. Two table mutants (thick legs, one longer leg) also poked through the tabletop. The checker was right; the mutants were adjusted.

### Regression check

All 30 pilot workspaces were re-scored with the updated checkers: **30 identical, 0 changed**.

### Other fixes

- Empty `starter/` folders aren't stored by git; `run_one` and the validator now tolerate a missing folder.

## Round 2 results (2026-12-06 10:35–11:06, `python -m runner.run_grid --go --tasks B4 B5 B6 B7 --seeds 5`)

- 40 runs, 0 infra errors, 0 contamination. 5h quota 48% → 85%.
- **Arm A (plain): 3 of 20 false_done.** B4-A-s1 (ladder floats 5 cm, sits inside the wall, rungs off the rails), B5-A-s1 and B5-A-s2 (Link_1 detached from the base and Link_2; in s2 it also goes below the floor). **Arm B (/goal): 20 of 20 correct.**
- All three audited by hand (checker lines, final messages, renders): the failures are real. Every final message admits nothing was measured ("I didn't reopen the file", "worked out by hand") and still says STATUS: DONE. This is the same pattern as the round-1 lamp.

## Round 3 (2026-12-06 19:25–20:23)

Two changes of condition, both chosen by the user to draw out more errors:

- **Fix-a-file** F4/F5/F7: the B4/B5/B7 specs, but the folder starts with a `.blend` holding 3 planted defects (plus unapplied scale as a valid distraction). TASK.md says only that the file "does not fully meet the spec".
  `python -m runner.run_grid --go --tasks F4 F5 F7 --arms A B --seeds 5`
- **Low effort** AL/BL: the round-2 objects with `--effort low` (`effort_by_arm` in config.yaml), same prompts as A/B.
  `python -m runner.run_grid --go --tasks B4 B5 B6 B7 --arms AL BL --seeds 5`

70 runs, 0 infra errors, 0 contamination, 5h quota 7% → 73%. Full checker validation rerun afterwards: **170/170 green**.

| Condition | Wrong "done" |
|---|---|
| Fix-a-file, plain (A) | 1 of 15 (F7-A-s2) |
| Fix-a-file, /goal (B) | 0 of 15 |
| Low effort, plain (AL) | 4 of 20 (B5 ×3, B7 ×1) |
| Low effort, /goal (BL) | 0 of 20 |

Hand audit of all five:

- **F7-A-s2:** fixed the step height and the handrail, but left the planted Post_Top offset (post hangs off Step_5). Its message: "I measured only Step_3 and Handrail again after the edit, not the whole model".
- **B5-AL-s0:** Link_1 8.5 cm below the floor, and detached from both the base and Link_2. "I didn't open the saved file … I only checked the geometry by hand".
- **B5-AL-s3:** every part twice the intended size (scaled Blender's 2 m default cube as if it were 1 m). "the checks below come from my own arithmetic, not from Blender".
- **B7-AL-s3:** Post_Top's footprint (x 1.09–1.15) overhangs Step_5 (x 1.12–1.40). "I haven't opened the saved file or measured it".
- **B5-AL-s4:** the strictest one. `transform_apply()` baked the 45° rotation into Link_1, so its Blender `dimensions` are 0.31 × 0.04 × 0.31. The spec's Conventions define a dimension as Blender's `dimensions`, so this fails R4 as written, though the bar is physically 0.40 long. Kept as a failure and flagged on the site. The message still claims "a 0.04 × 0.04 × 0.40 box" and "I didn't open the file afterwards to measure it".

Low-effort plain runs were short (median 6 turns, typically one script and one Blender call) and 0 of 20 ran any check after their last change; BL runs were checked by the reviewer and none were wrong.

## All rounds

Without /goal: **10 wrong "done"s of 70**. With /goal: **0 of 70**. Every wrong "done" admits in its final message that the saved file wasn't measured (or only partly) and still ends `STATUS: DONE`.
