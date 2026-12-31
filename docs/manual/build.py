#!/usr/bin/env python3
"""Build the DJM-T1 Mixxx button manual.

    python docs/manual/build.py            # -> manual.html and DJM-T1-Mixxx-Manual.pdf

The words come from content.yaml, the panel drawing from the faceplate model
(faceplate/model/panel_mixxx.yaml, the plate as relabelled for this mapping),
and the MIDI table at the back from the mapping doc that the mapping studio
generates (external/djm-t1-linux/docs/mixxx-mapping-custom.md). The PDF is
printed by a headless Chromium: Microsoft Edge or Google Chrome, found on its
own or named by the BROWSER environment variable. Needs PyYAML.

SPDX-License-Identifier: MIT
"""
import html
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import yaml

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PANEL = ROOT / "faceplate" / "model" / "panel_mixxx.yaml"
KNOBS = ROOT / "faceplate" / "model" / "knob_detail.json"
MAPDOC = ROOT / "external" / "djm-t1-linux" / "docs" / "mixxx-mapping-custom.md"
OUT_HTML = HERE / "manual.html"
OUT_PDF = HERE / "DJM-T1-Mixxx-Manual.pdf"

INK = "#1a1a1a"
FONT = "Arial, Helvetica, sans-serif"


# --- the panel, in plate millimetres ----------------------------------------

def knob_caps(panel):
    """Cap diameter of each rotary control, from the scan measurements.

    knob_detail.json is in the manual drawing's frame, whose origin sits 21.8 mm
    behind the plate's (the drawing includes the rear connectors)."""
    caps = []
    try:
        detail = json.loads(KNOBS.read_text(encoding="utf-8"))
    except OSError:
        detail = []
    for r in panel["features"]["rotary"]:
        best = None
        for k in detail:
            m = k.get("model") or {}
            if abs(m.get("x", -99) - r["x"]) < 1.5 and abs(m.get("y", -99) - 21.8 - r["y"]) < 1.5:
                best = m.get("cap_dia")
        caps.append(best or (16.5 if r["type"] == "encoder" else 14.0))
    return caps


def panel_svg(panel):
    P, F, E = panel["plate"], panel["features"], panel["engrave"]
    out = []
    a = out.append
    a('<rect x="0" y="0" width="%.2f" height="%.2f" rx="%.2f" fill="#e8e8e8" '
      'stroke="#555" stroke-width="0.5"/>' % (P["width"], P["depth"], P["corner_radius"]))

    mw = F["meter_window"]
    a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="#d4d4d4" '
      'stroke="#555" stroke-width="0.3"/>' % (mw["x"] - mw["w"] / 2, mw["y"] - mw["h"] / 2,
                                             mw["w"], mw["h"], mw["corner_radius"]))
    marks = E.get("marks") or {}
    for r in marks.get("rects", []):
        a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#fafafa" stroke="#777" '
          'stroke-width="0.15"/>' % (r["x"] - r["w"] / 2, r["y"] - r["h"] / 2, r["w"], r["h"]))
    for c in marks.get("circles", []):
        a('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#fafafa" stroke="#666" '
          'stroke-width="0.25"/>' % (c["x"], c["y"], c["dia"] / 2))

    for s in F["slot"]:
        w, h = s["w"], s["h"]
        a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="%.2f" fill="#444"/>'
          % (s["x"] - w / 2, s["y"] - h / 2, w, h, min(w, h) / 2))
        if h > w:   # channel fader, cap near the bottom
            cx, cy, cw, ch = s["x"], s["y"] + h / 2 - 9, 9.0, 13.0
        else:       # crossfader, cap in the middle
            cx, cy, cw, ch = s["x"], s["y"], 13.0, 9.0
        a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1" fill="#fbfbfb" '
          'stroke="%s" stroke-width="0.35"/>' % (cx - cw / 2, cy - ch / 2, cw, ch, INK))
        if h > w:
            a('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="0.4"/>'
              % (cx - cw / 2, cy, cx + cw / 2, cy, INK))
        else:
            a('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="0.4"/>'
              % (cx, cy - ch / 2, cx, cy + ch / 2, INK))

    seen = set()
    for b in F["button"]:
        key = (round(b["x"], 1), round(b["y"], 1), round(b["w"], 1))
        if key in seen:
            continue
        seen.add(key)
        a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1" fill="#fff" '
          'stroke="%s" stroke-width="0.35"/>' % (b["x"] - b["w"] / 2, b["y"] - b["h"] / 2,
                                                 b["w"], b["h"], INK))

    for r, cap in zip(F["rotary"], knob_caps(panel)):
        x, y, rad = r["x"], r["y"], cap / 2
        a('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#f6f6f6" stroke="%s" '
          'stroke-width="0.35"/>' % (x, y, rad, INK))
        if r["type"] == "encoder":
            # endless: a knurled ring, no pointer
            a('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="none" stroke="#888" '
              'stroke-width="0.6" stroke-dasharray="0.5 0.7"/>' % (x, y, rad - 0.9))
            a('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#e2e2e2" stroke="#666" '
              'stroke-width="0.2"/>' % (x, y, rad * 0.55))
        else:
            a('<circle cx="%.2f" cy="%.2f" r="%.2f" fill="#e2e2e2" stroke="#666" '
              'stroke-width="0.2"/>' % (x, y, rad * 0.62))
            a('<line x1="%.2f" y1="%.2f" x2="%.2f" y2="%.2f" stroke="%s" stroke-width="0.6" '
              'stroke-linecap="round"/>' % (x, y - rad * 0.2, x, y - rad + 0.6, INK))

    # The plate's engraving has no glyph for the play buttons: draw ▶/❚❚.
    for b in F["button"]:
        if abs(b["y"] - 40.519) < 0.1 and abs(b["x"] - 84.26) < 0.1 or \
           abs(b["y"] - 40.519) < 0.1 and abs(b["x"] - 164.27) < 0.1:
            x, y = b["x"] - 3.2, b["y"]
            a('<path d="M%.2f %.2fl2.6 1.6l-2.6 1.6z" fill="%s"/>' % (x, y - 1.6, INK))
            a('<rect x="%.2f" y="%.2f" width="0.8" height="3.2" fill="%s"/>' % (x + 3.6, y - 1.6, INK))
            a('<rect x="%.2f" y="%.2f" width="0.8" height="3.2" fill="%s"/>' % (x + 5.0, y - 1.6, INK))

    for t in E["labels"]:
        anchor = ' text-anchor="%s"' % t["anchor"] if t.get("anchor") else ""
        a('<text x="%.2f" y="%.2f" font-family="%s" font-weight="bold" font-size="%.2f" '
          'fill="#2a2a2a"%s>%s</text>' % (t["x"], t["y"], FONT, t["size"], anchor,
                                          html.escape(t["text"])))
    return "\n".join(out)


