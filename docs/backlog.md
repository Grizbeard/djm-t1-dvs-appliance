# Backlog

Open ideas and known problems, newest first within each group. Started
2026-12-21, the first day with the new owner; HANDOVER.md's *Not finished* is
the list from the handover.

## Panel (skin)

- **Options: "restart Mixxx"** (more urgent: the workaround for a deaf session). Restart without powering off, the way
  `mixxx-kiosk restart` does over SSH. A skin button can't run a command, so
  this needs a way in: a `[TerminalWide]` control the supervisor watches, or a
  Mixxx patch. Mixxx's own quit must stay "power off".
- **Options: "restart Pi"** next to "shut down". Same problem: the supervisor
  turns a clean exit into a poweroff; it needs a second exit path (a flag file
  or exit code the supervisor maps to `systemctl reboot`).
- **FIXED 2026-12-21: "tc off" never changed**, and neither did the flags on the
  diagnostics page: nine widgets used `<BindProperty>displayValue`, a read-only
  property (mixxx.log: 'Property "displayValue" was not defined'). They now use
  a display-only connection.
- **Replace "tc ok" on the deck header.** In this Mixxx `vinylcontrol_status`
  is 1 whenever vinyl control is on, so "tc ok" means "vinyl on", not "locked"
  (see the diag-panel notes). Either a lock light from `vinylcontrol_rate`
  (skin only) or a real quality bar (Mixxx patch exposing xwax's quality,
  ~20 lines; would be patch 0025).
- **Diagnostics page:** on the panel (options > meters), merged into `day-one`.
  Still to do: the "touching the scope does not scratch" test.
- **Master meter:** read USB in 5/6 (REC OUT) as `[Auxiliary1]` for metering
  only. Needs guards against a feedback loop (`mute` 1 at every start, kept
  out of every bus); unverified that 5/6 carries the master at all.
- **A deck meter after effects** (Mixxx patch): `[ChannelN],vu_meter` is taken
  before the effect units, so it doesn't show echo tails.

## DVS and audio

- **Vinyl modes on the mixer.** Map vinyl on/off, abs/rel and thru to
  mixer buttons (mapping studio profile), so setting up a deck doesn't need
  the screen.
- **Selector-driven thru.** The CD/PHONO/USB switches send MIDI (CH1 CC
  `0x6B`, CH2 CC `0x68`; midi-map.md). FX need the selector on USB (PHONO
  bypasses the computer), but the mapping could switch thru on automatically
  when a deck's selector goes to USB with vinyl control off, so the switch is
  the only thing to remember.
- **Smoother vinyl pitch (optional).** Measured 2026-12-21: both turntables
  hold their average speed within 0.02 % over 60 s; the BPM swing is wow
  within one rotation (deck 1: +/-0.2 %, repeats every 1.8 s, i.e. once per
  turn). Mixxx shows and plays the raw Kalman pitch. A heavier stable-mode
  setting in xwax's Kalman filter (timecoder.c) would smooth it without
  slowing scratch response; a Mixxx patch.
- **Config mode on demand.** A plain saved TigerVNC connection (`-via` SSH)
  can't start config mode; a socket-activated service on the Pi could.

- **FIXED 2026-12-21: the mixer's USB audio went silent about a minute into
  a session** ("deaf" sessions: thru silent, vinyl control dead; the mixer sent
  all-zero capture packets until the stream restarted, which is why restarting
  Mixxx "fixed" it). Root cause: **the driver did not follow the mixer's
  clock.** Both iso endpoints are *async* (the probe now logs it), and the
  mixer's 48 kHz runs slightly fast of the Pi's USB clock: it sends a 49-frame
  packet now and then. snd-usb-audio drives every Pioneer DJM with implicit
  feedback (playback packet sizes copy the capture sizes); djmt1_audio always
  sent exactly 48 frames, so the mixer's playback buffer ran short, and when
  it was **5 frames** short the firmware muted its USB audio.
  - Evidence (driver counters + usbmon): hands-off sessions, fix off: 5 of 6
    went silent, every onset at frames_extra = 5 (48.5-57.5 s in). Fix on
    (`implicit_fb=1`): 12 of 12 clean (8 at npkt 8 / nurb 4, 4 at npkt 1 /
    nurb 6), no packet errors, about 100 s each. Fisher p = 0.0007. Longest
    run since: 18 min, clean. With feedback the mixer runs about +40 ppm
    (16-frame bursts of 49-frame packets); the timecode shows those are real
    samples, not repeats.
  - Some sessions (2 of 16 fresh starts, either queue length) also **swing**
    between 47- and 49-frame packets, about 60 of each a second for seconds at
    a time, from the first seconds on. The sum stays right and capture is
    intact: carrier phase noise 3.56 deg in the bursts, 3.71 deg between them,
    where one lost sample per swing would give 4.6. Playback is not measured:
    listen. If it is ever audible, try not answering single +/-1 swings.
  - Installed through DKMS since 2026-12-22 ([pi/driver](../pi/driver)): it is
    built again for every kernel, and following the clock is its default. The
    earlier modules are in `~/djm-t1-backups/driver-20261221/` on the Pi.
  - The same branch fixes six driver bugs found in review (lost URBs stalled
    silently, an unplug use-after-free, a wrong iso interval, periods shorter
    than a URB, a missing memory barrier, a half-failed START) and adds
    `/proc/asound/DJMT1Audio/stats` (per-direction packets, errors, xruns,
    gaps, frames_extra, all-zero runs and their onsets) plus an opt-in
    `zero_restart_ms` stopgap. Merged into `day-one`, not into `appliance`.
  - Not done: the `set_rate` experiment (send SET_CUR 48 kHz like Windows) and
    a multi-hour soak; the stats file records any new onset.
