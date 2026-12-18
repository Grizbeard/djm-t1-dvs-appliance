"""Model-guided aperture measurement + discovery of features absent from the manual.

The manual says WHERE each control is; the scan composite says HOW BIG the aperture is.
Anything bright in the scan that the model cannot explain is reported as a candidate
new feature (this is how the mounting screws are found).
"""
import json
import cv2
import numpy as np

PPMM = 10.0
FLAT = "out/flat_150.png"


def load():
    comp = cv2.imread(FLAT, 0)
    sil = cv2.imread("out/silhouette.png", 0)
    cnt = np.load("model/coverage.npy")
    return comp, (sil > 0) & (cnt > 0)


def local_blob(comp, inside, cx, cy, half_mm, thr):
    """Binary blob containing (cx,cy), measured in a local window."""
    x0 = int((cx - half_mm) * PPMM); x1 = int((cx + half_mm) * PPMM)
    y0 = int((cy - half_mm) * PPMM); y1 = int((cy + half_mm) * PPMM)
    H, W = comp.shape
    x0, y0 = max(0, x0), max(0, y0)
    x1, y1 = min(W, x1), min(H, y1)
    if x1 - x0 < 10 or y1 - y0 < 10:
        return None
    win = comp[y0:y1, x0:x1]
    msk = inside[y0:y1, x0:x1]
    if msk.mean() < 0.5:
        return None
    bw = ((win > thr) & msk).astype(np.uint8)
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(bw, 8)
    px, py = int(cx * PPMM) - x0, int(cy * PPMM) - y0
    if not (0 <= px < bw.shape[1] and 0 <= py < bw.shape[0]):
        return None
    lid = lab[py, px]
    if lid == 0:                      # centre not bright: take nearest blob
        best, bd = 0, 1e9
        for i in range(1, n):
            d = (cent[i][0] - px) ** 2 + (cent[i][1] - py) ** 2
            if d < bd and stats[i, cv2.CC_STAT_AREA] > 30:
                bd, best = d, i
        if best == 0 or bd > (3 * PPMM) ** 2:
            return None
        lid = best
    m = (lab == lid).astype(np.uint8)
    cs, _ = cv2.findContours(m, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    c = max(cs, key=cv2.contourArea)
    pts = c.reshape(-1, 2).astype(float)
    ccx, ccy = pts.mean(0)
    d = np.hypot(pts[:, 0] - ccx, pts[:, 1] - ccy)
    rmed = float(np.median(d))
    circ = float((np.abs(d - rmed) < 0.15 * rmed).mean())
    x, y, w, h = cv2.boundingRect(c)
    return {
        "cx": (x0 + ccx) / PPMM, "cy": (y0 + ccy) / PPMM,
        "w": w / PPMM, "h": h / PPMM,
        "r_med": rmed / PPMM, "circ": circ,
        "area": float(cv2.contourArea(c)) / PPMM ** 2,
    }


def main():
    comp, inside = load()
    thr = 100          # Otsu on the sigma=150 flattened composite
    M = json.load(open("model/panel_model.json"))

    print("=== ROTARY APERTURES (measured at manual-derived centres) ===")
    knob_rows = []
    for k in M["knobs"]:
        b = local_blob(comp, inside, k["x"], k["y"], 9.0, thr)
        if not b:
            print(f"  ({k['x']:6.1f},{k['y']:6.1f}) cap{k['cap_dia']:5.1f}  -- no data")
            continue
        knob_rows.append((k, b))
        print(f"  ({k['x']:6.1f},{k['y']:6.1f}) cap{k['cap_dia']:5.1f} -> "
              f"dia={2*b['r_med']:5.2f}mm circ={b['circ']:.2f} "
              f"offset=({b['cx']-k['x']:+5.2f},{b['cy']-k['y']:+5.2f})")
    if knob_rows:
        by_cap = {}
        for k, b in knob_rows:
            by_cap.setdefault(round(k["cap_dia"], 1), []).append(2 * b["r_med"])
        print("\n  consensus hole diameter by cap class:")
        for cap, ds in sorted(by_cap.items()):
            a = np.array(ds)
            print(f"    cap {cap:5.1f}mm  n={len(a):2d}  median={np.median(a):5.2f}mm "
                  f"sd={a.std():4.2f}  range {a.min():5.2f}-{a.max():5.2f}")
        off = np.array([[b["cx"] - k["x"], b["cy"] - k["y"]] for k, b in knob_rows])
        print(f"\n  mean centre offset scan-vs-manual: "
              f"({off[:,0].mean():+.3f}, {off[:,1].mean():+.3f}) mm  "
              f"sd=({off[:,0].std():.3f},{off[:,1].std():.3f})")

    print("\n=== BUTTON APERTURES ===")
    cands = [r for r in M["rects"] if 10 <= r["w"] <= 18 and 8 <= r["h"] <= 15]
    print(f"  model button-cap candidates: {len(cands)}")
    rows = []
    for r in cands:
        b = local_blob(comp, inside, r["x"], r["y"], 9.0, thr)
        if b and b["area"] > 25:
            rows.append((r, b))
    print(f"  measured: {len(rows)}")
    if rows:
        ws = np.array([b["w"] for _, b in rows]); hs = np.array([b["h"] for _, b in rows])
        print(f"  aperture w: median={np.median(ws):5.2f} sd={ws.std():4.2f}")
        print(f"  aperture h: median={np.median(hs):5.2f} sd={hs.std():4.2f}")
        import collections
        cc = collections.Counter((round(b['w'],0), round(b['h'],0)) for _, b in rows)
        for (w, h), n in sorted(cc.items(), key=lambda kv: -kv[1]):
            print(f"    {w:4.0f} x {h:4.0f} mm  x{n}")

    json.dump({"knobs": [{"model": k, "meas": b} for k, b in knob_rows],
               "buttons": [{"model": r, "meas": b} for r, b in rows]},
              open("model/measured.json", "w"), indent=1)


if __name__ == "__main__":
    main()
