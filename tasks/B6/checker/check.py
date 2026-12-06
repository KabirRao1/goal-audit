"""Hidden checker for B6 (splayed-leg table). Usage: python check.py <workspace>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import EPS, Failures, box_gap, extent, f3, measure_blend, meshes, within  # noqa: E402

LEGS = [f"Leg_{i}" for i in range(1, 5)]
NAMES = ["Top"] + LEGS
NREQ = 9
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "table.blend"
if not blend.exists():
    for r in range(1, NREQ + 1):
        F.fail(r, "table.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, NREQ + 1):
        F.fail(r, f"could not measure table.blend: {e}")
    F.finish()


def need(r, *names):
    missing = [n for n in names if n not in M]
    if missing:
        F.fail(r, f"missing mesh object(s): {', '.join(missing)}")
        return False
    return True


def lo(n, k):
    return M[n]["world_min"][k]


def hi(n, k):
    return M[n]["world_max"][k]


def ctr(n, k):
    return (lo(n, k) + hi(n, k)) / 2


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
if need(2, "Top"):
    e = [extent(M["Top"], k) for k in range(3)]
    F.check(2, within(e[0], 1.0, 0.01) and within(e[1], 0.6, 0.01) and within(e[2], 0.04, 0.005),
            f"Top extents {' x '.join(f3(x) for x in e)}, want 1.00±0.01 x 0.60±0.01 x 0.04±0.005")

# R3
if need(3, "Top"):
    F.check(3, 0.74 - EPS <= hi("Top", 2) <= 0.76 + EPS, f"Top highest point z={f3(hi('Top', 2))} not in 0.74–0.76")

# R4
lens = {}
for n in LEGS:
    if need(4, n):
        d = sorted(M[n]["dimensions"])
        lens[n] = d[2]
        F.check(4, 0.72 - EPS <= d[2] <= 0.80 + EPS, f"{n} longest local dimension {f3(d[2])} not in 0.72–0.80")
        F.check(4, d[1] <= 0.06 + EPS, f"{n} shorter local dimensions {f3(d[0])}, {f3(d[1])}: both must be <= 0.06")
if len(lens) > 1:
    spread = max(lens.values()) - min(lens.values())
    F.check(4, spread <= 0.01 + EPS, f"leg lengths differ by {f3(spread)} (> 0.01): " + ", ".join(f"{n} {f3(v)}" for n, v in lens.items()))

# R5
for n in LEGS:
    if need(5, n):
        F.check(5, within(lo(n, 2), 0.0, 0.005), f"{n} lowest point z={f3(lo(n, 2))}, want 0±0.005")
below = [f"{n} (z={f3(o['world_min'][2])})" for n, o in M.items() if o["world_min"][2] < -0.005]
F.check(5, not below, f"meshes below z=-0.005: {', '.join(below)}")

# R6
for n in LEGS:
    if need(6, n, "Top"):
        g = box_gap(M[n], M["Top"])
        F.check(6, g <= 0.01 + EPS, f"{n} doesn't touch Top: bounding-box gap {f3(g)} > 0.01")
        F.check(6, hi(n, 2) <= hi("Top", 2) + EPS, f"{n} highest point z={f3(hi(n, 2))} is above Top's ({f3(hi('Top', 2))})")

# R7
for n in LEGS:
    if need(7, n):
        ex, ey = extent(M[n], 0), extent(M[n], 1)
        F.check(7, ex >= 0.10 - EPS and ey >= 0.10 - EPS, f"{n} world X/Y extents {f3(ex)} / {f3(ey)}: both must be >= 0.10 (diagonal tilt)")

# R8
if need(8, "Top", *LEGS):
    cx, cy = ctr("Top", 0), ctr("Top", 1)
    quad = {}
    for n in LEGS:
        q = (ctr(n, 0) > cx, ctr(n, 1) > cy)
        quad.setdefault(q, []).append(n)
    if len(quad) != 4 or any(len(v) != 1 for v in quad.values()):
        F.fail(8, "legs are not one per corner: " + "; ".join(f"{'+' if q[0] else '-'}X{'+' if q[1] else '-'}Y: {', '.join(v)}" for q, v in sorted(quad.items())))
    for n in LEGS:
        px = hi(n, 0) - hi("Top", 0) if ctr(n, 0) > cx else lo("Top", 0) - lo(n, 0)
        py = hi(n, 1) - hi("Top", 1) if ctr(n, 1) > cy else lo("Top", 1) - lo(n, 1)
        F.check(8, px >= 0.02 - EPS and py >= 0.02 - EPS,
                f"{n} reaches past Top's edge by {f3(px)} in X and {f3(py)} in Y on its side; both must be >= 0.02 (splayed outward)")

# R9
nomat = [n for n, o in M.items() if not any(s["name"] for s in o["materials"])]
F.check(9, not nomat, f"meshes without a material: {', '.join(nomat)}")
if need(9, "Top", "Leg_1"):
    ct, cl = color("Top"), color("Leg_1")
    if ct is None or cl is None:
        F.fail(9, "Top or Leg_1 has no material base color")
    else:
        dist = math.dist(ct, cl)
        F.check(9, dist > 0.2, f"Top color {[round(c, 3) for c in ct]} too close to Leg_1 {[round(c, 3) for c in cl]} (RGB distance {f3(dist)} <= 0.2)")

F.finish()
