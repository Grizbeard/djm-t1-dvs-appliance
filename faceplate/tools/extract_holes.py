"""Measure the plate silhouette and every aperture from the mm-space composite."""
import glob, json, os
import cv2
import numpy as np

PPMM = 10.0
W_MM, D_MM = 265.0, 403.0
CW, CH = int(W_MM * PPMM), int(D_MM * PPMM)


def plate_mask_raw(bgr):
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.medianBlur(g, 5)
    _, dark = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    big = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    m = np.where(lab == big, 255, 0).astype(np.uint8)
    ff = m.copy()
    h, w = m.shape
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 255)
    return m | cv2.bitwise_not(ff)


def main():
    reg = json.load(open("model/scan_registration.json"))
    sil = np.zeros((CH, CW), np.uint8)
    for f in sorted(glob.glob("scans/*.jpg")):
        name = os.path.basename(f)
        if name not in reg:
            continue
        r = reg[name]
        s, R, t = r["s"], np.array(r["R"]), np.array(r["t"])
        pm = plate_mask_raw(cv2.imread(f))
        M = np.hstack([(s * R) / PPMM, np.array(t).reshape(2, 1)])
        w = cv2.warpAffine(pm, M, (CW, CH),
                           flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP, borderValue=0)
        sil |= (w > 127).astype(np.uint8) * 255

    sil = cv2.morphologyEx(sil, cv2.MORPH_CLOSE, np.ones((9, 9), np.uint8))
    ys, xs = np.where(sil > 0)
    x0, x1, y0, y1 = xs.min()/PPMM, xs.max()/PPMM, ys.min()/PPMM, ys.max()/PPMM
    print("=== PLATE SILHOUETTE ===")
    print(f"  x: {x0:7.2f} .. {x1:7.2f} mm   width  = {x1-x0:7.2f} mm")
    print(f"  y: {y0:7.2f} .. {y1:7.2f} mm   depth  = {y1-y0:7.2f} mm")
    cv2.imwrite("out/silhouette.png", sil)

    comp = cv2.imread("out/composite_flat.png", 0)
    cnt = np.load("model/coverage.npy")
    inside = (sil > 0) & (cnt > 0)
    vals = comp[inside]
    print(f"\n=== COMPOSITE LUMINANCE inside plate ===")
    for p in (50, 75, 90, 95, 97, 99):
        print(f"  p{p}: {np.percentile(vals, p):6.1f}")

    # holes are the brightest class inside the plate
    thr = float(np.percentile(vals, 93))
    bw = ((comp > thr) & inside).astype(np.uint8) * 255
    bw = cv2.morphologyEx(bw, cv2.MORPH_OPEN, np.ones((5, 5), np.uint8))
    bw = cv2.morphologyEx(bw, cv2.MORPH_CLOSE, np.ones((5, 5), np.uint8))
    n, lab, stats, cent = cv2.connectedComponentsWithStats(bw, 8)
    print(f"\n=== APERTURE CANDIDATES (thr={thr:.0f}) ===")
    keep = []
    for i in range(1, n):
        a = stats[i, cv2.CC_STAT_AREA] / PPMM**2
        if a < 3.0:
            continue
        x = stats[i, cv2.CC_STAT_LEFT]/PPMM; y = stats[i, cv2.CC_STAT_TOP]/PPMM
        w = stats[i, cv2.CC_STAT_WIDTH]/PPMM; h = stats[i, cv2.CC_STAT_HEIGHT]/PPMM
        keep.append({"cx": round(cent[i][0]/PPMM,3), "cy": round(cent[i][1]/PPMM,3),
                     "w": round(w,3), "h": round(h,3), "area": round(a,2),
                     "fill": round(a/(w*h),3)})
    print(f"  kept {len(keep)} blobs >= 3 mm^2")
    import collections
    hist = collections.Counter()
    for k in keep:
        hist[(round(k["w"],1), round(k["h"],1))] += 1
    for (w,h),c in sorted(hist.items(), key=lambda kv:-kv[1])[:20]:
        print(f"    {w:6.1f} x {h:6.1f} mm   x{c}")
    json.dump({"silhouette": {"x0":x0,"x1":x1,"y0":y0,"y1":y1,
                              "w":x1-x0,"d":y1-y0},
               "apertures": keep},
              open("model/holes_raw.json","w"), indent=1)


if __name__ == "__main__":
    main()
