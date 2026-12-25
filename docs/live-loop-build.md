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
| Mixxx | `src/engine/wax/`: `WaxHistory` (the memory), `WaxTracker` (the thread), `WaxMatch` (compares the record with its loop, on that thread), `WaxGrid` (beat and count), `WaxLoop`, `WaxPeaks` and `WaxLane` (for the picture), `WaxDeck` (all of them, and the controls). `EngineDeck` calls it. `waveformrendererwax` draws the lane. Tests `src/test/wax*` |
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

Each has its test in `waxdeck_test.cpp`, `waxloop_test.cpp`, `waxmatch_test.cpp`, `waxgrid_test.cpp` or `waxpeaks_test.cpp`.

1. The needle is lifted or the record changed under a loop: the loop plays on; letting go ends in silence or the new
   record, without a bang. It does not grow past where the needle was lifted, and neither the lift nor the silence after it
   goes round in it.
2. Loop pressed without a sure tempo or with the needle up, or SHIFT + loop before enough was heard: refused visibly, the
   sound untouched. The tempo of the record before is not a tempo.
3. Thru switched off, or the input lost, while looping: the loop ends and the deck is an ordinary deck again.
4. The pitch slider moved while looping: more than 2 % of bending would be heard, so then the loop echoes out instead.
5. Nothing ticks or swells: every way in, round and out is faded, the echo's too, and a fade is as loud as its two sides.
   For that it goes by how much the two have been alike in the last 25 ms: two bars are, in the kick, and are not in the
   quiet before it. (On 24 of the owner's tracks, 259 fades over one beat: with one look before the fade, 40 were for a
   moment more than 2 dB louder than both sides; like this, none.) Pressing again in the middle of any of it does what it
   says, once, and is not lost.
6. The lights, the picture and the bar line it goes back on count the same, whatever is said about the beat meanwhile, also
   while the loop fills or is let go.
7. The loop is glued to a drummer and to nobody else: it does not follow a hand, another record, silence or a mistake, is
   never pulled (2 % at most, and no more than that in a second), and under a record as steady as a machine it is that record's
   own sound, sample by sample.
8. The lamp is green only if letting go at any moment would bring the record back in time.
9. Any buffer size from 128 to 2048 frames. A press is about what was heard then, one or two buffers ago.

It is made for 48 kHz, which is what the box runs at. At 44.1 kHz it works, but the detector hears tempos from 69 to 138 only
(not 75 to 150), and a change of the rate has the picture's filters worked out on the audio thread.

The picture is made from the sound as it comes in. A lane switched on under a loop therefore has nothing to show of that loop,
only of the record under it and of the next one.

## Controls

