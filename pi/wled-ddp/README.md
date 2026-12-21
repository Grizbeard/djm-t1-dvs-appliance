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
ssh griz@djm-t1.local 'bash /tmp/wled-ddp/install.sh 192.168.0.45'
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
DJM_WLED_HOST=192.168.0.45     # address, or name.local
DJM_WLED_LEDS=                 # empty: ask the WLED (GET /json/info)
DJM_WLED_ARGS=                 # any other djm-wled.py options
```

An address is the safest; a DHCP reservation keeps it from moving. To find a
WLED: the WLED app, `dns-sd -B _wled._tcp` on a Mac, or `avahi-browse -rt
_wled._tcp` where `avahi-utils` is installed. The one on the owner's network on
21 December 2026: `digquad1.local`, 192.168.0.45, named "Dig-Quad-V3"
(lanterna firmware, WLED 16.0.1, 502 LEDs).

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

## Later: switching it from the panel or the mixer (not built)

- **A mixer button combo.** The program already sees every control, so it can
  watch for a combo itself: one the mapping leaves free (the *Sends MIDI,
  deliberately unmapped* list in `external/djm-t1-linux/docs/mixxx-mapping-custom.md`),
  such as SHIFT + ACTIVE A (note 107) held for two seconds. The service would
  then run from boot, enabled, and sit idle (sending nothing, so the WLED keeps
  its own effect) until the combo; `djm-wled on` and `off` would become a
  signal to it rather than a start and a stop.
- **A panel option.** A skin button cannot run a command (the same problem as
  "restart Mixxx" in `docs/backlog.md`), but it can set a `[TerminalWide]`
  control, and a mapping can send MIDI: the lights mapping below would forward
  a new `[TerminalWide],wled` as one more message, and the program would
  switch on it. Controllers start before the skin is loaded, so that mapping connects to
  the skin's control lazily (AGENTS.md).

## Later: light from DVS (not built)

The light follows the mixer's controls, not the music. Mixxx knows the music,
vinyl-controlled decks included: `[ChannelN],beat_active` is 1 at each beat of
the beatgrid (2 playing backwards) and 0 again a fifth of a beat later, and
there are `bpm`, `play_indicator` and `vu_meter`. A mapping cannot open a
socket, but it can send MIDI to its controller, and this program reads MIDI:

1. **A port for Mixxx to send to.** Mixxx hides the kernel's "MIDI Through
   Port" unless Preferences > Controllers > *Enable MIDI Through Port* is
   ticked (`[Controller] midi_through_enabled`). Then it is a controller like
   any other, and Midi Through (client 14) passes whatever Mixxx sends it to
   every reader, `aseqdump -p 14:0` included. It is always there, so Mixxx
   finds it at start.
2. **A second, small mapping** for that port: in `init`, connect each deck's
   `beat_active`, `bpm` and `vu_meter` and send them on, say a note per deck
   for the beat, the BPM as two CCs (whole and fraction), the level as a CC no
   more than 20 times a second. It binds no inputs: Mixxx gets its own
   messages back through the port. It has its own script engine, shares only
   controls with DJM-T1_Custom, and Mixxx lists it only after a restart.
3. **Here**, a second port for aseqdump (`-p` takes a list), and the looks:
   beats as flashes in the playing deck's colour, the level as brightness, the
   tempo as the speed of a chase.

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
