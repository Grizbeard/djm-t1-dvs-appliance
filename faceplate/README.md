# DJM-T1 replacement top plate

Parametric drawing of a Pioneer DJM-T1 top plate, for cutting from acrylic.

**Plate: 265.0 × 376.7 mm.** Origin is the plate's top-left corner; +x right,
+y toward the front edge. All units mm, 1 SVG user unit = 1 mm.

## Files

| file | what it is |
|---|---|
| `model/panel.yaml` | **the parametric source — edit this** |
| `model/panel_mixxx.yaml` | same geometry, labels rewritten for the Mixxx mapping |
| `out/faceplate.svg` | three-layer drawing (`REFERENCE`, `ENGRAVE`, `CUT`) for Illustrator |
| `out/faceplate_mixxx.svg` | the Mixxx-labelled version (see `LABELS_MIXXX.md`) |
| `out/faceplate_mixxx_1to1.pdf` | clean 1:1 print of the Mixxx version, no reference layer |
| `model/reference_art.svg` | the manual's panel artwork, inlined into the layer above |
| `out/faceplate.dxf` | cut geometry only, R12 DXF |
| `out/faceplate_1to1.pdf` | 1:1 test print — check on the mixer before cutting |
| `out/composite_raw.png` | the four scans orthorectified into one mm-space image |
| `out/verify_overlay.png` | cut geometry overlaid on the real plate |
| `out/raw_extract.svg` | full original panel artwork, 1:1, if you want more of the graphics |

## Workflow

```bash
# edit model/panel.yaml, then:
.venv/Scripts/python tools/build.py           # -> out/faceplate.svg + .dxf
.venv/Scripts/python tools/build.py --model model/panel_mixxx.yaml --prefix faceplate_mixxx
.venv/Scripts/python tools/verify.py          # -> overlay against the plate scan
.venv/Scripts/python tools/extract_reference.py   # only to rebuild the art layer
```

## Layers

Bottom to top, as they appear in Illustrator's Layers panel:

| layer | contents |
|---|---|
| `REFERENCE` | 1,485 paths of the manual's original panel art, 1:1, original colours |
| `ENGRAVE` | 220 live text labels, plus `ENGRAVE_MARKS` (printed, non-cut features) |
| `CUT` | 79 closed contours, red, 0.1 mm stroke |

`REFERENCE` is the original artwork to restyle against — knob skirts, tick rings,
pointer marks, section boxes and dividers, all as editable vectors in the manual's
own greys. It is drawn at `params.reference_opacity` (0.45) so the cut and engrave
layers read over it; change that value, or just set the layer opacity in Illustrator.
Set `params.include_reference: false` to omit it entirely — do that before sending
anything to a cutter.

The 64 paths above `y = 0` are the rear connectors, which sit off the artboard
because they protrude past the plate's rear edge. They are kept rather than
discarded, since they show where things land; delete them if they get in the way.

Everything is aligned to the same origin, so a cut circle sits exactly concentric
with the artwork knob it belongs to.

To relabel for a Mixxx mapping, edit `engrave.labels` in `panel.yaml` (text, x, y,
size) and rebuild — or edit the text directly in Illustrator, since the ENGRAVE
layer is live text, not outlines. Outline it before sending to the laser.

## How the geometry was derived

Two independent sources, cross-checked against each other:

1. **The manual.** Page 13 of `DJM_T1_DRB1610_manual.pdf` carries the top panel as
   1,780 native vector paths, zero raster — CAD-derived line art. Scaling its
   270.43 × 411.28 pt body to the spec'd 265 × 403 mm gives X and Y scale factors
   agreeing to **0.002%**, which only happens for a true orthographic projection.
   Internal checks: BROWSE encoder at x = 132.50 (= 265/2), mirrored knob pairs
   summing to 265.00 ± 0.01 mm.

