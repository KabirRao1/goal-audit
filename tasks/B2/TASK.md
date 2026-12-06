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
