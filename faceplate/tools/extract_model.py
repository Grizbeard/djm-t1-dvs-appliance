"""PDF manual -> model/panel_model.json (control centres, in panel mm)."""
import os
import json
import pymupdf

# Pioneer's DJM-T1 Operating Instructions (DJM_T1_DRB1610_manual.pdf), from
# pioneerdj.com; not in the repository. Put it in ref/ or set DJM_T1_MANUAL.
PDF = os.environ.get("DJM_T1_MANUAL", "ref/DJM_T1_DRB1610_manual.pdf")
PAGE = 12
TOPVIEW = pymupdf.Rect(150, 60, 440, 497)
PANEL_PT = pymupdf.Rect(159.63, 77.40, 430.07, 488.68)
W_MM, D_MM = 265.0, 403.0
S = W_MM / PANEL_PT.width


def main():
    doc = pymupdf.open(PDF)
    page = doc[PAGE]
    circles, rects = [], []
    for d in page.get_drawings():
        r = d["rect"]
        if not (TOPVIEW.x0 <= r.x0 and r.x1 <= TOPVIEW.x1
                and TOPVIEW.y0 <= r.y0 and r.y1 <= TOPVIEW.y1):
            continue
        its = d["items"]
        nc = sum(1 for i in its if i[0] == "c")
        nl = sum(1 for i in its if i[0] == "l")
        w, h = r.width * S, r.height * S
        cx = (r.x0 + r.x1) / 2 - PANEL_PT.x0
        cy = (r.y0 + r.y1) / 2 - PANEL_PT.y0
        cx, cy = cx * S, cy * S
        if w < 0.8 or h < 0.8:
            continue
        if nc >= 4 and nl <= 2 and abs(w - h) < 0.06 * max(w, h):
            circles.append((cx, cy, (w + h) / 4))
        elif nc == 4 and nl >= 4 and max(w, h) / min(w, h) < 12:
            rects.append((cx, cy, w, h))

    # concentric clusters -> one rotary control each
    circles.sort(key=lambda c: -c[2])
    clusters = []
    for cx, cy, rad in circles:
        for cl in clusters:
            if (cx - cl[0]) ** 2 + (cy - cl[1]) ** 2 < 1.5 ** 2:
                cl[2].append(rad)
                break
        else:
            clusters.append([cx, cy, [rad]])

    knobs = [{"x": round(cx, 3), "y": round(cy, 3), "cap_dia": round(max(rs) * 2, 3)}
             for cx, cy, rs in clusters if max(rs) * 2 > 6]
    knobs.sort(key=lambda k: (round(k["y"] / 8), k["x"]))

    leds = [{"x": round(cx, 3), "y": round(cy, 3), "dia": round(rad * 2, 3)}
            for cx, cy, rs in clusters
            for rad in [max(rs)] if 1.8 < rad * 2 < 5.0]

    out = {
        "source": "DJM_T1_DRB1610_manual.pdf p.13 vector art",
        "panel_mm": {"w": W_MM, "d": D_MM},
        "scale_mm_per_pt": S,
        "knobs": knobs,
        "leds": leds,
        "rects": [{"x": round(a, 3), "y": round(b, 3), "w": round(c, 3), "h": round(d, 3)}
                  for a, b, c, d in rects],
    }
    with open("model/panel_model.json", "w") as f:
        json.dump(out, f, indent=1)
    print(f"knobs={len(knobs)} leds={len(leds)} rects={len(rects)}")


if __name__ == "__main__":
    main()
