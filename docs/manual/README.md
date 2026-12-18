# The button manual

[DJM-T1-Mixxx-Manual.pdf](DJM-T1-Mixxx-Manual.pdf): seven A4 pages in the
style of Pioneer's own operating instructions. They cover what every button,
knob and encoder does under the DJM-T1_Custom mapping, plus the MIDI
assignment map. Print it double-sided.

It is generated:

| File | What |
|---|---|
| `content.yaml` | The words, and where each numbered callout points |
| `build.py` | Draws the panel, lays out the pages, prints the PDF |
| `../../faceplate/model/panel_mixxx.yaml` | The panel geometry and its labels (the drawing) |
| `../../external/djm-t1-linux/docs/mixxx-mapping-custom.md` | The MIDI map at the back |

```sh
pip install pyyaml
python docs/manual/build.py
```

The PDF is printed by a headless Microsoft Edge or Google Chrome; set
`BROWSER` to the program if it is not found. `manual.html` is the
intermediate file, and opening it in a browser is the quick way to check a
change.

After a mapping change, export the mapping doc (HANDOVER.md, "Changing
things"), update the entries in `content.yaml` to match, and rebuild. A
relabelled control goes in the faceplate model first, so the drawing and the
plate agree.
