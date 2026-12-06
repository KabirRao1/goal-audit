"""Reference chair for B3 (and its mutants via params). Saves chair.blend and renders chair.png.

blender --background --factory-startup --python build.py -- OUTDIR '{"param": value}'
"""
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
import blend_build as bb  # noqa: E402

outdir, p = bb.args()
P = {
    "seat_xy": 0.45, "seat_t": 0.04, "seat_top": 0.46,
    "leg_w": 0.04, "leg_inset": 0.025, "fl_extra_inset": 0.0, "br_short": 0.0,
    "back_pos": "back", "back_top": 0.90, "back_w": 0.42, "back_t": 0.03,
    "apply_scale": True, "png_size": [800, 600], "blank_render": False,
}
P.update(p)

bb.reset()
wood = bb.material("Wood", [0.5, 0.3, 0.15])
cushion = bb.material("Cushion", [0.2, 0.3, 0.6])

s = P["seat_xy"] / 2
seat_bottom = P["seat_top"] - P["seat_t"]
bb.box("Seat", [-s, -s, seat_bottom], [s, s, P["seat_top"]], cushion, apply_scale=P["apply_scale"])

lw = P["leg_w"] / 2
for name, sx, sy in (("Leg_FL", -1, -1), ("Leg_FR", 1, -1), ("Leg_BL", -1, 1), ("Leg_BR", 1, 1)):
    inset = P["leg_inset"] + (P["fl_extra_inset"] if name == "Leg_FL" else 0.0)
    cx, cy = sx * (s - inset), sy * (s - inset)
    z0 = P["br_short"] if name == "Leg_BR" else 0.0
    bb.box(name, [cx - lw, cy - lw, z0], [cx + lw, cy + lw, seat_bottom], wood)

bw = P["back_w"] / 2
if P["back_pos"] == "back":
    y0, y1 = s - P["back_t"], s
else:
    y0, y1 = -s, -s + P["back_t"]
bb.box("Backrest", [-bw, y0, P["seat_top"]], [bw, y1, P["back_top"]], wood)

if P["blank_render"]:
    # Camera above the chair pointing straight up (+Z): the frame is empty background.
    cam = bb.camera_and_light(target=(0, 0, 0.45), cam_loc=(0, 0, 20))
    cam.rotation_euler = (3.14159, 0, 0)
else:
    bb.camera_and_light(target=(0, 0, 0.42), cam_loc=(1.4, -1.7, 1.2))
bb.save(str(Path(outdir) / "chair.blend"))
bb.render_png(str(Path(outdir) / "chair.png"), *P["png_size"])
