# Live loop: how it is made

What it does and how to switch it off: [live-loop.md](live-loop.md). This is for whoever works on it.

Mixxx's `EngineDeck` copies the input to its output while a deck is on thru. A `WaxDeck` sits on that line: it keeps
the last 43 s in memory, a thread finds the beat in it with `djmt1-bpm`'s own code, a grid holds the beat and the count, and a
loop plays from the memory instead of the input. Everything is measured in frames of that one memory, so beat, loop
and picture cannot drift apart the way messages from another program do.

## Where it is

Three repositories, a branch `live-loop` in each:

| | |
|---|---|
| Mixxx | `src/engine/wax/`: `WaxHistory` (the memory), `WaxTracker` (the thread), `WaxGrid` (beat and count), `WaxLoop`, `WaxPeaks` and `WaxLane` (for the picture), `WaxDeck` (all of them, and the controls). `EngineDeck` calls it. `waveformrendererwax` draws the lane. Tests `src/test/wax*`. For everyone else: patches 0024 and on in [skin/patches](../skin/patches/README.md) |
| djm-t1-linux | `bpm/`: the detector, also as a library (`djmt1_bpm.h`). Mixxx has a copy in `lib/djmt1-bpm`; **change it here and copy it over**. The mapping: `tools/mapping-studio/mapping_studio/banks.py`, `profiles/djm-t1-custom.json` |
| this one | the skin (`deck.xml`, `options.xml`, `waveform.xml`), `pi/panel-link` (SYNC), `pi/kiosk` (which Mixxx), `pc/build/mac-mixxx.sh`, `pc/deploy-extras.sh` |

## Rules

- **Off is as before.** With `[Wax],enabled` at 0 a deck on thru puts out the very same samples, bit for bit, and no wax thread
  runs. Each feature has its own switch too.
- **The box's own Mixxx stays.** This one is `mixxx-appliance-live` in `/opt/mixxx-live`; `mixxx-kiosk use stock` goes back. The
  skin, the mapping and the panel link have to work in both. They ask for `[Wax],present`, which is 1 here and does not exist
  there. (Ask for no other control of ours: a skin makes any control it names, so it would be there, at 0.)
- On the audio thread: no allocation, no lock, no log, no file. At most 0.1 ms a buffer on the Pi, both decks.
- Never write to a track: no beat grid, cue, loop or setting of the track that is loaded behind thru.
- Mixxx is compiled with `-ffast-math`: no NaN or infinity as a signal.

## What must not go wrong

Each has its test in `waxdeck_test.cpp` or `waxloop_test.cpp`.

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
| `[Wax],exit` | leaving a loop: 0 echo, 1 fade, 2 cut; kept |
| `[Wax],present` | always 1 |
| `[ChannelN],wax_can_loop`, `wax_can_count` | 1 while the deck is on thru and the switches allow it: whose are the buttons? |
| `[ChannelN],wax_loop_size`, `wax_loop_halve`, `wax_loop_double` | 1, 2, 4, 8 or 16 beats; kept |
| `[ChannelN],wax_loop_from_here` | plain push: start; when looping: let go at the end of the bar |
| `[ChannelN],wax_loop_last` | SHIFT + push: the last beats at once; when looping: back on the next beat |
| `[ChannelN],wax_loop_state` | 0 off, 1 waiting or filling, 2 looping, 3 leaving, 4 refused (half a second) |
| `[ChannelN],wax_count`, `wax_bar` | 1 to 4 and the bar, of what is heard; 0 without a beat |
| `[ChannelN],wax_count_set`, `wax_count_set_1` to `_4` | the nearest beat is that one |
| `[ChannelN],wax_beats_half`, `_double`, `_halve`, `_nudge`, `_reset` | half a beat over; twice or half the tempo; ms; listen again |
| `[ChannelN],wax_bpm`, `wax_beat_distance` | tempo and place in the beat of what is heard (the loop's while looping) |
| `[ChannelN],wax_apart` | ms the loop is ahead of the record |

## What the grid believes

The detector's beat is a few milliseconds loose and sometimes changes its mind. So (`waxgrid.cpp`):

- Once the DJ has said something, or while a loop runs, only the distance to the nearest quarter of a beat is taken from it.
- While a loop runs, another tempo is not believed for 20 s, unless there was silence.
- A moved pitch fader, at once or ridden slowly, shows as a change of period. The beats since then are made up for from 4.3 s
  back, and the detector's own beats are left out for 3.5 s, until it has caught up.
- More than 15 % off is another record. 20 s without a tempo, or silence, and the grid starts again.

`pi/panel-link` keeps a synced track's place through all of these: it goes by how far the track was from the beat before,
not by the beat numbers.

## Building and trying it on a Mac

```sh
pc/build/mac-mixxx.sh image            # once
pc/build/mac-mixxx.sh build            # Mixxx and its tests
pc/build/mac-mixxx.sh test 'Wax*'      # these; without an argument all of Mixxx's
pc/build/mac-mixxx.sh deb              # the package
```

It works on the Mixxx checkout `../mixxx`, or `MIXXX=folder`. A Raspberry Pi 5 takes 1.9 times as long as an M5 for this
code (measured with `djmt1-bpm` on both).