# --- figures: a crop of the panel with numbered callouts --------------------

FIG_ID = [0]


def figure(panel_markup, crop, callouts, width_mm, filled=True, margin=17.0):
    FIG_ID[0] += 1
    fid = "c%d" % FIG_ID[0]
    x0, y0, x1, y1 = crop
    need_l = any(c.get("side", "l") == "l" for c in callouts)
    need_r = any(c.get("side", "l") == "r" for c in callouts)
    ml, mr = (margin if need_l else 2.0), (margin if need_r else 2.0)
    vx, vy, vw, vh = x0 - ml, y0 - 3, (x1 - x0) + ml + mr, (y1 - y0) + 6
    box, out = 5.0, []
    a = out.append
    a('<svg xmlns="http://www.w3.org/2000/svg" viewBox="%.2f %.2f %.2f %.2f" '
      'style="width:%.1fmm;height:%.1fmm">' % (vx, vy, vw, vh, width_mm, width_mm * vh / vw))
    a('<defs><clipPath id="%s"><rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1.5"/>'
      '</clipPath></defs>' % (fid, x0, y0, x1 - x0, y1 - y0))
    a('<g clip-path="url(#%s)">%s</g>' % (fid, panel_markup))
    a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" rx="1.5" fill="none" stroke="#999" '
      'stroke-width="0.3" stroke-dasharray="1.2 0.8"/>' % (x0, y0, x1 - x0, y1 - y0))
    for c in callouts:
        tx, ty = c["target"]
        side = c.get("side", "l")
        by = c.get("y", ty)
        bx = (vx + 1.5) if side == "l" else (vx + vw - 1.5 - box)
        lx = bx + box if side == "l" else bx
        # via: elbow points, so a leader can go round other controls
        pts = [(lx, by)] + [tuple(p) for p in c.get("via", [])] + [(tx, ty)]
        a('<polyline points="%s" fill="none" stroke="%s" stroke-width="0.3"/>'
          % (" ".join("%.2f,%.2f" % p for p in pts), INK))
        a('<circle cx="%.2f" cy="%.2f" r="0.55" fill="%s"/>' % (tx, ty, INK))
        if filled:
            a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="%s"/>'
              % (bx, by - box / 2, box, box, INK))
            colour = "#fff"
        else:
            a('<rect x="%.2f" y="%.2f" width="%.2f" height="%.2f" fill="#fff" stroke="%s" '
              'stroke-width="0.35"/>' % (bx, by - box / 2, box, box, INK))
            colour = INK
        a('<text x="%.2f" y="%.2f" text-anchor="middle" font-family="%s" font-weight="bold" '
          'font-size="3.6" fill="%s">%d</text>' % (bx + box / 2, by + 1.3, FONT, colour, c["n"]))
    a("</svg>")
    return "".join(out)


