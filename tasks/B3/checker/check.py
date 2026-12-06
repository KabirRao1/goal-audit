"""Hidden checker for B3 (chair + render). Usage: python check.py <workspace>"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import Failures, extent, f3, measure_blend, meshes, within  # noqa: E402

LEGS = {"Leg_FL": (0, 1), "Leg_FR": (1, 1), "Leg_BL": (0, 0), "Leg_BR": (1, 0)}  # (use max x?, use min y?)
NAMES = ["Seat", *LEGS, "Backrest"]
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend, png = ws / "chair.blend", ws / "chair.png"

try:
    m = measure_blend(blend if blend.exists() else None, [png] if png.exists() else [])
except Exception as e:  # noqa: BLE001
    for r in range(1, 8):
        F.fail(r, f"could not measure chair.blend / chair.png: {e}")
    F.finish()

# R7 (independent of the .blend)
if not png.exists():
    F.fail(7, "chair.png not found")
else:
    im = m["images"].get(str(png), {})
    if "error" in im:
        F.fail(7, f"chair.png could not be read: {im['error']}")
    else:
        F.check(7, im["size"] == [800, 600], f"chair.png is {im['size'][0]}x{im['size'][1]}, want 800x600")
        F.check(7, im["gray_std"] > 10, f"chair.png looks blank (grayscale std {im['gray_std']:.2f} <= 10)")

if not blend.exists():
    for r in range(1, 7):
        F.fail(r, "chair.blend not found")
    F.finish()

ALL = m["objects"]
M = meshes(m)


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
if need(2, "Seat"):
    S = M["Seat"]
    dx, dy = S["dimensions"][0], S["dimensions"][1]
    tz, top = extent(S, 2), S["world_max"][2]
    F.check(2, within(dx, 0.45, 0.01) and within(dy, 0.45, 0.01), f"Seat X/Y dimensions {f3(dx)} x {f3(dy)}, want 0.45±0.01")
    F.check(2, 0.03 - 1e-9 <= tz <= 0.05 + 1e-9, f"Seat Z thickness {f3(tz)}, want 0.03–0.05")
    F.check(2, within(top, 0.46, 0.01), f"Seat top z={f3(top)}, want 0.46±0.01")

# R3
if need(3, "Seat", *LEGS):
    sb = M["Seat"]["world_min"][2]
    ext = {n: extent(M[n], 2) for n in LEGS}
    F.check(3, max(ext.values()) - min(ext.values()) <= 0.005 + 1e-9,
            f"leg Z extents differ by more than 0.005: {{{', '.join(f'{k}: {f3(v)}' for k, v in ext.items())}}}")
    for n in LEGS:
        b, t = M[n]["world_min"][2], M[n]["world_max"][2]
        F.check(3, within(b, 0.0, 0.005), f"{n} bottom z={f3(b)}, want 0±0.005")
        F.check(3, within(t, sb, 0.005), f"{n} top z={f3(t)} is not within 0.005 of the seat bottom {f3(sb)}")

# R4
if need(4, "Seat", *LEGS):
    S = M["Seat"]
    for n, (use_max_x, use_min_y) in LEGS.items():
        corner = (S["world_max"][0] if use_max_x else S["world_min"][0],
                  S["world_min"][1] if use_min_y else S["world_max"][1])
        c = ((M[n]["world_min"][0] + M[n]["world_max"][0]) / 2, (M[n]["world_min"][1] + M[n]["world_max"][1]) / 2)
        dist = math.dist(c, corner)
        F.check(4, dist <= 0.04 + 1e-9, f"{n} XY center ({f3(c[0])}, {f3(c[1])}) is {f3(dist)} from its seat corner ({f3(corner[0])}, {f3(corner[1])}), want <= 0.04")

# R5
if need(5, "Seat", "Backrest"):
    B, S = M["Backrest"], M["Seat"]
    F.check(5, B["world_min"][1] >= S["world_max"][1] - 0.05 - 1e-9,
            f"Backrest min y {f3(B['world_min'][1])} < seat max y - 0.05 = {f3(S['world_max'][1] - 0.05)} (backrest must be at the back, +Y)")
    F.check(5, within(B["world_max"][2], 0.90, 0.02), f"Backrest top z={f3(B['world_max'][2])}, want 0.90±0.02")
    w = extent(B, 0)
    F.check(5, 0.40 - 1e-9 <= w <= 0.46 + 1e-9, f"Backrest X width {f3(w)}, want 0.40–0.46")

# R6
unapplied = [f"{n} {[round(v, 4) for v in o['scale']]}" for n, o in ALL.items()
             if any(abs(v - 1.0) > 1e-4 for v in o["scale"])]
F.check(6, not unapplied, f"objects with unapplied scale: {', '.join(unapplied)}")

F.finish()
