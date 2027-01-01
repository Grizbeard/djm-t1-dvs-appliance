# Handover

Everything needed to keep playing this box and keep building it. Written
December 2026, when it changed hands. If you work with a coding agent, point
it at [AGENTS.md](AGENTS.md) too: it has the traps that cost the most time.

## What is in the box

- **Pioneer DJM-T1**, the mixer. Its analogue section (trim, EQ, faders,
  crossfader, master, booth, headphones, mic) works as it always did. Its
  digital controls (browse, load, play/cue, hot cue pads, loops, FX) drive
  Mixxx. The original USB connection to a laptop is now inside: the Pi is the
  laptop.
- **Raspberry Pi 5** (4 GB), inside the chassis, booting Raspberry Pi OS Lite
  (Debian 13 "trixie") from a 32 GB SD card. Its own power supply: the mixer
  does not power it.
- **8.8" 1920×480 touch panel**, showing Mixxx with the Terminal-wide skin.
- **Power light and fan** on the Pi's header: the light shows boot, Mixxx
  running, the mixer found, and shutdown ([pi/status-light/](pi/status-light/)).

The button manual is [docs/manual/DJM-T1-Mixxx-Manual.pdf](docs/manual/).

## Day one

1. **Power.** Turn the mixer and the Pi on (either order). The boot log
   scrolls, the logo animates, and Mixxx comes up in about 15 seconds. To
   turn off: **options → power → shut down**, wait for the light to go red,
   then switch off. Pulling the power without shutting down works, but until
   the system is made read-only (below) it risks the SD card.
2. **Wi-Fi.** **options → wi-fi → networks**: tap your network, type the
   password on the panel's keyboard, **done**. The line above the list then
   shows the address the box got. This panel was new at the handover; if it
   gives you trouble, plug in an Ethernet cable instead, which needs no setup.
3. **Sign in.** The box is `djm-t1` on the network (also `djm-t1.local`).
   The account is `griz`; its password is on the card that came with the box.
   From any computer on the same network:

   ```sh
   ssh griz@djm-t1.local
   ```

   SSH takes the password for now. Put your own key on and turn password
   logins off again, from your computer:

   ```sh
   ssh-copy-id griz@djm-t1.local
   ssh griz@djm-t1.local 'sudo rm /etc/ssh/sshd_config.d/01-handover-password.conf && sudo systemctl reload ssh'
   ```

   Then change the password: `passwd`. `griz` has passwordless `sudo`.
4. **Remote access from anywhere** (optional): Raspberry Pi Connect is
   installed and turned on, with screen sharing (wayvnc; the stand-alone
   `wayvnc.service` that came with it is disabled, as Pi Connect runs its own).
   `rpi-connect status` says whether it is signed in; if not, `rpi-connect
   signin` on the Pi links it to your own Raspberry Pi ID, and then
   connect.raspberrypi.com gives you its screen and a shell from a browser.
5. **Music.** Copy music to `~/Music` over the network
   (`scp -r folder griz@djm-t1.local:Music/`), or plug in a USB stick: it
   appears under **Computer → Removable Devices** in the library while it is
   in, and nothing is written to it ([pi/usb-media/](pi/usb-media/)). Mixxx
   also finds Serato's library on a mounted drive and shows its crates, with
   their cues, grids and keys.
6. **Turntables.** Phono into CH1 and CH2, input selectors on **USB**. Mixxx is
   set for Serato control vinyl (CV02, side A, 33⅓). For other timecode, see
   [mixxx/README.md](mixxx/README.md), which also has the sound routing. The
   MIDI bridge tells the mixer, at every start, to send the turntables' phono
   signal to the computer whatever the selectors say. With a selector on PHONO
   vinyl control still works, but the channel plays the timecode itself.

## GitHub

