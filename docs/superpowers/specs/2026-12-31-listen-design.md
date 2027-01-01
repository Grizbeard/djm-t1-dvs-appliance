# Hearing a pad in the headphones alone

Short design, 31 December 2026.

## Why

The owner, on the 31st: "I'm imagining a way to listen to the sampler in my headphones so I can remember what they are. Maybe I could hold the cue
button while playing it". And: "The cue I was talking about is the headphone cue".

**It is good when** holding the headphone CUE and pressing a pad is all there is to it, the room never hears any of it, and the DJ hears the loop as
it would be in the room: in time, in the bar, as loud.

**Not now:** a part of a loop (only the vocals) in the headphones while the room hears the others, two pads at once, a button for it on the screen.

## Ways to do it

The headphones of this mixer take CH 1, CH 2 and the master (manual, p. 31). The samplers come in on USB 5/6, after the channels, so they are always
in the room as well.

| | For | Against |
|---|---|---|
| **The loop takes the deck's place on a channel whose fader is down** (picked, 31 December) | nothing to buy, the mixer's own CUE, the knobs and the level of the headphones | needs a channel with its fader down, and the box has to know that it is |
| The microphone channel (the owner's question) | a fader of its own | it has no CUE: it goes to the master, and the headphones can only have that with everything else in it |
| Headphones on the box, by a USB sound card | both faders can be up | a gadget, a cable, no headphone knobs |

## What the DJ does

1. Pull the fader of one channel all the way down (the next record's, most of the time), or have it there already.
2. Hold its headphone CUE. Every pad with something in it says **listen** in place of *ready* or *playing*.
   Press one: its loop plays in the headphones from that moment on, in the same place of the bar as the
   room. The channel's own deck is quiet there meanwhile; whatever it plays goes on.
3. Another pad: that one instead. The same pad again: quiet. Let go of CUE: quiet, and the deck is back.

The mixer's own CUE goes on or off with the same press. If its lamp goes out, press it once more and hold it then.

A loop that the room hears already is heard in the headphones too, alone, and the room does not notice. A pad that is held opens its loop's parts as
ever, and what is turned off there is off in the headphones too: so a loop can be made ready before anybody hears it.

On the pad's field it says **listening**, and its lamp flashes shortly on the beat. For a loop that the room hears it is the other way round, lit and
off shortly on the beat; if the DJ has that one in the headphones as well, it is lit and says *listening*. If it cannot be, the fields say why as soon as CUE is held: **fader up**, or **fader?** when the mixer has not said yet
where that fader is (its MIDI button has to be lit; then move the fader once). If they still say *ready* while CUE is held, the box does not know
that it is, and a press is for the room. So nobody has to find that out by trying. The words change after 0.3 s: whoever only taps CUE, for the
mixer, sees nothing of it.

## Rules

- **Only with CH 1 and CH 2 lit in the mixer's MIDI section.** It sends neither its faders nor its two CUE buttons without (manual, p. 23), so then
  nobody knows that CUE is held, and the pad plays in the room. One can see it: the pads do not say *listen*.
- **Only with the fader all the way down**: the mixer has said 0. Once it says anything else the loop fades out with the next buffer.
- **Never in the room:** as long as it plays for the DJ alone, the sampler is not in what goes to USB 5/6, from its first buffer to its last.
- **In time:** it goes along with what the room hears, like every loop, but nobody goes along with it.
- **As loud as it would be in the room:** TRIM of that channel would make it louder in the headphones, so that much is taken off.
- With split cue on, the loop is on the left ear instead of the deck, and the room stays on the right one.
- An empty pad, and one that is just taking a loop, do nothing. SHIFT + pad empties it, as ever.
- `[Wax],listen` turns all of it off (options > controller > **cue: pads**): then CUE and the pads have nothing to do with each other, as before.

## How

`[ChannelN],wax_listen` is 1 while the CUE of that channel is held; the mapping writes it. `WaxListen` (one for all) knows which sampler the DJ listens
to and on which deck, and whether that may be. The sampler's button asks it before every buffer, and starts and stops the sampler: at once, but in the
bar (`WaxEncore::startOnOne` without the waiting). `EngineMixer` leaves a sampler that is for the DJ alone out of the bus, and `WaxSplit` puts it in
the deck's place.

## To be measured at the mixer

- Whether the CUE buttons say when they are let go of (NOTE 47 and 48, velocity 0). The effect buttons do: a favourite of the library is stored by
  holding one for a second, and that worked on the box. If these two only say that they were pressed, "held" becomes "pressed within the last
  second", and the loop ends with the next press.
- Whether a channel whose fader says 0 is really silent in the room. Split cue needs the same.
