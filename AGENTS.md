# AGENTS.md: the DJM-T1 DVS appliance

Instructions for a coding agent working on this project. Read
[README.md](README.md) for what the box is and [HANDOVER.md](HANDOVER.md) for
the build-and-deploy loops; this file is what those leave out: the traps that
each cost hours the first time.

## The shape of it

- Three repositories, worked on side by side in one folder: this one (with
  djm-t1-linux as the submodule `external/djm-t1-linux`, branch `appliance`),
  and a Mixxx fork checkout `../mixxx` on `appliance/integration-skin`.
- Mixxx changes the skin depends on exist twice: as commits on the Mixxx
  branch (what is built) and as numbered patches in `skin/patches/` against a
  plain Mixxx base commit (what someone else can apply). A new one gets both,
  with a row in `skin/patches/README.md`. The base commit and how to check the
  whole series applies are in that README. Number 0012 is unused on purpose.
- The hardware does the mixing (see the README's diagram). Never map the
  mixer's faders, EQ or crossfader to Mixxx's: the deck outputs are taken after
  Mixxx's own fader, so that would double up. The mapping keeps
  `[ChannelN],main_mix` at 1 (Mixxx applies effect units only to channels in
  Main: at 0 every deck effect is silent), and Main is unassigned in Sound
  Hardware, so the decks are not heard twice; the samplers reach USB 5/6 on the
  centre bus output (`type="Bus" index="1"` in `soundconfig.xml`).
- The turntables reach the computer because `djm_midi` sets the mixer's
  register `0x8002` to PHONO at every start (`0x1103`, `0x2203`;
  djm-t1-linux `docs/protocol.md`). Never write guessed values to that
  register: one stalled the mixer and rebooted the Pi. For DVS faults, start
  with djm-t1-linux `tools/dvs-check/`: it tells a mixer that sends no
  timecode from a computer that does not read it.

## Never

- Push to `mixxxdj/mixxx` or `tek-cat/djm-t1-linux`. In the Mixxx checkout,
  `origin` may well be mixxxdj; the fork is the remote that points at the
  owner's GitHub. Mixxx's own `AGENTS.md` governs anything meant for upstream
  Mixxx, including its rule that agents do not open pull requests there.
- Type or store passwords: Wi-Fi passwords, the Pi account's, GitHub tokens.
  The person does that.
- Quit Mixxx on the Pi with `pkill mixxx`, Mixxx's own quit, or by closing its
  window: **a clean Mixxx exit powers the Pi off** (that is the shut down
  button). Restart it with `~/.local/bin/mixxx-kiosk restart`.
- Run `pi/lean/readonly.sh` unasked. It moves settings and music to `/data`
  and makes the root read-only; afterwards system changes go through
  `appliance-update`.

## Talking to the Pi

- `ssh djm-t1` (or `griz@djm-t1.local`). `sudo -n` works without a password.
- Anything graphical needs `XDG_RUNTIME_DIR=/run/user/1000
  WAYLAND_DISPLAY=wayland-0`. With those: `grim /tmp/s.png` screenshots the
  panel (1920×480; `grim -s 0.5` for a smaller one), and `wlrctl pointer move
  -4000 -4000; wlrctl pointer move X Y; wlrctl pointer click left` taps it.
  Look at a screenshot after every visual change: the skin's failures are
  silent (a widget at 0×0, a wrong attribute) and only show on the screen.
- Send multi-command work as a script file (`scp` it, `ssh djm-t1 bash
  /tmp/x.sh`) rather than a long quoted one-liner, especially from Windows
  PowerShell, which strips quotes so that a quoted `|` becomes a real pipe on
  the Pi. Use `ssh -n` inside loops.
- `pkill -f pattern` in a remote command matches the remote shell running it
  and kills it: write the pattern as `'[m]ixxx'`.
- From Git Bash on Windows: use `/c/Windows/System32/OpenSSH/ssh.exe` and
  `scp.exe` if the key lives in the Windows ssh-agent; set
  `MSYS_NO_PATHCONV=1` or `djm-t1:/tmp/x` becomes a Windows path; pass local
  paths to `scp.exe` through `cygpath -w`.
- `~/.mixxx/mixxx.log` is written in bursts and is only complete after Mixxx
  exits. For live state, read controls or take a screenshot instead.
- Look whether somebody plays before doing anything heavy there. Whatever reads much of the card or fills the
  memory (a `find /`, a big copy, a build) can interrupt the sound
  (docs/live-loop-build.md, "What the audio thread must not wait for").
- The system journal lives in memory until `readonly.sh` has run: after a
  reboot the previous boot's log is gone. Mixxx's own logs (`mixxx.log.1` and
  on, one per session) survive.
- On the friend's network the Pi is `griz@djm-t1.local`; an `ssh djm-t1` alias
  may still point at the old bench address.
- A `REMOTE HOST IDENTIFICATION HAS CHANGED` error means a different SD card
  is in the Pi. Ask before replacing the known host key.

## Ordinary records, the tap and the panel link (docs/day-one.md)

- `/proc/asound/DJMT1Audio/stats` says whether the mixer's audio stopped (`capture.zero_onset`),
  and since when. It is lost at a reboot: read it first.
- `djm-panel` keeps the driver's monitor stream open. Stop it (`systemctl --user stop
  djm-panel djm-radio djm-wled`) before `rmmod djmt1_audio`.
- The bridge's port has more than one listener now. To press a mixer button in Mixxx with
  `aseqsend`, send to **Mixxx's** port, not to the first one `aconnect -l` lists: it is the
  client that is also "Connected From" the bridge's.
- A tap on the tab that is already open switches to another page. Check a screenshot before
  tapping, or the taps land on a deck.
- In the skin, `<BindProperty>displayValue` does nothing (the property is read-only). To show a
  control in a button, use a `<Connection>` with `<ConnectValueFromWidget>false`.
- On thru, nothing may touch the track still loaded on that deck (the owner's rule). A new deck
  button in the mapping needs the `thru_guard` check, in the skin the `passthrough` connection.
- The house lights are borrowed: `djm-wled off` puts back what the strip showed before. Never
  write to that WLED's settings or presets.

## The live loop (docs/live-loop.md, docs/live-loop-build.md)

- There can be two Mixxxes: `/opt/mixxx`, the box's own, and `/opt/mixxx-live`. `mixxx-kiosk use` says which
  one runs. The skin, the mapping and the panel link have to work in both, so ask for `[Wax],present`
  (or, in the mapping, `wax_can_loop`, `wax_can_count`, `wax_can_slice` and `[Wax],take`) before relying on anything
  named `wax`.
- The beat detector is one source, djm-t1-linux `bpm/djmt1_bpm.c`. `lib/djmt1-bpm` in the Mixxx fork is a
  copy: change the first, copy it over, build both.
- `src/engine/wax` runs on Mixxx's audio thread and is heard by the room. Run `pc/build/mac-mixxx.sh test 'Wax*:WWaxPad*'`
  after any change, and listen.
- Mixxx and `pi/stems`, which takes loops apart, talk through files in `Loops/.parts`. The folder is hidden because Mixxx's
  library scan would list the parts as tracks otherwise. The model there (304 MB) is downloaded by `install.sh`, never put into
  this repository or on a card for somebody else before its licence is settled.
- Split cue goes by the mixer's faders, which it tells only while its buttons CH 1 and CH 2 are lit.

## Editing Mixxx's settings on the Pi

`~/.mixxx/mixxx.cfg`, `soundconfig.xml` and the library database must only be
changed while Mixxx is not running: Mixxx rewrites its settings when it quits,
and the kiosk restarts Mixxx at once (or powers off, if it quit by itself).
Freeze the kiosk supervisor so it cannot start a new Mixxx, close Mixxx the
clean way, edit, then let the supervisor carry on, which starts Mixxx again:

```sh
export XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0
sup=$(pgrep -f '^/bin/bash /home/griz/.local/bin/mixxx-kiosk$')
mpid=$(pgrep -x mixxx)
kill -STOP $sup
~/.local/bin/mixxx-kiosk restart          # closes Mixxx; it saves and exits
while ps -o stat= -p $mpid | grep -qv Z; do sleep 1; done   # until it has
# ... edit ~/.mixxx/mixxx.cfg ...
kill -CONT $sup                           # Mixxx starts again
```

Put it in a script with `trap 'kill -CONT $sup' EXIT`, so that a failed edit
cannot leave the kiosk frozen. Do not delete `mixxxdb.sqlite` to reset the
library: with no music folder on record, Mixxx opens a folder-picker dialog at
start that a touch panel cannot answer. Empty its tables instead, keeping
`settings` and `directories`.

## Driving the mapping without touching the mixer

The MIDI bridge feeds Mixxx through an ALSA sequencer port. `aconnect -l`
shows it (look for the Pioneer DJM-T1 client and what it is "Connecting To");
`aseqsend -p <port> 90 00 7f` then `90 00 00` presses and releases note 0 on
channel 1, exactly as the mixer would (its releases are note-on with velocity
0, not note-off). Control numbers are in
`external/djm-t1-linux/docs/mixxx-mapping-custom.md`.

## The mapping

- Generated by the mapping studio from
  `external/djm-t1-linux/tools/mapping-studio/profiles/djm-t1-custom.json`;
  never hand-edit `DJM-T1_Custom.midi.xml` or `-scripts.js`. HANDOVER.md has
  the export commands; the exporter writes `*.js.new` beside an existing
  script.
- The generators for each section live in `tools/mapping-studio/mapping_studio/`
  (`banks.py` for the SELECT pads, `fxsections.py`, `pagenav.py`, ...), with
  Node harnesses in `tools/mapping-studio/tools/*_harness.js` that run the
  generated JavaScript
  against a mock engine. Run the studio's unit tests after a change.
- Each Mixxx controller gets its own script engine: two mappings share no
  JavaScript globals, only controls. There is no API to create a control from
  a mapping.
- On the Pi, controllers start **before** the skin is loaded, so a mapping
  cannot connect to a skin-created control (`[TerminalWide],...`) in `init`:
  connect lazily or poll.
- Mixxx only lists a new mapping file after a restart. `<output>` LEDs fire on
  change only; call `engine.trigger()` on start-up so they are right at once.
  One `<output>` naming a script function makes Mixxx drop every LED.
- The stock `Pioneer-DJM-T1` mapping (tagged `djm-t1-mapping-v1.0`) is the community
  mapping, kept as it is; personal changes go in DJM-T1_Custom.

## The skin

- `skin/Terminal-wide/style_*.qss`, the launch logos and parts of the skin are
  written by `skin/tools/generate.py` from `skin/tools/palettes/` and
  `skin/tools/templates/`. Edit those, regenerate, and check with
  `generate.py --check`. `style.qss` (geometry, fonts) and the `*.xml` are
  hand-written.
- Skin-owned state is `[TerminalWide],<name>` controls declared as
  `<attribute config_key=...>` in `skin.xml`; visibility switches use
  `<Connection><ConfigKey>...</ConfigKey><BindProperty>visible</BindProperty>`
  (with `<Transform><Not/></Transform>` to invert). Only a value above 0 shows the widget: −1 hides it, too.
- A `<PushButton>` toggles only a control that Mixxx has made as a toggle button (`ControlPushButton`, Toggle). On a plain
  `ControlObject` it writes 1 while it is held and then 0.
- A skin is read only when Mixxx starts: deploy, then restart Mixxx.
- On Windows, `skin/scripts/preview-terminal-wide.ps1` shows the skin at the
  panel's real size against a local Mixxx build. It closes every running
  Mixxx first.

## Building

- Mixxx for the Pi: `pc/build/build-mixxx.sh` in WSL as root, after
  `setup-buildenv.sh` once. It cross-compiles with the PC's aarch64 compiler
  against `/srv/pi-arm64`. It runs long (10 minutes compiling, 10 packaging);
  start it detached and poll its log rather than holding a terminal on it.
  Re-running `setup-buildenv.sh` upgrades the root's packages, after which a
  package built there can need newer libraries than the Pi has: `apt-get
  update` on the Pi before installing (`pc/deploy.sh --deb` does).
- Mixxx on Windows, for tests and previews: follow Mixxx's `CONTRIBUTING.md`.
  Build `RelWithDebInfo`; Debug builds of this Mixxx version crash at start-up
  for reasons unrelated to this work. Mixxx's tests are `mixxx-test.exe` in the
  build folder (filter with `--gtest_filter=`).
- Mixxx's pre-commit hook runs clang-format and fails the commit when it
  reformats something: add the files again and commit again.
- Line endings: the Windows checkouts may be CRLF. The build scripts make
  their own LF clones from the local repositories, so commit before building;
  uncommitted changes are not built.

## Where to look things up

- The mixer's MIDI: `external/djm-t1-linux/docs/midi-map.md` (measured, every
  control) and the generated `docs/mixxx-mapping-custom.md`.
- The mixer's USB protocol and audio: `protocol.md`, `audio-driver-design.md`
  and `WHITEPAPER.md` in `external/djm-t1-linux/docs/`; the full interface
  specification is on djm-t1-linux's `docs/interface-spec` branch.
- Panel geometry (for drawings, the manual, the faceplate):
  `faceplate/model/panel_mixxx.yaml`, in mm, taken from Pioneer's manual.
  Pioneer's DJM-T1 manual itself (from pioneerdj.com) is the best reference
  for what each control was designed to do.
- Why things are the way they are: `docs/decisions.md`, `docs/lean-build.md`,
  `docs/history/`, and the patch descriptions in `skin/patches/`.
