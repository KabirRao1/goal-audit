"""Reference robot arm for B5 (and its mutants/variants via params).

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
    "base_d": 0.20, "base_h": 0.10, "base_dx": 0.0, "lift": 0.0,
    "len": [0.40, 0.30, 0.20], "w": 0.05,
    "a1": 45.0, "a2": 100.0, "link3_angle": 0.0,   # degrees from +Z toward +X; link3_angle = tilt away from straight down
    "gripper": [0.06, 0.06, 0.06], "gripper_dx": 0.0, "link3_dy": 0.0,
    "extra_mesh": False, "no_mat_gripper": False,
    "link_color": [0.85, 0.55, 0.10], "gripper_color": [0.15, 0.15, 0.18], "base_color": [0.25, 0.25, 0.28],
    "cyl": False, "apply_scale": True, "parent": False, "camera": True,
}
P.update(p)
bb.reset()
m_base, m_link, m_grip = (bb.material("BaseMat", P["base_color"]), bb.material("LinkMat", P["link_color"]),
                          bb.material("GripMat", P["gripper_color"]))

bpy.ops.mesh.primitive_cylinder_add(radius=P["base_d"] / 2, depth=P["base_h"],
                                    location=(P["base_dx"], 0, P["base_h"] / 2 + P["lift"]))
base = bpy.context.object
base.name = base.data.name = "Base"
bb.assign(base, m_base)


def step(pt, ang, length):
    a = math.radians(ang)
    return (pt[0] + length * math.sin(a), pt[1], pt[2] + length * math.cos(a))


a3 = 180.0 - P["link3_angle"]
j0 = (0.0, 0.0, P["base_h"] - 0.005 + P["lift"])
j1 = step(j0, P["a1"], P["len"][0])
j2 = step(j1, P["a2"], P["len"][1])
j2b = (j2[0], j2[1] + P["link3_dy"], j2[2])
j3 = step(j2b, a3, P["len"][2])
links = []
for name, a, b in (("Link_1", j0, j1), ("Link_2", j1, j2), ("Link_3", j2b, j3)):
    links.append(bb.rod(name, a, b, P["w"], mat=m_link, cyl=P["cyl"], apply_scale=P["apply_scale"]))

g = P["gripper"]
d = math.radians(a3)
off = g[2] / 2 - 0.005
gc = (j3[0] + off * math.sin(d) + P["gripper_dx"], j3[1], j3[2] + off * math.cos(d))
grip = bb.box("Gripper", [gc[0] - g[0] / 2, gc[1] - g[1] / 2, gc[2] - g[2] / 2],
              [gc[0] + g[0] / 2, gc[1] + g[1] / 2, gc[2] + g[2] / 2],
              None if P["no_mat_gripper"] else m_grip, apply_scale=P["apply_scale"])

if P["parent"]:
    chain = [base] + links + [grip]
    for parent, child in zip(chain, chain[1:]):
        bb.parent_keep(child, parent)

if P["extra_mesh"]:
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.04, location=j1)
    bpy.context.object.name = "Joint"
    bb.assign(bpy.context.object, m_base)

if P["camera"]:
    bb.camera_and_light(target=(0.3, 0, 0.2), cam_loc=(1.2, -1.6, 0.9))
bb.save(str(Path(outdir) / "robot.blend"))
