# The live loop: looping a record that is playing

On thru, press the loop button and the record goes on as a loop of 1 to 16 beats, snapped to the
beat. Its waveform flows by above the other deck's, with the loop lit up in it. Other tracks SYNC to
the loop. Let go of it and it blends back into the record.

The owner's idea of 23 December 2026, built on the 24th. **Tested on a Mac only**, with recordings and
with the whole Mixxx on a virtual screen. It has not been on the box, and nobody has listened to it yet:
see [Not known yet](#not-known-yet). How it is made: [live-loop-build.md](live-loop-build.md).

![A record on thru above a track: filling, looping twice, leaving, and back](live-loop/states.png)

## Playing it

With thru on and a record playing:

| On the mixer | |
|---|---|
| AUTO LOOP, turn | how many beats: 1, 2, 4, 8 or 16. A running loop changes with it |
| AUTO LOOP, push | loop from here: starts at the nearest beat, is heard while it fills, then repeats. **Push again: back to the record** at the end of the bar |
| SHIFT + push | loop the beats that just played, at once. While it loops: back on the next beat |
| hot cue 1 to 4 | "this beat is the 1" (or 2, 3, 4). Their lights count along |
| SHIFT + hot cue 1, 2, 3 | the count is half a beat over (once more: back again); the tempo should be half; double |
| SHIFT + AUTO LOOP, turn | the beat 2 ms earlier or later a step |
| SHIFT + CH CUE (TAP) | listen for the tempo again |

The panel has the same on the deck: the count where the hot cues are, then **loop**, **last**, and
**− 4 +**. The loop button says what is going on: *filling*, *looping*, *leaving*, or *no beat* if it was
pressed before there was a sure tempo. Then nothing happens to the sound; wait until the count runs.

- **The count starts on the wrong beat** three times out of four, because the detector hears beats, not bars. Press
  hot cue 1 on the one, or tap 1, 2, 3, 4 along with it. It stays right from then on, also through a loop, until the needle is
  lifted. Pressed before the count runs, it is remembered, and the count starts from it. If nothing was pressed, a loop's first
  beat counts as the one.
- **If the lights run at half or twice the speed,** put the tempo right with SHIFT + hot cue 3 or 2, before or after counting: the
  beat you tapped last keeps its number.
- **If the lights change between the beats,** the detector is half a beat over. In 8 of 81 songs it was, from start to finish.
  Press hot cue 1 on the one all the same: pressed between two of its beats, it takes yours at once. That put 6 of the 8 right.
  About a quarter of a beat over (2 of 81) it has to be told twice, because one press could be a slip.
- **While a loop plays,** the hot cues and SHIFT + AUTO LOOP are about what you hear, the loop. They count for the record too if
  the two are in time. If they are not, because you have changed the record, say its one once it is back. Half and double
  tempo change the record's beats; the loop keeps its own length and lights until it is over.
- **After the needle was up it is another record,** wherever it comes down: the count goes dark and starts anew once the tempo is
  known. Half of the songs take 7 s for that, nine out of ten at most 18 s. Until then the loop button says *no beat*. A record
  that a hand has held still for a quarter of a second or more is the same to it: all it hears is that nothing comes.
- **Lift the needle under a loop** and the loop plays on. It cannot be made longer than what was heard before, and if the lift
  itself got into it, it is cut to half its beats. A loop that was still filling is dropped. If you let go before the next record's
  count runs, that record comes in with the echo at the end of the loop's bar, wherever its own beat is.
- **After moving the pitch fader, wait 5 s** before you loop or press a hot cue. The new tempo is heard about 4 s late, and a loop
  pushed sooner has the old length.
- **After a push on the record by hand** the beat has to find its place again. Tried on 81 songs: after 12 s three out of four were
  right, and about one in ten was still wrong a minute later. A hot cue pressed on the beat puts it right sooner, and says which
  beat it is.
- **The waveform:** "now" is in the middle, as in a track's, so the record's beats stand above the other deck's.
  To the right there is only what can be known: faint dashed lines where its next beats should be, with bar
  numbers. While a loop runs it takes the upper two thirds, and the record goes on as a thin strip under it. If
  the beats of the two are in line, it is a good moment to go back.
- **SYNC** (options > records > **vinyl sync** on): hold SYNC on the other deck and its track follows the record,
  and the loop while there is one. When the loop is let go, the track stays with the record. When you change the record, the
  track plays on at its own tempo; to follow the new one, switch SYNC off and on again.
- **The track that is loaded on the deck is never touched**: no cue, loop or grid of it changes.

## Switching it off

Each part has a switch on the options page, and all of them take effect at once:

![The options page](live-loop/options.png)

| Switch | Off means |
|---|---|
| records > **record tools** | none of it: thru is what it was before, to the sample. A loop that is playing gives way to the record at once |
| records > **live loop** | the loop knob and buttons do nothing on thru, as before |
| records > **beat count** | the same for the hot cue pads, and no count on the deck |
| record waveform > **waveform** | the lane is empty, as before |
| record waveform > **beats ahead** | no dashed lines to the right of "now" |
| records > **loop exit** | how it goes back: *echo* (the loop rings out), *fade* (over one beat), or *cut* |

**All the way back** to the Mixxx that was on the box, from the Mac:

```sh
export PI=griz@djm-t1.local             # unless ~/.ssh/config has a djm-t1
pc/deploy-extras.sh stock
```

That one was never replaced: the two are installed side by side, with the same settings and library. If the
new one crashes twice in a session, the box goes back to the old one by itself. The skin, the mapping and the
panel link stay, and do in the old Mixxx what they did before. So do any newer Debian libraries that came with the package.
`sudo apt remove mixxx-appliance-live` on the Pi takes the new one off for good.

## Putting it on the box

From the branch `live-loop` of this repository, after `git submodule update --init`:

```sh
pc/build/mac-mixxx.sh image             # once: the container to build in
pc/build/mac-mixxx.sh deb               # the package, in ../appliance-debs
export PI=griz@djm-t1.local             # unless ~/.ssh/config has a djm-t1
pc/deploy-extras.sh live-loop           # Mixxx, kiosk, skin, mapping, detector, panel link
```

The first two are needed only after a change to Mixxx: the package that goes with this branch is
`mixxx-appliance-live_2.7.0~live202612251631+g99ce41a8_arm64.deb`.

The box needs internet for that, once. Then restart the Pi, because the kiosk itself has changed. After that `mixxx-kiosk use live` and `use stock`
on the Pi switch between the two in about 15 seconds ([pi/kiosk](../pi/kiosk/README.md)).

**The first time, in this order:** a record on thru, with nothing pressed. Does it sound as ever, and does
the panel run as smoothly as before? Then the count, then a loop of 4 with the volume low, then letting go,
then 8 and 16, then SHIFT. SYNC last; **track later** on the options page may have to be set by ear.

## How well it works

- **The join.** 1320 loops from 88 of the owner's tracks, made to sound like vinyl (pitch off by up to 3 %, wow,
  noise, crackle), and 62 from 25 s of a real record:

  | | cut on the beat numbers | as built |
  |---|---|---|
  | starts inside a drum hit | 59 % (real record 61 %) | 0 % |
  | click of more than 6 dB in the treble | 5 % (real record 35 %) | 0 % |
  | length off, 4 / 8 / 16 beats, median | 0.3 / 0.5 / 1.0 ms | the same |

