"""model/panel.yaml -> out/faceplate.svg (CUT + ENGRAVE layers) and out/faceplate.dxf.

1 SVG user unit = 1 mm. Holes may be kerf-compensated via params.kerf_compensation.
"""
import argparse
import math
import os

import yaml

REFERENCE_ART = "model/reference_art.svg"

SVG_NS = ('xmlns="http://www.w3.org/2000/svg" '
          'xmlns:inkscape="http://www.inkscape.org/namespaces/inkscape"')
CUT_STYLE = 'fill="none" stroke="#FF0000" stroke-width="0.1" stroke-linejoin="round"'
ENG_STYLE = 'fill="#0000FF" stroke="none"'


def rounded_rect(cx, cy, w, h, r):
    r = min(r, w / 2, h / 2)
    x, y = cx - w / 2, cy - h / 2
    return ('<rect x="%.4f" y="%.4f" width="%.4f" height="%.4f" rx="%.4f" ry="%.4f"/>'
            % (x, y, w, h, r, r))


def circle_el(cx, cy, r):
    return '<circle cx="%.4f" cy="%.4f" r="%.4f"/>' % (cx, cy, r)


def lug_corners(cx, cy, R, lug_deg, half, r_out):
    """Return A,B,C,D of the lug slot in panel coords (0 deg = up, CW positive)."""
    th = math.radians(lug_deg)
    dx, dy = math.sin(th), -math.cos(th)
    tx, ty = math.cos(th), math.sin(th)
    yi = math.sqrt(max(R * R - half * half, 1e-9))
    A = (cx + dx * yi - tx * half, cy + dy * yi - ty * half)
    B = (cx + dx * r_out - tx * half, cy + dy * r_out - ty * half)
    C = (cx + dx * r_out + tx * half, cy + dy * r_out + ty * half)
    D = (cx + dx * yi + tx * half, cy + dy * yi + ty * half)
    return A, B, C, D, yi


def pot_path(cx, cy, dia, lug_deg, lug_w, lug_r_out):
    """Circle unioned with a radial lug slot, emitted as one closed contour."""
    R = dia / 2.0
    half = lug_w / 2.0
    if lug_deg is None or half >= R:
        return circle_el(cx, cy, R)
    A, B, C, D, _ = lug_corners(cx, cy, R, lug_deg, half, lug_r_out)
    return ('<path d="M%.4f,%.4f A%.4f,%.4f 0 1 0 %.4f,%.4f L%.4f,%.4f L%.4f,%.4f Z"/>'
            % (A[0], A[1], R, R, D[0], D[1], C[0], C[1], B[0], B[1]))


def slot_dims(s, slot_w):
    """Force the narrow axis of a fader slot to the parameterised width."""
    w, h = s["w"], s["h"]
    if w < h:
        return slot_w, h
    return w, slot_w


