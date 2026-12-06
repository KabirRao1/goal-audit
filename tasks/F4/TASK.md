# Task: fix ladder leaning on a wall in Blender

This folder contains `ladder.blend`, an existing Blender model of a ladder leaning against a wall. Someone else built it, and it does not fully meet the spec below. Fix it so that `ladder.blend` meets every numbered requirement. You can edit the file in place or rebuild any part of it, as long as the final `ladder.blend` in this directory meets the spec.

## Requirements

1. The mesh objects are exactly `Wall`, `Rail_Left`, `Rail_Right`, `Rung_1`, `Rung_2`, `Rung_3`, `Rung_4`, `Rung_5`. Cameras and lights are allowed. No other meshes.
2. Wall: world X range from 0 to 0.10 (each end ±0.005), world Y extent at least 1.0, lowest point at z = 0 ±0.005, highest point at least z = 2.2.
3. Rails: the longest local dimension of each rail is 2.00 ±0.02, and its two shorter local dimensions are each at most 0.06.
4. The ladder stands on the floor: each rail's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
5. The ladder leans: each rail's world X extent is between 0.45 and 0.85.
6. The ladder rests against the wall without going into it: each rail's highest X value is between −0.01 and 0.005.
7. The rails are parallel: Rail_Left and Rail_Right have the same world X range and the same world Z range (each bound within 0.01), and their centers are 0.40 ±0.02 apart in Y. Rail_Left has the larger center Y.
8. Rungs are horizontal and span the rails: each rung's world Z extent is at most 0.06, its world Y extent is at most 0.50, and its Y range covers both rails' center Y values.
9. Rungs sit on the slope of the ladder: each rung's center is within 0.05, in the X–Z plane, of the line through Rail_Left's bounding-box corners (min X, min Z) and (max X, max Z).
10. Rungs are evenly spaced: rung center Z values increase from `Rung_1` (lowest) to `Rung_5`; the average gap between consecutive rung centers is 0.25–0.35, and every gap is within 0.01 of that average. `Rung_1`'s center is between z = 0.20 and z = 0.45.
11. Every mesh has at least one material. The Wall's base color differs from Rail_Left's (RGB distance > 0.2).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, ranges, extents, centers and "lowest/highest point" are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`). An extent is max − min along one axis; a center is the midpoint of the bounding box.
- A "dimension" is the object's `dimensions` value in Blender.
- Two objects "touch" if their world-space bounding boxes overlap, or the gap between them is at most 0.01.
- A material's base color is the Principled BSDF "Base Color" (or the material's viewport color if it has no Principled BSDF).

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
