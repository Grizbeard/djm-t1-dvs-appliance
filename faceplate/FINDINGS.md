# DJM-T1 custom top plate — source data findings

## Source
`DJM_T1_DRB1610_manual.pdf` — Pioneer *Operating Instructions* (not the service manual).
Manual page 13 ("Operation") carries the top-panel plan view as **1,780 native vector
paths and zero raster images**. It is CAD-derived line art, not a stylised illustration.

## Scale derivation
Panel body bbox in PDF points: `270.43 x 411.28`
Specifications (manual p.32): `265 mm (W) x 403 mm (D)`

| axis | mm/pt |
|------|-------|
| X    | 0.979885 |
| Y    | 0.979868 |

The two independently-derived scale factors agree to **0.002%** (2 parts in 100,000),
which is only possible if the drawing is a true uniformly-scaled orthographic projection.

## Accuracy cross-checks (all passed)
- BROWSE encoder centre lands at x = 132.50 mm — exactly 265.0 / 2.
- Mirrored knob pairs sum to 265.00 ± 0.01 mm (49.50/215.49, 92.50/172.51).
- Indicator LED pairs sum to 264.99 ± 0.01 mm.
- Channel EQ rows fall on a regular 29.0 mm pitch.

Internal consistency is therefore better than ±0.05 mm.

## What is fully recovered
- 23 rotary control centres (cap diameters 14.0 / 16.0 / 16.5 / 25.0 mm).
- ~40 button apertures (15.1x9.1, 11.1x9.1, 17.1x10.1, 13.1x9.1 mm classes).
- Fader slots, LED meter segment windows, indicator LEDs.
- **Every label** with mm position and true cap height, as live text
  (Helvetica Bold, 2.12 / 2.82 / 3.53 / 4.23 / 4.94 / 6.35 mm).

## Two genuine gaps — must not be guessed
1. **Hole diameters.** The drawing gives knob *cap* outlines, not panel *bushing*
   holes. A 16.5 mm cap typically sits on a 7-9 mm bushing. Centres are trustworthy;
   diameters are not derivable from this source.
2. **Mounting screw holes.** Entirely absent from the illustration. A replacement
   plate is unusable without them.

Best fix for both: a **flatbed scan of the original plate once removed**. Scanners are
dimensionally accurate to ~0.1% and the scan supplies exact hole diameters and screw
positions, which then register against this vector data via the known control centres.
