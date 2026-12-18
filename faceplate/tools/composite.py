"""Warp all four scans into panel mm space and merge to one orthorectified image.

Output composite is exactly PANEL_W x PANEL_D mm at PPMM pixels/mm, so pixel (u,v)
is millimetre (u/PPMM, v/PPMM) on the real plate.
"""
import glob, json, os
import cv2
import numpy as np

PPMM = 10.0
W_MM, D_MM = 265.0, 403.0
CW, CH = int(W_MM * PPMM), int(D_MM * PPMM)


def plate_mask(bgr):
    """Silhouette of the plate within one scan (dark body, holes filled in)."""
    g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY)
    g = cv2.medianBlur(g, 5)
    _, dark = cv2.threshold(g, 0, 255, cv2.THRESH_BINARY_INV + cv2.THRESH_OTSU)
    dark = cv2.morphologyEx(dark, cv2.MORPH_CLOSE, np.ones((15, 15), np.uint8))
    n, lab, stats, _ = cv2.connectedComponentsWithStats(dark, 8)
    if n < 2:
        return np.zeros(g.shape, np.uint8)
    big = 1 + np.argmax(stats[1:, cv2.CC_STAT_AREA])
    m = np.where(lab == big, 255, 0).astype(np.uint8)
    # fill interior holes so apertures count as plate
    ff = m.copy()
    h, w = m.shape
    cv2.floodFill(ff, np.zeros((h + 2, w + 2), np.uint8), (0, 0), 255)
    m = m | cv2.bitwise_not(ff)
    m = cv2.erode(m, np.ones((9, 9), np.uint8))
    return m


def main():
    reg = json.load(open("model/scan_registration.json"))
    acc = np.zeros((CH, CW), np.float32)
    cnt = np.zeros((CH, CW), np.float32)
    for f in sorted(glob.glob("scans/*.jpg")):
        name = os.path.basename(f)
        if name not in reg:
            continue
        r = reg[name]
        s, R, t = r["s"], np.array(r["R"]), np.array(r["t"])
        bgr = cv2.imread(f)
        g = cv2.cvtColor(bgr, cv2.COLOR_BGR2GRAY).astype(np.float32)
        pm = plate_mask(bgr).astype(np.float32)
        A = (s * R) / PPMM
        M = np.hstack([A, t.reshape(2, 1)])
        wimg = cv2.warpAffine(g, M, (CW, CH), flags=cv2.INTER_CUBIC | cv2.WARP_INVERSE_MAP,
                              borderValue=0)
        wmsk = cv2.warpAffine(pm, M, (CW, CH), flags=cv2.INTER_NEAREST | cv2.WARP_INVERSE_MAP,
                              borderValue=0)
        v = wmsk > 127
        acc[v] += wimg[v]
        cnt[v] += 1
        print(f"{name}: covers {v.mean()*100:5.1f}% of panel area")

    cov = cnt > 0
    comp = np.zeros((CH, CW), np.float32)
    comp[cov] = acc[cov] / cnt[cov]
    print(f"\ncoverage: {cov.mean()*100:.1f}% of panel  "
          f"(>=2 scans: {(cnt>=2).mean()*100:.1f}%)")
    gaps = (~cov).sum()
    print(f"uncovered pixels: {gaps} ({gaps/(CW*CH)*100:.2f}%)")

    out = np.clip(comp, 0, 255).astype(np.uint8)
    cv2.imwrite("out/composite_raw.png", out)
    np.save("model/coverage.npy", cnt)

    # flatten illumination: divide by heavily blurred self
    bg = cv2.GaussianBlur(comp, (0, 0), 60)
    flat = np.zeros_like(comp)
    m = cov & (bg > 1)
    flat[m] = comp[m] / bg[m]
    if m.any():
        lo, hi = np.percentile(flat[m], [1, 99.5])
        flat = np.clip((flat - lo) / (hi - lo), 0, 1) * 255
    flat[~cov] = 0
    cv2.imwrite("out/composite_flat.png", flat.astype(np.uint8))
    print("wrote out/composite_raw.png, out/composite_flat.png")


if __name__ == "__main__":
    main()
