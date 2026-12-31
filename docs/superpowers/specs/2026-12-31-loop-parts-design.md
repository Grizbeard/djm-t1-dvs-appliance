# The parts of a sampled loop: drums, bass, vocals, other

Short design, 31 December 2026. It goes on from the [sampler loops](2026-12-31-sampler-loops-design.md), whose pads it uses.

## Why

The owner, on the 31st: "backlog is a way of auto-parsing into stems too [...] turning on/off stems via a sub-step in the sampler or cue loop
menu [...] remove vocals / isolate bass / etc straight from the vinyl", and then: "this would be, right now at least, just for sampled loops
with clean ways to indicate it's ready (and likely clearing out later when we're done for space purposes, stems can be big)".

**It is good when** a loop that was taken from a record can lose its vocals, or be nothing but its bass, a quarter of a minute after it was
taken, without the box missing a beat meanwhile, and without anything to clean up.

**Not now:** the parts of a whole track or of the running record (it takes longer than the music lasts), a volume for each part, an effect
on one part, parts of one loop with parts of another as one pad.

## What the DJ has

- Every loop that gets into a pad is taken apart by itself, in the background. Its field shows the letters **D B V O**: dark while the box works
  on it, lit when they are ready. A letter that is struck out is a part that is off.
- **Hold the pad** (0.4 s): the four pads of that side are now that loop's drums, bass, vocals and other, and their fields say so in
  large letters. A light that is on is a part that is heard.
  - **A tap** turns a part off, or on again, at once: when the pad goes down, not when it comes up.
  - **Held for longer**, it is off (or on) for as long as the finger stays: a cut by hand.
  - **SHIFT + pad**: only this part. Once more: all of them.
- **Back to the loops:** ACTIVE on the mixer, or a touch on the loop's name at the left of the strip. (SELECT leads to the hot cues, as ever, and
  once more to the loops: the mixer itself changes what the pads are with each press of it, and does not say to what.) What was turned off stays off. It never
  goes back by itself: a pad that was "vocals" a moment ago must not start a loop because eight seconds have passed.
- A loop whose parts are ready starts and stops with a tap as before, but the tap counts when the finger comes up. So a hold never starts or stops
  anything, wherever in the bar it falls.
- All four on is the loop itself, bit for bit, and not the sum of its parts.
- **Emptying the pad deletes the parts.** The loop itself stays in the library. Loaded into a pad again, it is taken apart again.
- A switch, options > controller > "pads: loops, parts", the right one. Off: nothing is computed, and a hold does nothing.

## How

- **A program of its own does the work** (`pi/stems/djm-stems`, Python with onnxruntime), at the lowest priority, on two of the four cores, and gone from
  memory a minute after the last loop. The model is Demucs v4 (`htdemucs`), measured on the box this morning: 16 beats (7.5 s) in 13 s on two cores,
  1.1 GB of memory while it runs, no dropout, 53 °C.
- **It and Mixxx talk through files**, in a folder `.parts` inside the folder of the loops (hidden, or Mixxx would list the parts as tracks). `NAME` is the loop's file without `.wav`:

  | File | written by | |
  |---|---|---|
  | `NAME.want` | Mixxx | text: the full path of the loop's file |
  | `NAME.wav` | the program | ready: 48 kHz (or what the loop has), 24 bit, 6 channels: drums, bass, vocals, left and right each; as many frames as the loop's file, frame for frame |
  | `NAME.failed` | the program | text: why not |

  The program deletes `NAME.want` when either is there. If Mixxx deletes it first, nobody wants it any more: the program stops at the next chance and
  leaves nothing behind. Files appear under their names only when they are whole.
- **The loop's file** has 8192 frames of the loop's end before its start (`WaxRound::kBefore`), and then the loop. The parts have the same. What is
  separated is the loop in the round: it is fed with its own end before its start and its own start after its end, so that the parts join as the
  loop does.
- **"Other" is not stored:** it is the loop less the three. So nothing is ever lost, and all four together are the loop.
- **Mixxx plays the loop less what is off.** That is done where the player reads the file, frame for frame, before tempo and key lock. The parts are held in
  memory (9 MB for 8 s). Turned on or off, a part fades over 5 ms.

**Other ways, and why not:** Mixxx's own stem files need the track to be loaded anew, which stops a loop that plays, and work only on the decks.
Doing the work inside Mixxx would put a gigabyte and a second thread pool into the program that must not stumble. Another computer would be
quicker, but the box has to work alone.

## My calls

1. Every loop is taken apart without being asked. It costs nothing but some warmth, and it is ready when it is wanted.
2. The newest loop first: it is the one the DJ is thinking of.
3. The hold is 0.4 s, as with the copy of the deck's loop, and the four pads stay the parts until they are told otherwise: one hand can do it.
4. The files of the parts are deleted with the pad, not with the box: loops that wait in the pads over night keep theirs. After a start all parts
   are on.
5. ACTIVE leads back with one press. (Built like that on 31 December; this design had only SELECT for it, which takes two.)
6. Neither a hold nor a pause leads back. A hold on a part would be heard, and a pause would change under the DJ's fingers what a pad does.
