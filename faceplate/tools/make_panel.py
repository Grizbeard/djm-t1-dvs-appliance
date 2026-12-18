"""Assemble every measurement into model/panel.yaml - the editable parametric source.

Only features the scan confirms are true openings go into `features` (the CUT layer).
Printed / translucent features (meter segments, indicator lamps, AUTO LOOP marks) go
into `engrave.marks`, because an opaque plate cannot reproduce them by cutting.
"""
import os
import collections
import json

import pymupdf
import yaml

# Pioneer's DJM-T1 Operating Instructions (DJM_T1_DRB1610_manual.pdf), from
# pioneerdj.com; not in the repository. Put it in ref/ or set DJM_T1_MANUAL.
PDF = os.environ.get("DJM_T1_MANUAL", "ref/DJM_T1_DRB1610_manual.pdf")
PX0, PY0, S = 159.63, 77.40, 0.979885
PLATE_Y0 = 21.8                      # plate rear edge, in manual-model coords
PLATE_W, PLATE_D = 265.0, 376.7


def yshift(y):
    return round(y - PLATE_Y0, 3)


def labels():
    doc = pymupdf.open(PDF)
    p = doc[12]
    TV = pymupdf.Rect(150, 60, 440, 497)
    seen, out = set(), []
    for b in p.get_text("dict")["blocks"]:
        if b["type"] != 0:
            continue
        for l in b["lines"]:
            for s in l["spans"]:
                r = pymupdf.Rect(s["bbox"])
                if not (TV.x0 <= r.x0 and r.x1 <= TV.x1
                        and TV.y0 <= r.y0 and r.y1 <= TV.y1):
                    continue
                t = s["text"].strip()
                if not t or "SquareNumber" in s["font"]:
                    continue
                ox = (s["origin"][0] - PX0) * S
                oy = (s["origin"][1] - PY0) * S
                if not (0 <= ox <= PLATE_W and PLATE_Y0 <= oy <= PLATE_Y0 + PLATE_D):
                    continue
                key = (t, round(ox, 1), round(oy, 1))
                if key in seen:
                    continue
                seen.add(key)
                out.append({"text": t, "x": round(ox, 2), "y": yshift(oy),
                            "size": round(s["size"] * S, 2)})
    out.sort(key=lambda d: (d["y"], d["x"]))
    return out


def main():
    M = json.load(open("model/panel_model.json"))
    KD = json.load(open("model/knob_detail.json"))
    SC = json.load(open("model/screws.json"))

    rotary = []
    for r in KD:
        k = r["model"]
        if r["keyed"]:
            typ, snap = "pot_keyed", int(round(r["lug_deg"] / 90.0) * 90 % 360)
        elif r["dia"] < 9.5:
            typ, snap = "pot_trim", None
        else:
            typ, snap = "encoder", None
        e = {"x": round(k["x"], 2), "y": yshift(k["y"]), "type": typ,
             "measured_dia": round(r["dia"], 2)}
        if snap is not None:
            e["lug_deg"] = snap
            e["lug_deg_measured"] = round(r["lug_deg"], 1)
        rotary.append(e)

    buttons = [{"x": round(r["x"], 2), "y": yshift(r["y"]),
                "w": round(r["w"], 2), "h": round(r["h"], 2)}
               for r in M["rects"] if 10 <= r["w"] <= 18 and 8 <= r["h"] <= 15]
    buttons.sort(key=lambda b: (b["y"], b["x"]))

    slots = [
        {"id": "ch1_fader", "x": 92.50, "y": yshift(299.27), "w": 3.02, "h": 47.50},
        {"id": "ch2_fader", "x": 172.47, "y": yshift(299.27), "w": 3.02, "h": 47.50},
        {"id": "crossfader", "x": 132.50, "y": yshift(371.93), "w": 53.00, "h": 3.02},
    ]
    screws = [{"x": s["x"], "y": yshift(s["y"])} for s in SC["screws"]]

    meter = {"id": "level_meter", "x": 132.50, "y": yshift(136.31),
             "w": 42.47, "h": 73.48, "corner_radius": 2.0}

    mark_rects = [{"x": round(r["x"], 2), "y": yshift(r["y"]),
                   "w": round(r["w"], 2), "h": round(r["h"], 2)}
                  for r in M["rects"] if 0.8 < r["w"] < 3.0 and 2.0 < r["h"] < 5.0]
    mark_rects.sort(key=lambda b: (b["y"], b["x"]))
    mark_circles = [{"x": round(l["x"], 2), "y": yshift(l["y"]),
                     "dia": round(l["dia"], 2)} for l in M["leds"]]

    doc = {
        "meta": {
            "title": "Pioneer DJM-T1 replacement top plate",
            "units": "mm",
            "origin": "top-left of plate; +x right, +y toward the front edge",
            "sources": [
                "geometry: DJM_T1_DRB1610_manual.pdf p.13 vector art (CAD-derived)",
                "apertures/screws: 4 flatbed scans of the original plate registered "
                "to the manual (mean centre agreement 0.05 mm, scatter 0.27 mm)",
                "pot spec: Alps RK09L1240019, M9x0.75 bushing, 2 mm lug at R6",
            ],
            "verify_before_cutting": [
                "params.fader_slot_width - the dust skirt masks the true opening in "
                "both the manual and the scan; measure the plate with calipers",
                "params.pot_trim_hole_dia and params.encoder_hole_dia",
                "plate.corner_radius",
                "features.meter_window - confirm the lens insert size",
            ],
            "notes": [
                "Meter segments, indicator lamps and AUTO LOOP marks are translucent "
                "printed windows on the original, NOT openings (scan brightness 80-150 "
                "vs 200+ for a confirmed hole). They live in engrave.marks. An opaque "
                "plate cannot reproduce them by cutting - drill them, or use frosted "
                "acrylic and engrave.",
            ],
        },
        "plate": {
            "width": PLATE_W,
            "depth": PLATE_D,
            "corner_radius": 2.0,
            "thickness": 2.0,
        },
        "params": {
            "pot_hole_dia": 9.5,
            "pot_lug_width": 2.2,
            "pot_lug_r_outer": 7.1,
            "pot_trim_hole_dia": 8.9,
            "encoder_hole_dia": 10.9,
            "screw_hole_dia": 3.4,
            "screw_csk_dia": 6.0,
            "button_corner_radius": 1.0,
            "fader_slot_width": 3.02,
            "kerf_compensation": 0.0,
            "include_reference": True,   # inline model/reference_art.svg as a layer
            "reference_opacity": 0.45,
        },
        "features": {
            "rotary": rotary,
            "button": buttons,
            "slot": slots,
            "screw": screws,
            "meter_window": meter,
        },
        "engrave": {
            "labels": labels(),
            "marks": {"rects": mark_rects, "circles": mark_circles},
        },
    }
    with open("model/panel.yaml", "w", encoding="utf-8") as f:
        yaml.safe_dump(doc, f, sort_keys=False, allow_unicode=True, width=100)

    print("plate %.1f x %.1f mm" % (PLATE_W, PLATE_D))
    print("  CUT features:")
    print("    rotary      : %d  %s" % (len(rotary),
          dict(collections.Counter(r["type"] for r in rotary))))
    print("    button      : %d" % len(buttons))
    print("    slot        : %d" % len(slots))
    print("    screw       : %d" % len(screws))
    print("    meter_window: 1")
    print("  ENGRAVE:")
    print("    labels      : %d" % len(doc["engrave"]["labels"]))
    print("    marks       : %d rects + %d circles"
          % (len(mark_rects), len(mark_circles)))


if __name__ == "__main__":
    main()