Three repositories, described in the [README](README.md#three-repositories).
You are a collaborator on all three, so you can push to them directly; or fork
them, if you would rather have your own. The standalone skin repository,
`Grizbeard/mixxx-terminal-wide`, is archived: its history now lives here in
`skin/`. Two experiment branches stayed there, readable but no longer
developed: `post-fader-fx` (effects after the channel faders; tried and
shelved) and `fx-page-units`.

Never push to the projects these fork from, `mixxxdj/mixxx` and
`tek-cat/djm-t1-linux`: changes for them go through a pull request from the
fork, and Mixxx's own rules for those are in its `AGENTS.md`.

## Setting up a computer to build on

Mixxx and the MIDI bridge build on a PC and are copied to the Pi; the audio driver and
the small helper programs are compiled on the Pi itself, which takes seconds. The scripts were written for Windows with WSL (a Debian distribution);
any Debian or Ubuntu machine should do, run as root, though that has not been
tried.

```sh
mkdir projects && cd projects
git clone --recurse-submodules https://github.com/Grizbeard/djm-t1-dvs-appliance.git
git clone -b appliance/integration-skin https://github.com/Grizbeard/mixxx.git
# optional: only to work on the driver or the mapping outside the submodule
git clone -b appliance https://github.com/Grizbeard/djm-t1-linux.git
```

Keep them side by side: the build scripts look for `mixxx` and
`djm-t1-linux` next to this repository and fall back to GitHub when they are
not there. Then, once, in WSL as root:

```sh
bash djm-t1-dvs-appliance/pc/build/setup-buildenv.sh
```

That builds an arm64 Debian root in `/srv/pi-arm64` to compile against (a
while, and a few GB). Give WSL memory first: `%USERPROFILE%\.wslconfig` with
`[wsl2]` and `memory=24GB` lets a Mixxx build use 22 jobs and take about 10
minutes, plus about 10 more for packaging. Details:
[pi/lean/README.md](pi/lean/README.md).

For SSH without typing, add to `~/.ssh/config`:

```
Host djm-t1
    HostName djm-t1.local
    User griz
```

## Changing things

Each kind of change has its own loop. `pc/deploy.sh` does the copying and the
restart for all of them, and keeps what it replaced in `~/.cache/deploy-*` on
the Pi.

| To change | Edit | Then |
|---|---|---|
| The skin's layout or behaviour | `skin/Terminal-wide/*.xml`, `style.qss` | `pc/deploy.sh --skin-only` |
| The skin's colours | `skin/tools/palettes/`, `skin/tools/templates/` | `python skin/tools/generate.py`, then deploy |
| What a button does | the mapping-studio profile, in the submodule (below) | export, then `pc/deploy.sh --mapping-only` |
| Mixxx itself | the `mixxx` checkout, on `appliance/integration-skin` | commit, `pc/build/build-mixxx.sh`, `pc/deploy.sh --deb ../appliance-debs/mixxx-appliance_*.deb` |
| The Mixxx with [the live loop](docs/live-loop.md) | the `mixxx` checkout, on `live-loop` ([how to get that branch](docs/live-loop-build.md#where-it-is)) | commit, `pc/build/mac-mixxx.sh deb` (on an Apple-silicon Mac), `pc/deploy-extras.sh live-loop`; back with `pc/deploy-extras.sh stock` |
| The audio driver | `external/djm-t1-linux/kernel/` | `pc/deploy-extras.sh driver`, then reboot the Pi |
| The MIDI bridge | `external/djm-t1-linux` (`djm_midi`) | `pc/build/build-djm.sh`, install the deb on the Pi, reboot; or beside the one that is there: `pc/deploy-extras.sh bridge` ([pi/bridge](pi/bridge/README.md)) |
| Tempo and key, panel link, radio, lights | `external/djm-t1-linux/bpm/`, `pi/panel-link/`, `pi/radio/`, `pi/wled-ddp/` | `pc/deploy-extras.sh` |
| What takes sampled loops apart | `pi/stems/` | `pc/deploy-extras.sh stems` |
| The Pi's system | `pi/` | the install script in that folder, on the Pi |

**The mapping** is generated, not written by hand. Its source is
`external/djm-t1-linux/tools/mapping-studio/profiles/djm-t1-custom.json`; from
`tools/mapping-studio/`:

```sh
python -m mapping_studio export profiles/djm-t1-custom.json --dir ../../mixxx --author <you>
python tools/mapping_doc.py profiles/djm-t1-custom.json > ../../docs/mixxx-mapping-custom.md
```

The exporter writes `DJM-T1_Custom-scripts.js.new` rather than overwrite a
script that exists: compare, then move it into place. Then commit in the
submodule (on its `appliance` branch), push it, and commit the new submodule
commit here. The button manual comes from that same profile
([docs/manual/](docs/manual/)): rebuild it after a mapping change.

**The skin** is generated in part: `generate.py` writes the `style_*.qss`
colour files and the launch logos from one palette per colour scheme; the
layout (`*.xml`) and geometry (`style.qss`) are hand-written.
`python skin/tools/generate.py --check` says whether the generated files are
current. The skin needs the Mixxx patches in `skin/patches/`; a skin feature
that needs Mixxx to change is a commit on the Mixxx branch *and* a patch here
(`skin/patches/README.md` explains the series).

**Mixxx** is a normal Mixxx checkout and builds on Windows too, which is the
quick way to try a change: `skin/scripts/preview-terminal-wide.ps1` opens the
skin at the panel's size against a Windows build.

**Packages built on the PC** sometimes want newer libraries than the Pi has,
because the build root updates itself. `pc/deploy.sh --deb` runs `apt-get
update` first, which takes care of it.

## Living with the Pi

- **Restart Mixxx** without powering off: `mixxx-kiosk restart` over SSH (with
  `XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0` set, as
  `pc/deploy.sh` does). Quitting Mixxx any other way powers the Pi off: that is
  how the shut down button works.
- **If Mixxx crashes three times in two minutes**, the panel shows a text
  login. Over SSH: `sudo rm -f /run/greetd.run && sudo systemctl restart
  greetd`, or reboot.
- **Logs:** `~/.mixxx/mixxx.log` (Mixxx writes it in bursts; it is complete
  once Mixxx has quit; earlier sessions are `mixxx.log.1` and on),
  `journalctl --user -t mixxx-kiosk`, and `journalctl --user -u
  djm-midi-kernel` for the MIDI bridge. The system journal is lost at each
  reboot until `readonly.sh` has run.
- **Vinyl control trouble:** djm-t1-linux `tools/dvs-check/` records what the
  mixer sends and runs Mixxx's decoder over it.
- **Screenshots of the panel** over SSH: `grim /tmp/screen.png` with the two
  variables above set. `wlrctl pointer move X Y` and `wlrctl pointer click left`
  tap it.
- **Kernel updates** are held, so an ordinary `apt upgrade` leaves the kernel alone.
  `update-kernel` on the Pi moves to the newest one: the audio driver is rebuilt for it
  automatically (DKMS), and it only says to reboot once the driver is there
  ([pi/driver/](pi/driver/)).

## Not finished

Known open ends at the handover, roughly in order of how much they matter:

- ~~DVS sometimes stops following the records with the selectors on USB.~~ **Solved on
  21 December 2026:** the audio driver did not follow the mixer's clock
  ([docs/day-one.md](docs/day-one.md#the-dropout)).
- **The root filesystem is still writable.** `pi/lean/readonly.sh` makes it
  read-only (settings and music move to `/data`), so pulling the power is
  safe. Written and ready, never run: run it once the box is set up the way
  you want, after reading the script.
- **To check by ear and hand:** the sampler level against the decks, loop roll
  and cue loop on the SELECT pads, and the Filter Echo / Filter Reverb effects.
- **Bar markers:** the waveform can move its downbeat (`beats_downbeat_earlier`
  / `_later`), but nothing on the panel is mapped to it yet.
- **The fan and light:** working in software; whether the fan starts at its
  lowest speed, and the light's standby red, were never watched on the real
  thing.
- **One unexplained reboot** (2 October 2026, no under-voltage logged). The
  journal is only kept across reboots once `readonly.sh` has run.
- **The acrylic top plate** ([faceplate/](faceplate/)) is drawn but not cut:
  four dimensions need calipers first (`verify_before_cutting` in
  `faceplate/model/panel_mixxx.yaml`).
