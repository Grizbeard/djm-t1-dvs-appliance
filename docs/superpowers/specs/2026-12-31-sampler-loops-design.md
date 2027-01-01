# Loops of the record that wait in the sampler pads

Design, 31 December 2026. Nothing of this is built. It goes on from the [live loop](../../live-loop.md), which is on the box, and
from [how that is made](../../live-loop-build.md).

## Why

The owner plays records on thru and wants to collect pieces of them, to play later or on top of the same record. In their words:

> i want a way to maybe hold the sampler button and it snaps to the bars (starting on 1, ending on 4 when it's within half a bar).
> uses 4/8/16 based on the loop count - then i can play that later when needed (so it isnt on by default but its in there). proper
> beat aligned, proper sync, by default it plays when the bar is over too so i can play with loops from the current track. [...] still
> need the global way of resetting to the 1 bar, and clean ways to show which loops are loaded and an easy way to clear vs play vs solo
> (maybe solo comes later)

Today a loop gets into a sampler only by being played on the deck first and then thrown there, and it comes back on the nearest
beat, not on the next 1.

**It is good when** the owner can, with a record running and people listening, take four bars without anybody hearing it, see where they
are, and bring them in on the 1, all with one finger and without looking at a manual.

**Goals**

- Take 1, 2 or 4 bars of the record on thru, silently, snapped to the bar.
- Start them on the 1, stop them at the end of a bar.
- See at a glance what is in the eight pads and what each is doing.
- Empty a pad with one press.
- One button that says "this is the 1" for everything.

**Not now:** the parts (drums, bass, vocals, other) of a loop, split cue, solo, taking loops from a *track*, slicing a loop in a sampler,
effects on the samplers. Split cue and the parts come next, each with a design of its own.

**It must not become:** something that changes the sound of the record while a loop is taken; something that touches the track that is
loaded on a deck on thru; a pad that does something else than last time because of a setting one cannot see.

## What the DJ has

The pads are sampler pads after SELECT, once options > controller > "select: hot cues and" is on *sampler*. The left four (A1 to A4) belong
to deck 1, the right four (B1 to B4) to deck 2. The loop knob always stays the record's, and the number on it says how much a pad takes.

| The pad is | a press | SHIFT + press |
|---|---|---|
| **empty**, the deck is on thru | takes 4, 8 or 16 beats from the nearest 1, unheard | nothing |
| **taking** | that is enough: it ends with the nearest of 1, 2 or 4 bars | drops it |
| **ready** | starts on the next 1 | empties the pad |
| about to start | does not start | empties the pad |
| **playing** | stops at the end of the bar | stops at once and empties the pad |
| about to stop | stops at once | stops at once and empties the pad |

- **The nearest 1** is up to half a bar back or ahead. Pressed late, nothing is lost: the box remembers the last 43 seconds.
- **Has nobody said where the 1 is** since the needle came down, the press says it, as it does with the loop knob: the pad takes from the
  nearest beat, and from then on that beat is the 1. (Left to itself the count is on the wrong beat three times out of four.)
- **Pressed a little late,** up to a quarter of a beat after the 1, a pad starts at once and in step, without its first moment, and stops at
  once. Later than that it waits.
- **Several at once** is fine: pads can take one after the other and overlap, and they play together. To change from one to the other,
  press both; both changes happen on the same 1.
- **How loud:** as loud as the record was on that channel, by the mixer's trim and fader as far as the box knows them. If the fader was
  down, because the record was only in the headphones, as loud as it would be with the fader up. That stays with the loop, also when the
  box was off. SHIFT + AUTO LOOP turns the four of that side, as now.
- **No beat yet:** nothing is taken. The pad blinks three times and its field says *no beat*.
- **1 or 2 on the loop knob:** a pad takes that many beats, from the nearest beat.
- **The deck has a track, not thru:** an empty pad loads the track that is selected in the library, as now.
- **ACTIVE lit:** a full pad sounds for as long as it is held, at once, from its 1, on the nearest beat, as now.

**While the deck itself loops:** a tap on an empty pad hands the loop over and the record goes quiet, as now. Holding the pad for
0.4 s puts a silent copy into it, and the deck goes on. A tap on a pad that holds the very loop the deck is playing hands it over too:
otherwise it would be heard twice.

**CUE on thru says "this is the 1".** For the count and for the loop on the deck that is so already. New:

- **Loops of this record** in the pads, playing or waiting: only the name of their 1 changes. They were counted wrong in the same way. What
  is heard does not change, and nothing is cut again: such a loop goes round from the middle of a bar, but it starts on its 1.
- **A pad that is just taking** begins again from the right 1. The memory has it.
- **Loops from somewhere else that go along with this deck** move by whole beats, at once, so that their 1 is there.
- **Everything else** is left alone.

*Half a beat* (SHIFT + hot cue 1, or the panel) does the same with half beats.

**A track has a 1 too,** and it can be wrong: Mixxx takes the first beat for it. So that a loop comes in right over a track, SHIFT + ACTIVE
in hot cue mode, which does nothing today, says "this is the 1" for the track: its numbered bar lines move there. Pressed between two
lines, more than a third of a beat from both, the lines move by half a beat as well. That is saved with the track. On thru the button is
the same as CUE.

### What it looks like

![The strip along the bottom of the panel: eight fields, one per pad; below, four of them larger](2026-12-31-sampler-loops.png)

(The letters D B V O belong to the parts, which come later.)

| | the pad's light | its field in the strip |
|---|---|---|
| empty | dim | "empty" |
| taking | blinks fast | yellow frame, fills from left to right |
| ready | on | its waveform, how many bars |
| about to start, about to stop | blinks fast | "in 3", "in 2", "in 1" |
| playing | off for a moment on every beat | green frame, a line that runs through the waveform |

The strip is along the bottom, over the full width, 72 pixels high, where the tracks' overviews are now. A deck on thru has no overview,
so its half shows its four pads. A deck with a track keeps its overview, and only pads with something in them take some of its width. If the
overviews have been put somewhere else in the options, the strip is there for the pads alone. A touch on a field is a press on that pad.

## Who sets the beat

- **Whoever has been playing the longest and goes along with nobody** leads: a record with a count, a track, or a loop in a sampler. A
  loop that starts goes along with that one: its beat, now also its bar, and its tempo, or half or double.
- **The record goes off while a loop plays:** the loop plays on at the same tempo and leads from then on. Today it takes 8 seconds until
  others can go by it; a second pad that is pressed in that time starts out of step. That is put right with this.
- **The next record cannot be steered.** The DJ matches it to the loop with the pitch fader, as with any two records.
- **Nobody plays:** a loop starts at once, from its 1.
- **The end of a bar** is the leader's, or its own if nobody leads.

Where the 1 is: for a record, where the lights on the pads say it is; for a track, at the numbered bar lines of its waveform; for a loop,
on the beat that was the 1 when it was taken.

**On top of the record it came from** a loop has to be closer than that. The same kick twice, some milliseconds apart, sounds hollow, and the
beats of the detector are looser. The loop on the deck is therefore steered by its sound, against the record, to better than a
millisecond (`WaxMatch`). A pad that plays over its own record is steered the same way, and is compared before it starts, so that its first
hit is right. The aim: on the owner's machine-made records within 1 ms half of the time and within 2 ms nine times out of ten. That is
the first thing to try, on the bench. If it cannot be had, the owner hears both before the rest is built.

## What must not go wrong

1. While pads take, what is heard is the same to the last bit as without.
2. A loop taken by a pad is cut as well as one made on the deck: whole beats, the same join.
3. The needle goes up while a pad takes: it keeps 4, 2 or 1 whole bars, whichever have been heard; less than one is dropped.
4. A quiet place in the music does not end it. If the beat itself is lost, because another track has begun, it is dropped, and its field says
   so. A short loop can be done before anybody knows that; then it has both tracks in it, and the DJ empties the pad.
5. A press never makes anything louder than the record was with its fader up, and nothing starts by itself.
6. No file, no room on the card, no free sampler: the pad blinks three times, its field says why, and the record plays on.
7. The box is switched off the clean way: the loops are in their pads the next time, as loud as they were.
8. On the Pi: no dropout with one pad taking, four playing and both decks on.

## Ways to build it

**How a pad takes**

- *A loop of its own that nobody hears.* The deck's loop is one class (`WaxLoop`) that fills from the record's memory. Every pad gets another
  one of it, muted, and hands its sound to the same worker, file and sampler as a throw does. Same cut, tested already. Costs memory: 11 MB
  a pad, of the 3.3 GB that are free on the box.
- *The deck's own loop, unheard, and thrown.* Least code. But a deck has one loop: nobody could loop while a pad takes, or take twice.
- *Cut it out of the memory afterwards.* No work in the audio thread, but a second way to find the join, with faults of its own.

**When it starts**

- *Wait for the 1.* What the owner asked for ("when the bar is over").
- *At once, on the nearest beat.* As it is today. Quicker, but the bars do not line up. That is what ACTIVE is for.

**Where one sees it**

- *The strip along the bottom*: always there on the decks page, eight fields that are big enough to touch.
- *On the deck, in place of the hot cue row*: near the pads' numbers, but only one deck's, and no room for a waveform.
- *The browse page*, where the sample slots are now: not to be seen while mixing.

**Picked:** the first of each. The owner said yes to the behaviour and to the drawing on 31 December ("That all sounds good"). How a pad
takes is the builder's call.

## What is decided, and by whom

The owner: 4, 8 or 16 beats by the loop knob; from the nearest 1; silent until wanted; starts when the bar is over; stops at the end of
one; SHIFT + pad empties; CUE is the 1 for everything; the loop knob stays with the record; fields in the strip; solo later; every
feature can be switched off.

Mine, to be corrected while reading:

1. A second press while taking means "that is enough", not "cancel". It comes closest to letting go of a held button.
2. If nobody has said where the 1 is, the pad's press says it.
3. A quarter of a beat of grace after the 1.
4. Pads add up. None stops another.
5. SHIFT + ACTIVE in hot cue mode says where a *track's* 1 is, and saves that with the track.
6. SHIFT + a playing pad no longer moves it by half a beat, because SHIFT + pad empties. Put the deck right instead (*half a beat* on
   thru, SHIFT + ACTIVE for a track), and the loops go along.
7. A loop that was taken with the fader down plays as loud as with the fader up.
8. Emptying a pad does not delete the loop. It stays in the library under "Live loops" and can be loaded again, as the thrown ones do now.
   One of 16 beats is about 2.5 MB, and there is room for thousands. Nothing is deleted by itself. The parts, which are bigger, get a rule of
   their own.
9. If more loops at another tempo play than the Pi can carry with key lock, the next one plays without: in time, but higher or lower, like a
   record on the pitch fader. Timed on the box: that is the seventh, and no more than two of them begin with the same buffer.

## For the builder

- One switch, `[Wax],take`, options > records, on by default. Off, the pads do what they did before. Three things stay whatever it says: a loop
  that goes along with a deck jumps by whole beats when the 1 of that deck is said anew, it leads from the moment on which its leader is gone, and how
  loud it is goes with its file.
- The engine decides when something starts and stops, not the mapping: a script is too late by milliseconds. The mapping and the skin tell
  it which pad was pressed and show what it says. So a pad has a state that both can read, and one control to press.
- `WaxPace::Beat` has a tempo and a place within the beat. It needs the place within the bar, or "unknown", from all three kinds of
  leader: `WaxGrid::count()` for a record, the grid's first marker for a track (as `waveformrenderbeat` draws it, patch 0016), and
  the loop's one (its track's main cue) for a loop.
- "Of this record" means: from this deck since the needle came down last.
- `WaxLoop::recordEnds()` drops a loop that is still filling. For a pad it has to keep the whole bars instead.
- A sampler is 1.35 ms ahead of the decks (their EQ, `live-loop-build.md`). Over its own record that has to be made up for.
- Key lock, estimated from the Mac: four loops at once take 3 ms of every 5.3 on the Pi. Time it there early, and set the limit by it.
- A loop's level has to be kept with its track. Today it is only in the sampler's volume knob.
- A tap and a hold of an empty pad begin the same way: the file is made at the press, so that a throw is no slower than today.
- The mapping is generated (`tools/mapping-studio`), with a harness that runs it. The skin is Terminal-wide.
- Tested like the live loop: the engine against drum patterns with known beats and against the owner's recordings, the pads in the
  harness, pictures of the strip in all four colour schemes, then on the box with a record.
- The manual (its page 6 is the card for the pads) and `docs/live-loop.md` change with it.
