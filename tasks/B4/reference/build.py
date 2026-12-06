"""Reference ladder for B4 (and its mutants/variants via params).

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
    "wall_thick": 0.10, "rail_len": 2.0, "rail_w": 0.05, "tilt_deg": 18.0, "spacing": 0.40,
    "rung_w": 0.04, "rung_len": None, "rung_z0": 0.30, "rung_gap": 0.30, "rung_dz": {},
    "rung_tilt_deg": 0.0, "rung_dx": 0.0, "lift": 0.0, "wall_gap": 0.0, "right_dz": 0.0,
    "swap_rails": False, "swap_rungs": False, "extra_mesh": False, "no_mat_rung": False,
    "wall_color": [0.82, 0.80, 0.74], "wood_color": [0.55, 0.33, 0.14],
    "cyl": False, "apply_scale": True, "parent": False, "camera": True,
}
P.update(p)
bb.reset()
m_wall, m_wood = bb.material("WallMat", P["wall_color"]), bb.material("WoodMat", P["wood_color"])

bb.box("Wall", [0, -0.6, 0], [P["wall_thick"], 0.6, 2.5], m_wall)

t, L, w = math.radians(P["tilt_deg"]), P["rail_len"], P["rail_w"]
# AABB of a tilted rail: min z = zb - (w/2) sin t; max x = xt + (w/2) cos t  (cylinder: same to first order)
zb = (w / 2) * math.sin(t) + P["lift"]
xt = -(w / 2) * math.cos(t) - P["wall_gap"]
xb = xt - L * math.sin(t)
zt = zb + L * math.cos(t)


def centre_x(z):
    return xb + (z - zb) * math.tan(t)


names = ["Rail_Left", "Rail_Right"]
if P["swap_rails"]:
    names.reverse()
rails = []
for name, y, dz in ((names[0], P["spacing"] / 2, 0.0), (names[1], -P["spacing"] / 2, P["right_dz"])):
    rails.append(bb.rod(name, (xb, y, zb + dz), (xt, y, zt + dz), w, mat=m_wood, cyl=P["cyl"], apply_scale=P["apply_scale"]))

rl = P["rung_len"] or (P["spacing"] + 0.04)
rung_names = [f"Rung_{i}" for i in range(1, 6)]
if P["swap_rungs"]:
    rung_names[0], rung_names[4] = rung_names[4], rung_names[0]
for i in range(5):
    z = P["rung_z0"] + i * P["rung_gap"] + P["rung_dz"].get(str(i + 1), 0.0) + P["lift"]
    x = centre_x(z) + P["rung_dx"]
    a = math.radians(P["rung_tilt_deg"])
    dy, dzr = (rl / 2) * math.cos(a), (rl / 2) * math.sin(a)
    mat = None if (P["no_mat_rung"] and i == 2) else m_wood
    r = bb.rod(rung_names[i], (x, -dy, z - dzr), (x, dy, z + dzr), P["rung_w"], mat=mat, cyl=P["cyl"], apply_scale=P["apply_scale"])
    if P["parent"]:
        bb.parent_keep(r, rails[0])

if P["extra_mesh"]:
    bpy.ops.mesh.primitive_plane_add(size=3, location=(-0.5, 0, 0))
    bpy.context.object.name = "Floor"
    bb.assign(bpy.context.object, m_wall)

if P["camera"]:
    bb.camera_and_light(target=(-0.3, 0, 1.0), cam_loc=(-3.2, -3.0, 2.0))
bb.save(str(Path(outdir) / "ladder.blend"))