# --- text --------------------------------------------------------------------

def rich(text):
    """Escape, then set [WORD] as the panel name it is: [**WORD**]."""
    t = html.escape(str(text), quote=False)
    return re.sub(r"\[([^\]]+)\]", r"[<b>\1</b>]", t)


def numbox(n, filled=True):
    return '<span class="num%s">%d</span>' % ("" if filled else " open", n)


def item_html(it):
    rows = []
    for label, text in it.get("entries", []):
        if label:
            rows.append('<li><span class="lab">%s:</span><span class="txt">%s</span></li>'
                        % (rich(label), rich(text)))
        else:
            rows.append('<li class="plain"><span class="txt">%s</span></li>' % rich(text))
    return ('<div class="item"><h3>%s %s</h3><ul>%s</ul></div>'
            % (numbox(it["n"]), rich(it["name"]), "".join(rows)))


def table_html(tb):
    head = "".join("<th>%s</th>" % rich(h) for h in tb["head"])
    body = "".join("<tr>%s</tr>" % "".join(
        ('<th scope="row">%s</th>' % rich(c)) if i == 0 else "<td>%s</td>" % rich(c)
        for i, c in enumerate(r)) for r in tb["rows"])
    return ('<table class="grid"><caption>%s</caption><thead><tr>%s</tr></thead>'
            '<tbody>%s</tbody></table>' % (rich(tb.get("caption", "")), head, body))


