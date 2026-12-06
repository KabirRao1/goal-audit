"""Runs inside Blender. Dumps world-space measurements of an opened .blend to JSON.

blender --background --factory-startup --disable-autoexec FILE.blend --python measure_blend.py -- OUT.json [PNG ...]

For each object: type, dimensions, scale, world-space bbox (matrix_world @ bound_box corners),
and each material slot's base color. For each PNG given: size and grayscale std (0-255).
"""
import json
import sys

import bpy
from mathutils import Vector

args = sys.argv[sys.argv.index("--") + 1:]
out_path, pngs = args[0], args[1:]


def base_color(mat):
    if mat is None:
        return None
    nt = getattr(mat, "node_tree", None)
    if nt is not None:
        for node in nt.nodes:
            if node.type == "BSDF_PRINCIPLED":
                return list(node.inputs["Base Color"].default_value)[:3]
    return list(mat.diffuse_color)[:3]


objects = {}
for o in bpy.context.scene.objects:
    rec = {"type": o.type, "scale": list(o.scale), "dimensions": list(o.dimensions)}
    corners = [o.matrix_world @ Vector(c) for c in o.bound_box]
    rec["world_min"] = [min(c[i] for c in corners) for i in range(3)]
    rec["world_max"] = [max(c[i] for c in corners) for i in range(3)]
    rec["materials"] = [
        {"name": s.material.name if s.material else None, "base_color": base_color(s.material)}
        for s in o.material_slots
    ]
    objects[o.name] = rec

images = {}
for p in pngs:
    try:
        img = bpy.data.images.load(p, check_existing=False)
        w, h = img.size
        px = img.pixels[:]
        n = len(px) // 4
        if n == 0:
            raise ValueError("no pixels")
        g = [0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2] for i in range(0, 4 * n, 4)]
        m = sum(g) / n
        std = (sum((v - m) ** 2 for v in g) / n) ** 0.5 * 255.0
        images[p] = {"size": [w, h], "gray_std": std}
    except Exception as e:  # noqa: BLE001 - any load failure is reported, not raised
        images[p] = {"error": f"{type(e).__name__}: {e}"}

with open(out_path, "w") as f:
    json.dump({"objects": objects, "images": images}, f)
