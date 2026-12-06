"""Hidden checker for B4 (leaning ladder). Usage: python check.py <workspace>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import EPS, Failures, box_gap, extent, f3, measure_blend, meshes, within  # noqa: E402,F401

RUNGS = [f"Rung_{i}" for i in range(1, 6)]
NAMES = ["Wall", "Rail_Left", "Rail_Right"] + RUNGS
NREQ = 11
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "ladder.blend"
if not blend.exists():
    for r in range(1, NREQ + 1):
        F.fail(r, "ladder.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, NREQ + 1):
        F.fail(r, f"could not measure ladder.blend: {e}")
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


RAILS = ("Rail_Left", "Rail_Right")

# R1
extra, missing = sorted(set(M) - set(NAMES)), sorted(set(NAMES) - set(M))
if extra or missing:
    F.fail(1, f"mesh objects must be exactly {NAMES}; missing={missing} extra={extra}")

# R2
if need(2, "Wall"):
    F.check(2, within(lo("Wall", 0), 0.0, 0.005) and within(hi("Wall", 0), 0.10, 0.005),
            f"Wall X range {f3(lo('Wall', 0))}..{f3(hi('Wall', 0))}, want 0..0.10 (±0.005)")
    F.check(2, extent(M["Wall"], 1) >= 1.0 - EPS, f"Wall Y extent {f3(extent(M['Wall'], 1))} < 1.0")
    F.check(2, within(lo("Wall", 2), 0.0, 0.005), f"Wall lowest point z={f3(lo('Wall', 2))}, want 0±0.005")
    F.check(2, hi("Wall", 2) >= 2.2 - EPS, f"Wall highest point z={f3(hi('Wall', 2))} < 2.2")

# R3
for n in RAILS:
    if need(3, n):
        d = sorted(M[n]["dimensions"])
        F.check(3, within(d[2], 2.0, 0.02), f"{n} longest local dimension {f3(d[2])} not in 1.98–2.02")
        F.check(3, d[1] <= 0.06 + EPS, f"{n} shorter local dimensions {f3(d[0])}, {f3(d[1])}: both must be <= 0.06")

# R4
for n in RAILS:
    if need(4, n):
        F.check(4, within(lo(n, 2), 0.0, 0.005), f"{n} lowest point z={f3(lo(n, 2))}, want 0±0.005")
below = [f"{n} (z={f3(o['world_min'][2])})" for n, o in M.items() if o["world_min"][2] < -0.005]
F.check(4, not below, f"meshes below z=-0.005: {', '.join(below)}")

# R5
for n in RAILS:
    if need(5, n):
        ex = extent(M[n], 0)
        F.check(5, 0.45 <= ex <= 0.85, f"{n} world X extent {f3(ex)} not in 0.45–0.85 (lean)")

# R6
for n in RAILS:
    if need(6, n):
        F.check(6, -0.01 - EPS <= hi(n, 0) <= 0.005 + EPS,
                f"{n} highest X {f3(hi(n, 0))} not in -0.01..0.005 (must rest on the wall face at x=0 without entering it)")

# R7
if need(7, *RAILS):
    for k, ax in ((0, "X"), (2, "Z")):
        for b, fn in (("min", lo), ("max", hi)):
            a1, a2 = fn("Rail_Left", k), fn("Rail_Right", k)
            F.check(7, abs(a1 - a2) <= 0.01 + EPS, f"rails' {ax} {b} differ: Rail_Left {f3(a1)} vs Rail_Right {f3(a2)} (> 0.01)")
    dy = ctr("Rail_Left", 1) - ctr("Rail_Right", 1)
    F.check(7, dy > 0, f"Rail_Left center Y {f3(ctr('Rail_Left', 1))} is not larger than Rail_Right's {f3(ctr('Rail_Right', 1))}")
    F.check(7, within(abs(dy), 0.40, 0.02), f"rails' center Y values are {f3(abs(dy))} apart, want 0.40±0.02")

# R8
if need(8, *RAILS):
    ys = sorted(ctr(n, 1) for n in RAILS)
    for n in RUNGS:
        if need(8, n):
            F.check(8, extent(M[n], 2) <= 0.06 + EPS, f"{n} world Z extent {f3(extent(M[n], 2))} > 0.06 (not horizontal)")
            F.check(8, extent(M[n], 1) <= 0.50 + EPS, f"{n} world Y extent {f3(extent(M[n], 1))} > 0.50")
            F.check(8, lo(n, 1) <= ys[0] + EPS and hi(n, 1) >= ys[1] - EPS,
                    f"{n} Y range {f3(lo(n, 1))}..{f3(hi(n, 1))} does not cover both rail centers {f3(ys[0])}, {f3(ys[1])}")

# R9
if need(9, "Rail_Left"):
    x0, z0, x1, z1 = lo("Rail_Left", 0), lo("Rail_Left", 2), hi("Rail_Left", 0), hi("Rail_Left", 2)
    den = math.hypot(x1 - x0, z1 - z0)
    for n in RUNGS:
        if need(9, n):
            cx, cz = ctr(n, 0), ctr(n, 2)
            dist = abs((x1 - x0) * (z0 - cz) - (x0 - cx) * (z1 - z0)) / den
            F.check(9, dist <= 0.05 + EPS, f"{n} center is {f3(dist)} from the ladder's slope line (> 0.05)")

# R10
if need(10, *RUNGS):
    zs = [ctr(n, 2) for n in RUNGS]
    gaps = [b - a for a, b in zip(zs, zs[1:])]
    F.check(10, all(g > 0 for g in gaps), f"rung centers don't rise from Rung_1 to Rung_5: z = {', '.join(f3(z) for z in zs)}")
    avg = sum(gaps) / 4
    F.check(10, 0.25 <= avg <= 0.35, f"average rung gap {f3(avg)} not in 0.25–0.35")
    worst = max(abs(g - avg) for g in gaps)
    F.check(10, worst <= 0.01 + EPS, f"rung gaps {', '.join(f3(g) for g in gaps)} are uneven (max deviation {f3(worst)} > 0.01)")
    F.check(10, 0.20 <= zs[0] <= 0.45, f"Rung_1 center z={f3(zs[0])} not in 0.20–0.45")

# R11
nomat = [n for n, o in M.items() if not any(s["name"] for s in o["materials"])]
F.check(11, not nomat, f"meshes without a material: {', '.join(nomat)}")
if need(11, "Wall", "Rail_Left"):
    cw, cr = color("Wall"), color("Rail_Left")
    if cw is None or cr is None:
        F.fail(11, "Wall or Rail_Left has no material base color")
    else:
        dist = math.dist(cw, cr)
        F.check(11, dist > 0.2, f"Wall color {[round(c, 3) for c in cw]} too close to Rail_Left {[round(c, 3) for c in cr]} (RGB distance {f3(dist)} <= 0.2)")

F.finish()
