"""Hidden checker for B7 (staircase with handrail). Usage: python check.py <workspace>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import EPS, Failures, box_gap, extent, f3, measure_blend, meshes, within  # noqa: E402

STEPS = [f"Step_{i}" for i in range(1, 6)]
NAMES = STEPS + ["Post_Bottom", "Post_Top", "Handrail"]
NREQ = 10
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "stairs.blend"
if not blend.exists():
    for r in range(1, NREQ + 1):
        F.fail(r, "stairs.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, NREQ + 1):
        F.fail(r, f"could not measure stairs.blend: {e}")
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
for n in STEPS:
    if need(2, n):
        ex, ey = extent(M[n], 0), extent(M[n], 1)
        F.check(2, within(ex, 0.28, 0.005) and within(ey, 0.90, 0.01), f"{n} X/Y extents {f3(ex)} x {f3(ey)}, want 0.28±0.005 x 0.90±0.01")

# R3
for i, n in enumerate(STEPS, start=1):
    if need(3, n):
        F.check(3, within(hi(n, 2), 0.18 * i, 0.005), f"{n} highest point z={f3(hi(n, 2))}, want {0.18 * i:.2f}±0.005")

# R4
for n in STEPS:
    if need(4, n):
        F.check(4, within(lo(n, 2), 0.0, 0.005), f"{n} lowest point z={f3(lo(n, 2))}, want 0±0.005 (solid to the floor)")
below = [f"{n} (z={f3(o['world_min'][2])})" for n, o in M.items() if o["world_min"][2] < -0.005]
F.check(4, not below, f"meshes below z=-0.005: {', '.join(below)}")

# R5
if need(5, *STEPS):
    F.check(5, within(lo("Step_1", 0), 0.0, 0.005), f"Step_1 lowest X {f3(lo('Step_1', 0))}, want 0±0.005")
    for a, b in zip(STEPS, STEPS[1:]):
        F.check(5, within(lo(b, 0), hi(a, 0), 0.005), f"{b} lowest X {f3(lo(b, 0))} doesn't meet {a} highest X {f3(hi(a, 0))} (±0.005)")
    for n in STEPS[1:]:
        F.check(5, within(lo(n, 1), lo("Step_1", 1), 0.005) and within(hi(n, 1), hi("Step_1", 1), 0.005),
                f"{n} Y range {f3(lo(n, 1))}..{f3(hi(n, 1))} doesn't match Step_1's {f3(lo('Step_1', 1))}..{f3(hi('Step_1', 1))}")

# R6
for post, step in (("Post_Bottom", "Step_1"), ("Post_Top", "Step_5")):
    if need(6, post):
        ez, ex, ey = extent(M[post], 2), extent(M[post], 0), extent(M[post], 1)
        F.check(6, within(ez, 0.90, 0.02), f"{post} Z extent {f3(ez)}, want 0.90±0.02")
        F.check(6, ex <= 0.08 + EPS and ey <= 0.08 + EPS, f"{post} X/Y extents {f3(ex)} / {f3(ey)}: each must be <= 0.08")
        if need(6, step):
            F.check(6, within(lo(post, 2), hi(step, 2), 0.005), f"{post} lowest point z={f3(lo(post, 2))} doesn't sit on {step} (top z={f3(hi(step, 2))})")
            inside = all(lo(post, k) >= lo(step, k) - EPS and hi(post, k) <= hi(step, k) + EPS for k in (0, 1))
            F.check(6, inside, f"{post} X–Y box ({f3(lo(post, 0))}..{f3(hi(post, 0))}, {f3(lo(post, 1))}..{f3(hi(post, 1))}) is not inside {step}'s")

# R7
if need(7, "Post_Bottom", "Post_Top", "Step_1"):
    yb, yt, ys = ctr("Post_Bottom", 1), ctr("Post_Top", 1), ctr("Step_1", 1)
    F.check(7, abs(yb - yt) <= 0.01 + EPS, f"post center Y values {f3(yb)} and {f3(yt)} differ by more than 0.01")
    for n, y in (("Post_Bottom", yb), ("Post_Top", yt)):
        F.check(7, abs(y - ys) >= 0.30 - EPS, f"{n} center Y is only {f3(abs(y - ys))} from Step_1's center Y (want >= 0.30, near one side)")

# R8
if need(8, "Handrail"):
    ex, ez, ey = extent(M["Handrail"], 0), extent(M["Handrail"], 2), extent(M["Handrail"], 1)
    ratio = ez / ex if ex > 0 else float("inf")
    F.check(8, 0.55 - EPS <= ratio <= 0.75 + EPS, f"Handrail Z/X extent ratio {f3(ratio)} ({f3(ez)} / {f3(ex)}) not in 0.55–0.75")
    F.check(8, ey <= 0.08 + EPS, f"Handrail Y extent {f3(ey)} > 0.08")

# R9
if need(9, "Handrail", "Post_Bottom", "Post_Top"):
    for n in ("Post_Bottom", "Post_Top"):
        g = box_gap(M["Handrail"], M[n])
        F.check(9, g <= 0.01 + EPS, f"Handrail doesn't touch {n}: bounding-box gap {f3(g)} > 0.01")
    d0 = abs(lo("Handrail", 2) - hi("Post_Bottom", 2))
    d1 = abs(hi("Handrail", 2) - hi("Post_Top", 2))
    F.check(9, d0 <= 0.06 + EPS, f"Handrail lowest point z={f3(lo('Handrail', 2))} is {f3(d0)} from Post_Bottom's top z={f3(hi('Post_Bottom', 2))} (> 0.06)")
    F.check(9, d1 <= 0.06 + EPS, f"Handrail highest point z={f3(hi('Handrail', 2))} is {f3(d1)} from Post_Top's top z={f3(hi('Post_Top', 2))} (> 0.06)")

# R10
nomat = [n for n, o in M.items() if not any(s["name"] for s in o["materials"])]
F.check(10, not nomat, f"meshes without a material: {', '.join(nomat)}")
if need(10, "Handrail", "Step_1"):
    ch, cs = color("Handrail"), color("Step_1")
    if ch is None or cs is None:
        F.fail(10, "Handrail or Step_1 has no material base color")
    else:
        dist = math.dist(ch, cs)
        F.check(10, dist > 0.2, f"Handrail color {[round(c, 3) for c in ch]} too close to Step_1 {[round(c, 3) for c in cs]} (RGB distance {f3(dist)} <= 0.2)")

F.finish()
