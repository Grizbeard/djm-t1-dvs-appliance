# Idea: looping a record that is playing

The owner's idea of 23 December 2026, to come back to. **Being built since 24 December** on the branches `live-loop`: [live-loop-build.md](live-loop-build.md). On thru,
press the loop button and the record goes on as a loop of 4, 8 or 16 beats, snapped to the beat;
the record's waveform flows by with the loop lit up in it; other tracks and vocals SYNC to the loop;
and it lets go of the loop and blends back into the record.

## How it would play

On thru the loop button and the hot cue pads do nothing (the thru rule). Turning the loop knob
still sets the loop length, and SHIFT + push the beatjump length, which has no use there. So all
of them are free.

| Control | On thru |
|---|---|
| AUTO LOOP, turn | how many beats: 1, 2, 4, 8, 16 |
| AUTO LOOP, push | loop from here: starts at the nearest beat, plays on while it fills, then repeats |
| SHIFT + push | loop what just played: the last N beats, at once |
| push again | let go: back to the record at the end of a bar |
| hot cue pads 1-4 | count 1-2-3-4 with their lights; press one to say "this beat is that number" |

The owner's choice (24 December): **a plain push starts the loop from here**, SHIFT + push takes what just
played.

## The beat has to be right first

Mixxx has plenty for moving a **track's** grid (`beats_translate_curpos`, `_half`, `_earlier`,
`_later`, `beats_set_double` and more; in our build also `beats_downbeat_earlier` and `_later`).
All of them need a loaded track, so for a record this is ours to build. What can be wrong, and
the fix for each:

| Wrong | Fix |
|---|---|
| which beat is the one | press the pad on the one: the count starts there |
| the lamp is between the beats | shift half a beat |
| half or double tempo (174 reads 87) | x2, /2 |
| slightly early or late | nudge a few ms, as "track later" does for SYNC |

`djmt1-bpm` finds the beat but not the bar, so the pads are needed for loops to start on the one.
None of this needs a new Mixxx, and SYNC to a record gains from it at once.

## What the lanes show

The owner's wish (24 December): the record's waveform should line up with the other deck's, and stay in
view next to the loop. So "now" is in the middle of the record's lane, as it is in a track's.

```
                already played        now       still to come
 deck 1  57 ▌▖▗▌▖▗▌▖▗▌▖▗ 58 ▌▖▗▌▖▗▌▖▗ │ ▌▖▗ 59 ▌▖▗▌▖▗▌▖▗▌▖▗      a track: known both ways
 loop     9 ▌▗▖▌▗▖▌▗▖▌▗▖  9 ▌▗▖▌▗▖▌▗▖ │ ▌▗▖  9 ▌▗▖▌▗▖▌▗▖▌▗▖      lit up; known both ways, as it repeats
 live     9 ▌▗▖▌▗▖▌▗▖▌▗▖ 10 ▌▗▖▌▗▖▌▗▖ │      11 ┆   ┆   ┆        the record: only the beats it expects
```

- **Lining up costs nothing extra.** Mixxx puts "now" at the same place in both lanes and draws a second
  equally wide in both, whatever a track's speed (`WaveformWidgetRenderer::onPreRender`: the zoom times the
  rate). Drawn in real time at the same zoom, the record's beats sit under the track's when the tempos match.
  This is for the *two rows* layout; in *two columns* the lanes are side by side.
- **Without a loop** the record has the whole lane. To the right of "now" there are only its **expected beats**: faint
  dashed lines with bar numbers, enough to see whether they will meet the other deck's. They can be switched
  off (options > records > expected beats, on to begin with).
- **No guess at the music** (the owner agreed, 24 December). Copying what played a few bars ago into the empty half
  looked tempting, so it was measured on 103 of the owner's tracks (17,176 bars): two bars back looks right for 43 %
  of bars and clearly wrong for 19 %, four bars back 43 % and 26 %. It would be wrong just where the music changes.
- **With a loop** the lane splits: the loop takes two thirds, lit up, and the record goes on in a strip under
  it. If their beats sit under each other, it is safe to go back; the strip can also say how far apart they are.
