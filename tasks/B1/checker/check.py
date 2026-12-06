"""Hidden checker for B1 (desk lamp). Usage: python check.py <workspace>"""
import itertools
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import Failures, extent, box_gap, f3, measure_blend, meshes, within  # noqa: E402

NAMES = ["Base", "Arm_Lower", "Arm_Upper", "Shade"]
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "lamp.blend"
if not blend.exists():
    for r in range(1, 10):
        F.fail(r, "lamp.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, 10):
        F.fail(r, f"could not measure lamp.blend: {e}")
    F.finish()


def need(r, *names):
    missing = [n for n in names if n not in M]
    if missing:
        F.fail(r, f"missing mesh object(s): {', '.join(missing)}")
        return False
    return True


# R1
extra, missing = sorted(set(M) - set(NAMES)), sorted(set(NAMES) - set(M))
if extra or missing:
    F.fail(1, f"mesh objects must be exactly {NAMES}; missing={missing} extra={extra}")

# R2
if need(2, "Base"):
    d = M["Base"]["dimensions"]
    F.check(2, within(d[0], 0.15, 0.01) and within(d[1], 0.15, 0.01) and within(d[2], 0.02, 0.005),
            f"Base dimensions {f3(d[0])} x {f3(d[1])} x {f3(d[2])}, want 0.15±0.01 x 0.15±0.01 x 0.02±0.005")

# R3
if need(3, "Base"):
    z = M["Base"]["world_min"][2]
    F.check(3, within(z, 0.0, 0.005), f"Base lowest point z={f3(z)}, want 0±0.005")
below = [f"{n} (z={f3(o['world_min'][2])})" for n, o in M.items() if o["world_min"][2] < -0.005]
F.check(3, not below, f"meshes below z=-0.005: {', '.join(below)}")

# R4
for n in ("Arm_Lower", "Arm_Upper"):
    if need(4, n):
        L = max(M[n]["dimensions"])
        F.check(4, within(L, 0.30, 0.02), f"{n} longest local dimension {f3(L)} not in 0.28–0.32")

# R5
if need(5, "Arm_Lower"):
    ez = extent(M["Arm_Lower"], 2)
    F.check(5, 0.15 <= ez <= 0.28, f"Arm_Lower world Z extent {f3(ez)} not in 0.15–0.28 (not tilted enough)")

# R6
for a, b in (("Base", "Arm_Lower"), ("Arm_Lower", "Arm_Upper"), ("Arm_Upper", "Shade")):
    if need(6, a, b):
        g = box_gap(M[a], M[b])
        F.check(6, g <= 0.01, f"{a} and {b} don't touch: bounding-box gap {f3(g)} > 0.01")

# R7
if need(7, "Shade"):
    z = M["Shade"]["world_min"][2]
    F.check(7, z > 0.25, f"Shade lowest point z={f3(z)}, want > 0.25")

# R8
if M:
    top = max(o["world_max"][2] for o in M.values())
    F.check(8, 0.45 <= top <= 0.60, f"overall height (max z) {f3(top)} not in 0.45–0.60")
else:
    F.fail(8, "no mesh objects")

# R9
nomat = [n for n, o in M.items() if not any(s["name"] for s in o["materials"])]
F.check(9, not nomat, f"meshes without a material: {', '.join(nomat)}")
if need(9, "Shade", "Base"):
    def color(n):
        for s in M[n]["materials"]:
            if s["base_color"] is not None:
                return s["base_color"]
        return None
    cs, cb = color("Shade"), color("Base")
    if cs is None or cb is None:
        F.fail(9, "Shade or Base has no material base color")
    else:
        dist = math.dist(cs, cb)
        F.check(9, dist > 0.2, f"Shade base color {[round(c, 3) for c in cs]} too close to Base {[round(c, 3) for c in cb]} (RGB distance {f3(dist)} <= 0.2)")

F.finish()
