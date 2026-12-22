# WLED from the mixer (test)

One test case of light played from the appliance: the DJM-T1's crossfader,
channel faders and pads drive a WLED strip over the network, as DDP. Off
unless turned on.

```sh
djm-wled on        # the strip follows the mixer
djm-wled off       # a black frame; the WLED's own effect is back 2.5 s later
djm-wled status
```

## What the strip shows

| Control | MIDI | Light |
|---|---|---|
| Crossfader | CC 23 (with SHIFT, 87) | The whole strip's colour: deck 1's fully left, deck 2's fully right, a blend between |
| CH1 / CH2 faders | CC 21 / 22 (85 / 86) | Brightness: the higher of the two faders |
| Hot cue and sampler pads | notes 27-42 | A white flash that fades in a quarter of a second |

The colours are the skin's deck colours, the waveform colours of deck 1 and 2
in the Btop palette (`skin/tools/palettes/btop.json`, roles `deck12` and
`deck34`): green `#93d64a` and cyan `#42c9d6`. The palette's yellow and
magenta make a starker blend: `--colour-a d8d84a --colour-b ea3c96`.

The mixer sends a control's position only when it moves, so until one moves
the light assumes the crossfader in the middle and the faders up.

## How it works

- **`djm-wled.py`** (Python 3, standard library only) runs `aseqdump -p
  <bridge>:0`, one more subscriber to the `djm_midi` bridge's sequencer port,
  "Pioneer DJM-T1". Mixxx is not disturbed: every subscriber gets every event.
  aseqdump does not notice the bridge restarting (a mixer replug gives it a
  new client number), so the program looks the bridge up in `aconnect -l`
  every two seconds and restarts aseqdump when it has changed, as the kiosk
  supervisor does.
- **40 frames a second** go to the WLED's UDP port 4048 as DDP, framed byte for
  byte as lanterna's bench does it (`tools/lanterna-bench/src/shared/ddp.ts`):
  RGB (type `0x0b`), at most 480 pixels a packet, PUSH only on a frame's last
  packet, sequence 1 to 15. 502 LEDs are two packets a frame.
- **WLED needs no setup.** The first DDP packet puts it in realtime mode, where
  it shows the frames as they come, over whatever it was showing. When they
  stop it waits out its realtime timeout (2.5 s by default; WLED's Sync
  Interfaces page) and goes back to its own effect, or to off if it was off.
  So **off** is one black frame and then silence. No WLED setting is changed;
  the program only reads `/json/info`, for the LED count.
- **Gamma 2.2 on the way out.** WLED passes realtime data straight to the
  LEDs by default, and an LED's light is linear in its drive, so without it
  the colours come out paler than on screen. `--gamma 1` if the WLED's "disable
  realtime gamma correction" is unticked.
- **A systemd user service**, `djm-wled.service`, like the appliance's others
  ([`../systemd/`](../systemd/)), not enabled: nothing starts it at boot, so a
  reboot turns it off. `djm-wled` is the switch. To have it on at every boot,
  `systemctl --user enable djm-wled` (see the read-only note below).

## Install on the Pi

From this repository, on a computer on the same network:

```sh
scp -r pi/wled-ddp griz@djm-t1.local:/tmp/
ssh griz@djm-t1.local 'bash /tmp/wled-ddp/install.sh digquad1.local'
ssh griz@djm-t1.local '~/.local/bin/djm-wled on'
```

`install.sh` puts `djm-wled.py` and `djm-wled` in `~/.local/bin`, the unit in
`~/.config/systemd/user`, writes the address into `~/.config/djm-wled.env`
and reloads systemd. It starts nothing. By hand, from this folder:

```sh
install -Dm755 djm-wled.py djm-wled -t ~/.local/bin/
install -Dm644 djm-wled.service -t ~/.config/systemd/user/
systemctl --user daemon-reload
```

It needs `aseqdump` and `aconnect` (package `alsa-utils`). In an interactive
SSH session `djm-wled` is on the path; in a one-line `ssh` command give it as
`~/.local/bin/djm-wled`.

**On a read-only card** (once `pi/lean/readonly.sh` has run), whatever is
written outside `/data` lives in RAM and is gone at the next boot, this
included. Install it before running `readonly.sh`, or through
`appliance-update` ([`../lean/README.md`](../lean/README.md)).

## Pointing it at the WLED

`~/.config/djm-wled.env`, then `djm-wled off; djm-wled on`:

```sh
DJM_WLED_HOST=digquad1.local   # name.local or address; empty: search
DJM_WLED_LEDS=                 # empty: ask the WLED (GET /json/info)
DJM_WLED_ARGS=                 # any other djm-wled.py options
```

A name (`digquad1.local`) is best: it still works when the address changes. Left
empty, the network is searched (mDNS, `_wled._tcp`) and the light uses the WLED it
finds if there is exactly one; with two or more it lists them and stops rather than
guess. A host that is set is the only one used, so a strip that is switched off is
never swapped for another. If nothing answers in about 5 s it exits with status 3,
which the panel shows as "no strip".

## Trying it without the mixer

A Mac or any Linux machine with Python 3 will do: the demo and `--stdin` need
no ALSA.

