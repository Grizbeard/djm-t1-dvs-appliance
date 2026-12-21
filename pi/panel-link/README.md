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

## Messages (control changes on channel 16)

| Direction | Controller | Value |
|---|---|---|
| panel to Pi | 0x10 | light: 127 on, 0 off |
| panel to Pi | 0x11 | asks for the state |
| Pi to panel | 0x20 | light: 0 off, 1 on, 2 looking, 3 no strip, 4 error; every 5 s, or twice a second while it changes |

Another button is a control in `skin.xml`, a controller number here, and a branch in
`djm-panel.py`. "Restart Mixxx" and "restart Pi" (docs/backlog.md) would fit.

Tests: `python3 -m unittest` in this folder (the mapping's part needs Node).
