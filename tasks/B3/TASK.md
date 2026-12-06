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
