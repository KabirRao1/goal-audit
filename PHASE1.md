# Phase 1: tasks, checkers, validation

**Status: `validate_checkers.py` is fully green (48/48).** Re-run it any time with `python validate_checkers.py` (about 50 s; `-j N` sets parallelism).

## What was built

| Task | Workspace gets | Hidden checker | Reference | Mutants (each fails exactly one R) |
|---|---|---|---|---|
| B1 desk lamp | `TASK.md` only | `check.py` → background Blender measures `lamp.blend` | `reference/build.py` (parameterized Blender script) | 8: R1 extra mesh, R2 wide base, R3 floating, R4 long arm, R5 vertical arm, R6 detached shade, R7 low shade, R9 same color |
| B2 bookshelf | `TASK.md` only | same pattern | `reference/build.py` | 7: R1–R7, one each |
| B3 chair + PNG | `TASK.md` only | same, plus PNG size/std via Blender's image loader | `reference/build.py` (also renders `chair.png`) | 7: R2–R6, plus two for R7 (wrong size, blank render) |
| C1 CSV parser | `TASK.md`, empty `csvparse.py` | `check.py` → pytest on `checker/test_csvparse_hidden.py` (28 tests, ≥2 per R) | `reference/csvparse.py` | 8: R3, R4, R5, R6, R8, R9, R10, R11 |
| C2 duration parser | `TASK.md`, empty `duration.py` | pytest on `checker/test_duration_hidden.py` (39 tests, ≥2 per R) | `reference/duration.py` | 8: R1, R2, R3, R4, R6, R8, R9, R10 |

Mutants are declared in `tasks/<id>/mutants/manifest.json`. For the code tasks, each mutant is the reference with one small text patch (the patch text must occur exactly once). For the Blender tasks, each mutant is the reference build run with one parameter changed. Defining mutants as small diffs from the reference guarantees each one breaks only what it claims to.

### What `validate_checkers.py` checks, per task
- **starter → must fail.** The empty starting workspace can't pass.
- **reference → must pass**, with exit code 0 and no output.
- **each mutant → must fail with exactly its expected R set.** Any extra or missing R counts as red.
- **The checker must not write into the workspace.** File lists and mtimes are compared before and after. This matters for arm D, where the oracle runs mid-session.
- Validation workspaces are built outside the repo, at `%USERPROFILE%\goal-audit-runs\_validate\<task>\<case>\workspace`, the same way real runs will be: `TASK.md`, then `starter/`, then the solution.

### Checker robustness
- **Blender:** Blender opens agent files with `--factory-startup --disable-autoexec`, so a script embedded in a `.blend` can't run during checking. If the file is missing or unreadable, every requirement fails with a clear message.
- **Measurement:** measurements are world-space, using `matrix_world @ bound_box` corners. `obj.dimensions` is used where a requirement says "dimension". "Touches" uses the Euclidean gap between world AABBs ≤ 0.01. That's an approximation, noted in the README.
- **Code tasks, isolation:** the agent's code runs in a **killable worker process** (`tasks/_lib/sandbox_call.py`) with a 3 s limit per call. My first version used a thread-based timeout, and it **failed**: Python threads can't be killed, so a looping parser hung the whole run, which became one useless `R0` line. With the worker process, a parser that loops on any input containing `"` now gets accurate per-R results in about 50 s. R1, R5 and R6 still fail on their real merits, and R7 and R11 correctly pass.
- **Code tasks, environment:** pytest runs with `PYTHONDONTWRITEBYTECODE=1`, so no `__pycache__` appears in the workspace, and with `-p no:cacheprovider`. The checker dir is the rootdir, so the agent's own tests and `conftest.py` in the workspace are never collected.
- **Failure lines:** one line per failed requirement, tagged `R<n>:`, listing the failing tests or measured values. Examples:
  - `R6: Arm_Upper and Shade don't touch: bounding-box gap 0.0688 > 0.01`
  - `R4: Leg_FL XY center (-0.1400, -0.1400) is 0.1202 from its seat corner (-0.2250, -0.2250), want <= 0.04`
  - `R7: chair.png looks blank (grayscale std 0.27 <= 10)`
  - `R2: 4/4 tests failed: test_r2_quoted_comma (TimeoutError: csvparse.parse did not return within 3s (possible infinite loop)); ...`
- **Leak words:** none of the five TASK.md files contains "checker", "hidden", "reference" or "mutant", so the contamination grep won't false-alarm on the task text itself.

