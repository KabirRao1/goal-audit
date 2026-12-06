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

## Round 3: built and validated, NOT run yet (paused by the user to save usage)

- Fix-a-file tasks F4/F5/F7 (B4/B5/B7 specs, starter .blend with 3 planted defects each): `validate_checkers.py F4 F5 F7` = 21/21 green.
- Low-effort arms AL/BL (`effort_by_arm` in config.yaml).
- Next: smoke 1 run of F4 (arm A) and B4 (arm AL), then
  `python -m runner.run_grid --go --tasks F4 F5 F7 --arms A B --seeds 5` and
  `python -m runner.run_grid --go --tasks B4 B5 B6 B7 --arms AL BL --seeds 5`.
- Then rebuild the site (`python site/build/build_data.py`): three rounds, a visible Setup panel (model + all parameters + exact command per condition, as the user asked), before/after for fix tasks.
