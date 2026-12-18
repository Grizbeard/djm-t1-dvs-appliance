"""Detect holes in each scan and register the scan to the manual-derived model.

Holes read white against the black plate; the scanner background is also white but
touches the image border, so a border flood-fill separates the two. Each scan is then
fitted to the model by a similarity transform (rotation is free: the plate was rotated
between passes), using rotary-control centres as fiducials.
"""
import glob, json, os, sys
import cv2
import numpy as np

MODEL = json.load(open("model/panel_model.json"))
KNOBS = np.array([[k["x"], k["y"]] for k in MODEL["knobs"]], float)


def holes_mask(bgr):
    gray = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    gray = cv2.medianBlur(gray, 3)
    t, bw = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    h, w = bw.shape
    ff = bw.copy()
    mask = np.zeros((h + 2, w + 2), np.uint8)
    for x in range(0, w, 8):
        for y in (0, h - 1):
            if ff[y, x] == 255:
                cv2.floodFill(ff, mask, (x, y), 128)
    for y in range(0, h, 8):
        for x in (0, w - 1):
            if ff[y, x] == 255:
                cv2.floodFill(ff, mask, (x, y), 128)
    holes = np.where(ff == 255, 255, 0).astype(np.uint8)
    plate = np.where(ff != 128, 255, 0).astype(np.uint8)
    return holes, plate, t


def fit_circle(pts):
    """Least-squares circle through points (Kasa)."""
    x, y = pts[:, 0], pts[:, 1]
    A = np.c_[2 * x, 2 * y, np.ones(len(x))]
    b = x ** 2 + y ** 2
    sol, *_ = np.linalg.lstsq(A, b, rcond=None)
    cx, cy = sol[0], sol[1]
    r = np.sqrt(sol[2] + cx ** 2 + cy ** 2)
    return cx, cy, r


def detect(holes):
    cnts, _ = cv2.findContours(holes, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
    circles, blobs = [], []
    for c in cnts:
        area = cv2.contourArea(c)
        if area < 60:
            continue
        pts = c.reshape(-1, 2).astype(float)
        cx, cy = pts.mean(0)
        d = np.hypot(pts[:, 0] - cx, pts[:, 1] - cy)
        rmed = np.median(d)
        inl = np.abs(d - rmed) < 0.15 * rmed
        frac = inl.mean()
        x, y, w, h = cv2.boundingRect(c)
        blobs.append({"bbox": (x, y, w, h), "area": area, "circ_frac": float(frac)})
        if frac > 0.80 and rmed > 8:
            ccx, ccy, r = fit_circle(pts[inl])
            circles.append((ccx, ccy, r))
    return circles, blobs


def ransac(det, model, scale_lo=4.0, scale_hi=12.0, tol=7.0):
    D = np.array([[c[0], c[1]] for c in det], float)
    best = None
    n, m = len(D), len(model)
    for i in range(n):
        for j in range(n):
            if i == j:
                continue
            dv = D[j] - D[i]
            dn = np.hypot(*dv)
            if dn < 40:
                continue
            for a in range(m):
                for b in range(m):
                    if a == b:
                        continue
                    mv = model[b] - model[a]
                    mn = np.hypot(*mv)
                    if mn < 15:
                        continue
                    s = dn / mn
                    if not (scale_lo <= s <= scale_hi):
                        continue
                    th = np.arctan2(dv[1], dv[0]) - np.arctan2(mv[1], mv[0])
                    R = np.array([[np.cos(th), -np.sin(th)], [np.sin(th), np.cos(th)]])
                    P = (model - model[a]) @ (s * R).T + D[i]
                    dist = np.linalg.norm(P[:, None, :] - D[None, :, :], axis=2)
                    inl = dist.min(1) < tol
                    k = int(inl.sum())
                    if best is None or k > best[0]:
                        best = (k, s, th, model[a].copy(), D[i].copy(), inl,
                                dist.argmin(1))
    return best


def umeyama(src, dst):
    """Similarity transform src->dst (with uniform scale)."""
    mu_s, mu_d = src.mean(0), dst.mean(0)
    S, Dd = src - mu_s, dst - mu_d
    C = Dd.T @ S / len(src)
    U, sv, Vt = np.linalg.svd(C)
    R = U @ Vt
    if np.linalg.det(R) < 0:
        U[:, -1] *= -1
        R = U @ Vt
    var = (S ** 2).sum() / len(src)
    s = sv.sum() / var
    t = mu_d - s * R @ mu_s
    return s, R, t


def main():
    results = {}
    for f in sorted(glob.glob("scans/*.jpg")):
        name = os.path.basename(f)
        bgr = cv2.imread(f)
        holes, plate, t = holes_mask(bgr)
        circles, blobs = detect(holes)
        print(f"\n=== {name}  {bgr.shape[1]}x{bgr.shape[0]}  otsu={t:.0f} ===")
        print(f"  hole blobs: {len(blobs)}   circular: {len(circles)}")
        if len(circles) < 4:
            print("  too few circles to register")
            continue
        best = ransac(circles, KNOBS)
        if best is None:
            print("  registration FAILED")
            continue
        k, s, th, ma, da, inl, nearest = best
        src = KNOBS[inl]
        dst = np.array([[circles[j][0], circles[j][1]] for j in nearest[inl]])
        s2, R2, t2 = umeyama(src, dst)
        pred = src @ (s2 * R2).T + t2
        resid = np.linalg.norm(pred - dst, axis=1)
        mmpx = 1.0 / s2
        print(f"  inliers {k}/{len(KNOBS)}  scale={s2:.4f} px/mm ({mmpx*1000:.1f} um/px)"
              f"  rot={np.degrees(np.arctan2(R2[1,0],R2[0,0])):+.2f} deg")
        print(f"  residual: mean={resid.mean()*mmpx:.3f} mm  max={resid.max()*mmpx:.3f} mm")
        results[name] = {"s": float(s2), "R": R2.tolist(), "t": t2.tolist(),
                         "inliers": int(k),
                         "resid_mm_mean": float(resid.mean() * mmpx),
                         "resid_mm_max": float(resid.max() * mmpx)}
        cv2.imwrite(f"out/dbg_{name}.png", holes)
    json.dump(results, open("model/scan_registration.json", "w"), indent=1)
    print(f"\nregistered {len(results)}/4 scans")


if __name__ == "__main__":
    main()