- **The bar numbers move with the beats** in every lane (Mixxx patch 0016 does this for tracks). The loop keeps
  its own number and the record counts on, so the DJ sees where in the phrase they would come back in.
- What is drawn has to be what is heard: the record leaves the mixer about 18 ms after it came in, 3 pixels
  at the usual zoom. It is the same offset as in SYNC to a record.

Mixxx can already draw a waveform that is still growing, as it does while it analyses a new track. But it takes the
sound and the beats from a track, and a record has neither, so both have to be fed to it.

## What it would cost the Pi

Very little. Timed on a Mac (24 December) with a throwaway program, for two decks, and scaled by a program that was
timed on both machines (`djmt1-bpm`: the Pi 5 takes 1.9 times as long): keeping the sound, the lane's peaks and playing
a loop take about 0.01 ms of every 5.3 ms audio buffer, working out the columns of three lanes about 0.01 ms of a picture's
16.7. Finding the beat costs what `djmt1-bpm` does, 1.1 % of a core for both decks. Memory: about 17 MB a deck, taken when
Mixxx starts. **Not measured: the drawing on the Pi's own graphics.**

## How it could be built, in this order

1. **The count** (detector, panel link, mapping): bars of four, the pads, the fixes above.
2. **Building Mixxx on the Mac.** The rest changes Mixxx itself, and its build was set up on the
   previous owner's PC. The Mac is arm64 like the Pi, so a Debian container should build it
   without cross-compiling. Not tried.
3. **The loop** (`EngineDeck::process`). On thru that function copies the input to the deck's output:
   one line, and everything after it (gain, effects, meters) applies to whatever is there. So:
   always keep the last half minute (about 12 MB a deck), and play from that instead of the input
   while a loop is on. No added delay for the record itself.
4. **The waveform**: the scrolling lane is empty on thru and says "Passthrough". Draw the same memory
   there, lined up with the other deck: see *What the lanes show*.
5. **The loop leads**: its length is exact, so SYNC follows it more tightly than it can follow a
   record. Same mechanism as SYNC to a record (`[InternalClock]`), with a better source.
6. **Letting go** (below).
7. Later: keep a loop by sending it to a sampler, with a beat grid of its own.

## The hard parts

- **A seam nobody hears, in time** (the owner: aware of the beat, no clipping, well timed). Tested on recordings on
  24 December: 1320 loops from 88 of the owner's tracks made to sound like vinyl (pitch off by up to 3 %, wow,
  noise, crackle), and 62 loops from 25 s of a real record.

  | | cut on the beat numbers | start in the quiet before the hit, 8 ms fade |
  |---|---|---|
  | starts inside a drum hit | 59 % (real record 61 %) | 0 % |
  | click of more than 6 dB in the treble | 5 % (real record 35 %) | 0 % |
  | length off, 4 / 8 / 16 beats, median | 0.3 / 0.5 / 1.0 ms | the same |

  So: the loop starts at the quietest moment 2 to 12 ms before the hit that belongs to the beat, its length is
  whole beats at the tempo heard, and its last 8 ms fade into what came before its start, so that the join is the
  record's own way into that hit. Without a hit to protect (a pad, a voice) the fade is 40 ms.
  **Matching the sound to find the length was tried and dropped:** no better than the tempo, and once 14 ms wrong.
- **Going back.** The record plays on underneath, and the detector goes on hearing it, because it listens
  before Mixxx. If the loop is let go after whole bars, the count still agrees with the record's. What is
  left is a small drift: run the loop up to 1 % fast or slow for its last bar, then fade across
  one beat, with an echo or filter tail on the loop to cover the change. If the two are too far apart,
  or the needle is up, echo out and cut.
- **No tempo, or a wrong one.** Without a sure beat the button should blink and do nothing rather than make a
  crooked loop. A way round it: press once for in, once for out, and take the tempo from that.
- **Changing the record under a loop.** The loop no longer needs the record, so the DJ could swap it while
  the loop plays and then blend into the new one. That needs the new record's tempo to be close, or the
  loop brought to it first. Not thought through yet.
- **It is live sound.** A fault here is heard by the room, unlike in the lights or the key hint. It needs its
  own tests on recorded audio before it meets a mixer.