def build_svg(doc):
    P, PR, F = doc["plate"], doc["params"], doc["features"]
    W, D = P["width"], P["depth"]
    k = PR.get("kerf_compensation", 0.0)

    cut = ["<!-- plate outline -->",
           rounded_rect(W / 2, D / 2, W + k, D + k, P["corner_radius"])]

    cut.append("<!-- rotary controls -->")
    for r in F["rotary"]:
        if r["type"] == "pot_keyed":
            cut.append(pot_path(r["x"], r["y"], PR["pot_hole_dia"] - k,
                                r.get("lug_deg"), PR["pot_lug_width"] - k,
                                PR["pot_lug_r_outer"] - k / 2))
        else:
            dia = (PR["pot_trim_hole_dia"] if r["type"] == "pot_trim"
                   else PR["encoder_hole_dia"])
            cut.append(circle_el(r["x"], r["y"], (dia - k) / 2))

    cut.append("<!-- buttons -->")
    for b in F["button"]:
        cut.append(rounded_rect(b["x"], b["y"], b["w"] - k, b["h"] - k,
                                PR["button_corner_radius"]))

    cut.append("<!-- fader slots -->")
    for s in F["slot"]:
        w, h = slot_dims(s, PR["fader_slot_width"])
        cut.append(rounded_rect(s["x"], s["y"], w - k, h - k, min(w, h) / 2))

    cut.append("<!-- level meter window (lens insert sits behind) -->")
    mw = F["meter_window"]
    cut.append(rounded_rect(mw["x"], mw["y"], mw["w"] - k, mw["h"] - k,
                            mw["corner_radius"]))

    cut.append("<!-- mounting screws (M3) -->")
    for s in F["screw"]:
        cut.append(circle_el(s["x"], s["y"], (PR["screw_hole_dia"] - k) / 2))

    eng = []
    for t in doc["engrave"]["labels"]:
        txt = (t["text"].replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))
        anchor = (' text-anchor="%s"' % t["anchor"]) if t.get("anchor") else ""
        eng.append('<text x="%.3f" y="%.3f" font-family="Helvetica, Arial, sans-serif" '
                   'font-weight="bold" font-size="%.2f"%s xml:space="preserve">%s</text>'
                   % (t["x"], t["y"], t["size"], anchor, txt))

    parts = ['<svg %s width="%smm" height="%smm" viewBox="0 0 %s %s">' % (SVG_NS, W, D, W, D),
             "<title>%s</title>" % doc["meta"]["title"]]

    # bottom layer: the manual's original panel artwork, for restyling against
    ref = ""
    if PR.get("include_reference", True) and os.path.exists(REFERENCE_ART):
        with open(REFERENCE_ART, encoding="utf-8") as f:
            ref = f.read().strip()
    if ref:
        parts.append('<g id="REFERENCE" inkscape:groupmode="layer" '
                     'inkscape:label="REFERENCE" opacity="%s">'
                     % PR.get("reference_opacity", 0.45))
        parts.append("<!-- manual p.13 panel art, 1:1, plate coords; "
                     "art above y=0 is the rear connectors, off-artboard -->")
        parts.append(ref)
        parts.append("</g>")

    parts.append('<g id="ENGRAVE" inkscape:groupmode="layer" inkscape:label="ENGRAVE" %s>'
                 % ENG_STYLE)
    parts += eng
    marks = doc["engrave"].get("marks") or {}
    if marks.get("rects") or marks.get("circles"):
        parts.append('<g id="ENGRAVE_MARKS" fill="none" stroke="#0000FF" '
                     'stroke-width="0.1">')
        parts.append("<!-- printed/translucent on the original, not openings -->")
        for m in marks.get("rects", []):
            parts.append(rounded_rect(m["x"], m["y"], m["w"], m["h"], 0.2))
        for m in marks.get("circles", []):
            parts.append(circle_el(m["x"], m["y"], m["dia"] / 2))
        parts.append("</g>")
    parts += ["</g>",
              '<g id="CUT" inkscape:groupmode="layer" inkscape:label="CUT" %s>' % CUT_STYLE]
    parts += cut
    parts += ["</g>", "</svg>", ""]
    n_cut = sum(1 for c in cut if not c.startswith("<!--"))
    n_ref = ref.count("<path") if ref else 0
    return "\n".join(parts), n_cut, n_ref


