# DJM-T1 DVS Appliance

A Pioneer DJM-T1 with a Raspberry Pi 5 and an 8.8" 1920×480 touch panel built
into it, running Mixxx as a standalone digital-vinyl system. Plug in two
turntables with control vinyl and it is a self-contained DVS rig: no laptop.
Power it on and it boots straight into Mixxx; the shut down button on Mixxx's
options page powers it off.

**New here? Read [HANDOVER.md](HANDOVER.md) first.** The button-by-button
manual is in [docs/manual/](docs/manual/). What December 2026 added (tempo, beat and key of
ordinary records, SYNC to them, a phone radio, house lights, and the end of the DVS dropout):
[docs/day-one.md](docs/day-one.md). And after that a loop of a record that is playing, pads that slice it or take pieces of it for later, such a piece without its
vocals or as nothing but its bass, and split cue: [docs/live-loop.md](docs/live-loop.md).

## How it works

```
 control vinyl ─ turntable ─ phono in ─ DJM-T1 ADC ─ USB in 1/2, 3/4 ─┐
                                                                      │
                               Mixxx vinyl control decodes timecode <─┘

 Mixxx deck 1 ─ USB out 1/2 ─ CH1 (input selector: USB) ─┐ analogue EQ, faders,
 Mixxx deck 2 ─ USB out 3/4 ─ CH2 (input selector: USB) ─┴ crossfader → MASTER
 Mixxx centre bus (samplers) ─ USB out 5/6 ─ master return, after the faders
```

The mixer mixes; Mixxx plays the decks. Mixxx's own faders and EQ are never
touched. The decks stay in Mixxx's Main mix, because Mixxx applies its effects
only to channels in it, but Main itself goes to no output; the samplers reach
USB 5/6 on Mixxx's centre crossfader bus. The MIDI bridge sets the mixer to
send the turntables' phono signal to the computer, so the input selectors stay
on USB. The mixer's controls that
have no analogue job (browse, hot cues, loops, FX, the SELECT pads) are a MIDI
controller for Mixxx, through the DJM-T1_Custom mapping. The effects are
Mixxx's, pre-fader on each deck.

## Three repositories

| Repository | Branch | What |
|---|---|---|
| **this one**, `Grizbeard/djm-t1-dvs-appliance` | `main` | The Pi: kiosk, provisioning, status light, USB media; the PC build scripts; the Terminal-wide skin (`skin/`); the docs and manual |
| [`Grizbeard/djm-t1-linux`](https://github.com/Grizbeard/djm-t1-linux), submodule at `external/djm-t1-linux` | `appliance` | The kernel audio driver, the MIDI bridge (`djm_midi`), the DJM-T1_Custom mapping and the mapping studio that generates it. A fork of [`tek-cat/djm-t1-linux`](https://github.com/tek-cat/djm-t1-linux) |
| [`Grizbeard/mixxx`](https://github.com/Grizbeard/mixxx) | `appliance/integration-skin` | Mixxx 2.7 with the changes the skin needs (Wi-Fi panel, sampler strip, search keyboard, Camelot keys, Serato fixes and more), cross-built into the `mixxx-appliance` package |

On the branch `day-one` the submodule comes from a fork instead,
[`booherbg/djm-t1-linux`](https://github.com/booherbg/djm-t1-linux/tree/day-one), branch `day-one`:
it has the driver that follows the mixer's clock, the tempo and key detector and the tests
([docs/day-one.md](docs/day-one.md)). On the branch `live-loop` it is that fork's `live-loop`, and
Mixxx is the one above with patches 0024 to 0066 of [`skin/patches/`](skin/patches/).

The skin's Mixxx changes also live as a patch series in
[`skin/patches/`](skin/patches/), which applies to a plain Mixxx commit; the
Mixxx branch is what gets built. Which commit of each the box runs:
[mixxx/README.md](mixxx/README.md).

Clone with the submodule:

```sh
git clone --recurse-submodules https://github.com/Grizbeard/djm-t1-dvs-appliance.git
```

## Layout

| Path | Contents |
|---|---|
| `HANDOVER.md` | Start here: access, the PC setup, the change-and-deploy loop, what is unfinished |
| `AGENTS.md` | Instructions for a coding agent (Claude Code reads it through `CLAUDE.md`) |
| `docs/manual/` | The printable button manual and its source |
| `docs/day-one.md` | What the branch `day-one` adds, how it works, how to install it |
| `docs/backlog.md` | Open ideas and known problems |
| `docs/live-loop.md` | Looping a record that is playing, loops of it in the pads, their drums, bass and vocals, split cue: how to play it, switch it off, put it on the box. `live-loop-build.md`: how it is made |
| `docs/live-stems.md` | An experiment: the running record without its vocals or its drums, while it plays |
| `docs/superpowers/` | The designs and plans of the pads, the parts and split cue: what was decided, and by whom |
| `docs/decisions.md` | Why a kernel driver, why external mixing |
| `docs/lean-build.md` | Why Pi OS Lite, Mixxx built on the PC, and a read-only root |
| `docs/hardware.md` | Power, USB, thermal |
| `docs/parts.md` | Parts for the mixer: the dark lamp, crossfader, knobs, buttons, boards |
| `docs/history/` | Plans and surveys from the build, kept for their reasoning |
| `skin/` | Terminal-wide: the skin, its palette generator, its Mixxx patches |
| `mixxx/` | The Mixxx build the box runs, and settings outside the skin and mapping |
| `pc/build/` | Cross-building Mixxx and the DJM-T1 packages in WSL |
| `pc/deploy.sh` | Skin, mapping and packages onto the Pi, then restart Mixxx |
| `pc/deploy-extras.sh` | The audio driver, tempo detector, panel link, radio, lights and the live loop onto the Pi |
| `pc/mac/` | Mixxx's settings window on a Mac, over the network |
| `pc/prep-card.ps1`, `pc/backup-card.ps1` | Preparing and imaging SD cards |
| `pi/lean/` | Turning a blank Pi OS Lite card into the appliance |
| `pi/kiosk/` | Boot straight into Mixxx; the splash; quit = power off |
| `pi/status-light/` | The power light and the fan |
| `pi/usb-media/` | USB sticks mounted for Mixxx's library |
| `pi/driver/` | The audio driver through DKMS, and updating the kernel safely |
| `pi/bridge/` | The MIDI bridge that tells of SHIFT, beside the one that the box came with |
| `pi/panel-link/` | Buttons on the panel that act on the Pi; tempo, key and SYNC for ordinary records |
| `pi/radio/` | Listen to the mixer on a phone |
| `pi/stems/` | Takes the loops in the pads apart: drums, bass, vocals, other |
| `pi/recorder/` | Why was the sound interrupted? A recording of what the kernel did with the audio thread |
| `pi/wled-ddp/` | House lights that follow the music |
| `pi/systemd/` | Why the services are user services |

## License

MIT for this repository's own files, Copyright (c) 2026 Justin Morken: see
[LICENSE](LICENSE). The skin in `skin/` is CC BY-SA 3.0, as the Mixxx skins it
derives from are: see [skin/LICENSE](skin/LICENSE). The patches in
`skin/patches/` are changes to Mixxx and carry Mixxx's GPL-2.0-or-later.