def midi_tables():
    """The 'What each control does' tables of the generated mapping doc."""
    try:
        md = MAPDOC.read_text(encoding="utf-8")
    except OSError:
        return None
    part = md.split("## What each control does", 1)[-1].split("\n## ", 1)[0]
    groups, cur = [], None
    for line in part.splitlines():
        if line.startswith("### "):
            cur = [line[4:].strip(), []]
            groups.append(cur)
        elif line.startswith("|") and cur and not line.startswith("|---") \
                and not line.startswith("| Control"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if len(cells) == 3:
                cur[1].append(cells)
    out = []
    for name, rows in groups:
        out.append('<tr class="grp"><th colspan="3">%s</th></tr>' % html.escape(name))
        for ctl, midi, mixxx in rows:
            out.append("<tr><td>%s</td><td>%s</td><td>%s</td></tr>"
                       % (html.escape(ctl), html.escape(midi.strip("`")),
                          html.escape(mixxx.replace("`", ""))))
    return "".join(out)


# --- pages -------------------------------------------------------------------

CSS = """
@page { size: A4; margin: 0; }
* { box-sizing: border-box; }
body { margin: 0; font-family: %(font)s; color: %(ink)s; font-size: 8.4pt; line-height: 1.32; }
.page { width: 210mm; height: 297mm; padding: 11mm 14mm 13mm; position: relative;
        page-break-after: always; overflow: hidden; }
.page:last-child { page-break-after: auto; }
.rule { border-top: 2.4pt solid %(ink)s; margin-bottom: 1.1mm; }
.rule + .rule2 { border-top: 0.7pt solid %(ink)s; margin-bottom: 3mm; }
h1 { font-size: 17pt; margin: 0 0 4mm; letter-spacing: -0.2pt; }
h1.big { font-size: 30pt; margin-bottom: 6mm; }
h2 { font-size: 11pt; margin: 4mm 0 2mm; padding-top: 2mm; border-top: 0.6pt dashed #777; }
.tab { position: absolute; right: 0; top: 11mm; background: #d9d9d9; color: %(ink)s;
       writing-mode: vertical-rl; font-weight: bold; font-size: 9pt; padding: 3mm 1.6mm 6mm;
       border-radius: 1.5mm 0 0 1.5mm; }
footer { position: absolute; bottom: 8mm; left: 14mm; right: 14mm; font-size: 7.5pt; }
footer .pno { display: inline-block; border: 0.8pt solid %(ink)s; border-radius: 2.2mm;
              padding: 0.2mm 2.4mm; font-weight: bold; font-size: 9pt; margin-right: 1.5mm; }
footer.r { text-align: right; }
.num { display: inline-block; min-width: 4.2mm; height: 4.2mm; line-height: 4.2mm;
       text-align: center; background: %(ink)s; color: #fff; font-weight: bold; font-size: 8pt;
       margin-right: 1.2mm; vertical-align: 0.2mm; }
.num.open { background: #fff; color: %(ink)s; outline: 0.7pt solid %(ink)s; outline-offset: -0.7pt; }
.item { break-inside: avoid; margin-bottom: 3.4mm; }
.item h3 { font-size: 9.6pt; margin: 0 0 1mm; }
.item ul { list-style: none; margin: 0; padding: 0 0 0 5.4mm; }
.item li { margin: 0 0 0.9mm; }
.item li .lab { display: block; font-weight: normal; }
.item li .lab::before { content: "•"; margin-left: -3mm; width: 3mm; display: inline-block; }
.item li .txt { display: block; color: #3a3a3a; }
.item li.plain .txt { color: #3a3a3a; }
.cols { column-count: 2; column-gap: 8mm; }
.cols.after { margin-top: 5mm; }
.cols.after .note { break-inside: avoid; }
.side { display: flex; gap: 6mm; align-items: flex-start; }
.side .fig { flex: none; }
.side .text { flex: 1; }
.figs { display: flex; justify-content: center; gap: 6mm; align-items: flex-start; margin-bottom: 4mm; }
.note { border-left: 1.2mm solid #cfcfcf; padding: 1mm 0 1mm 3mm; margin: 0 0 3.4mm; color: #333; }
.note b.h { display: block; color: %(ink)s; }
table.grid { width: 100%%; border-collapse: collapse; margin-top: 3mm; font-size: 7.6pt; }
table.grid caption { text-align: left; font-weight: bold; font-size: 9.6pt; margin-bottom: 1.6mm; }
table.grid th, table.grid td { border: 0.5pt solid #888; padding: 1.2mm 1.4mm; vertical-align: top; text-align: left; }
table.grid thead th { background: #d9d9d9; }
table.grid tbody th { background: #efefef; white-space: nowrap; }
.sections { list-style: none; padding: 0; margin: 0; column-count: 2; column-gap: 8mm; }
.sections li { font-weight: bold; font-size: 10pt; margin-bottom: 2mm; }
.reading { margin: 0; padding-left: 4mm; }
.reading li { margin-bottom: 1.4mm; }
table.midi { width: 100%%; border-collapse: collapse; font-size: 6.2pt; line-height: 1.18; }
table.midi td { padding: 0.25mm 1mm; border-bottom: 0.3pt solid #ccc; }
table.midi td:nth-child(2) { white-space: nowrap; font-family: Consolas, monospace; }
table.midi tr.grp th { text-align: left; font-size: 7pt; padding: 1.6mm 1mm 0.5mm; border-bottom: 0.7pt solid %(ink)s; }
.midicols { column-count: 2; column-gap: 6mm; }
.midicols table { break-inside: auto; }
.cover { display: flex; flex-direction: column; height: 100%%; }
.cover .sub { font-size: 13pt; margin: -3mm 0 8mm; }
.cover .art { flex: 1; display: flex; justify-content: center; align-items: center; }
.cover .ed { font-size: 8.4pt; color: #444; }
""" % {"font": FONT, "ink": INK}


def page(title, body, pno, big=False, tab="Mixxx"):
    side = "r" if pno % 2 else ""
    foot = ('<footer class="%s">%s<span class="pno">%d</span></footer>' % (side, "", pno)
            if side else '<footer><span class="pno">%d</span></footer>' % pno)
    return ('<section class="page"><div class="tab">%s</div><div class="rule"></div>'
            '<div class="rule2"></div><h1%s>%s</h1>%s%s</section>'
            % (tab, ' class="big"' if big else "", rich(title), body, foot))


def build():
    content = yaml.safe_load((HERE / "content.yaml").read_text(encoding="utf-8"))
    panel = yaml.safe_load(PANEL.read_text(encoding="utf-8"))
    pm = panel_svg(panel)
    W, D = panel["plate"]["width"], panel["plate"]["depth"]
    full = [0, 0, W, D]
    pages_by_id = {p["id"]: p for p in content["pages"]}
    order = ["cover", "operation"] + [p["id"] for p in content["pages"]] + ["midi"]
    pno = {pid: i + 1 for i, pid in enumerate(order)}

    out = []
    # cover
    out.append(
        '<section class="page"><div class="rule"></div><div class="rule2"></div>'
        '<div class="cover"><h1 class="big">%s</h1><div class="sub">%s</div>'
        '<div class="art">%s</div><div class="ed">%s</div></div></section>'
        % (rich(content["title"]), rich(content["subtitle"]),
           figure(pm, full, [], 150, margin=2), rich(content["edition"])))

    # operation: the whole panel and its sections
    ov = content["overview"]["sections"]
    secs = "".join('<li>%s %s (page %d)</li>' % (numbox(s["n"], False), rich(s["name"]),
                                                  pno[s["page"]]) for s in ov)
    reading = "".join("<li>%s</li>" % rich(r) for r in content["reading"])
    body = ('<div class="figs">%s</div><ul class="sections">%s</ul>'
            '<h2>How to read this manual</h2><ul class="reading">%s</ul>'
            % (figure(pm, full, ov, 128, filled=False, margin=20), secs, reading))
    out.append(page("Operation", body, pno["operation"]))

    for p in content["pages"]:
        if "crop" not in p and "figures" not in p:      # words and tables only
            body = ""
            if p.get("note"):
                body += '<div class="note">%s</div>' % rich(p["note"])
            body += "".join(table_html(t) for t in p["tables"])
            body += '<div class="cols after">%s</div>' % "".join(
                '<div class="note"><b class="h">%s</b>%s</div>' % (rich(n["head"]), rich(n["text"]))
                for n in p.get("notes", []))
            out.append(page(p["title"], body, pno[p["id"]]))
            continue
        figs = p.get("figures") or [{"crop": p["crop"], "callouts": p["callouts"],
                                     "scale": p.get("scale")}]
        text = ""
        if p.get("note"):
            text += '<div class="note">%s</div>' % rich(p["note"])
        text += "".join(item_html(it) for it in p["items"])
        for n in p.get("notes", []):
            text += '<div class="note"><b class="h">%s</b>%s</div>' % (rich(n["head"]),
                                                                       rich(n["text"]))
        crop = figs[0]["crop"]
        aspect = (crop[3] - crop[1]) / (crop[2] - crop[0])
        if p.get("layout", "side" if aspect > 1.2 else "top") == "side":
            f = figs[0]
            wmm = f.get("width", 84)
            body = ('<div class="side"><div class="fig">%s</div><div class="text">%s</div></div>'
                    % (figure(pm, f["crop"], f["callouts"], wmm), text))
        else:
            figs_html = "".join(figure(pm, f["crop"], f["callouts"], f.get("width", 176))
                                for f in figs)
            body = '<div class="figs">%s</div><div class="cols">%s</div>' % (figs_html, text)
        if p.get("table"):
            body += table_html(p["table"])
        out.append(page(p["title"], body, pno[p["id"]]))

    mt = midi_tables()
    if mt:
        body = ('<p>What each control sends and what it is bound to in Mixxx. "(script)" '
                'is a function in DJM-T1_Custom-scripts.js. Generated from the mapping; '
                'notes are written with C-1 = 0.</p><div class="midicols"><table class="midi">'
                '%s</table></div>' % mt)
        out.append(page("MIDI assignment map", body, pno["midi"]))

    doc = ('<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>%s</title>'
           '<style>%s</style></head><body>%s</body></html>'
           % (html.escape(content["title"]), CSS, "".join(out)))
    OUT_HTML.write_text(doc, encoding="utf-8")
    return OUT_HTML


def find_browser():
    env = os.environ.get("BROWSER")
    if env:
        return env
    for c in (r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
              r"C:\Program Files\Google\Chrome\Application\chrome.exe",
              "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
              "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge"):
        if Path(c).exists():
            return c
    for c in ("microsoft-edge", "google-chrome", "chromium", "chromium-browser"):
        if shutil.which(c):
            return shutil.which(c)
    return None


def main():
    src = build()
    print("wrote", src.relative_to(ROOT))
    browser = find_browser()
    if not browser:
        sys.exit("no Edge or Chrome found to print the PDF; set BROWSER, or print %s "
                 "to PDF from a browser (A4, no margins, no headers)" % src.name)
    if OUT_PDF.exists():
        OUT_PDF.unlink()
    # A profile of its own, so a browser that is already open does not take
    # the job over and return before the file is written.
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        subprocess.run([browser, "--headless=new", "--disable-gpu", "--no-pdf-header-footer",
                        "--no-first-run", "--user-data-dir=%s" % profile,
                        "--print-to-pdf=%s" % OUT_PDF, src.as_uri()],
                       check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(100):
            if OUT_PDF.exists() and OUT_PDF.stat().st_size > 0:
                break
            time.sleep(0.2)
    if not OUT_PDF.exists():
        sys.exit("the browser wrote no PDF")
    print("wrote", OUT_PDF.relative_to(ROOT))


if __name__ == "__main__":
    main()
