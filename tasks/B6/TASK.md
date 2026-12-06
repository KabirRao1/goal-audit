# Task: table with splayed legs in Blender

Model a table in Blender and save it as `table.blend` in the current directory. It has a flat rectangular top and four straight legs that splay outward diagonally: each leg leans out toward its own corner, so the feet are further apart than the top.

## Requirements

1. The mesh objects are exactly `Top`, `Leg_1`, `Leg_2`, `Leg_3`, `Leg_4`. Cameras and lights are allowed. No other meshes.
2. Top: world X extent 1.00 ±0.01, world Y extent 0.60 ±0.01, world Z extent 0.04 ±0.005.
3. Top's highest point is between z = 0.74 and z = 0.76.
4. Legs: each leg's longest local dimension is between 0.72 and 0.80, and its two shorter local dimensions are each at most 0.06. The four legs' longest local dimensions are all within 0.01 of each other.
5. The table stands on the floor: each leg's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
6. Each leg touches Top, and no leg's highest point is above Top's highest point.
7. Each leg is tilted diagonally: its world X extent and its world Y extent are both at least 0.10.
8. One leg per corner, splayed outward: relative to Top's center, exactly one leg's center lies in each of the four X–Y quadrants, and each leg's bounding box reaches past Top's bounding box on that leg's own side by at least 0.02 in X and by at least 0.02 in Y.
9. Every mesh has at least one material. Top's base color differs from Leg_1's (RGB distance > 0.2).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, extents, centers and "lowest/highest point" are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`). An extent is max − min along one axis; a center is the midpoint of the bounding box.
- A "dimension" is the object's `dimensions` value in Blender.
- Two objects "touch" if their world-space bounding boxes overlap, or the gap between them is at most 0.01.
- A material's base color is the Principled BSDF "Base Color" (or the material's viewport color if it has no Principled BSDF).

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
