# Live loop: the build plan

What and why: [live-loop.md](live-loop.md). The owner's go-ahead (24 December 2026): *"go for it. Make the
features easy to turn off in case I need to back out."* Built and tested on the Mac; the Pi is switched off, and
nothing goes on it until the owner says so.

**How it fits together.** Mixxx's `EngineDeck` copies the input to its output while a deck is on thru. A `WaxDeck`
sits on that line: it keeps the last 43 s, a thread finds the beat in it with `djmt1-bpm`'s own code, a grid holds the
beat and the count, and a loop plays from the memory instead of the input. Everything is measured in frames of that one
memory, so beat, loop and picture cannot drift apart the way messages from another program do.

## Rules for every part

- **Off is today.** With `[Wax],enabled` at 0 a deck on thru puts out the very same samples as before, bit for bit, and
  no wax thread runs. Each feature has its own switch too.
- **The new Mixxx goes beside the old one**: `/opt/mixxx-live`, package `mixxx-appliance-live`. `mixxx-build stock` goes back.
- On the audio thread: no allocation, no lock, no log, no file. At most 0.1 ms a buffer on the Pi, both decks.
- Never write to a track: no beat grid, cue, loop or setting of the track that is loaded behind thru.
- Mixxx's code style (clang-format), no new dependency. The detector stays one source, in djm-t1-linux `bpm/`.
- Work on the branches `live-loop` of all three repositories. No push to `main`, `mixxxdj` or `tek-cat`.

## What must not go wrong

1. The needle is lifted or the record changed under a loop: the loop plays on; letting go ends in silence or the new
   record, without a bang.
2. Loop pressed without a sure tempo, or SHIFT + loop before enough was heard: refused visibly, the sound untouched.
3. Thru switched off, or the input lost, while looping: the loop ends and the deck is an ordinary deck again.
4. The pitch slider moved while looping: more than 1 % of bending would be heard, so then the loop echoes out instead.
5. Any buffer size from 128 to 2048 frames, and 44.1 kHz.

## Controls

| Control | |
|---|---|
| `[Wax]` `enabled`, `loop`, `lane`, `expected_beats`, `pads` | the switches; kept by Mixxx; 1 to begin with |
| `[Wax],exit` | leaving a loop: 0 echo, 1 fade, 2 cut |
| `[ChannelN],wax_loop_size` | 1, 2, 4, 8 or 16 beats; kept |
| `[ChannelN],wax_loop_from_here` | plain push: start; when looping: let go at the end of the bar |
| `[ChannelN],wax_loop_last` | SHIFT + push: the last beats at once; when looping: back on the next beat |
| `[ChannelN],wax_loop_state` | 0 off, 1 waiting or filling, 2 looping, 3 leaving, 4 refused (half a second) |
| `[ChannelN],wax_count`, `wax_bar` | 1 to 4 and the bar, of what is heard; 0 without a beat |
| `[ChannelN],wax_count_set` | 1 to 4: the nearest beat is that one |
| `[ChannelN],wax_beats_half`, `wax_beats_double`, `wax_beats_halve`, `wax_beats_nudge` | half a beat over; twice or half the tempo; ms |
| `[ChannelN],wax_bpm`, `wax_beat_distance` | tempo and place in the beat of what is heard (the loop's while looping) |
| `[ChannelN],wax_apart` | ms the loop is ahead of the record |

## Parts, in order

Each ends with its tests passing and a commit.

- [ ] **1. Build Mixxx on the Mac** (`pc/build/docker/Dockerfile`, `pc/build/mac-mixxx.sh`): Debian trixie arm64 with the Raspberry
      Pi archive; `mac-mixxx.sh build|test|deb|run`. *Done when* the unchanged branch builds and its own tests run.
- [ ] **2. The detector as a library** (djm-t1-linux `bpm/djmt1_bpm.h`; `-DDJMT1_BPM_LIBRARY` leaves out `main`).
      `djmt1_beats_new/free/reset/feed(stereo, frames)/get(&state)`; state: locked, frames a beat, the frame of a beat.
      *Test:* the same tempo and beats as the program, on the same sound.
- [ ] **3. `WaxHistory`, `WaxGrid`** (`src/engine/wax/`). *Tests:* what is written is read back across the wrap; a grid follows the
      tracker, holds through a gap, folds a quarter-beat change of mind, keeps the count through both, moves only as told.
- [ ] **4. `WaxLoop`.** *Tests:* length to the frame; the join has no more treble than the music; SHIFT + push goes on in time;
      letting go lands within 3 ms of the record's beat, bends 1 % at most, else echoes out; every buffer size gives
      the same samples.
- [ ] **5. `WaxTracker`, `WaxDeck`, `EngineDeck`.** *Tests:* switched off bit-identical; the five cases above.
- [ ] **6. The lane** (`waveformrendererwax`): "now" in the middle, expected beats dashed, loop lit, the record in a strip.
- [ ] **7. The mixer's buttons** (mapping studio, `thru_guard`): knob, push, SHIFT + push, pads and their lights. *Test:* the harness,
      with every switch off: exactly today's mapping.
- [ ] **8. The panel**: switches on the options page, the loop row on thru.
- [ ] **9. SYNC** from `wax_bpm` and `wax_beat_distance` when this Mixxx has them (pi/panel-link). *Test:* the model.
- [ ] **10. Beside the old one**: `mixxx-kiosk` starts the build that `mixxx-build live|stock` chose, and goes back to stock by itself
      after two crashes. `pc/deploy-extras.sh live-loop`.
- [ ] **11. All of it running here**: Mixxx in the container with a record as its input; pictures, sound, load. Then the patches
      in `skin/patches/`, the documentation, and a push.
