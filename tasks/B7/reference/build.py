"""Reference staircase for B7 (and its mutants/variants via params).

blender --background --factory-startup --python build.py -- OUTDIR '{"param": value}'
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
import bpy  # noqa: E402
import blend_build as bb  # noqa: E402

outdir, p = bb.args()
P = {
    "run": 0.28, "width": 0.90, "rise": 0.18, "rise_dz": {}, "tread_only": False, "x_gap": 0.0, "step2_dy": 0.0,
    "post_w": 0.05, "post_h": 0.90, "post_y": None, "post_top_y": None, "post_lift": 0.0, "post_top_dx": 0.0,
    "rail_w": 0.05, "rail_d": None, "rail_dz": 0.0, "rail_flat": False, "rail_short": 0.0,
    "extra_mesh": False, "no_mat_rail": False,
    "step_color": [0.70, 0.66, 0.60], "rail_color": [0.35, 0.20, 0.08],
    "cyl": False, "apply_scale": True, "parent": False, "camera": True,
}
P.update(p)
bb.reset()
m_step, m_rail = bb.material("StepMat", P["step_color"]), bb.material("RailMat", P["rail_color"])
hw = P["width"] / 2
steps, x = [], 0.0
for i in range(1, 6):
    top = P["rise"] * i + P["rise_dz"].get(str(i), 0.0)
    bottom = top - 0.04 if P["tread_only"] else 0.0
    dy = P["step2_dy"] if i == 2 else 0.0
    steps.append(bb.box(f"Step_{i}", [x, -hw + dy, bottom], [x + P["run"], hw + dy, top], m_step, apply_scale=P["apply_scale"]))
    x += P["run"] + P["x_gap"]

py = P["post_y"] if P["post_y"] is not None else hw - 0.05
pty = P["post_top_y"] if P["post_top_y"] is not None else py


def post(name, step, y, dx=0.0):
    smn, smx = bb.aabb(step)
    cx = (smn[0] + smx[0]) / 2 + dx
    z0 = smx[2] + P["post_lift"]
    if P["cyl"]:
        o = bb.rod(name, (cx, y, z0), (cx, y, z0 + P["post_h"]), P["post_w"], mat=m_rail, cyl=True)
    else:
        w = P["post_w"] / 2
        o = bb.box(name, [cx - w, y - w, z0], [cx + w, y + w, z0 + P["post_h"]], m_rail, apply_scale=P["apply_scale"])
    return o, (cx, y, z0 + P["post_h"])


pb, tb = post("Post_Bottom", steps[0], py)
pt, tt = post("Post_Top", steps[4], pty, P["post_top_dx"])
a, b = list(tb), list(tt)
if P["rail_flat"]:
    a[2] = b[2]
if P["rail_short"]:
    f = 1 - P["rail_short"] / ((b[0] - a[0]) ** 2 + (b[2] - a[2]) ** 2) ** 0.5
    b = [a[k] + (b[k] - a[k]) * f for k in range(3)]
a[2] += P["rail_dz"]
b[2] += P["rail_dz"]
rail = bb.rod("Handrail", a, b, P["rail_w"], P["rail_d"], mat=None if P["no_mat_rail"] else m_rail,
              cyl=P["cyl"], apply_scale=P["apply_scale"])

if P["parent"]:
    for o in (pb, pt, rail):
        bb.parent_keep(o, steps[0])

if P["extra_mesh"]:
    bb.box("Landing", [x, -hw, 0], [x + 0.9, hw, P["rise"] * 5], m_step)

if P["camera"]:
    bb.camera_and_light(target=(0.7, 0, 0.8), cam_loc=(3.0, -3.2, 2.4))
bb.save(str(Path(outdir) / "stairs.blend"))
