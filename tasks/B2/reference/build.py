"""Reference bookshelf for B2 (and its mutants via params).

blender --background --factory-startup --python build.py -- OUTDIR '{"param": value}'
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
import blend_build as bb  # noqa: E402

outdir, p = bb.args()
P = {
    "W": 0.80, "D": 0.30, "H": 1.20,
    "side_t": 0.018, "shelf_t": 0.018, "back_t": 0.008,
    "back_side": "+y", "front_y": None,
    "shelf_overhang": 0.0, "shelf3_dz": 0.0, "extra_label": False,
}
P.update(p)
W, D, H = P["W"], P["D"], P["H"]

bb.reset()
wood = bb.material("Wood", [0.55, 0.35, 0.2])
backm = bb.material("BackPanel", [0.4, 0.25, 0.15])

if P["back_side"] == "+y":
    back_y = (D / 2 - P["back_t"], D / 2)
    body_y = (-D / 2, D / 2 - P["back_t"])
else:
    back_y = (-D / 2, -D / 2 + P["back_t"])
    body_y = (-D / 2 + P["back_t"], D / 2)
if P["front_y"] is not None:
    body_y = (P["front_y"], body_y[1])

st = P["side_t"]
bb.box("Side_L", [-W / 2, body_y[0], 0], [-W / 2 + st, body_y[1], H], wood)
bb.box("Side_R", [W / 2 - st, body_y[0], 0], [W / 2, body_y[1], H], wood)
bb.box("Back", [-W / 2, back_y[0], 0], [W / 2, back_y[1], H], backm)

t = P["shelf_t"]
x0, x1 = -W / 2 + st - P["shelf_overhang"], W / 2 - st + P["shelf_overhang"]
step = (H - t) / 4
for i in range(5):
    c = t / 2 + i * step + (P["shelf3_dz"] if i == 2 else 0.0)
    bb.box(f"Shelf_{i + 1}", [x0, body_y[0], c - t / 2], [x1, body_y[1], c + t / 2], wood)

if P["extra_label"]:
    top2 = t / 2 + step + t / 2
    bb.box("Label", [-0.025, -0.01, top2], [0.025, 0.01, top2 + 0.03], bb.material("LabelMat", [0.9, 0.9, 0.9]))

bb.camera_and_light(target=(0, 0, 0.6), cam_loc=(1.6, -2.4, 1.4))
bb.save(str(Path(outdir) / "bookshelf.blend"))
