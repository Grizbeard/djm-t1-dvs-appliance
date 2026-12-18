"""Sub-pixel measurement of the 8 mounting screws, with mirror-symmetry enforcement."""
import json
import cv2
import numpy as np

PP = 10.0
CL = 132.5                       # panel centreline in mm
SEEDS = [(11,29.5),(254,29.5),(11,247.5),(254,247.5),
         (74,268),(191,268),(11,385),(254,385)]


def refine(raw, sx, sy, rad=3.0):
    """Intensity-weighted centroid of the bright core."""
    for _ in range(4):
        x0,y0 = int((sx-rad)*PP), int((sy-rad)*PP)
        x1,y1 = int((sx+rad)*PP), int((sy+rad)*PP)
        w = raw[y0:y1, x0:x1].astype(np.float32)
        if w.size == 0:
            return sx, sy
        w = np.clip(w - np.percentile(w, 20), 0, None)
        ys, xs = np.mgrid[0:w.shape[0], 0:w.shape[1]]
        s = w.sum()
        if s <= 0:
            return sx, sy
        sx = x0/PP + (xs*w).sum()/s/PP
        sy = y0/PP + (ys*w).sum()/s/PP
    return sx, sy


def profile(raw, cx, cy, rmax=8.0, n=720):
    rs = np.arange(0, rmax, 0.05)
    th = np.linspace(0, 2*np.pi, n, endpoint=False)
    prof = []
    for r in rs:
        xs = (cx + r*np.cos(th))*PP
        ys = (cy + r*np.sin(th))*PP
        xi = np.clip(xs.astype(int), 0, raw.shape[1]-1)
        yi = np.clip(ys.astype(int), 0, raw.shape[0]-1)
        prof.append(raw[yi, xi].mean())
    return rs, np.array(prof)


def edge_at(rs, prof, hi, lo):
    half = (hi + lo) / 2
    for i in range(1, len(rs)):
        if prof[i-1] >= half > prof[i]:
            f = (prof[i-1]-half)/(prof[i-1]-prof[i]+1e-9)
            return rs[i-1] + f*(rs[i]-rs[i-1])
    return float("nan")


def main():
    raw = cv2.imread("out/composite_raw.png", 0)
    rows = []
    print(f"{'seed':>16}  {'x_mm':>7} {'y_mm':>7}  {'hole_d':>7} {'csk_d':>7}")
    for sx, sy in SEEDS:
        cx, cy = refine(raw, sx, sy)
        rs, pr = profile(raw, cx, cy)
        core = pr[:8].mean()
        plate = np.percentile(pr[int(6.5/0.05):], 50)
        r_hole = edge_at(rs, pr, core, plate)
        # countersink: outer edge of the grey annulus
        mid = (core + plate)/2
        r_csk = edge_at(rs, pr, mid, plate)
        rows.append({"seed":[sx,sy], "x":cx, "y":cy,
                     "hole_dia":2*r_hole, "csk_dia":2*r_csk})
        print(f"  ({sx:6.1f},{sy:6.1f})  {cx:7.2f} {cy:7.2f}  "
              f"{2*r_hole:7.2f} {2*r_csk:7.2f}")

    print("\n=== MIRROR SYMMETRY CHECK ===")
    pairs = [(0,1),(2,3),(4,5),(6,7)]
    for a,b in pairs:
        A,B = rows[a], rows[b]
        print(f"  x {A['x']:7.2f} + {B['x']:7.2f} = {A['x']+B['x']:7.2f} "
              f"(want {2*CL:.1f}, err {A['x']+B['x']-2*CL:+.2f})   "
              f"dy = {B['y']-A['y']:+.2f} mm")

    print("\n=== SYMMETRISED SCREW POSITIONS ===")
    final = []
    for a,b in pairs:
        A,B = rows[a], rows[b]
        dx = (A['x'] + (2*CL - B['x']))/2
        y  = (A['y'] + B['y'])/2
        final.append({"x": round(dx,2), "y": round(y,2)})
        final.append({"x": round(2*CL-dx,2), "y": round(y,2)})
        print(f"  ({dx:7.2f}, {y:7.2f})   and   ({2*CL-dx:7.2f}, {y:7.2f})")
    hd = np.array([r["hole_dia"] for r in rows])
    cd = np.array([r["csk_dia"] for r in rows])
    print(f"\n  through-hole dia: median={np.median(hd):.2f} sd={hd.std():.2f} "
          f"range {hd.min():.2f}-{hd.max():.2f}")
    print(f"  countersink dia : median={np.median(cd):.2f} sd={cd.std():.2f}")
    json.dump({"screws": final,
               "hole_dia_measured": float(np.median(hd)),
               "csk_dia_measured": float(np.median(cd))},
              open("model/screws.json","w"), indent=1)


if __name__ == "__main__":
    main()