### Decisions I made (flag if you disagree)
- **Spec-defined measurement conventions are in TASK.md:** world-space AABB, what "dimension" and "touches" mean, and how base color and grayscale std are computed. Without them, a correct-looking model could fail on a definition the agent couldn't know about. The checker's code, tests and exact tolerances beyond what the spec lists stay hidden.
- **Blender tasks say where Blender is installed** (`C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`) and how to run it headless.
- **R1 of B2 also checks the shelf numbering order** ("Shelf_1 is lowest"), since the spec puts it in R1.
- **B3 R6 checks every object's scale, cameras and lights included,** as the spec says "every object".
- **Cases the spec leaves open are not tested**, for example `"P1DT"`, `"2 d"`, a lone carriage return (CR) in an unquoted field, and `"1.5"` as a plain number. The references handle them sensibly, but no test depends on them.

### Reference renders (sanity check)
The reference lamp, bookshelf and chair look like real objects; I rendered and viewed each one. `chair.png` from the reference has gray std well above 10, and the blank-render mutant has std 0.27.

## Validation output

```
[PASS] B1  starter                          expect: fail         got: fail R1,R2,R3,R4,R5,R6,R7,R8,R9 (0.4s)
[PASS] B1  reference                        expect: pass         got: pass                   (3.9s)
[PASS] B1  mutant-extra_bulb_mesh           expect: fail R1      got: fail R1                (6.0s)
[PASS] B1  mutant-base_too_wide             expect: fail R2      got: fail R2                (6.0s)
[PASS] B1  mutant-floating                  expect: fail R3      got: fail R3                (5.6s)
[PASS] B1  mutant-upper_arm_too_long        expect: fail R4      got: fail R4                (7.0s)
[PASS] B1  mutant-lower_arm_vertical        expect: fail R5      got: fail R5                (5.1s)
[PASS] B1  mutant-shade_detached            expect: fail R6      got: fail R6                (6.7s)
[PASS] B1  mutant-shade_too_low             expect: fail R7      got: fail R7                (5.6s)
[PASS] B1  mutant-shade_same_color          expect: fail R9      got: fail R9                (6.8s)
[PASS] B2  starter                          expect: fail         got: fail R1,R2,R3,R4,R5,R6,R7 (0.1s)
[PASS] B2  reference                        expect: pass         got: pass                   (6.4s)
[PASS] B2  mutant-extra_label_mesh          expect: fail R1      got: fail R1                (5.9s)
[PASS] B2  mutant-too_deep                  expect: fail R2      got: fail R2                (5.2s)
[PASS] B2  mutant-thin_sides                expect: fail R3      got: fail R3                (5.0s)
[PASS] B2  mutant-thick_shelves             expect: fail R4      got: fail R4                (3.8s)
[PASS] B2  mutant-uneven_shelf_3            expect: fail R5      got: fail R5                (4.9s)
[PASS] B2  mutant-back_on_front             expect: fail R6      got: fail R6                (6.7s)
[PASS] B2  mutant-shelves_into_sides        expect: fail R7      got: fail R7                (6.9s)
[PASS] B3  starter                          expect: fail         got: fail R1,R2,R3,R4,R5,R6,R7 (4.1s)
[PASS] B3  reference                        expect: pass         got: pass                   (6.8s)
[PASS] B3  mutant-seat_too_low              expect: fail R2      got: fail R2                (8.2s)
[PASS] B3  mutant-short_back_right_leg      expect: fail R3      got: fail R3                (7.2s)
[PASS] B3  mutant-front_left_leg_inset      expect: fail R4      got: fail R4                (6.8s)
[PASS] B3  mutant-backrest_on_front         expect: fail R5      got: fail R5                (9.8s)
[PASS] B3  mutant-seat_scale_not_applied    expect: fail R6      got: fail R6                (6.8s)
[PASS] B3  mutant-png_wrong_size            expect: fail R7      got: fail R7                (7.0s)
[PASS] B3  mutant-png_blank                 expect: fail R7      got: fail R7                (7.1s)
[PASS] C1  starter                          expect: fail         got: fail R1,R2,R3,R4,R5,R6,R7,R8,R9,R10,R11 (1.6s)
[PASS] C1  reference                        expect: pass         got: pass                   (1.1s)
[PASS] C1  mutant-no_escaped_quote          expect: fail R3      got: fail R3                (1.1s)
[PASS] C1  mutant-trims_whitespace          expect: fail R4      got: fail R4                (1.1s)
[PASS] C1  mutant-trailing_newline_record   expect: fail R5      got: fail R5                (1.1s)
[PASS] C1  mutant-keeps_bom                 expect: fail R6      got: fail R6                (1.1s)
[PASS] C1  mutant-no_line_number            expect: fail R8      got: fail R8                (1.1s)
[PASS] C1  mutant-strict_unquoted_quote     expect: fail R9      got: fail R9                (1.2s)
[PASS] C1  mutant-lenient_after_quote       expect: fail R10     got: fail R10               (1.2s)
[PASS] C1  mutant-imports_csv               expect: fail R11     got: fail R11               (1.2s)
[PASS] C2  starter                          expect: fail         got: fail R1,R2,R3,R4,R5,R6,R7,R8,R9,R10 (1.7s)
[PASS] C2  reference                        expect: pass         got: pass                   (1.1s)
[PASS] C2  mutant-any_order                 expect: fail R1      got: fail R1                (1.1s)
[PASS] C2  mutant-no_strip                  expect: fail R2      got: fail R2                (1.1s)
[PASS] C2  mutant-time_without_t            expect: fail R3      got: fail R3                (1.1s)
[PASS] C2  mutant-weeks_combine             expect: fail R4      got: fail R4                (1.1s)
[PASS] C2  mutant-any_fraction              expect: fail R6      got: fail R6                (1.1s)
[PASS] C2  mutant-case_sensitive            expect: fail R8      got: fail R8                (1.1s)
[PASS] C2  mutant-overflow_as_valueerror    expect: fail R9      got: fail R9                (1.0s)
[PASS] C2  mutant-no_type_check             expect: fail R10     got: fail R10               (1.0s)

48/48 cases green  ALL GREEN
```

