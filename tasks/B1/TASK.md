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
