"""Hidden checker for B2 (bookshelf). Usage: python check.py <workspace>"""
import itertools
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "_lib"))
from checklib import Failures, extent, f3, measure_blend, meshes, overlap_depths, union, within  # noqa: E402

SHELVES = [f"Shelf_{i}" for i in range(1, 6)]
NAMES = ["Side_L", "Side_R", "Back"] + SHELVES
ws = Path(sys.argv[1]).resolve()
F = Failures()
blend = ws / "bookshelf.blend"
if not blend.exists():
    for r in range(1, 8):
        F.fail(r, "bookshelf.blend not found")
    F.finish()
try:
    M = meshes(measure_blend(blend))
except Exception as e:  # noqa: BLE001
    for r in range(1, 8):
        F.fail(r, f"could not measure bookshelf.blend: {e}")
    F.finish()


def need(r, *names):
    missing = [n for n in names if n not in M]
    if missing:
        F.fail(r, f"missing mesh object(s): {', '.join(missing)}")
        return False
    return True


def zc(o):
    return (o["world_min"][2] + o["world_max"][2]) / 2


# R1
extra, missing = sorted(set(M) - set(NAMES)), sorted(set(NAMES) - set(M))
if extra or missing:
    F.fail(1, f"mesh objects must be exactly {NAMES}; missing={missing} extra={extra}")
if all(s in M for s in SHELVES):
    order = sorted(SHELVES, key=lambda s: zc(M[s]))
    F.check(1, order == SHELVES, f"shelves are not numbered bottom to top: by height {order}")

# R2
if M:
    U = union(list(M.values()))
    w, d, h = (U["world_max"][i] - U["world_min"][i] for i in range(3))
    F.check(2, within(w, 0.80, 0.01) and within(d, 0.30, 0.01) and within(h, 1.20, 0.01),
            f"overall size {f3(w)} x {f3(d)} x {f3(h)} (X x Y x Z), want 0.80 x 0.30 x 1.20 ±0.01")
    F.check(2, within(U["world_min"][2], 0.0, 0.005), f"overall min z {f3(U['world_min'][2])}, want 0±0.005")
else:
    F.fail(2, "no mesh objects")

# R3
for n in ("Side_L", "Side_R"):
    if need(3, n):
        tx, ez = extent(M[n], 0), extent(M[n], 2)
        F.check(3, within(tx, 0.018, 0.002), f"{n} X thickness {f3(tx)}, want 0.018±0.002")
        F.check(3, within(ez, 1.20, 0.01), f"{n} Z extent {f3(ez)}, want 1.20±0.01")

# R4
for n in SHELVES:
    if need(4, n):
        tz, ex = extent(M[n], 2), extent(M[n], 0)
        F.check(4, within(tz, 0.018, 0.002), f"{n} Z thickness {f3(tz)}, want 0.018±0.002")
        F.check(4, ex >= 0.76 - 1e-9, f"{n} X extent {f3(ex)}, want >= 0.76")

# R5
if need(5, *SHELVES):
    b1, t5 = M["Shelf_1"]["world_min"][2], M["Shelf_5"]["world_max"][2]
    F.check(5, within(b1, 0.0, 0.005), f"Shelf_1 bottom z={f3(b1)}, want 0±0.005")
    F.check(5, within(t5, 1.20, 0.005), f"Shelf_5 top z={f3(t5)}, want 1.20±0.005")
    cs = [zc(M[s]) for s in SHELVES]
    gaps = [b - a for a, b in zip(cs, cs[1:])]
    F.check(5, max(gaps) - min(gaps) <= 0.005 + 1e-9,
            f"shelf center gaps {[round(g, 4) for g in gaps]} differ by {f3(max(gaps) - min(gaps))} > 0.005")

# R6
if need(6, "Back") and M:
    B, U = M["Back"], union(list(M.values()))
    ty = extent(B, 1)
    F.check(6, ty <= 0.01 + 1e-9, f"Back Y thickness {f3(ty)}, want <= 0.01")
    F.check(6, within(B["world_max"][1], U["world_max"][1], 0.005),
            f"Back max y {f3(B['world_max'][1])} is not at the overall max y {f3(U['world_max'][1])} (back must be on the +Y side)")
    by = (B["world_min"][1] + B["world_max"][1]) / 2
    uy = (U["world_min"][1] + U["world_max"][1]) / 2
    F.check(6, by > uy, f"Back center y {f3(by)} is not on the +Y side of the shelf (center {f3(uy)})")

# R7
bad = []
for a, b in itertools.combinations(sorted(M), 2):
    ov = overlap_depths(M[a], M[b])
    if all(v > 0.002 for v in ov):
        bad.append(f"{a}/{b} (overlap {', '.join(f3(v) for v in ov)})")
F.check(7, not bad, f"interpenetrating pairs: {'; '.join(bad)}")

F.finish()