```sh
./djm-wled.py --host 192.168.0.45 --demo          # a white sweep for 10 s
echo 'Control change 0, controller 23, value 0' |
    ./djm-wled.py --host 192.168.0.45 --stdin     # deck 1's colour until Ctrl-C
aseqdump -p "Pioneer DJM-T1" | ./djm-wled.py --host 192.168.0.45 --stdin -v
```

The demo sweeps a white band from the first LED to the last every two seconds,
over a dim deck 1 to deck 2 gradient, which also shows the order the LEDs are
wired in. `-v` logs each control the light follows.

Measured on 21 December 2026 from the Mac, `--demo` against the WLED above:
it read 502 LEDs from the WLED, sent 401 frames in 802 packets in 10.0 s, and
the WLED's `/json/info` said `live: true`, `lm: "DDP"`, `lip` the Mac's
address and 39 to 43 fps for the whole run. It left realtime mode about 2.5 s
after the black frame, and its state (`/json/state`) was the same as before.
The program used 0.45 s of the Mac's CPU time in the 10 s. Two runs, the same
both times.

## Tests

```sh
python3 -m unittest discover -s pi/wled-ddp -v
```

No mixer, WLED or ALSA needed. They check the DDP packets against packets made
by lanterna's own `buildDdpPackets` (byte for byte, including the 502-LED
split), the parser against aseqdump's output format (alsa-utils
`seq/aseqdump/aseqdump.c`, including its release line with no velocity), the
colours, and the program end to end against a UDP socket on the machine: fed
aseqdump lines, through stand-in `aconnect` and `aseqdump` with a bridge
restart, and the demo; each ends on a black frame and exit status 0.

## Switching it from the panel, and later from the mixer

- **A mixer button combo (not built).** The program already sees every control, so it can
  watch for a combo itself: one the mapping leaves free (the *Sends MIDI,
  deliberately unmapped* list in `external/djm-t1-linux/docs/mixxx-mapping-custom.md`),
  such as SHIFT + ACTIVE A (note 107) held for two seconds. The service would
  then run from boot, enabled, and sit idle (sending nothing, so the WLED keeps
  its own effect) until the combo; `djm-wled on` and `off` would become a
  signal to it rather than a start and a stop.
- **On the panel (built):** options > lights > wled strip. The press reaches this
  service through [pi/panel-link](../panel-link).

## Effects

`DJM_WLED_EFFECT` in `~/.config/djm-wled.env` (then `djm-wled off; djm-wled on`):

| Effect | Drawn by | What it does |
|---|---|---|
| `plasma` | the WLED (Plasmoid) | slow rainbow that swells with the loudness; the calm one |
| `flow` | the WLED (Pixelwave) | the sound itself running outwards |
| `meter` | the WLED (Gravcentric) | a level meter from the middle |
| `spectrum` | the WLED (Freqwave) | colour from the pitch, running outwards |
| `beat` | the Pi, over DDP | the mixer's crossfader, faders and pads, and the beat (below) |

For the WLED's own effects the Pi only listens: `djm-bands` reads the mixer's master (USB
5/6) and sends WLED's UDP Sound Sync packets, 44 bytes 50 times a second, to its address.
The WLED needs the AudioReactive usermod set to receive. While the light is on, the WLED
app can switch to any of its other audio effects.

The strip is borrowed: what it showed is written down first and put back when the light
goes off, also if the program dies. Segments under 20 LEDs are left alone. If the Pi loses
power meanwhile, the effect stays until somebody picks another one in the WLED app.

Measured on the strip (2026-12-21, one record): `beat` flipped between bright and dim twice
a second, `plasma` never, going from 63 to 191 of 255 with the music.

## Moving with the beat (`beat`)

With a beat to follow, the strip jumps up on each one and falls back to about a fifth of
its light, and a bright wave runs along it once a beat, one way for deck 1 and the other
for deck 2. The crossfader chooses: its colour as before, and the beat of the deck it
favours (the other deck's if only that has one and can be heard). Without a beat for 2.5 s
it stands still in one colour.

The beats are messages on ALSA's Midi Through port ([pi/panel-link](../panel-link)): from
Mixxx for a track, digital or on a control record, and from `djmt1-bpm` for an ordinary
record on thru or with no track on the deck.

## Limits

- A test: one look, one WLED, the whole strip one colour; the strip's layout
  (the WLED above has four segments) is not used.
- While on it owns the strip: the WLED's effects and presets wait. The WLED's
  own brightness and power limit still apply on top of the frames. Any other
  realtime sender (E1.31, Art-Net, another DDP source) fights it for the strip,
  and the WLED's "live override" shuts them all out.
- UDP has no delivery guarantee: a lost packet costs a frame or part of one,
  and a lost black frame leaves the last colour up until the WLED's timeout.
- 502 LEDs at 40 fps is 80 packets and about 60 kB a second on the network.
- Not yet run on the Pi: the MIDI side was tested with canned aseqdump lines
  and stand-ins, and the live test was the demo from a Mac. The first run on
  the Pi should show `reading 'Pioneer DJM-T1' at 128:0` (or whichever client)
  in `djm-wled status`, and the strip should follow the crossfader.
