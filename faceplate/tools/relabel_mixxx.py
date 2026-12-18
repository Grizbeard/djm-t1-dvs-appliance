"""model/panel.yaml -> model/panel_mixxx.yaml: labels rewritten for DJM-T1_Custom.

Geometry is untouched; only engrave.labels changes. Source of truth for the new
wording is djm-t1-linux/docs/mixxx-mapping-custom.md (generated from the
mapping-studio profile profiles/djm-t1-custom.json).

Panel labels are centred under their control but stored left-anchored, so a
renamed label would drift. Every rewritten label is re-emitted anchored at the
ORIGINAL string's centre, measured in Helvetica Bold at its own size.
"""
import pymupdf
import yaml

SRC = "model/panel.yaml"
DST = "model/panel_mixxx.yaml"

# (old text, x, y rounded to 0.1) -> new text, or None to delete.
RENAME = {
    # ---- FX sections: FX1 drives deck A's units, FX2 deck B's -------------
    ("FX1", 32.2, 69.1): "FX  DECK A",
    ("FX2", 225.2, 69.1): "FX  DECK B",
    # knob turns the unit's super knob (or its dry/wet; the skin chooses)
    ("DRY/ WET", 41.0, 74.4): "FX AMOUNT",
    ("DRY/ WET", 207.0, 74.4): "FX AMOUNT",
    # SHIFT + FX ON steps the unit's chain preset
    ("GROUP", 16.8, 94.7): "NEXT",
    ("/ SINGLE", 16.8, 97.2): "CHAIN",
    ("GROUP", 236.8, 94.7): "NEXT",
    ("/ SINGLE", 236.8, 97.2): "CHAIN",
    # SHIFT + effect button = library favourites 1-6
    ("LFO", 19.7, 123.6): "FAV 1",
    ("LFO", 19.7, 152.6): "FAV 2",
    ("LFO", 19.7, 181.6): "FAV 3",
    ("LFO", 239.7, 123.6): "FAV 4",
    ("LFO", 239.7, 152.6): "FAV 5",
    ("LFO", 239.7, 181.6): "FAV 6",
    # effects are picked on screen now, not by SHIFT + effect button
    ("FX", 24.5, 129.2): None,
    ("SELECT", 20.8, 131.7): None,
    ("FX", 236.9, 129.2): None,
    ("SELECT", 233.1, 131.7): None,

    # ---- ASSIGN buttons pick which unit the section controls --------------
    ("FX   ASSIGN", 84.3, 57.3): "FX UNIT",
    ("FX   ASSIGN", 164.3, 57.3): "FX UNIT",
    ("FX1", 81.4, 64.8): "UNIT 1",
    ("FX2", 97.4, 64.8): "UNIT 2",
    ("FX1", 161.4, 64.8): "UNIT 3",
    ("FX2", 177.4, 64.8): "UNIT 4",

    # ---- transport --------------------------------------------------------
    ("MASTER", 115.9, 71.9): "LEADER",      # SHIFT + SYNC = sync_leader
    ("MASTER", 137.4, 71.9): "LEADER",
    ("DUPLICATE", 84.9, 14.2): "CLONE",     # SHIFT + LOAD = clone other deck
    ("DUPLICATE", 164.9, 14.2): "CLONE",

    # ---- browse -----------------------------------------------------------
    ("FLD OPEN", 136.8, 48.9): "FOCUS",     # SHIFT+PUSH: tree <-> track list

    # ---- global -----------------------------------------------------------
    ("SNAP", 31.4, 53.7): "QUANTIZE",       # quantize on both decks
    ("QUANTIZE", 29.0, 61.1): "SLIP",       # SHIFT + SNAP = slip

    # ---- deck section headers (no C/D decks on this rig) ------------------
    ("DECK A /C", 25.6, 189.6): "DECK A",
    ("DECK B /D", 218.6, 189.6): "DECK B",

    # ---- AUTO LOOP shift layer: beatjump ----------------------------------
    ("LOOP", 12.5, 211.5): "BEAT",          # SHIFT + turn
    ("MOVE", 12.4, 214.0): "JUMP",
    ("SAMPLE", 49.6, 211.5): "JUMP",        # SHIFT + push
    ("LEVEL", 51.0, 214.0): "SIZE",
    ("SAMPLE", 203.6, 211.5): "JUMP",
    ("LEVEL", 205.0, 214.0): "SIZE",
    ("LOOP", 244.5, 211.5): "BEAT",
    ("MOVE", 244.3, 214.0): "JUMP",

    # ---- pad layer select -------------------------------------------------
    ("SELECT", 31.0, 226.2): "PAD MODE",
    ("SELECT", 224.0, 226.2): "PAD MODE",
    ("CROSS.F. CONTROL", 22.2, 233.3): None,   # not mapped
    ("CROSS.F. CONTROL", 215.2, 233.3): None,

    # ---- pad SHIFT actions ------------------------------------------------
    ("DEL", 25.3, 248.1): "CLEAR",          # under HOT CUE
    ("DEL", 41.5, 248.1): "EJECT",          # under SAMPLER
    ("DEL", 218.3, 248.1): "EJECT",
    ("DEL", 234.5, 248.1): "CLEAR",

    # ---- ACTIVE switches the hot cue bank ---------------------------------
    ("ACTIVE", 24.1, 351.1): "BANK",
    ("ACTIVE", 233.1, 351.1): "BANK",

    # ---- branding ---------------------------------------------------------
    ("2 CHANNEL TRAKTOR MIXER", 112.3, 311.0): "2 CHANNEL MIXXX MIXER",
}

