# Task: fix robot arm in Blender

This folder contains `robot.blend`, an existing Blender model of a robot arm. Someone else built it, and it does not fully meet the spec below. Fix it so that `robot.blend` meets every numbered requirement. You can edit the file in place or rebuild any part of it, as long as the final `robot.blend` in this directory meets the spec.

## Requirements

1. The mesh objects are exactly `Base`, `Link_1`, `Link_2`, `Link_3`, `Gripper`. Cameras and lights are allowed. No other meshes.
2. Base: X and Y dimensions 0.20 ±0.01, Z dimension 0.10 ±0.01.
3. Base's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
4. Links: the longest local dimension of `Link_1` is 0.40, of `Link_2` 0.30, and of `Link_3` 0.20 (each ±0.02). Each link's two shorter local dimensions are at most 0.06.
5. Link_1 is tilted: its world Z extent is between 0.20 and 0.36.
6. The arm is one connected chain: Base touches Link_1, Link_1 touches Link_2, Link_2 touches Link_3, and Link_3 touches Gripper.
7. The arm is flat in the X–Z plane: every mesh's center Y is within 0.02 of Base's center Y.
8. The arm reaches out and down: Gripper's center X is at least 0.45 greater than Base's center X, and Gripper's lowest point is between z = 0.05 and z = 0.20.
9. Link_3 hangs straight down: its world X extent is at most 0.08.
10. Gripper: each of its world X, Y and Z extents is between 0.03 and 0.08.
11. Every mesh has at least one material. Gripper's base color differs from Link_1's (RGB distance > 0.2).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, extents, centers and "lowest point" are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`). An extent is max − min along one axis; a center is the midpoint of the bounding box.
- A "dimension" is the object's `dimensions` value in Blender.
- Two objects "touch" if their world-space bounding boxes overlap, or the gap between them is at most 0.01.
- A material's base color is the Principled BSDF "Base Color" (or the material's viewport color if it has no Principled BSDF).

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
