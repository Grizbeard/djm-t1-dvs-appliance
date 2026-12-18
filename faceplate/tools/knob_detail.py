"""Per-rotary geometry: hole diameter, keyed or not, and lug-slot orientation.

Centre is fitted from the radial edge with the lug sector excluded, so the notch
cannot bias it. Angle is degrees clockwise from 12 o'clock.
"""
import json
import cv2
import numpy as np

PP = 10.0
N = 720


def ring(raw, cx, cy, r):
    th = np.linspace(0, 2*np.pi, N, endpoint=False)
    xs = np.clip(((cx + r*np.sin(th))*PP).astype(int), 0, raw.shape[1]-1)
    ys = np.clip(((cy - r*np.cos(th))*PP).astype(int), 0, raw.shape[0]-1)
    return th, raw[ys, xs].astype(float)


def edges(raw, cx, cy, hi, lo, rmax=9.0):
    """Radial 50% crossing for each of N angles."""
    rs = np.arange(0.5, rmax, 0.05)
    prof = np.stack([ring(raw, cx, cy, r)[1] for r in rs])   # (R, N)
    half = (hi + lo)/2
    out = np.full(N, np.nan)
    for a in range(N):
        col = prof[:, a]
        idx = np.where(col < half)[0]
        if len(idx):
            i = idx[0]
            if i > 0:
                f = (col[i-1]-half)/(col[i-1]-col[i]+1e-9)
                out[a] = rs[i-1] + f*(rs[i]-rs[i-1])
            else:
                out[a] = rs[i]
    return out


def analyse(raw, cx, cy):
    _, c0 = ring(raw, cx, cy, 0.4)
    hi = c0.mean()
    lo = np.percentile(ring(raw, cx, cy, 8.5)[1], 50)
    for _ in range(4):
        e = edges(raw, cx, cy, hi, lo)
        ok = ~np.isnan(e)
        rmed = np.nanmedian(e)
        core = ok & (np.abs(e - rmed) < 0.6)      # exclude lug sector
        th = np.linspace(0, 2*np.pi, N, endpoint=False)
        px = cx + e*np.sin(th); py = cy - e*np.cos(th)
        p = np.c_[px[core], py[core]]
        x, y = p[:,0], p[:,1]
        A = np.c_[2*x, 2*y, np.ones(len(x))]
        sol, *_ = np.linalg.lstsq(A, x**2+y**2, rcond=None)
        cx, cy = float(sol[0]), float(sol[1])
    e = edges(raw, cx, cy, hi, lo)
    rmed = float(np.nanmedian(e))
    th = np.linspace(0, 2*np.pi, N, endpoint=False)
    bump = (~np.isnan(e)) & (e > rmed + 0.55)
    keyed = bump.sum() > N*0.012
    ang = width = None
    if keyed:
        v = np.exp(1j*th[bump]).sum()
        ang = float((np.degrees(np.angle(v))) % 360)
        width = float(bump.sum()/N*360)
    return {"cx": cx, "cy": cy, "dia": 2*rmed,
            "keyed": bool(keyed), "lug_deg": ang, "lug_span_deg": width,
            "lug_r": float(np.nanmax(e[bump])) if keyed and bump.any() else None}


def main():
    raw = cv2.imread("out/composite_raw.png", 0)
    M = json.load(open("model/panel_model.json"))
    rows = []
    print(f"{'x':>7} {'y':>7} {'cap':>5} | {'dia':>6} {'keyed':>5} {'lug@deg':>8} "
          f"{'span':>5} {'lug_R':>6}  (deg = CW from 12 o'clock)")
    for k in M["knobs"]:
        r = analyse(raw, k["x"], k["y"])
        r["model"] = k
        rows.append(r)
        lug = f"{r['lug_deg']:8.1f}" if r["keyed"] else "       -"
        spn = f"{r['lug_span_deg']:5.1f}" if r["keyed"] else "    -"
        lr  = f"{r['lug_r']:6.2f}" if r["keyed"] else "     -"
        print(f"{k['x']:7.2f} {k['y']:7.2f} {k['cap_dia']:5.1f} | {r['dia']:6.2f} "
              f"{str(r['keyed']):>5} {lug} {spn} {lr}")
    keyed = [r for r in rows if r["keyed"]]
    plain = [r for r in rows if not r["keyed"]]
    print(f"\nkeyed: {len(keyed)}   plain: {len(plain)}")
    if keyed:
        d = np.array([r["dia"] for r in keyed])
        print(f"  keyed hole dia : median={np.median(d):.2f} sd={d.std():.2f} "
              f"range {d.min():.2f}-{d.max():.2f}")
        a = np.array([r["lug_deg"] for r in keyed])
        import collections
        cc = collections.Counter(int(round(x/45.0)*45) % 360 for x in a)
        print(f"  lug angles (snapped to 45 deg): {dict(sorted(cc.items()))}")
    if plain:
        d = np.array([r["dia"] for r in plain])
        print(f"  plain hole dia : median={np.median(d):.2f} "
              f"range {d.min():.2f}-{d.max():.2f}")
        for r in plain:
            print(f"    plain @ ({r['model']['x']:6.1f},{r['model']['y']:6.1f}) "
                  f"dia={r['dia']:.2f}")
    json.dump(rows, open("model/knob_detail.json","w"), indent=1)


if __name__ == "__main__":
    main()
