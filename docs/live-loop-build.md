# Live loop: how it is made

What it does and how to switch it off: [live-loop.md](live-loop.md). This is for whoever works on it.

Mixxx's `EngineDeck` copies the input to its output while a deck is on thru. A `WaxDeck` sits on that line: it keeps
the last 43 s in memory, a thread finds the beat in it with `djmt1-bpm`'s own code, a grid holds the beat and the count, and a
loop plays from the memory instead of the input. Everything is measured in frames of that one memory, so beat, loop
and picture cannot drift apart the way messages from another program do.

## Where it is

Three repositories, a branch `live-loop` in each. Mixxx's is on the owner's Mac only, and all of it is in patch 0024 (below).

| | |
|---|---|
| Mixxx | `src/engine/wax/`: `WaxHistory` (the memory), `WaxTracker` (the thread), `WaxGrid` (beat and count), `WaxLoop`, `WaxPeaks` and `WaxLane` (for the picture), `WaxDeck` (all of them, and the controls). `EngineDeck` calls it. `waveformrendererwax` draws the lane. Tests `src/test/wax*` |
| djm-t1-linux | `bpm/`: the detector, also as a library (`djmt1_bpm.h`). Mixxx has a copy in `lib/djmt1-bpm`; **change it here and copy it over**. The mapping: `tools/mapping-studio/mapping_studio/banks.py`, `profiles/djm-t1-custom.json` |
| this one | the skin (`deck.xml`, `options.xml`, `waveform.xml`), `pi/panel-link` (SYNC), `pi/kiosk` (which Mixxx), `pc/build/mac-mixxx.sh`, `pc/deploy-extras.sh` |

Mixxx's branch, from the appliance's own and [the patch](../skin/patches/README.md):

```sh
git -C ../mixxx switch -c live-loop origin/appliance/integration-skin
git -C ../mixxx am "$PWD"/skin/patches/0024-*.patch
```

After a change there, the patch has to be made again: one commit from `appliance/integration-skin` to the end of `live-loop`.

## Rules

- **Off is as before.** With `[Wax],enabled` at 0 a deck on thru puts out the very same samples, bit for bit, and no wax thread
  runs. Each feature has its own switch too. Switched off under a loop, the record first takes over within 5 ms.
- **The box's own Mixxx stays.** This one is `mixxx-appliance-live` in `/opt/mixxx-live`; `mixxx-kiosk use stock` goes back. The
  skin, the mapping and the panel link have to work in both. They ask for `[Wax],present`, which is 1 here and does not exist
  there. (Ask for no other control of ours: a skin makes any control it names, so it would be there, at 0.)
- On the audio thread: no allocation, no lock, no log, no file. At most 0.1 ms a buffer on the Pi, both decks.
- Never write to a track: no beat grid, cue, loop or setting of the track that is loaded behind thru.
- What the DJ says about the beat is about what is heard. Under a loop that is the loop, and the record too if it is in time with
  it (the same tempo, within 0.1 of a beat). If not, the record's own count is forgotten, and it goes on with the loop's
  when it takes over.
- Mixxx is compiled with `-ffast-math`: no NaN or infinity as a signal.

## What must not go wrong

Each has its test in `waxdeck_test.cpp`, `waxloop_test.cpp`, `waxgrid_test.cpp` or `waxpeaks_test.cpp`.

1. The needle is lifted or the record changed under a loop: the loop plays on; letting go ends in silence or the new
   record, without a bang. It does not grow past where the needle was lifted, and neither the lift nor the silence after it
   goes round in it.
2. Loop pressed without a sure tempo or with the needle up, or SHIFT + loop before enough was heard: refused visibly, the
   sound untouched. The tempo of the record before is not a tempo.
3. Thru switched off, or the input lost, while looping: the loop ends and the deck is an ordinary deck again.
4. The pitch slider moved while looping: more than 1 % of bending would be heard, so then the loop echoes out instead.
5. Nothing ticks or swells: every way in, round and out is faded, the echo's too, and a fade is as loud as its two sides.
   For that it goes by how much the two have been alike in the last 25 ms: two bars are, in the kick, and are not in the
   quiet before it. (On 24 of the owner's tracks, 259 fades over one beat: with one look before the fade, 40 were for a
   moment more than 2 dB louder than both sides; like this, none.) Pressing again in the middle of any of it does what it
   says, once, and is not lost.
6. The lights, the picture and the bar line it goes back on count the same, whatever is said about the beat meanwhile, also
   while the loop fills or is let go.
7. Any buffer size from 128 to 2048 frames. A press is about what was heard then, one or two buffers ago.

