"""Reference desk lamp for B1 (and its mutants via params).

blender --background --factory-startup --python build.py -- OUTDIR '{"param": value}'
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
import bpy  # noqa: E402
import blend_build as bb  # noqa: E402

outdir, p = bb.args()
P = {
    "base_xy": 0.15, "base_z": 0.02, "lift": 0.0,
    "arm_r": 0.012, "lower_len": 0.30, "lower_tilt_deg": 35.0,
    "upper_len": 0.30, "upper_tilt_deg": -40.0,
    "shade_depth": 0.12, "shade_radius": 0.07, "shade_dx": 0.0,
    "base_color": [0.1, 0.1, 0.1], "arm_color": [0.6, 0.6, 0.6], "shade_color": [0.8, 0.1, 0.1],
    "extra_mesh": False,
}
P.update(p)

bb.reset()
m_base = bb.material("BaseMat", P["base_color"])
m_arm = bb.material("ArmMat", P["arm_color"])
m_shade = bb.material("ShadeMat", P["shade_color"])

h = P["base_xy"] / 2
base = bb.box("Base", [-h, -h, 0], [h, h, P["base_z"]], m_base)


def arm(name, length, tilt_deg):
    bpy.ops.mesh.primitive_cylinder_add(radius=P["arm_r"], depth=length, rotation=(0, math.radians(tilt_deg), 0))
    o = bpy.context.object
    o.name = name
    bb.assign(o, m_arm)
    return o


lower = arm("Arm_Lower", P["lower_len"], P["lower_tilt_deg"])
mn, mx = bb.aabb(lower)
bb.move_by(lower, (-0.04 - mn[0], 0, (P["base_z"] - 0.002) - mn[2]))
lmn, lmx = bb.aabb(lower)

upper = arm("Arm_Upper", P["upper_len"], P["upper_tilt_deg"])
mn, mx = bb.aabb(upper)
bb.move_by(upper, (lmx[0] - mx[0], 0, (lmx[2] - 0.01) - mn[2]))
umn, umx = bb.aabb(upper)

bpy.ops.mesh.primitive_cone_add(radius1=P["shade_radius"], radius2=0.015, depth=P["shade_depth"])
shade = bpy.context.object
shade.name = "Shade"
bb.assign(shade, m_shade)
mn, mx = bb.aabb(shade)
cx = (mn[0] + mx[0]) / 2
bb.move_by(shade, (umn[0] + P["shade_dx"] - cx, 0, (umx[2] + 0.005) - mx[2]))

if P["extra_mesh"]:
    smn, smx = bb.aabb(shade)
    c = [(smn[i] + smx[i]) / 2 for i in range(3)]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.02, location=c)
    bulb = bpy.context.object
    bulb.name = "Bulb"
    bb.assign(bulb, bb.material("BulbMat", [1.0, 1.0, 0.8]))

if P["lift"]:
    for o in (base, lower, upper, shade):
        bb.move_by(o, (0, 0, P["lift"]))
    if P["extra_mesh"]:
        bb.move_by(bulb, (0, 0, P["lift"]))

bb.camera_and_light(target=(0, 0, 0.25), cam_loc=(0.9, -1.1, 0.7))
bb.save(str(Path(outdir) / "lamp.blend"))
