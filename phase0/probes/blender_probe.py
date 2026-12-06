"""Phase 0 item 6. Run as: blender --background [file.blend] --python blender_probe.py -- MODE OUTDIR
MODE=make: build a small scene and save OUTDIR/probe.blend
MODE=read: (with probe.blend opened) print world-space bboxes and render OUTDIR/probe.png at 800x600
"""
import json, sys
import bpy
from mathutils import Vector

mode, outdir = sys.argv[sys.argv.index("--") + 1:][:2]
if mode == "make":
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    bpy.context.object.name = "Base"
    bpy.context.object.scale = (0.15, 0.15, 0.02)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.01, depth=0.3, location=(0, 0, 0.2), rotation=(0.6, 0, 0))
    bpy.context.object.name = "Arm_Lower"
    bpy.ops.object.camera_add(location=(1.2, -1.2, 0.9), rotation=(1.1, 0, 0.785))
    bpy.context.scene.camera = bpy.context.object
    bpy.ops.object.light_add(type="SUN", location=(0, 0, 3))
    bpy.ops.wm.save_as_mainfile(filepath=outdir + "/probe.blend")
    print("SAVED", outdir + "/probe.blend")
else:
    out = {}
    for o in bpy.context.scene.objects:
        if o.type != "MESH":
            out[o.name] = {"type": o.type}
            continue
        cs = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo = [min(c[i] for c in cs) for i in range(3)]
        hi = [max(c[i] for c in cs) for i in range(3)]
        out[o.name] = {"type": "MESH", "dimensions": [round(v, 4) for v in o.dimensions],
                       "world_min": [round(v, 4) for v in lo], "world_max": [round(v, 4) for v in hi]}
    print("OBJECTS " + json.dumps(out))
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_WORKBENCH"
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 800, 600, 100
    sc.render.filepath = outdir + "/probe.png"
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(outdir + "/probe.png")
    px = list(img.pixels)
    g = [0.299 * px[i] + 0.587 * px[i + 1] + 0.114 * px[i + 2] for i in range(0, len(px), 4)]
    m = sum(g) / len(g)
    std = (sum((v - m) ** 2 for v in g) / len(g)) ** 0.5 * 255
    print("RENDER " + json.dumps({"size": list(img.size), "gray_std_0_255": round(std, 2)}))