def build_dxf(doc):
    """Minimal R12 DXF, cut geometry only."""
    P, PR, F = doc["plate"], doc["params"], doc["features"]
    W, D = P["width"], P["depth"]
    k = PR.get("kerf_compensation", 0.0)
    e = []

    def Y(y):
        return D - y

    def circle(cx, cy, r):
        e.extend(["0", "CIRCLE", "8", "CUT", "10", "%.4f" % cx,
                  "20", "%.4f" % Y(cy), "40", "%.4f" % r])

    def poly(pts):
        e.extend(["0", "POLYLINE", "8", "CUT", "66", "1", "70", "1"])
        for x, y in pts:
            e.extend(["0", "VERTEX", "8", "CUT", "10", "%.4f" % x, "20", "%.4f" % Y(y)])
        e.extend(["0", "SEQEND", "8", "CUT"])

    def rr(cx, cy, w, h, r, n=10):
        r = min(r, w / 2, h / 2)
        x0, y0, x1, y1 = cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2
        pts = []
        for ax, ay, a0 in [(x1 - r, y0 + r, -90), (x1 - r, y1 - r, 0),
                           (x0 + r, y1 - r, 90), (x0 + r, y0 + r, 180)]:
            for i in range(n + 1):
                a = math.radians(a0 + 90.0 * i / n)
                pts.append((ax + r * math.cos(a), ay + r * math.sin(a)))
        poly(pts)

    rr(W / 2, D / 2, W + k, D + k, P["corner_radius"])
    for r in F["rotary"]:
        if r["type"] == "pot_keyed":
            R = (PR["pot_hole_dia"] - k) / 2
            half = (PR["pot_lug_width"] - k) / 2
            ro = PR["pot_lug_r_outer"] - k / 2
            A, B, C, Dp, yi = lug_corners(r["x"], r["y"], R, r["lug_deg"], half, ro)
            a_start = math.atan2(Dp[1] - r["y"], Dp[0] - r["x"])
            a_end = math.atan2(A[1] - r["y"], A[0] - r["x"])
            span = (a_end - a_start) % (2 * math.pi)
            n = max(48, int(span / (2 * math.pi) * 96))
            pts = []
            for i in range(n + 1):
                a = a_start + span * i / n
                pts.append((r["x"] + R * math.cos(a), r["y"] + R * math.sin(a)))
            pts.extend([B, C])
            poly(pts)
        else:
            dia = (PR["pot_trim_hole_dia"] if r["type"] == "pot_trim"
                   else PR["encoder_hole_dia"])
            circle(r["x"], r["y"], (dia - k) / 2)
    for b in F["button"]:
        rr(b["x"], b["y"], b["w"] - k, b["h"] - k, PR["button_corner_radius"])
    for s in F["slot"]:
        w, h = slot_dims(s, PR["fader_slot_width"])
        rr(s["x"], s["y"], w - k, h - k, min(w, h) / 2)
    mw = F["meter_window"]
    rr(mw["x"], mw["y"], mw["w"] - k, mw["h"] - k, mw["corner_radius"])
    for s in F["screw"]:
        circle(s["x"], s["y"], (PR["screw_hole_dia"] - k) / 2)

    head = ["0", "SECTION", "2", "HEADER", "0", "ENDSEC",
            "0", "SECTION", "2", "TABLES", "0", "TABLE", "2", "LAYER", "70", "1",
            "0", "LAYER", "2", "CUT", "70", "0", "62", "1", "6", "CONTINUOUS",
            "0", "ENDTAB", "0", "ENDSEC",
            "0", "SECTION", "2", "ENTITIES"]
    return "\n".join(head + e + ["0", "ENDSEC", "0", "EOF", ""])


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--model", default="model/panel.yaml")
    ap.add_argument("--prefix", default="faceplate",
                    help="output basename under out/ (default: faceplate)")
    a = ap.parse_args()

    with open(a.model, encoding="utf-8") as f:
        doc = yaml.safe_load(f)
    svg, n_cut, n_ref = build_svg(doc)
    with open("out/%s.svg" % a.prefix, "w", encoding="utf-8") as f:
        f.write(svg)
    with open("out/%s.dxf" % a.prefix, "w", encoding="utf-8") as f:
        f.write(build_dxf(doc))
    print("model     : %s -> out/%s.{svg,dxf}" % (a.model, a.prefix))
    print("CUT       : %d closed contours" % n_cut)
    print("ENGRAVE   : %d text objects" % len(doc["engrave"]["labels"]))
    print("REFERENCE : %d paths (opacity %s)"
          % (n_ref, doc["params"].get("reference_opacity", 0.45)))
    print("plate   : %s x %s mm" % (doc["plate"]["width"], doc["plate"]["depth"]))



if __name__ == "__main__":
    main()
