# Mixxx on the box

## The build

The box runs Mixxx 2.7 from the fork's appliance branch, packaged as
`mixxx-appliance` and installed under `/opt/mixxx` (so it never collides with
Debian's own `mixxx`).

| | |
|---|---|
| Repository | [`Grizbeard/mixxx`](https://github.com/Grizbeard/mixxx) |
| Branch | `appliance/integration-skin` |
| On the box (2026-12-18) | `278740decb`, package `2.7.0~appliance202612181704+g278740de` |
| DJM-T1 packages on the box | `djm-midi` and `djmt1-audio-6.18.50+rpt-rpi-2712`, from djm-t1-linux `29ba626f` (now part of its `appliance` branch) |

What the branch adds over Mixxx's `main`, one commit or so each: the skin
widgets and controls the Terminal-wide skin needs (each is one of the patches
in [`../skin/patches/`](../skin/patches/), whose README says what breaks
without it), the Remix and Filter Echo / Filter Reverb effects, and fixes to
the Serato library import: 56 commits. In a clone of the fork, with Mixxx
itself added as a remote (`git remote add upstream
https://github.com/mixxxdj/mixxx.git`), `git log --oneline
upstream/main..appliance/integration-skin` lists them.

`dpkg-query -W mixxx-appliance` on the Pi gives the commit the box runs: the
`+g` suffix of the version.

## Settings that live only in `~/.mixxx`

Neither the skin nor the mapping carries these; they are Mixxx's own settings
on the Pi, and a new card needs them set again (or `~/.mixxx` copied over).

**Sound hardware** (Preferences → Sound Hardware, ALSA, 48 kHz, `hw:` device
"Pioneer DJM-T1"):

| Mixxx | DJM-T1 channels |
|---|---|
| Deck 1 output | 1–2 (CH1, input selector on USB) |
| Deck 2 output | 3–4 (CH2, input selector on USB) |
| Main output | 5–6 (the master return, after the channel faders: carries the samplers only) |
| Vinyl Control 1 / 2 inputs | 1–2 / 3–4 (CH1 / CH2's phono, whatever the input selector says) |

The mapping sets `[Channel1]` and `[Channel2]` `main_mix` to 0 at startup, so
the decks reach the master only through the channel strips. If that ever
fails, the decks double up through 5/6 and the channel faders stop closing
them: check that first if a fader seems not to work.

Mixxx forgets a sound card it cannot find at startup. The kiosk keeps a copy
of the last setup that had the mixer in it (`~/.mixxx/soundconfig.kiosk.xml`)
and puts it back, so starting the box with the mixer off does not lose it.

**Vinyl control** (Preferences → Vinyl Control): decks 1 and 2 are set to
Serato control vinyl ("Serato CV02 Vinyl, Side A"), 33⅓, relative mode. Mixxx
also reads Serato CD, Traktor, MixVibes and Rekordbox timecodes. The kiosk
has no easy way into the preferences window, so change it in
`~/.mixxx/mixxx.cfg` (`vinylcontrol_vinyl_type` and `vinylcontrol_speed_type`
under `[Channel1]` and `[Channel2]`) while Mixxx is stopped, since it writes
the file when it quits. AGENTS.md, "Editing Mixxx's settings on the Pi", has
the way to stop it without powering off.

**Library:** `KeyNotation` is Lancelot (Camelot-style keys, patch 0019), and
`[Library] HonorExternalMetadata` 1 (patch 0017) lets Serato and Rekordbox
data win over Mixxx's own analysis.

**Controller:** "DJM-T1 MIDI 1" uses `DJM-T1_Custom.midi.xml` from
`~/.mixxx/controllers/`. The stock `Pioneer-DJM-T1` mapping is there too, for
comparison; only one should be enabled.
