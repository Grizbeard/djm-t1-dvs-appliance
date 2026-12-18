"""Find bright circular features the manual cannot explain -> mounting screw holes."""
import json
import cv2
import numpy as np

PPMM = 10.0
CENTRELINE = 132.5


def robust_circle(pts):
    cx, cy = pts.mean(0)
    for _ in range(6):
        d = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
        r = np.median(d)
        keep = np.abs(d - r) < 0.20 * r
        if keep.sum() < 6:
            break
        p = pts[keep]
        x, y = p[:, 0], p[:, 1]
        A = np.c_[2 * x, 2 * y, np.ones(len(x))]
        b = x ** 2 + y ** 2
        sol, *_ = np.linalg.lstsq(A, b, rcond=None)
        cx, cy = sol[0], sol[1]
        r = np.sqrt(sol[2] + cx ** 2 + cy ** 2)
    d = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
    r = float(np.median(d))
    circ = float((np.abs(d - r) < 0.15 * r).mean())
    return cx, cy, r, circ


def main():
    comp = cv2.imread("out/flat_150.png", 0)
    sil = cv2.imread("out/silhouette.png", 0)
    cnt = np.load("model/coverage.npy")
    inside = (sil > 0) & (cnt > 0)
    M = json.load(open("model/panel_model.json"))

    known = [(k["x"], k["y"], k["cap_dia"] / 2 + 2) for k in M["knobs"]]
    known += [(l["x"], l["y"], 3.0) for l in M["leds"]]
    rects = [r for r in M["rects"] if r["w"] > 5 and r["h"] > 3]

    bw = ((comp > 100) & inside).astype(np.uint8) * 255
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    cs, _ = cv2.findContours(bw, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)

    found = []
    for c in cs:
        a = cv2.contourArea(c) / PPMM ** 2
        if not (3.0 <= a <= 40.0):
            continue
        pts = c.reshape(-1, 2).astype(float)
        if len(pts) < 12:
            continue
        cx, cy, r, circ = robust_circle(pts)
        dia = 2 * r / PPMM
        cx, cy = cx / PPMM, cy / PPMM
        if circ < 0.88 or not (2.5 <= dia <= 7.5):
            continue
        if any((cx - kx) ** 2 + (cy - ky) ** 2 < kr ** 2 for kx, ky, kr in known):
            continue
        if any(abs(cx - r_["x"]) < r_["w"] / 2 + 1 and abs(cy - r_["y"]) < r_["h"] / 2 + 1
               for r_ in rects):
            continue
        found.append({"x": round(cx, 2), "y": round(cy, 2),
                      "dia": round(dia, 2), "circ": round(circ, 2)})

    found.sort(key=lambda f: (round(f["y"] / 5), f["x"]))
    print(f"=== UNEXPLAINED CIRCULAR FEATURES: {len(found)} ===")
    for f in found:
        mate = min((g for g in found if g is not f),
                   key=lambda g: abs((f["x"] + g["x"]) - 2 * CENTRELINE) + abs(f["y"] - g["y"]),
                   default=None)
        sym = ""
        if mate:
            s = f["x"] + mate["x"]
            if abs(s - 2 * CENTRELINE) < 1.5 and abs(f["y"] - mate["y"]) < 1.5:
                sym = f"  <-mirror pair sum={s:.2f} (want {2*CENTRELINE:.1f})"
        print(f"   x={f['x']:7.2f} y={f['y']:7.2f}  dia={f['dia']:5.2f}mm "
              f"circ={f['circ']:.2f}{sym}")
    json.dump(found, open("model/screws_raw.json", "w"), indent=1)


if __name__ == "__main__":
    main()