2. **The plate itself.** Four flatbed scans, each registered to the manual by a
   similarity transform fitted on rotary centres, then warped into one mm-space
   composite. The four independently recovered scales agree to 0.14%, and the mean
   scan-vs-manual centre offset is **(−0.05, −0.08) mm** with 0.27 mm scatter.

Positions come from the manual (cleaner, symmetric); apertures, screws and the
plate outline come from the scans. The pot hole is corroborated three ways: the
scan measures ø9.51 mm (sd 0.14, n=18) and the Alps RK09L1240019 bushing is
M9×0.75.

## Cut inventory (79 contours)

| feature | n | notes |
|---|---|---|
| plate outline | 1 | 265.0 × 376.7, r2.0 |
| keyed pots | 18 | ø9.5 + 2.2 mm lug slot to R7.1 |
| trim pots | 2 | ø8.9 — verify |
| encoders | 3 | ø10.9 — verify (BROWSE, 2× AUTO LOOP) |
| buttons | 43 | four size classes, 9.1–17.1 mm |
| fader slots | 3 | 2 channel + crossfader — verify width |
| level meter window | 1 | 42.47 × 73.48, lens insert sits behind |
| mounting screws | 8 | M3, ø3.4 clearance |

Lug orientation is not uniform: 16 pots point up (0°), the two HEADPHONES pots
point right (90°). That is captured per-control as `lug_deg`.

## Verify before cutting

These are the numbers the sources genuinely cannot settle:

- **`fader_slot_width` (3.02 mm).** A dust skirt under the slot masks the real
  opening, so the manual draws the visible slot and the scan sees the skirt.
  Measure the plate with calipers — the true opening is likely wider.
- **`pot_trim_hole_dia` (8.9) and `encoder_hole_dia` (10.9).** Scan-derived only.
- **`plate.corner_radius` (2.0).** Estimated from a rough silhouette.
- **`meter_window`.** Confirm against the lens insert.
- **Print `out/faceplate_1to1.pdf` at 100% and lay it on the mixer.** This is the
  single most valuable check and costs one sheet of paper.

## Things that are *not* holes

Scan brightness cleanly separates openings (lum > 200) from printed/translucent
areas (80–150) against a 39 plate background:

- the 48 level-meter segments — printed on a translucent lens
- the 7 indicator lamps (POWER, SELECT, CROSS F. REVERSE) — peak 147, never open
- the 12 AUTO LOOP / SAMPLE LEVEL marks

These are in `engrave.marks` (SVG group `ENGRAVE_MARKS`), not the cut layer. An
opaque acrylic plate cannot reproduce a translucent window by cutting: either
drill them, or use frosted/edge-lit acrylic and engrave.

## `kerf_compensation`

Set `params.kerf_compensation` to your laser's kerf width (e.g. 0.1). Holes shrink
by that amount and the outline grows, so the cut result lands on nominal.

## Not in the repository

This folder was its own project (`djm-t1-faceplate`) until the handover. Left
out of the public repository:

- **Pioneer's artwork.** `ref/manual_p13.png`, `model/reference_art.svg`, and
  every output with the `REFERENCE` layer in it (`out/faceplate.svg`,
  `out/faceplate_mixxx.svg`, the `_1to1` test prints other than the Mixxx
  one) are Pioneer's manual drawing, not ours to publish. Download the DJM-T1
  Operating Instructions (`DJM_T1_DRB1610_manual.pdf`) from Pioneer DJ, put it
  in `ref/` (or point `DJM_T1_MANUAL` at it) and run
  `tools/extract_reference.py`; `build.py` then draws the layer again.
  Without it, `build.py` leaves the layer out and the cut and engrave layers
  come out the same.
- **`model/coverage.npy`** (42 MB), the scan-coverage array that
  `tools/composite.py` writes from `scans/` and `tools/extract_holes.py`
  reads. Rebuild it with `composite.py`.
- The intermediate images in `out/` (composites, crops, debug overlays).

Set up the tools with `python -m venv .venv` and
`.venv/Scripts/pip install -r requirements.txt` (`.venv/bin/` off Windows).