# Labels with no counterpart on the original plate. Centred.
ADD = [
    # replaces the TRAKTOR mark (vector art, bbox x 111.66-153.35, y 242.93-248.56)
    {"text": "MIXXX", "x": 132.51, "y": 248.56, "size": 7.0, "anchor": "middle"},
]


def width(text, size):
    return pymupdf.get_text_length(text, "hebo", size)


def main():
    with open(SRC, encoding="utf-8") as f:
        doc = yaml.safe_load(f)

    def match(t):
        """Nearest rename key for this label, within 0.15 mm (rounding-proof)."""
        best, bd = None, 0.15
        for k in RENAME:
            if k[0] != t["text"]:
                continue
            d = max(abs(k[1] - t["x"]), abs(k[2] - t["y"]))
            if d <= bd:
                best, bd = k, d
        return best

    out, hits, dropped = [], set(), 0
    for t in doc["engrave"]["labels"]:
        key = match(t)
        if key is not None:
            hits.add(key)
            new = RENAME[key]
            if new is None:
                dropped += 1
                continue
            centre = t["x"] + width(t["text"], t["size"]) / 2.0
            out.append({"text": new, "x": round(centre, 2), "y": t["y"],
                        "size": t["size"], "anchor": "middle"})
        else:
            out.append(dict(t))

    out.extend(dict(a) for a in ADD)

    # Auto-fit: a rewritten label that sits inside a button must not outgrow it.
    buttons = doc["features"]["button"]
    shrunk = []
    for t in out:
        if not t.get("anchor"):
            continue
        baseline_mid = t["y"] - t["size"] * 0.36      # optical centre of the caps
        host = None
        for b in buttons:
            if (abs(t["x"] - b["x"]) <= b["w"] / 2 + 0.5
                    and abs(baseline_mid - b["y"]) <= b["h"] / 2 + 2.5):
                if host is None or b["w"] < host:
                    host = b["w"]
        if host is None:
            continue
        avail = host - 1.0                            # 0.5 mm clear each side
        w = width(t["text"], t["size"])
        if w > avail:
            new_size = round(t["size"] * avail / w, 2)
            shrunk.append((t["text"], t["size"], new_size))
            t["size"] = new_size
    for txt, a, b in shrunk:
        print("  fit: %-10s %.2f -> %.2f mm" % (txt, a, b))

    # collapse exact duplicates (the manual draws some labels twice)
    seen, dedup = set(), []
    for t in out:
        k = (t["text"], round(t["x"], 1), round(t["y"], 1), t.get("anchor"))
        if k in seen:
            continue
        seen.add(k)
        dedup.append(t)
    dedup.sort(key=lambda t: (t["y"], t["x"]))

    missing = sorted(set(RENAME) - hits)
    if missing:
        print("WARNING: %d rename keys matched nothing:" % len(missing))
        for k in missing:
            print("   %r" % (k,))

    doc["engrave"]["labels"] = dedup
    doc["meta"]["title"] = "Pioneer DJM-T1 top plate - Mixxx (DJM-T1_Custom)"
    doc["meta"].setdefault("notes", []).append(
        "Labels rewritten for the DJM-T1_Custom Mixxx mapping; source of truth is "
        "djm-t1-linux/docs/mixxx-mapping-custom.md. Geometry is identical to "
        "panel.yaml. Analog controls (TRIM, EQ, faders, crossfader, MASTER, BOOTH, "
        "PHONES, MIC/AUX) keep their original wording because the mixer still does "
        "them in hardware and the mapping leaves them unbound.")

    with open(DST, "w", encoding="utf-8") as f:
        yaml.safe_dump(doc, f, sort_keys=False, allow_unicode=True, width=100)

    renamed = len([k for k in hits if RENAME[k] is not None])
    print("renamed : %d labels" % renamed)
    print("dropped : %d labels" % dropped)
    print("added   : %d labels" % len(ADD))
    print("total   : %d -> %d" % (len(doc["engrave"]["labels"]) and
                                  len(yaml.safe_load(open(SRC, encoding="utf-8"))
                                      ["engrave"]["labels"]), len(dedup)))
    print("wrote %s" % DST)


if __name__ == "__main__":
    main()
