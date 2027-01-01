# Parts for the mixer

What can be replaced on a DJM-T1, what it is called and where it is sold. The numbers are from
the parts pages of Pioneer's service manual (RRV4196, pages 66 to 73, [free to
read](https://instrumentalparts.com/content/pdf/DJM-T.pdf)); prices are of 2026-12-31. Shops often
write "T1" and mean the DDJ-T1, a controller: compare the number, not the name.

Nothing here has been ordered or tried yet. Unplug the mixer before opening it.

## The dark lamp: hot cue 2 of deck B

It is not a bulb. Each pad has two small LEDs, a green and an orange one, soldered to the board
under the pads; for deck B that is **PNLR Assy, DWX3263** (deck A: PNLL Assy, DWX3262). Only the
green one is dark; in sampler mode the pad lights up orange (the owner, 2026-12-31).

- **The kind:** small, round and with legs through the board, not surface mount. That is from the
  drawing (page 70); nobody has looked at the board yet. Measure the old one: 3 mm is likely. Its own
  number and its colour's voltage are not on the parts pages.
- **First solder its two joints again.** A cracked joint looks the same as a dead LED.
- **Which of the two it is:** let pads 1, 3 and 4 light up green and see which place glows.
- **The new one** has to be the same kind of green: yellowish green takes about 2 V, emerald green
  about 3 V, and the wrong one is too dim or too bright. Its flat side goes where the old one's was.
- **If a good LED stays dark there,** it is the resistor or the driver before it.
- **No soldering:** the whole board, new, $45.03 at
  [Instrumental Parts](https://instrumentalparts.com/pnlr-assy/) (other pages of the shop said
  $55.80 and $63.00; whether it is in stock is not said).

The way in, read from the drawing: pull the knobs and fader caps; take out the screws around the
top panel (DBA1290); lift the panel, which hangs on two flat cables (25 and 27 lines, to CN102
and CN103); then the fader section comes out, and the pads' board is screwed to it from below
(BBZ30P060FTB) and has one plug with 15 lines, to the board of deck A.

The pad works without its light. It can wait until the mixer is open for something else.

## What wears

| | Pioneer's number | Where, for how much |
|---|---|---|
| **Crossfader** | DXA2422 (before: DXA2257). The mixer came with DXA2243, no longer made | [Planet DJ](https://www.planetdj.com/pioneer-dxa2422), $72.95, in stock; its page names the DJM-T1 |
| Crossfader, for scratching | not Pioneer's: Audio Innovate **Mini InnoFader Plus** | [innofader.com](https://innofader.com/products.php?id=16) lists the DJM-T1, for the crossfader only; no contact, so nothing to wear, and the cut-in can be set |
| **Channel faders** | DWX3260 (deck A), DWX3261 (deck B): the fader with its board | AVLGEAR had DWX3261 at about $135, not in stock |
| Grease for the channel faders | GYA1001: 8 spots of less than a milligram, then 10 to 20 strokes | try this first when one is stiff |
| Fader guides | DNK5851 slider base ($13.62), DNK5852 shaft holder ($12.38), DNH2954 lever plate | Instrumental Parts |

A scratchy or stiff fader often only wants cleaning, with something made for faders: contact
spray takes the grease away.

## Knobs and buttons

| | Pioneer's number |
|---|---|
| Fader cap: body, insert, stopper | DAC2684, DAC2685 ($11.93), DNK5888 ($11.93) |
| Trim | DAA1276 |
| Rotary knobs on the panel | DAA1183 (B, $11.93), DAA1278, DAA1279 (B), DAA1280 (G) |
| Big knob (browse) | DAA1281 ($11.93) |
| Dial | DAA1277 |
| Knobs at the front (headphones) | DAA1164 |
| Hot cue buttons, one strip a deck | DAC2762 (AVLGEAR: $76, to order) |
| CUE / MODE, SELECT / FX / MIDI | DAC2758 / DAC2759 / DAC2760 / DAC2761 |
| DECK / SYNC / LOAD A / LOAD B | DAC2763 / DAC2765 / DAC2766 / DAC2767 |
| ACTIVE / UTILITY / SHIFT / SNAP | DAC2775 / DAC2776 / DAC2778 / DAC2779 |
| Power button | DAC2306 |

## Boards, fuse, feet

| | Pioneer's number |
|---|---|
| Inputs at the back | DWX3282 ($85.36) |
| Outputs | DWX3257 |
| The panel's main board: knobs, buttons, lamps | DWX3259 |
| Trims | DWX3268, DWX3269 |
| Headphones, switches at the front | DWX3267, DWX3266 |
| Fuse, T 500 mA | AEK1051 |
| Rubber feet | REC-434 ($11.43) |

Prices without a shop are Instrumental Parts'
([what they have for the DJM-T1](https://instrumentalparts.com/shop-by-brand/pioneer-dj-spare-parts-cdj-djm-ddj/pioneer-djm-t1-spare-parts-djm-t1/)).

## Before buying: a health check

The mixer reports every fader, knob and button over MIDI, so the box can write down what comes
while somebody moves each of them once, slowly, from end to end. A worn fader jumps, never quite
reaches its ends or flickers when it is left alone; a worn button comes twice. That tells which of
the parts above are needed, if any. The crossfader's and the channel faders' sound path is their
own: for that, listen with a steady tone on.
