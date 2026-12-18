"""Dump the DJM-T1 top-panel plan view from the manual PDF as 1:1 mm SVG.

Fidelity check for the extraction pipeline: output should overlay the manual
drawing exactly, but in real-world millimetres.
"""
import os
import json, sys
import pymupdf

# Pioneer's DJM-T1 Operating Instructions (DJM_T1_DRB1610_manual.pdf), from
# pioneerdj.com; not in the repository. Put it in ref/ or set DJM_T1_MANUAL.
PDF = os.environ.get("DJM_T1_MANUAL", "ref/DJM_T1_DRB1610_manual.pdf")
PAGE = 12                      # 0-based; manual page 13 "Operation"
TOPVIEW = pymupdf.Rect(150, 60, 440, 497)

# Panel body bbox in PDF points, measured from the filled grey body path.
PANEL_PT = pymupdf.Rect(159.63, 77.40, 430.07, 488.68)
SPEC_W_MM = 265.0              # Specifications, manual p.32
SPEC_D_MM = 403.0

SX = SPEC_W_MM / PANEL_PT.width
SY = SPEC_D_MM / PANEL_PT.height


def mm(pt):
    """PDF point -> panel mm, origin at panel top-left."""
    return ((pt[0] - PANEL_PT.x0) * SX, (pt[1] - PANEL_PT.y0) * SY)


def path_to_d(items):
    d, cur = [], None
    for it in items:
        k = it[0]
        if k == "l":
            a, b = mm(it[1]), mm(it[2])
            if cur is None or abs(cur[0]-a[0]) > 1e-6 or abs(cur[1]-a[1]) > 1e-6:
                d.append(f"M{a[0]:.4f},{a[1]:.4f}")
            d.append(f"L{b[0]:.4f},{b[1]:.4f}")
            cur = b
        elif k == "c":
            a, c1, c2, b = mm(it[1]), mm(it[2]), mm(it[3]), mm(it[4])
            if cur is None or abs(cur[0]-a[0]) > 1e-6 or abs(cur[1]-a[1]) > 1e-6:
                d.append(f"M{a[0]:.4f},{a[1]:.4f}")
            d.append(f"C{c1[0]:.4f},{c1[1]:.4f} {c2[0]:.4f},{c2[1]:.4f} {b[0]:.4f},{b[1]:.4f}")
            cur = b
        elif k == "re":
            r = it[1]
            p0, p1 = mm((r.x0, r.y0)), mm((r.x1, r.y1))
            d.append(f"M{p0[0]:.4f},{p0[1]:.4f}H{p1[0]:.4f}V{p1[1]:.4f}H{p0[0]:.4f}Z")
            cur = None
        elif k == "qu":
            q = it[1]
            pts = [mm((q.ul.x, q.ul.y)), mm((q.ur.x, q.ur.y)),
                   mm((q.lr.x, q.lr.y)), mm((q.ll.x, q.ll.y))]
            d.append("M" + " L".join(f"{x:.4f},{y:.4f}" for x, y in pts) + "Z")
            cur = None
    return " ".join(d)


def rgb(c):
    if c is None:
        return "none"
    return "#%02x%02x%02x" % tuple(max(0, min(255, round(v*255))) for v in c[:3])


def main():
    doc = pymupdf.open(PDF)
    page = doc[PAGE]
    out, kept = [], 0
    for dpath in page.get_drawings():
        r = dpath["rect"]
        if not (TOPVIEW.x0 <= r.x0 and r.x1 <= TOPVIEW.x1
                and TOPVIEW.y0 <= r.y0 and r.y1 <= TOPVIEW.y1):
            continue
        d = path_to_d(dpath["items"])
        if not d:
            continue
        fill = rgb(dpath.get("fill")) if dpath["type"] in ("f", "fs") else "none"
        stroke = rgb(dpath.get("color")) if dpath["type"] in ("s", "fs") else "none"
        lw = (dpath.get("width") or 0.3) * SX
        out.append(f'<path d="{d}" fill="{fill}" stroke="{stroke}" '
                   f'stroke-width="{lw:.4f}" fill-rule="evenodd"/>')
        kept += 1

    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" width="{SPEC_W_MM}mm" '
           f'height="{SPEC_D_MM}mm" viewBox="0 0 {SPEC_W_MM} {SPEC_D_MM}">\n'
           + "\n".join(out) + "\n</svg>\n")
    with open("out/raw_extract.svg", "w", encoding="utf-8") as f:
        f.write(svg)
    print(f"scale: {SX:.6f} mm/pt (W)  {SY:.6f} mm/pt (D)  delta={abs(SX-SY)/SX*100:.3f}%")
    print(f"paths kept: {kept}")


if __name__ == "__main__":
    main()