- **In the whole program** a breakbeat at 128.00 looped every 89,995 frames, which is 128.007 bpm; every round was
  the same as the first, and before and after the loop the record came through unchanged.
- **The tempo** is right for about nine tenths of the time and has no reading for most of the rest; breakbeats
  do as well as the others ([panel link](../pi/panel-link/README.md)). For the first 15 to 30 s of a broken beat it can
  be wrong: have a look whether the dashed lines and the hits agree before looping.
- **SYNC** keeps a track within about 5 ms of the record (9 at worst, on four songs), and stays there when a loop starts and
  ends. After the pitch fader was moved the tempo has to be heard anew: after a quick 3 % the two were up to 114 ms apart, and
  within 5 ms again 13 s later. Measured in Mixxx's engine; the sound card, the mixer and the needle come on top.
- **Another record.** The needle was moved 217 times between 24 of the owner's tracks, and a loop of 4 pushed 1 to 25 s after each.
  Not one had the wrong length: in the first 6 s all were refused, after 8 s 4 in 10, after 15 s 2 in 10, after 25 s none. Hot
  cue 1 pressed on a beat within about 4 s of the needle coming down counted from that beat in 204 of 204.
- **What it costs:** about 0.01 ms of every 5.3 ms audio buffer for two decks (timed on the Mac and scaled to
  the Pi), 1.1 % of a core for finding the beat, and 17 MB a deck.

## Not known yet

- **How it sounds.** The numbers above are not ears.
- Whether the Pi's graphics keep up with the extra lane. If the panel stutters: record waveform > waveform, off.
- A whole evening of it, with scratching, needle drops and mixing in between.
- A record changed by hand while a loop plays. In the tests it works: the loop goes on, and letting go leads into the new
  record, on its beat if the tempos are near, else with an echo. But there the needle is a file that stops and starts.
- Whether the box notices that the needle is up: that is less than −60 dB for a quarter of a second. Its inputs measured
  −83 dB with nothing playing. And whether it thinks so when it is not: a full stop in the music as quiet as that would start the
  count anew. In the one recording there is of a real record, the quietest quarter of a second was −34 dB.

## Why it is the way it is

- **A plain push starts from here**, SHIFT + push takes what just played (the owner's choice).
- **It starts at the quietest moment 2 to 12 ms before the hit** that belongs to the beat, is whole beats long at the
  tempo heard, and its last 8 ms fade into what came before its start. So the join is the record's own way
  into that hit. Without a hit to protect (a pad, a voice) the fade is 40 ms. Matching the sound to find the length was
  tried and dropped: no better than the tempo, and once 14 ms wrong.
- **Going back** happens on a bar line. The loop is bent by at most 1 % to meet the record's beat there. If they are too
  far apart for that, the loop rings out as an echo and the record comes in on one of its own beats.
- **The beat is held** while a loop runs, or once a hot cue was pressed. The detector changes its mind about every two
  minutes, mostly by a quarter or half a beat, and a record does not do that: so then it is not believed. Any other place
  it stays at for 8 s means that a hand has moved the record. A push of exactly a quarter or half a beat therefore goes
  unnoticed, until a hot cue is pressed. A moved pitch fader is always believed.
- **After the needle was up nothing is kept.** At first the old tempo stood until the detector had noticed the new one by itself.
  Then a loop pushed one second after a change of record was out of time in 214 of 217 tries, and after 15 s still in 68.
- **No guess at the coming music** (the owner agreed). Copying what played a few bars ago into the empty half was measured
  on 103 tracks (17,176 bars): two bars back looks right for 43 % of bars and clearly wrong for 19 %, four bars
  back 43 % and 26 %. It would be wrong just where the music changes.
- **The bar numbers move with the beats** in every lane. The loop keeps its own number and the record counts on, so
  one sees where in the phrase one would come back in.
- In the *two columns* layout it is the same, standing up: the beats line up across, and the record's strip is to the
  left of the loop.

## Later

- Keep a loop: send it to a sampler, with a beat grid of its own.
- A way to loop without a tempo: once for in, once for out, and take the tempo from that.
