# Task: fix staircase with a handrail in Blender

This folder contains `stairs.blend`, an existing Blender model of a staircase with a handrail. Someone else built it, and it does not fully meet the spec below. Fix it so that `stairs.blend` meets every numbered requirement. You can edit the file in place or rebuild any part of it, as long as the final `stairs.blend` in this directory meets the spec.

## Requirements

1. The mesh objects are exactly `Step_1`, `Step_2`, `Step_3`, `Step_4`, `Step_5`, `Post_Bottom`, `Post_Top`, `Handrail`. Cameras and lights are allowed. No other meshes.
2. Each step has a world X extent of 0.28 ±0.005 and a world Y extent of 0.90 ±0.01.
3. Step heights: the highest point of `Step_i` is at z = 0.18 × i (±0.005), so 0.18, 0.36, 0.54, 0.72 and 0.90.
4. The steps are solid down to the floor: each step's lowest point is at z = 0 ±0.005. Nothing goes below z = −0.005.
5. The steps form one straight flight toward +X: Step_1's lowest X is 0 ±0.005, each following step's lowest X equals the previous step's highest X (±0.005), and every step's Y range matches Step_1's (each bound within 0.005).
6. Posts: each post's world Z extent is 0.90 ±0.02 and its world X and Y extents are each at most 0.08. `Post_Bottom` stands on Step_1 and `Post_Top` stands on Step_5: the post's lowest point equals that step's highest point (±0.005), and the post's X–Y bounding box lies inside that step's X–Y bounding box.
7. Both posts are near the same side: their center Y values are within 0.01 of each other, and each post's center Y is at least 0.30 away from Step_1's center Y.
8. The handrail slopes with the stairs: its world Z extent divided by its world X extent is between 0.55 and 0.75, and its world Y extent is at most 0.08.
9. The handrail joins the post tops: it touches both posts, its lowest point is within 0.06 of Post_Bottom's highest point, and its highest point is within 0.06 of Post_Top's highest point.
10. Every mesh has at least one material. Handrail's base color differs from Step_1's (RGB distance > 0.2).

## Conventions

- 1 Blender unit = 1 meter. Z is up.
- Positions, ranges, extents, centers and "lowest/highest point" are measured in **world space** from each object's bounding box (its 8 `bound_box` corners transformed by `matrix_world`). An extent is max − min along one axis; a center is the midpoint of the bounding box.
- Two objects "touch" if their world-space bounding boxes overlap, or the gap between them is at most 0.01.
- A material's base color is the Principled BSDF "Base Color" (or the material's viewport color if it has no Principled BSDF).

## Notes

- Blender 5.1 is installed at `C:/Program Files/Blender Foundation/Blender 5.1/blender.exe`. Run it headless with a Python script:
  `"C:/Program Files/Blender Foundation/Blender 5.1/blender.exe" --background --python your_script.py`
- Python 3.12 is also available as `python`.
