# Split cue on a mixer that has none

Short design, 31 December 2026.

## Why

The owner, on the 31st: "split cue would be nice but I'm not sure how to do it on this setup". And before that, about other ideas:
"Let's stay within the confines of the mixer for now."

**It is good when** the next record is in the left ear and what the room hears in the right one, in time with each other to the sample, without
another cable or gadget, and when nobody but the DJ ever hears that.

**Not now:** a split for more than two channels, another sound card for the headphones, what the mixer's own knobs do to the record in the room
(the right ear hears it before them).

## Ways to do it

| | For | Against |
|---|---|---|
| **The channel itself carries the split while its fader is down** (picked, 31 December) | nothing to buy, the headphones stay in the mixer, both ears are the same path and so exactly in time | the box has to know that the fader is down |
| Headphones on the box, by a USB sound card | Mixxx can do that already, in stereo too | a gadget, a cable, no headphone knobs, and the mixer's cue buttons only by way of MIDI |
| The mixer | | it plays the same into both ears (manual, p. 18 and 31) |

Every sound goes through the box before it gets to the mixer. A channel whose fader is all the way down is heard by nobody but the DJ, by its CUE
button. So for as long as it is down, its deck's output carries the deck itself on the left and what the room hears on the right, each in mono.
CUE on the mixer, HEADPHONES MIXING to the left: split cue.

## What the DJ does

1. Once: options > controller > *split cue* on. It is off to begin with. The buttons MIDI of CH 1 and CH 2 on the mixer have to be lit,
   or the mixer does not say where its faders are.
2. Pull the fader of the next record all the way down and press its CUE button. A second later the word **split** is lit at the top of its deck's
   column: left ear this deck, right ear the room. If it says **fader?** instead, the mixer has not said yet where the fader is: is the MIDI button
   lit? Then move the fader once.
3. Open the fader: from the first step of it the deck has its own stereo again.
4. To hear the next record in both ears, tap **split** (it then says *stereo*); another tap brings it back. It is back by itself after the fader has
   been up.

## Rules

- **Down** means that the mixer has said 0, and nothing else for a second. A record that is scratched with the fader does not get there. What the
  mixer has not said since the start of Mixxx is not known, and then there is no split.
- **What the room hears:** the other deck, unless its fader is known to be down, and the samplers (USB 5/6, which come after the faders).
- **If the room hears nothing** (10 s below -50 dB), the deck has both ears: a record that one listens to before the first guest is there is in stereo.
- It begins with a fade of 10 ms and ends with one of 5 ms. From the fader's first step to the mixer's ear it takes about 20 ms: a buffer of the sound
  card, and what the mixer's message needs. At that point the fader has hardly opened.
- Tempo, waveforms, loops, radio, lights and the box's own meters go by the deck's own sound, not by the split.

## What can go wrong

- **The MIDI button of the channel is switched off while the fader is down.** Then the box does not hear that the fader opens, and the room gets the
  split. The word *split* on the screen shows it, a tap ends it. That is why it is off to begin with.
- **The mapping stops or starts again** (Mixxx goes down, a controller is set up anew): then it says that nobody knows where the faders are, and nothing is split
  until the mixer has spoken of that fader once more.
- The mixer's EQ and TRIM of the channel work on both ears, because both go through that channel. With its bass killed, the room's bass is missing in the
  right ear as well.
- The mixer's meter of that channel shows both sides, not the deck alone.
- With both CUE buttons lit, the other deck is in both ears as well.

**Later**, either of these would do away with the first of them:

- The mixer mirrors its controls on a second USB pipe (HID, djm-t1-linux `docs/hid-analysis.md`), which the bridge reads already and throws away.
  Whether it tells the faders there with the MIDI buttons off is not known. One recording at the mixer, with every control moved once, answers it.
- The mixer sends its master back to the box (REC OUT, USB 5/6). The box could listen there for whether the deck is in it. Then the crossfader would do
  as well.

## How

`WaxSplit` in Mixxx's engine, after everything else has used the decks' sound. It reads `[ChannelN],wax_mixer_fader`, which the mapping
writes. Controls: `[Wax],split` (the switch, kept), `[ChannelN],wax_can_split` (1: the fader is down and the room hears something; 2: the switch is on
and the mixer has not said where the fader is; else 0), `[ChannelN],wax_split` (1 while it is split; a button, and to press it is the tap).

**Measured** with the whole program, two records on thru and the fader by MIDI (31 December): split 1.0 s after the fader is down; own stereo within 20 ms
of its first step; twelve cuts of 0.15 s: never split. While it is split, the left side is the deck and the right one the other deck's output, frame by
frame, to the last bit that a float has.

## My calls

1. Always the left ear for the deck that is being cued, whichever deck it is.
2. Off to begin with, unlike the other new things: it is the only one that changes what a channel sends to the mixer without a button being pressed for it.
3. A second of patience, and ten for the silence.
4. The switch and the word on the deck are on the screen only. The mixer has no button left for it.