- **Latency: done 2026-12-21.** Mixxx's buffer 1024 -> 256 frames
  (`soundconfig.xml` latency 5 -> 3; backup `soundconfig.xml.bak-20261221`),
  the driver's playback queue 4 x 8 ms -> 4 x 1 ms. Needle-to-sound,
  **calculated from the buffer sizes, never measured**: ~100 ms typical
  (47-129) -> ~18 ms typical (10-28). Checked: 0 xruns with
  both decks playing, vinyl control and two FX units, and under 45 s of all
  four cores saturated; longest gap between USB completions 1.3 ms.
  128 frames (latency 2) xruns on the first track load and under stress: not
  used. Left: one capture xrun on the first track load of a session (3 of 3
  sessions looked at; later loads are clean). It restarts the stream, so a
  record already playing on thru would click. Closing Mixxx while a deck plays
  counts one more in the driver's lifetime total, which means nothing.
- **Deck 2's timecode ring is a teardrop, not a circle** (2026-12-21): second
  harmonic -16 to -18 dB in the raw capture, so it is the needle, cartridge,
  tracking force or record, not software. Swap needles and records to find
  which. Since 2026-12-31 the deck has another headshell with another cartridge:
  measure again before looking further.
- **Vinyl BPM: on the panel since 2026-12-21** (`bpm/` in djm-t1-linux,
  `pi/panel-link`; the driver's `monitor=1`). First real record: 119.0, then
  120.0, steady, beats 0.50 s apart. The deck's box says wax on thru or with
  no track; the lamp blinks on the beat; a tap or SHIFT + CH CUE starts again.
  Broken beats, gaps between tracks and run-out grooves have been looked at
  since (djm-t1-linux `bpm/README.md`). Still open: 174 reading 87, by design
  (SHIFT + hot cue 3 doubles it).
- **On the Pi since 2026-12-21, never yet used with a real record:** SYNC to a
  record (options > records > vinyl sync, off by default; the timing is
  to be set by ear with "track later") and the key hint (~8A). The buttons were
  all pressed on the panel; SYNC itself has only run in the model.
- **Thru leaves the loaded track alone (2026-12-21, the owner's rule).** Mixxx
  itself does not check: on thru, four TAPs rewrote the hidden track's beatgrid
  and an empty hot cue pad set a cue in it. The mapping (`thru_guard`) and the
  skin now block CUE, hot cues, loops, rolls and beatjump there. LOAD, SYNC and
  the pitch bends still act; a keyboard or a second controller is not covered. A
  Mixxx patch would cover everything.
- **Looping a live record** (the owner's idea, 2026-12-23): built on the branch
  `live-loop` ([live-loop.md](live-loop.md)), on the box since 2026-12-31 and
  used by the owner. Still to do: slices on the mixer, and whether the Pi draws
  the extra lane smoothly.
- **Loops of the record waiting in the sampler pads** (the owner's idea,
  2026-12-31): built the same day
  ([live-loop.md](live-loop.md#loops-that-wait-in-the-pads)), on the box since
  that evening and played for an hour. What came of that, 2027-01-01: SELECT leads
  from the stems back to the loops, a stem rings out, a pad stops at once, holding
  one whose stems are not ready yet is harmless, and nothing is emptied by a tap
  any more (built, not on the box yet). Ideas of the same night, for the owner to
  choose from: loops in the *hot cue* pads too, which play in place of the record,
  on its channel, one at a time and changing with the phrase, while the sampler's
  are for on top; and a filter and the loop knob for the one pad whose stems are
  open. Left for later: once a loop's place over its record is known to
  the tenth of a millisecond, write it into the loop's own beats, so that two
  loops of one record still fit each other that well when the record is gone.
- **Drums, bass, vocals, other of a sampled loop** (the owner's idea,
  2026-12-31): built the same day
  ([live-loop.md](live-loop.md#drums-bass-vocals-other), `pi/stems`), on the box
  since that evening. The first loop after the box was switched on took 21 s, the
  others 13. A test of the model on the box that morning: 16 beats at 128 BPM in
  12.1 s on three cores (13.1 s on two, 21.0 s on one), 1.1 GB of memory, no
  dropout while Mixxx played, 53 C. Left: a volume or an effect for one part; and
  who holds the rights to the model's weights has to be settled before a card with
  them on it goes to somebody else (`pi/stems/README.md`).
- **Split cue** (the owner's wish, 2026-12-31): built the same day
  ([live-loop.md](live-loop.md#split-cue)), on the box since that evening, and off
  to begin with. It trusts what the mixer says of its faders, and that says nothing while
  CH 1 or CH 2 is not lit. Two ways out of that, neither tried: the HID reports
  (below), or listening on REC OUT (USB 5/6) for whether the deck is in it.
- **A loop in the headphones alone, to remember which it is** (the owner's
  wish, 2026-12-31): built the same evening
  ([live-loop.md](live-loop.md#hearing-a-pad-first)), on the box since. Hold the
  headphone CUE of a channel whose fader is down and press a pad. To find out at
  the mixer: does that button say when it is let go of (notes 47 and 48)? If not:
  pressed within the last second counts as held, and the next press ends it. The
  mixer sends these two buttons only with CH 1 or CH 2 lit, and else the pad plays
  in the room: here too the HID reports (below) may know more. Left: one part of a
  loop (only its vocals) in the headphones while the room hears the others.
- **SELECT's layer** (2027-01-01): that button makes the mixer change what its
  eight pads send, and no HID report says which of the two it is at. One test of
  ten seconds could make the mapping simpler: does the mixer change it when it is
  *sent* notes 25 and 26? Then the mapping can just put it back.
- **The microphone/AUX strip** hears only its own jacks: nothing that the
  computer plays can be put on it from inside (tried with the owner, 2027-01-01,
  knobs up, every USB channel in turn).
- **The samplers on a channel of their own** (the owner's wish, 2026-12-31: "just
  like my Roland 505"): a USB sound card at the box for the centre bus, its cable
  into the mixer's AUX IN. Then the LEVEL and the HI and LOW of that section are
  the sampler's, after the crossfader. Mixxx can play to two cards, and puts
  right what their clocks are apart. What it lacks is a way to play the loops
  earlier by as much as that card is later than the mixer: a shift in `WaxPace`.
  No headphone CUE there either, and a drum machine would want the same jack.
- **A loop's parts as a filter for the running record** (the owner's idea,
  2026-12-31: "drums only on the live vinyl"). Tried the same evening, on the
  Mac, with 72 s of each of 18 of the owner's songs: the first 16 beats are the
  loop, and what follows is filtered with what its parts say about the same place
  of the loop. Measured against the drums that the model finds in the whole
  piece (the same one as in `pi/stems`):

  | what the filter goes by | the rest goes down by | error beside the drums | drums to error |
  |---|---|---|---|
  | nothing: the record as it is | 0 dB | none | 0.3 dB |
  | the place in the loop, 47 bands | 10.5 | -9.5 dB | 6.5 |
  | the drums' sounds (24 spectra from the loop's drums, 24 from its rest) | 8.0 | -11.1 | 6.4 |
  | both | 10.2 | -11.8 | 7.7 |
  | the best that any such filter could do | 15.1 | -17.8 | 14.2 |

  So it is no stem, but "everything else turned down by 10 dB". It is good where
  the drums are a machine's (Solomun 14 dB, Chemical Brothers and Stanton
  Warriors 11), and poor where the loop has few drums or the band plays freely
  (Portishead, Cerrone 2.5). 47 bands are as good as 1025, so it is an equalizer
  that changes 90 times a second, which costs the box next to nothing. By the
  place alone it knows its curve ahead of time and need not be late; the drums'
  sounds have to be heard first, which takes 20 to 40 ms.

  And on vinyl: 20 places on the records that the owner played on 31 December,
  as the mixer sent them to the Pi, 120 to 176 bpm. It is no worse there than
  with files: the rest goes down by 11.0 dB, the error is 10.6 dB below the drums,
  drums to error 8.1 dB where the record as it is has -0.8 and the best possible
  13.3. Good on ten of the 20 (8 to 16 dB). Poor where the record has hardly any
  drums at that moment, and where its loop was taken in a break and the drums
  come in later. So the loop to filter with has to be one that has the drums in
  it, and the box could say so. Nobody has judged it by ear yet: the owner has
  both to listen to.
- **A drum machine in time with the record** (the owner's question,
  2026-12-31). Mixxx sends no MIDI clock and drops an incoming one, but the box
  knows the beat and the 1 of a record on thru, of its loop and of a track (it
  drives the lights with them). A small service could send a steady MIDI clock
  over USB, with start on the 1, so that the drum machine follows. Its sound
  goes into the mixer's AUX IN: a level and a two-band EQ of its own, mixed in
  after the crossfader (Pioneer's manual, page 23), so it takes no channel.
  Which devices there are has to be known.
- **Other MIDI controllers** (the same day): Mixxx runs several at once and has
  mappings for about 144; for others one can be written. One is chosen in
  Mixxx's settings, which the kiosk does not show. A pad controller could take
  over the sampler pads. It has to be plugged in before Mixxx starts, which
  looks for controllers only then (`ControllerManager::updateControllerList()`).
- **Where every knob stands at start, and with CH 1 and CH 2 dark:** (some of it
  is known since 2027-01-01: the CH2 fader comes by HID with CH2 dark, 10 bits;
  the table is in djm-t1-linux `docs/hid-analysis.md`) the mixer
  sends a knob's position only when it moves, and trim, EQ and fader only while
  the channel's MIDI button is lit. Its HID reports may carry them all
  (djm-t1-linux `docs/hid-analysis.md`), and `djm_midi` reads those already. To
  find out: `djm_midi --hid-probe -v` in place of the service, every control moved
  once, with the two buttons lit and dark. The same recording shows which
  buttons, knobs and faders of the mixer are worn.
- **Thru off glitch:** switching thru off replays a short slice of the last
  audio (a stale buffer). Seen 2026-12-21 on deck 2.
- **Kiosk start can race the PHONO register write;** the bridge ignores the
  mixer's ack. Add a settle delay on first start and check the ack.
- **djm_midi (review 2026-12-21, not fixed):** MIDI and HID callbacks ignore
  resubmit failures (MIDI input can die while the process lives) and spin on
  error statuses; LED writes are synchronous with results ignored; SysEx is
  packed wrongly. `audio/` and `midi/djm_full.c` are dead code for the
  appliance.
- **Echo's quantize with a thru deck** has no BPM to follow; consider a
  thru-friendly FX chain.

## System

- **Wi-Fi drops between the Mac and the Pi** on the home mesh (two access
  points). Ethernet, or pin the Pi to one access point (`nmcli con modify
  <network> 802-11-wireless.bssid <address>`).
- **Music sync** from the Mac (or M1) to `/data/music`; for now
  `~/Music/dvs-test` holds the loom MP3s, copied by hand.
- **`mixxx-config-mode`** (`pi/kiosk/`): works (tested 2026-12-21 with
  TigerVNC; macOS Screen Sharing refuses a VNC server without a password).
  Install it to `~/.local/bin` via `pi/kiosk/install.sh` and document it in
  HANDOVER.md.
- **Read-only root** (`pi/lean/readonly.sh`): still not run. `/data` is
  mounted and holds the music already (fstab lines match what readonly.sh
  writes); the rest moves when it runs.
- **Regression kit** (djm-t1-linux `tests/`, on `day-one`): `run-offline.sh`,
  and on the Pi `dvs-health` (11 OK after a reboot, 2026-12-21) and
  `dvs-golden` (records a baseline; not run yet). Record one once deck 2's
  needle is sorted out.
- **WLED strip: options > lights > wled strip** (2026-12-21; `pi/wled-ddp`,
  `pi/panel-link`). Finds the strip by name (`digquad1.local`) or, with none
  set, the only WLED on the network. The crossfader, faders and pads driving it
  have only been tested with recorded MIDI: try it with hands on the mixer.
  `djm-panel` is also the way in for "restart Mixxx" and "restart Pi".
- **SSH password login** still on (`01-handover-password.conf`).
- **Mixxx library scan on startup** is on (`RescanOnStartup 1`); fine while the
  library is small, slow once it is large.
