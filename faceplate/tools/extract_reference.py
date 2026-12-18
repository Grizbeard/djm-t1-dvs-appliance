"""Extract the manual's top-panel vector art as a reference layer.

Emits model/reference_art.svg containing only the inner markup of a <g>, in plate
coordinates (origin = plate top-left), ready for build.py to inline as a layer.
Colours, stroke widths and fill rules are preserved as drawn in the manual.

Art above the plate's rear edge (the protruding connectors) keeps its true negative
y, so it sits just off the artboard rather than being discarded.
"""
import os
import pymupdf

# Pioneer's DJM-T1 Operating Instructions (DJM_T1_DRB1610_manual.pdf), from
# pioneerdj.com; not in the repository. Put it in ref/ or set DJM_T1_MANUAL.
PDF = os.environ.get("DJM_T1_MANUAL", "ref/DJM_T1_DRB1610_manual.pdf")
PAGE = 12
TOPVIEW = pymupdf.Rect(150, 60, 440, 497)
PANEL_PT = pymupdf.Rect(159.63, 77.40, 430.07, 488.68)
S = 265.0 / PANEL_PT.width
PLATE_Y0 = 21.8


def mm(pt):
    return ((pt[0] - PANEL_PT.x0) * S,
            (pt[1] - PANEL_PT.y0) * S - PLATE_Y0)


def path_d(items):
    d, cur = [], None
    for it in items:
        k = it[0]
        if k == "l":
            a, b = mm(it[1]), mm(it[2])
            if cur is None or abs(cur[0] - a[0]) > 1e-4 or abs(cur[1] - a[1]) > 1e-4:
                d.append("M%.3f,%.3f" % a)
            d.append("L%.3f,%.3f" % b)
            cur = b
        elif k == "c":
            a, c1, c2, b = mm(it[1]), mm(it[2]), mm(it[3]), mm(it[4])
            if cur is None or abs(cur[0] - a[0]) > 1e-4 or abs(cur[1] - a[1]) > 1e-4:
                d.append("M%.3f,%.3f" % a)
            d.append("C%.3f,%.3f %.3f,%.3f %.3f,%.3f" % (c1 + c2 + b))
            cur = b
        elif k == "re":
            r = it[1]
            p0, p1 = mm((r.x0, r.y0)), mm((r.x1, r.y1))
            d.append("M%.3f,%.3fH%.3fV%.3fH%.3fZ"
                     % (p0[0], p0[1], p1[0], p1[1], p0[0]))
            cur = None
        elif k == "qu":
            q = it[1]
            pts = [mm((q.ul.x, q.ul.y)), mm((q.ur.x, q.ur.y)),
                   mm((q.lr.x, q.lr.y)), mm((q.ll.x, q.ll.y))]
            d.append("M" + " L".join("%.3f,%.3f" % p for p in pts) + "Z")
            cur = None
    return " ".join(d)


def rgb(c):
    if c is None:
        return "none"
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v * 255))) for v in c[:3])


def main():
    doc = pymupdf.open(PDF)
    page = doc[PAGE]
    out, n, off = [], 0, 0
    for dp in page.get_drawings():
        r = dp["rect"]
        if not (TOPVIEW.x0 <= r.x0 and r.x1 <= TOPVIEW.x1
                and TOPVIEW.y0 <= r.y0 and r.y1 <= TOPVIEW.y1):
            continue
        d = path_d(dp["items"])
        if not d:
            continue
        fill = rgb(dp.get("fill")) if dp["type"] in ("f", "fs") else "none"
        stroke = rgb(dp.get("color")) if dp["type"] in ("s", "fs") else "none"
        lw = (dp.get("width") or 0.3) * S
        out.append('<path d="%s" fill="%s" stroke="%s" stroke-width="%.3f"/>'
                   % (d, fill, stroke, lw))
        n += 1
        if (r.y1 - PANEL_PT.y0) * S - PLATE_Y0 < 0:
            off += 1

    with open("model/reference_art.svg", "w", encoding="utf-8") as f:
        f.write("\n".join(out) + "\n")
    print("reference paths: %d  (%d entirely above the plate's rear edge)" % (n, off))
    print("wrote model/reference_art.svg")


if __name__ == "__main__":
    main()
