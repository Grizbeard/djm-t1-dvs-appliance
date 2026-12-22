# Panel link: buttons on the panel that act on the Pi

A Mixxx skin button can only set a Mixxx control; it cannot run a command. This
connects such controls to the Pi:

```
options page ─ [TerminalWide],wled_tap ─▶ T1 panel link mapping ─ MIDI Through ─▶ djm-panel.py
      ▲                                                                              │ systemctl --user
      └────── [TerminalWide],wled_state ◀─ the mapping ◀─ MIDI Through ◀─ its state ──┘ start/stop djm-wled
```

"Midi Through" is a loopback port ALSA always has, so it is there before Mixxx
starts (Mixxx only looks for controllers then). Nothing sent on it reaches the
mixer, and the DJM-T1 mapping is not involved.

For now there is one button: **options > lights > wled strip** ([pi/wled-ddp](../wled-ddp)).
It shows what the light is doing, not what was asked for:

| Text | Meaning |
|---|---|
| off / on | the light service is stopped / has found the strip and is sending |
| looking | started, looking for the strip (about 5 s at most) |
| no strip | the strip does not answer; press to try again |
| error | the service failed: `~/.local/bin/djm-wled status` |
| no link | Mixxx does not hear `djm-panel`, or the mapping is off |

The light is off after a reboot.

## The tempo of an ordinary record

With thru on, or no track on the deck, the deck's bpm box says **wax** and shows the
tempo of the record that is playing; 0.0 means it is not sure. The lamp under the word
blinks on each beat, and more faintly on whatever it hears before it has a tempo. A tap
on the box, or SHIFT + CH CUE (TAP) on the mixer, makes it forget and listen again (about
8 s). It also lets go by itself: after three seconds of silence, after 30 s without a
beat, or when a different tempo has clearly fitted better for five. `djm-panel` runs
`djmt1-bpm` (djm-t1-linux, `bpm/`) on the driver's monitor PCM and passes the number on.
It needs two things on the Pi, and without them the box simply reads 0.0:

- the driver from djm-t1-linux branch `bpm/detector`, with `monitor=1` added to
  `/etc/modprobe.d/djmt1_audio.conf`;
- `djmt1-bpm`, built there with `make -C bpm`, in `~/.local/bin`.

While it listens it keeps the driver loaded: stop `djm-panel` before `rmmod`.

On 57 tracks it was not tuned on, 81 % read within 0.5 bpm of Mixxx's own analysis
(86 % allowing for half or double tempo), with a first reading a median of 7 s into the track (one in ten took 24 s or more). About one
second in ten of what it showed was plainly wrong (more than 2 % off, not half or
double), mostly on dotted and broken beats. It reads 75-150 bpm, so drum and bass at 174 shows as
87. On the Pi it uses about 1 % of one core.
**Not yet tried on a real music record.**

## Install

```sh
scp -r pi/panel-link griz@djm-t1.local:/tmp/
ssh griz@djm-t1.local 'bash /tmp/panel-link/install.sh'
```

The first run edits `mixxx.cfg`, so it closes and restarts Mixxx (not while a deck is
playing) and keeps `mixxx.cfg.bak-<time>`. It sets `[Controller] midi_through_enabled`
and `Midi_Through_Port-0`, and points the port at `T1-Panel.midi.xml`. The button is in
the Terminal-wide skin (`pc/deploy.sh --skin-only`).

Look at it: `journalctl --user-unit djm-panel -n 20`, and
`aseqdump -p "Midi Through"` for the messages.

## Messages (control changes on channel 16, but for the tempo)

| Direction | Controller | Value |
|---|---|---|
| panel to Pi | 0x10 | light: 127 on, 0 off |
| panel to Pi | 0x11 | asks for the state |
| panel to Pi | 0x12 | start deck 1 or 2's tempo again |
| Pi to panel | 0x21, 0x22 | deck 1, deck 2: 1 a beat, 2 a hit before there is a tempo. The mapping sends 1 as well, for the beats of a track Mixxx plays; `djm-wled` moves the strip on them |
| Pi to panel | 0x20 | light: 0 off, 1 on, 2 looking, 3 no strip, 4 error; every 5 s, or twice a second while it changes |
| Pi to panel | pitch bend, channel 1 = deck 1, channel 2 = deck 2 | tempo in fiftieths of a bpm, 0 not sure |

Another button is a control in `skin.xml`, a controller number here, and a branch in
`djm-panel.py`. "Restart Mixxx" and "restart Pi" (docs/backlog.md) would fit.

Tests: `python3 -m unittest` in this folder (the mapping's part needs Node).
