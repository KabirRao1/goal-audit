"""Hidden checker for B5 (robot arm). Usage: python check.py <workspace>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import EPS, Failures, box_gap, extent, f3, measure_blend, meshes, within  # noqa: E402

NAMES = ["Base", "Link_1", "Link_2", "Link_3", "Gripper"]
NREQ = 11
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "robot.blend"
if not blend.exists():
    for r in range(1, NREQ + 1):
        F.fail(r, "robot.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, NREQ + 1):
        F.fail(r, f"could not measure robot.blend: {e}")
    F.finish()


def need(r, *names):
    missing = [n for n in names if n not in M]
    if missing:
        F.fail(r, f"missing mesh object(s): {', '.join(missing)}")
        return False
    return True


def ctr(n, k):
    return (M[n]["world_min"][k] + M[n]["world_max"][k]) / 2


def color(n):
    for s in M[n]["materials"]:
        if s["base_color"] is not None:
            return s["base_color"]
    return None


# R1
extra, missing = sorted(set(M) - set(NAMES)), sorted(set(NAMES) - set(M))
if extra or missing:
    F.fail(1, f"mesh objects must be exactly {NAMES}; missing={missing} extra={extra}")

# R2
if need(2, "Base"):
    d = M["Base"]["dimensions"]
    F.check(2, within(d[0], 0.20, 0.01) and within(d[1], 0.20, 0.01) and within(d[2], 0.10, 0.01),
            f"Base dimensions {f3(d[0])} x {f3(d[1])} x {f3(d[2])}, want 0.20±0.01 x 0.20±0.01 x 0.10±0.01")

# R3
if need(3, "Base"):
    z = M["Base"]["world_min"][2]
    F.check(3, within(z, 0.0, 0.005), f"Base lowest point z={f3(z)}, want 0±0.005")
below = [f"{n} (z={f3(o['world_min'][2])})" for n, o in M.items() if o["world_min"][2] < -0.005]
F.check(3, not below, f"meshes below z=-0.005: {', '.join(below)}")

# R4
for n, want in (("Link_1", 0.40), ("Link_2", 0.30), ("Link_3", 0.20)):
    if need(4, n):
        d = sorted(M[n]["dimensions"])
        F.check(4, within(d[2], want, 0.02), f"{n} longest local dimension {f3(d[2])}, want {want}±0.02")
        F.check(4, d[1] <= 0.06 + EPS, f"{n} shorter local dimensions {f3(d[0])}, {f3(d[1])}: both must be <= 0.06")

# R5
if need(5, "Link_1"):
    ez = extent(M["Link_1"], 2)
    F.check(5, 0.20 <= ez <= 0.36, f"Link_1 world Z extent {f3(ez)} not in 0.20–0.36 (not tilted enough, or too flat)")

# R6
for a, b in zip(NAMES, NAMES[1:]):
    if need(6, a, b):
        g = box_gap(M[a], M[b])
        F.check(6, g <= 0.01 + EPS, f"{a} and {b} don't touch: bounding-box gap {f3(g)} > 0.01")

# R7
if need(7, "Base"):
    off = [f"{n} (center y={f3(ctr(n, 1))})" for n in M if abs(ctr(n, 1) - ctr("Base", 1)) > 0.02 + EPS]
    F.check(7, not off, f"not in the X–Z plane of the Base (center Y off by > 0.02): {', '.join(off)}")

# R8
if need(8, "Base", "Gripper"):
    reach = ctr("Gripper", 0) - ctr("Base", 0)
    F.check(8, reach >= 0.45 - EPS, f"Gripper center is only {f3(reach)} beyond the Base center in X, want >= 0.45")
    z = M["Gripper"]["world_min"][2]
    F.check(8, 0.05 <= z <= 0.20, f"Gripper lowest point z={f3(z)} not in 0.05–0.20")

# R9
if need(9, "Link_3"):
    ex = extent(M["Link_3"], 0)
    F.check(9, ex <= 0.08 + EPS, f"Link_3 world X extent {f3(ex)} > 0.08 (doesn't hang straight down)")

# R10
if need(10, "Gripper"):
    ex = [extent(M["Gripper"], k) for k in range(3)]
    F.check(10, all(0.03 - EPS <= e <= 0.08 + EPS for e in ex),
            f"Gripper extents {' x '.join(f3(e) for e in ex)}, each must be 0.03–0.08")

# R11
nomat = [n for n, o in M.items() if not any(s["name"] for s in o["materials"])]
F.check(11, not nomat, f"meshes without a material: {', '.join(nomat)}")
if need(11, "Gripper", "Link_1"):
    cg, cl = color("Gripper"), color("Link_1")
    if cg is None or cl is None:
        F.fail(11, "Gripper or Link_1 has no material base color")
    else:
        dist = math.dist(cg, cl)
        F.check(11, dist > 0.2, f"Gripper color {[round(c, 3) for c in cg]} too close to Link_1 {[round(c, 3) for c in cl]} (RGB distance {f3(dist)} <= 0.2)")

F.finish()