It is made for 48 kHz, which is what the box runs at. At 44.1 kHz it works, but the detector hears tempos from 69 to 138 only
(not 75 to 150), and a change of the rate has the picture's filters worked out on the audio thread.

The picture is made from the sound as it comes in. A lane switched on under a loop therefore has nothing to show of that loop,
only of the record under it and of the next one.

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
| `[ChannelN],wax_apart` | ms the loop is ahead of the record; 0 while the record's beat is not known |

## What the grid believes

The detector's beat is a few milliseconds loose. In 115 minutes of the owner's music it changed its mind 52 times; 48 of
those lasted 3 s or more, and 40 of the 48 were a quarter or half a beat, to within 0.04. So (`waxgrid.cpp`, everything in beats
of the detector's own):

- **Nobody has said anything:** a small error is eased in, and any other place is taken after 3 s.
- **The DJ has, or a loop runs:** a quarter or half a beat off is its mistake, and ignored. An odd place that stays for 8 s means
  that a hand has moved the record, and is taken. Another tempo is not believed for 20 s.
- **Open:** for the first 20 s of a beat it is believed as if nobody had said anything, also under a loop. Whatever the DJ says
  ends that.
- **The needle is up** after a quarter of a second below −60 dBFS. Then everything is forgotten, tempo, place and count, and the
  detector rests; from the frame where the needle is down again a new one listens. What was before that is not looped any more.
  To let the old detector find out by itself was tried first, and is why it is like this: it stands by a tempo through 3 s of
  silence and up to 30 s of music that does not fit it. (`djmt1_beats_hint` with the old tempo would save 2 s of the 7 when the
  same record goes on. What it does to another record has not been tried.)
- **A hot cue before there is a beat** is remembered for 20 s. When the beat is found, or found again at another tempo, the count
  starts from where it was pressed, as if it were pressed then. Until somebody counts, a loop's first beat is the one.
- **A hot cue** more than 0.15 beats off ours says that one of us is wrong:
  - within 0.1 of the detector's beat: the detector is right, at once.
  - else, more than 0.35 off, so between two of our beats: nobody slips that far. We are half a beat over, and move, at once.
  - else, about a quarter off: it may be a slip. Pressed there twice within 20 s, we move by a quarter.
  - and if the detector comes to the place that was pressed within 20 s, it is believed after 3 s; anywhere else, no more than
    before.

  A loop's beats come from the record's, so they move along. Those of a loop that is no longer in time with the record move by
  half a beat only, by themselves.
- **Half or double tempo** (SHIFT + hot cue 2 or 3): the beat that was counted last stays a beat and keeps its number, so one can
  tap 1, 2, 3, 4 along with the record and put the tempo right afterwards. If nobody has counted, the one stays the one. A loop
  that is in time keeps the length of its beats, and has its ones where the record now has them.
- **A moved pitch fader**, at once or ridden slowly, shows as a change of period. The beats since then are made up for from
  4.3 s back, or from when a hot cue or the half beat last put them right (not from a nudge of 2 ms), and the detector's own beats
  are left out for 3.5 s, until it has caught up.
- More than 15 % off is another record. 20 s without a tempo, or no music, and the grid starts again.

The seconds in which the grid was off the beat, on 81 songs with the real detector and everything else simulated, before the
needle and the odd places were looked at, and now:

| | before | now |
|---|---|---|
| left alone, counted / under a loop | 5.5 / 6.0 % | 4.4 / 2.9 % |
| pushed by 0.12 to 0.63 of a beat, from 5 s after | 41 to 98 % | 12 to 24 % |
| needle up for 1.8 s, down 0.31 to 0.75 of a beat over | 94 to 100 % | 7 to 8 %, and no beat for 8 to 9 % |
| the same, but down in time (nothing to notice) | 4.0 % | 5.8 %, and no beat for 8.6 % |

"Off the beat" here means away from where the detector has the beat for most of that song. Against Mixxx's own beat grids that
is the wrong place in 13 of the 81: half a beat over in 8, a quarter in 2, 0.12 to 0.16 of a beat in 3. The grid cannot know;
the DJ hears it. With hot cue 1 pressed on the beat, 30 ms loose, this many were right:

| the detector is over by | songs | after one press, before / now | after four |
|---|---|---|---|
| half a beat | 8 | 0 / 6 | 0 / 5 |
| a quarter | 2 | 0 / 0 | 0 / 2 |
| nothing | 68 | 66 / 67 | 68 / 68 |

The two that one press does not put right are "Dark Lady", where the detector wanders between three places, and "Dancing Queen",
0.36 over and played by hand. The third after four presses is "Mwaki": two of them in a row came 65 and 45 ms late.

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