| Control | |
|---|---|
| `[Wax]` `enabled`, `loop`, `lane`, `expected_beats`, `pads` | the switches; kept by Mixxx; 1 to begin with |
| `[Wax],exit` | leaving a loop: 0 echo, 1 fade, 2 cut; kept |
| `[Wax],follow` | 1: the loop stays glued to the record; 0: it goes on as it was made; kept; 1 to begin with |
| `[Wax],present` | always 1 |
| `[ChannelN],wax_can_loop`, `wax_can_count` | 1 while the deck is on thru and the switches allow it: whose are the buttons? |
| `[ChannelN],wax_loop_size`, `wax_loop_halve`, `wax_loop_double` | 1, 2, 4, 8 or 16 beats; kept |
| `[ChannelN],wax_loop_from_here` | plain push: start; when looping: let go at the end of the bar |
| `[ChannelN],wax_loop_last` | SHIFT + push: the last beats at once; when looping: back on the next beat |
| `[ChannelN],wax_loop_state` | 0 off, 1 waiting or filling, 2 looping, 3 leaving, 4 refused (half a second) |
| `[ChannelN],wax_count`, `wax_bar` | 1 to 4 and the bar, of what is heard; 0 without a beat |
| `[ChannelN],wax_count_set`, `wax_count_set_1` to `_4` | the nearest beat is that one |
| `[ChannelN],wax_beats_half`, `_double`, `_halve`, `_nudge`, `_reset` | half a beat over; twice or half the tempo; ms; listen again |
| `[ChannelN],wax_bpm`, `wax_beat_distance` | tempo and place in the beat of what is heard (the loop's while looping, as fast as it is going) |
| `[ChannelN],wax_apart` | ms the loop is ahead of the record; 0 while the record's beat is not known |
| `[ChannelN],wax_in_line` | the lamp: 0 no loop is playing, 1 the record has no beat (it stands, or the needle is up), 2 it would not come back in time, 3 it would |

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
- **Under a loop somebody hears it better** than the detector: see the next section. For 2 s after `follow()` the detector is not
  asked at all, and for 9 s after `moved()` not about the place.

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

## How the loop stays with the record

The detector takes 12 s to notice that a hand has moved the record, and its beats are too loose to steer by. But under a loop
there is something better to compare the record with: the loop. So four times a second `WaxMatch`, on the tracker's thread, takes the
last second of the record and looks where its hits (how much louder it got within 8 ms, in three bands) come in the loop.

1. **About where?** Against the two bars before the loop closed, at every place within half a beat. No drummer is exact, so
   here a hit may be up to 16 ms early or late, the more the less it counts. What each look says is added up, so another place
   has to be the best one for two or three seconds.
2. **Exactly where?** Against the loop itself, within 24 ms of that place, to better than a millisecond.

It says that it is not sure if there was next to nothing to hear, if two places are about as good, or if the best one is at the edge of
those 24 ms. What is done with it, in `WaxLoop::correct()`, depends on how far that is from where the grid has the record:

| beats off | it is | |
|---|---|---|
| up to 0.04 | the drummer | `WaxGrid::follow()`: a fifth of it is believed at each look, and for every 10 ms the tempo changes by 0.025 % |
| up to 0.46 | a hand | `WaxGrid::moved()`: the grid is there at once |
| more | a doubt | there is music that sounds the same half a beat on. The lamp goes out, and nothing moves |

`WaxLoop::follow()` steers the loop by the grid, and only by its speed: as fast as the record, and faster or slower by what is
between the two over 1.2 s. Never more than 2 %, and changing by no more than 2 % in a second. Closer than 3 ms and 0.05 % is close
enough: then the speed is 1 and the samples are the record's own. Farther than 0.15 of a beat, at another tempo, in doubt, or when nobody has
been sure for 2 s, it goes on as fast as it was. `[Wax],follow` at 0 leaves the speed at 1; the grid and the lamp know as much as before.

**The lamp** is `WaxLoop::isInLine()`: whether `letGo()` would find a bar to meet the record on with no more than 2 % of
bending, now or at any moment until the next bar. That is up to 0.09 of a beat.

How long the lamp stayed green after something had happened to the record, on 81 songs with the real detector and everything else
simulated (half of the songs / nine in ten):

| | by the detector alone | now |
|---|---|---|
| pushed by 0.2 to 0.4 of a beat, loops of 1 to 16 | 12 / 17 s | 2.4 / 5.6 s |
| pushed by a quarter | for good in 68 of 81 | 2.6 / 6.1 s |
| pushed by half a beat | for good in 65 of 81 | 4.6 / 11.1 s |
| stopped by hand / needle up | 0.8 / 0.6 s | the same |
| pitch fader 3 % | 4.1 / 6.1 s | 3.4 / 6.1 s |
| pitch fader 1 % | 5.1 / 8.1 s | the loop follows; green, and rightly so, for 93 % of the next minute |
| left alone: green though more than 30 ms off | 1.1 to 1.4 % of the time | 1.3 to 1.5 %; 0 without the nine songs that drift by themselves |

Within 30 ms of a made-up drummer on the same songs (the tempo wanders by 0.5 %, 1.4 at most), without the glue and with it: loops of
4 beats 23 and 84 % of the time, 16 beats 17 and 74 %; with one half as wild 47 and 97 %. The real ones are in
[live-loop.md](live-loop.md#how-well-it-works). They were measured by comparing what was heard with the record afterwards, over 2 s at
a time; the machine-made songs by the clock, as their tempo is known. On those, the glue costs a little evenness: the speed is exactly 1 for
85 % of the time, and more than half a percent off for 1 % of it, once a minute.

Tried and left out:

- Moving the loop where it starts again, instead of its speed: once a round is too rare for a loop of 16, and a step of 20 ms is heard.
- Hits compared as sharp as they are, also in the first look: real drummers were in line for 83 % of the time instead of 88.
- Catching up in 0.6 s: on machine-made music a misreading of 3 ms was then heard as half a percent, 2.8 times a minute.
  In 2 s: drummers get away more often.
- Putting the lamp out when nobody has been sure for 1, 1.5, 2 or 3 s, always or only with a drummer who wanders: that costs two to four
  times as much green that is right as it saves green that is wrong.

## Building and trying it on a Mac

```sh
pc/build/mac-mixxx.sh image            # once
pc/build/mac-mixxx.sh build            # Mixxx and its tests
pc/build/mac-mixxx.sh test 'Wax*'      # these; without an argument all of Mixxx's
pc/build/mac-mixxx.sh deb              # the package
```

It works on the Mixxx checkout `../mixxx`, or `MIXXX=folder`. A Raspberry Pi 5 takes 1.9 times as long as an M5 for this
code (measured with `djmt1-bpm` on both).
