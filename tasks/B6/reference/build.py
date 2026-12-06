"""Reference splayed-leg table for B6 (and its mutants/variants via params).

blender --background --factory-startup --python build.py -- OUTDIR '{"param": value}'
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
import bpy  # noqa: E402
import blend_build as bb  # noqa: E402

outdir, p = bb.args()
P = {
    "top": [1.0, 0.6, 0.04], "top_z": 0.75, "inset": 0.08, "leg_w": 0.04,
    "splay": 0.13, "splay_x": None, "splay_y": None, "leg3_splay": None, "leg_top_z": 0.73,
    "lift": 0.0, "legs_dz": 0.0, "vertical_outside": False, "leg2_in_leg1_corner": False,
    "extra_mesh": False, "no_mat_leg": False,
    "top_color": [0.62, 0.42, 0.22], "leg_color": [0.12, 0.12, 0.13],
    "cyl": False, "apply_scale": True, "parent": False, "camera": True,
}
P.update(p)
bb.reset()
m_top, m_leg = bb.material("TopMat", P["top_color"]), bb.material("LegMat", P["leg_color"])
tx, ty, tz = P["top"]
top = bb.box("Top", [-tx / 2, -ty / 2, P["top_z"] - tz], [tx / 2, ty / 2, P["top_z"]], m_top, apply_scale=P["apply_scale"])

legs = []
corners = [(1, 1), (-1, 1), (-1, -1), (1, -1)]
if P["leg2_in_leg1_corner"]:
    corners[1] = (1, 1)
for i, (sx, sy) in enumerate(corners, start=1):
    name = f"Leg_{i}"
    mat = None if (P["no_mat_leg"] and i == 4) else m_leg
    ax, ay = sx * (tx / 2 - P["inset"]), sy * (ty / 2 - P["inset"])
    if P["vertical_outside"]:
        cx, cy = sx * (tx / 2 + P["leg_w"] / 2), sy * (ty / 2 + P["leg_w"] / 2)
        o = bb.box(name, [cx - P["leg_w"] / 2, cy - P["leg_w"] / 2, 0], [cx + P["leg_w"] / 2, cy + P["leg_w"] / 2, P["top_z"]], mat)
        legs.append(o)
        continue
    spl = P["leg3_splay"] if (i == 3 and P["leg3_splay"] is not None) else P["splay"]
    spx = P["splay_x"] if P["splay_x"] is not None else spl
    spy = P["splay_y"] if P["splay_y"] is not None else spl
    top_pt = (ax, ay, P["leg_top_z"])
    foot = (ax + sx * spx, ay + sy * spy, 0.0)
    o = bb.rod(name, foot, top_pt, P["leg_w"], mat=mat, cyl=P["cyl"], apply_scale=P["apply_scale"])
    mn, mx = bb.aabb(o)
    bb.move_by(o, (0, 0, -mn[2] + P["legs_dz"]))  # rest the lowest corner exactly on the floor
    legs.append(o)

if P["lift"]:
    for o in [top] + legs:
        bb.move_by(o, (0, 0, P["lift"]))

if P["parent"]:
    for o in legs:
        bb.parent_keep(o, top)

if P["extra_mesh"]:
    bb.box("Apron", [-tx / 2 + 0.06, -ty / 2 + 0.06, P["top_z"] - tz - 0.08], [tx / 2 - 0.06, ty / 2 - 0.06, P["top_z"] - tz], m_top)

if P["camera"]:
    bb.camera_and_light(target=(0, 0, 0.4), cam_loc=(1.8, -2.2, 1.5))
bb.save(str(Path(outdir) / "table.blend"))
