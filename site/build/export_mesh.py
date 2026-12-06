"""Runs inside Blender. Exports every mesh of an opened .blend as world-space triangles for the website.

blender --background --factory-startup --disable-autoexec FILE.blend --python export_mesh.py -- OUT.json

Output: {"objects": [{name, color [r,g,b] 0-1, v [x,y,z,...] (world, 4 dp), i [a,b,c,...], min, max}]}
min/max are the world-space AABB from the 8 bound_box corners (what the checkers measure).
"""
import json
import sys

import bpy
from mathutils import Vector

out_path = sys.argv[sys.argv.index("--") + 1]


def base_color(o):
    for s in o.material_slots:
        m = s.material
        if m is None:
            continue
        nt = getattr(m, "node_tree", None)
        if nt is not None:
            for node in nt.nodes:
                if node.type == "BSDF_PRINCIPLED":
                    return [round(x, 4) for x in list(node.inputs["Base Color"].default_value)[:3]]
        return [round(x, 4) for x in list(m.diffuse_color)[:3]]
    return None


deps = bpy.context.evaluated_depsgraph_get()
objs = []
for o in bpy.context.scene.objects:
    if o.type != "MESH":
        continue
    ev = o.evaluated_get(deps)
    me = ev.to_mesh()
    me.calc_loop_triangles()
    mw = o.matrix_world
    v = []
    for vert in me.vertices:
        w = mw @ vert.co
        v += [round(w.x, 4), round(w.y, 4), round(w.z, 4)]
    idx = []
    for t in me.loop_triangles:
        idx += list(t.vertices)
    corners = [mw @ Vector(c) for c in o.bound_box]
    objs.append({"name": o.name, "color": base_color(o), "v": v, "i": idx,
                 "min": [round(min(c[k] for c in corners), 4) for k in range(3)],
                 "max": [round(max(c[k] for c in corners), 4) for k in range(3)]})
    ev.to_mesh_clear()

with open(out_path, "w") as f:
    json.dump({"objects": objs}, f, separators=(",", ":"))
