# Idea: looping a record that is playing

The owner's idea of 23 December 2026, to come back to. **Nothing of this is built.** On thru,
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

SHIFT + push may well become the usual one: the music is already recorded, so there is nothing to
wait for, and you have heard that the part is worth looping.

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
   there, with beat lines and the loop lit. It can only show what has played, so "now" sits at the
   right-hand edge.
5. **The loop leads**: its length is exact, so SYNC follows it more tightly than it can follow a
   record. Same mechanism as SYNC to a record (`[InternalClock]`), with a better source.
6. **Letting go** (below).
7. Later: keep a loop by sending it to a sampler, with a beat grid of its own.

## The hard parts

- **A seam nobody hears.** A record's speed wanders by about 0.2 %, some 4 ms over 4 beats at 120, and the
  detector's beats are only good to a few ms. So the tempo gives the rough length, and the exact one comes
  from the audio: compare the end with the beginning, pick the length where they match best, and
  crossfade a few ms.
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
