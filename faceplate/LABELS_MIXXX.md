# Mixxx relabel — what changed and why

Every change below traces to `djm-t1-linux/docs/mixxx-mapping-custom.md`, generated
from the mapping-studio profile `profiles/djm-t1-custom.json` (branch
`mapping/djm-t1-custom`). Geometry is byte-identical to `panel.yaml` — only
`engrave.labels` differs.

46 labels rewritten, 6 removed, 1 added. 215 labels total (was 220).

## Changed

| area | was | now | Mixxx control |
|---|---|---|---|
| FX section header | `FX1` / `FX2` | `FX DECK A` / `FX DECK B` | FX1 drives deck 1's units, FX2 deck 2's |
| FX knob | `DRY/ WET` | `FX AMOUNT` | unit `super1` (default) or `mix` — skin chooses |
| FX ON shift | `GROUP / SINGLE` | `NEXT CHAIN` | `next_chain_preset` |
| effect button shift | `LFO` ×6 | `FAV 1`–`FAV 6` | `[Library] favorite_N_activate/_store` (patch 0014) |
| effect select | `FX SELECT` ×2 | *removed* | effects are picked on the skin's fx page now |
| ASSIGN header | `FX ASSIGN` | `FX UNIT` | button picks which unit the section controls |
| ASSIGN buttons | `FX1` / `FX2` | `UNIT 1` / `UNIT 2` (deck A), `UNIT 3` / `UNIT 4` (deck B) | `fx1Select1/2`, `fx2Select1/2` |
| SYNC shift | `MASTER` | `LEADER` | `sync_leader` |
| LOAD shift | `DUPLICATE` | `CLONE` | `cloneFromA` / `cloneFromB` |
| BROWSE push shift | `FLD OPEN` | `FOCUS` | `browseShiftPush` — tree ↔ track list |
| global button | `SNAP` | `QUANTIZE` | `quantizeAll` (both decks) |
| global shift | `QUANTIZE` | `SLIP` | `slipAll` |
| pad section header | `DECK A /C` / `DECK B /D` | `DECK A` / `DECK B` | two decks on this rig |
| AUTO LOOP shift turn | `LOOP MOVE` | `BEAT JUMP` | `beatjump` by `beatjump_size` |
| AUTO LOOP shift push | `SAMPLE LEVEL` | `JUMP SIZE` | steps 1, 2, 4, 8, 16, 32 |
| layer button | `SELECT` | `PAD MODE` | firmware; layer 2 chosen in the skin |
| layer button shift | `CROSS.F. CONTROL` ×2 | *removed* | not mapped |
| hot cue shift | `DEL` | `CLEAR` | `hotcueXClear` |
| sampler shift | `DEL` | `EJECT` | `samplerXEject` |
| ACTIVE button | `ACTIVE` | `BANK` | `bankA` / `bankB` — cues 1‑4 ↔ 5‑8 |
| branding | `2 CHANNEL TRAKTOR MIXER` | `2 CHANNEL MIXXX MIXER` | — |
| branding | *(TRAKTOR mark, vector art)* | `MIXXX` added | — |

## Deliberately unchanged

- **`REL.` / `ABS.`** — SHIFT+PLAY is `relativeA`, SHIFT+CUE is `absoluteA`. Still exact.
- **`BEND`** — SHIFT+ASSIGN is `rate_temp_down` / `rate_temp_up`. Still exact.
- **`TAP`** — SHIFT+channel CUE is `bpm_tap`. Still exact.
- **`TREE`** — SHIFT+BROWSE is `[Playlist] SelectPlaylist`. Still exact.
- **`PLAY MODE`** — in the sampler layer ACTIVE sets hold/toggle and SHIFT+ACTIVE
  sets repeat, exactly as the original panel meant it.
- **`CUE`, `SYNC`, `LOAD`, `ON`, `AUTO LOOP`, `HOT CUE`, `SHIFT`, `PUSH`, `VIEW`,
  `BROWSE`, `DECK A/B`** — same function, same word.
- **All analog markings** — `TRIM`, `HI`, `MID`, `LOW`, `CH1/CH2`, `MASTER`,
  `BOOTH MONITOR`, `HEADPHONES`, `MIXING`, `LEVEL`, `PHONES`, `CD/PHONO/USB`,
  `FEELING ADJ.`, `CROSS F. REVERSE`, `MIDI`, `UTILITY`, `WAKE UP`, `POWER`, and
  the meter scale. The mixer does these in hardware and the mapping leaves them
  unbound on purpose, so the original wording is still correct.

## Two labels that can't tell the whole truth

- **`SAMPLER`** is the *default* second pad layer. The skin can switch it to cue
  loop or loop roll (options → controller → "select: hot cues and"), which a fixed
  engraving cannot show. `EJECT` likewise becomes "clear cue" in cue-loop mode.
- **`FX AMOUNT`** is the super knob by default, but each unit's fx-page button can
  retarget it to dry/wet. `FX AMOUNT` covers both readings; neither word alone does.

## Auto-fit

Panel labels are centred under their control but stored left-anchored, so a renamed
label would drift. Every rewritten label is re-emitted anchored at the **original
string's centre**, measured in Helvetica Bold. Seven that sit inside a button were
also shrunk to clear it by 0.5 mm a side:

| label | size |
|---|---|
| `QUANTIZE` | 3.39 → 2.76 mm |
| `UNIT 1`–`UNIT 4` | 3.53 → 3.19 mm |
| `PAD MODE` | 2.68 → 2.25 mm |

## Rebuild

```bash
.venv/Scripts/python tools/relabel_mixxx.py                                  # -> model/panel_mixxx.yaml
.venv/Scripts/python tools/build.py --model model/panel_mixxx.yaml --prefix faceplate_mixxx
```

The rename table is the `RENAME` dict at the top of `tools/relabel_mixxx.py`, keyed
by (old text, x, y) with 0.15 mm tolerance. Edit there and re-run, or edit
`engrave.labels` in `model/panel_mixxx.yaml` directly and just rebuild.