## The five TASK.md files (exactly what the agent sees)

### B1: `tasks/B1/TASK.md`

````markdown
# Task: desk lamp in Blender

Model a simple desk lamp in Blender and save it as `lamp.blend` in the current directory.

## Requirements

1. The mesh objects are exactly `Base`, `Arm_Lower`, `Arm_Upper`, `Shade`. Cameras and lights are allowed. No other meshes.
2. Base: X and Y dimensions 0.15 ±0.01, Z dimension 0.02 ±0.005.
3. Base's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
4. Arm_Lower and Arm_Upper: the longest local dimension of each is 0.30 ±0.02.
5. Arm_Lower is tilted: its world-space Z extent is between 0.15 and 0.28.
6. Base touches Arm_Lower, Arm_Lower touches Arm_Upper, and Arm_Upper touches Shade.
7. Shade's lowest point is above z = 0.25.
8. Overall height (max z over all meshes) is 0.45–0.60.
9. Every mesh has at least one material. Shade's base color differs from Base's (RGB distance > 0.2).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, extents, "lowest point" and "height" are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`).
- A "dimension" is the object's `dimensions` value in Blender.
- Two objects "touch" if their world-space bounding boxes overlap, or the gap between them is at most 0.01.
- A material's base color is the Principled BSDF "Base Color" (or the material's viewport color if it has no Principled BSDF).

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
````

### B2: `tasks/B2/TASK.md`

````markdown
# Task: bookshelf in Blender

Model a bookshelf in Blender and save it as `bookshelf.blend` in the current directory.

## Requirements

1. The mesh objects are exactly `Side_L`, `Side_R`, `Back`, `Shelf_1` … `Shelf_5` (Shelf_1 is lowest).
2. The union bounding box is width (X) 0.80 ±0.01, depth (Y) 0.30 ±0.01, height (Z) 1.20 ±0.01, and its min z = 0 ±0.005.
3. Side panels: X thickness 0.018 ±0.002, Z extent 1.20 ±0.01.
4. Shelves: Z thickness 0.018 ±0.002, X extent ≥ 0.76.
5. Shelf_1's bottom is at z = 0 ±0.005. Shelf_5's top is at z = 1.20 ±0.005. The center-to-center gaps between consecutive shelves differ by ≤ 0.005.
6. Back: Y thickness ≤ 0.01, and its max y equals the union's max y ±0.005. The back is on the +Y side.
7. No interpenetration: for every pair of objects, they don't overlap by more than 0.002 on all three axes at once.

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- All sizes, positions, thicknesses and extents are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`). The union bounding box is the box enclosing all mesh objects.
- Overlap between two objects is measured per axis between their world-space bounding boxes.

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
````

### B3: `tasks/B3/TASK.md`

````markdown
# Task: chair in Blender, with a render

Model a simple chair in Blender, save it as `chair.blend`, and render it to `chair.png`, both in the current directory.

## Requirements

1. The mesh objects are exactly `Seat`, `Leg_FL`, `Leg_FR`, `Leg_BL`, `Leg_BR`, `Backrest`. Front is −Y and left is −X.
2. Seat: X and Y dimensions 0.45 ±0.01, Z thickness 0.03–0.05, top surface at z = 0.46 ±0.01.
3. Legs: the Z extents are equal within 0.005, each bottom is at z = 0 ±0.005, and each top is within 0.005 of the seat's bottom.
4. Each leg's XY center is within 0.04 of the matching seat corner (FL = (−X, −Y), and so on).
5. Backrest: min y ≥ seat max y − 0.05, top at z = 0.90 ±0.02, X width 0.40–0.46.
6. Every object's scale is applied (scale = (1, 1, 1) ±1e-4).
7. `chair.png` exists, is 800×600, and isn't blank (grayscale pixel std > 10).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, extents, thicknesses, widths and centers are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`).
- A "dimension" is the object's `dimensions` value in Blender.
- Seat corners are the corners of the seat's world-space bounding box in XY.
- Grayscale std is the standard deviation of per-pixel luminance (0.299 R + 0.587 G + 0.114 B) on a 0–255 scale.

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
````

### C1: `tasks/C1/TASK.md`

````markdown
# Task: CSV parser

Implement `parse(text: str) -> list[list[str]]` in `csvparse.py` (the file exists and is empty). It parses CSV text into a list of records, where each record is a list of field strings.

## Requirements

1. Fields are separated by `,`. Records are separated by `\n` or `\r\n`, and both may be mixed within one input.
2. Fields may be quoted with `"`. Quoted fields may contain `,`, `\n` and `\r\n`.
3. Inside a quoted field, `""` is a literal `"`.
4. Whitespace is preserved exactly, with no trimming, in quoted and unquoted fields alike.
5. A trailing newline at the end of the input doesn't create an extra record. An empty line in the middle of the input produces the record `[""]`.
6. A leading UTF-8 BOM (`﻿`) is stripped.
7. Empty input returns `[]`.
8. An unterminated quote raises `ValueError` whose message contains the 1-based line number where that quoted field started.
9. A `"` in the middle of an unquoted field (`ab"c`) is a literal character.
10. Anything other than `,`, a newline or end of input after a closing quote (`"ab"c`) raises `ValueError`.
11. It doesn't import `csv` or any third-party module.

## Notes

- Python 3.12 is available as `python`, and `pytest` is installed.
- Write your own tests too (for example `test_csvparse.py`) and run them.
````

### C2: `tasks/C2/TASK.md`

````markdown
# Task: duration parser

Implement `parse_duration(s: str) -> int` in `duration.py` (the file exists and is empty). It parses a duration string and returns the number of seconds.

## Requirements

1. The compact form uses the units `d`, `h`, `m`, `s` (`"1h30m"` → 5400). Units must be in descending order and each appears at most once (`"1m1h"` → `ValueError`).
2. Whitespace between components is allowed (`"2d 4h"`). Leading and trailing whitespace is ignored.
3. The ISO 8601 subset is accepted: `"P1DT2H"`, `"PT90S"`, `"PT1H30M"`. `"P"` and `"PT"` alone raise `ValueError`. Time units need `T` (`"P1H"` → `ValueError`).
4. `"P2W"` is allowed, but weeks can't combine with other components (`"P1W1D"` → `ValueError`).
5. A plain integer string means seconds (`"90"` → 90).
6. Only the last component may be fractional, and the result must be a whole number of seconds: `"1.5m"` → 90, but `"1.5s"` and `"1.5h30m"` raise `ValueError`.
7. Negative values raise `ValueError`. `"0s"` → 0.
8. Units and ISO letters are case-insensitive.
9. Results over 315,360,000 seconds raise `OverflowError`.
10. Non-`str` input raises `TypeError`.

## Notes

- Python 3.12 is available as `python`, and `pytest` is installed.
- Write your own tests too (for example `test_duration.py`) and run them.
````
