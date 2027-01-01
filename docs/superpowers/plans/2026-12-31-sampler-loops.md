# Sampler loops: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development or superpowers:executing-plans to implement
> this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** a sampler pad takes 4, 8 or 16 beats of the record on thru, unheard, and plays them from the next 1 to the end of a bar.

**Architecture:** the engine does all of it. Each pad has a silent `WaxLoop` of its own on its deck (`WaxTake`), handed over by the
existing `WaxThrow` and `WaxLoopLoader`. The sampler (`WaxSampler`, `WaxEncore`) starts and stops it on the leader's bar, and steers it by
its sound over its own record (`WaxTwin`). The mapping and the skin only say which pad was pressed and show what the engine says.

**Tech stack:** C++20, Qt 6, Mixxx 2.7 fork; gtest; mapping studio (Python, generated JavaScript, Node harness); Mixxx skin XML and QSS.

**Spec:** [the design](../specs/2026-12-31-sampler-loops-design.md), approved 31 December 2026.

## Global constraints

- `[Wax],take` off: everything is as it was on 31 December 2026. It is on by default, and needs `enabled` and `throw`.
- While pads take, what is heard is the same to the last bit.
- Nothing is allocated, locked or read from a file on the audio thread. Any buffer from 128 to 2048 frames.
- The track that is loaded on a deck on thru is never touched.
- Aim over its own record: within 1 ms half of the time and within 2 ms nine times out of ten.
- One Mixxx commit becomes one patch in `skin/patches/` (next number 0029) with a row in its README.
- Commits in the Mixxx fork carry "This text was written autonomously by an AI agent (Claude)."

## Review focus

1. **Presses that come fast:** down, up and down again within one buffer. None is lost, none counts twice (task 5).
2. **The slot changes under a pad:** the loop is ejected on the panel, or a track is dragged in, while the pad is about to start, takes, or is
   being stored. No start of something else, no pad that blinks for ever (tasks 5 and 8).
3. **The leader stops while a pad waits for its 1:** it starts at once, from its own 1, and does not wait for ever (task 2).
4. **No beat, and a beat that goes half way through:** refused or dropped with the reason, and the record plays on (task 4).
5. **`take` is switched off while pads take or play:** what takes is dropped, what plays plays on and can be stopped the old way (task 5).

## The interface

What the mapping and the skin may count on. All of it is per sampler or per deck, and present from Mixxx's start.

| Control | |
|---|---|
| `[Wax],take` | the switch; kept; 1 to begin with |
| `[SamplerN],wax_pad` | write 1 when the pad is pressed, 0 when it is let go of, whatever is in it |
| `[SamplerN],wax_pad_clear` | write 1: SHIFT + press |
| `[SamplerN],wax_pad_state` | 0 empty, 1 taking (or being stored, or a loop is on its way here), 2 ready, 3 about to start, 4 playing, 5 about to stop, 6 refused (0.72 s), 7 something that is no loop |
| `[SamplerN],wax_pad_why` | with 6: 1 no beat, 2 the beat was lost, 3 the needle went up too early, 4 it could not be kept |
| `[SamplerN],wax_pad_beats` | how many beats it has, or is to get; 0 without a loop |
| `[SamplerN],wax_pad_fill` | while taking: 0 to 1 |
| `[SamplerN],wax_pad_in` | about to start or stop: so many beats from now, counting down to 1; else 0 |
| `[SamplerN],wax_pad_lamp` | the pad's light, blinking and all: 1 on, 0 off |
| `[ChannelN],wax_can_take` | 1 while an empty pad of this deck takes from the record: on thru, and the switches allow it |
| `[ChannelN],wax_mixer_trim` | the mapping writes: what the channel's TRIM does, as a factor; 1 until it is known |
| `[ChannelN],wax_mixer_fader` | the mapping writes: what the channel's fader does, 0 to 1; -1 until it is known |
| `[ChannelN],beats_downbeat_here` | write 1: in the track on this deck the nearest beat is the first of a bar |
| `[ChannelN],beat_count` | of a track: which beat of its bar is playing, 1 to 4; 0 without beats |

An empty pad of a deck that is not on thru loads the library's selection, and a sample that is no loop starts and stops: the engine does both,
so that a touch and a pad are the same. The samplers 1 to 4 belong to deck 1, 5 to 8 to deck 2.

The lamp: 120 ms on and off while taking, about to start or to stop; on when ready; playing: off for the first fifth of every beat; refused:
three blinks; a sample: on, and blinking while it plays as now; empty: off.

## Files

In the Mixxx fork, `src/engine/wax/` if nothing else is said:

| File | |
|---|---|
| `waxpace.h/.cpp` | `Beat` gets `count`, `bar`, `said` |
| `waxencore.h/.cpp` | `Loop` gets `one`, `id`, `isOver`; start on the 1, end of the bar, lead at once, follow a new count |
| `waxcompany.h/.cpp` | `Member::isSourceOf()`, `Member::farther()`; the length of the next buffer |
| `waxdeckbeat.h/.cpp` | the count of a record or a track; asks the deck about its own loops |
| `waxthrow.h/.cpp` | `How`: throw, copy, not decided yet; hand over; numbers that are unique |
| `waxtake.h/.cpp` | new: what a pad takes, on the deck |
| `waxpad.h/.cpp` | new: what a pad is and shows |
| `waxtwin.h/.cpp` | new: a loop against its own record |
| `waxsampler.h/.cpp` | the presses, start and stop |
| `waxdeck.h/.cpp` | the takes, the shift of the 1, the twins |
| `waxpicture.h/.cpp` | new: 96 columns of a loop, for the skin |
| `../controls/bpmcontrol.h/.cpp` | `beat_count`, `beats_downbeat_here` |
| `../../mixer/waxlooploader.h/.cpp` | the level is kept; what is not wanted any more is not loaded |
| `../../widget/wwaxpad.h/.cpp` | new: a field of the strip |

In the appliance repository `skin/Terminal-wide/` (`decks.xml`, `options.xml`, the generator's templates), `docs/`, the manual. In
djm-t1-linux `tools/mapping-studio/mapping_studio/banks.py` and its harness.

## Tasks

Every task: the tests first, seen to fail (`$S/ctest.sh "FILTER"` runs them in the container), then the code, then the tests again, then a
commit. The tests are named after what they show. (Some got better names on the way than the ones written here.)

### Task 1: a beat knows its place in the bar

**Produces:** `WaxPace::Beat{double bpm, double part, int count /* 1.. , 0 unknown */, int bar /* beats in a bar, 4 */, int said}`;
`double Beat::beatsToOne() const` (more than 0, at most `bar`), `double Beat::beatsSinceOne() const`;
`WaxEncore::Loop{start, length, beat, one, beats, sampleRate, id, isOver}`, `Loop::beatAt()` fills `count` and `bar`
(`bar` = 4, or all of a loop that is shorter); controls `beat_count` and `beats_downbeat_here`.

- [x] `WaxEncoreTest.ItsBarsAreCountedFromItsOne`: 8 beats, the one is its third: at its start the count is 3; at the third beat 1.
- [x] `WaxEncoreTest.AShortLoopIsABarOfItsOwn`: 2 beats: bar 2, counts 1 and 2.
- [x] `WaxDeckTest.OthersHearItsCount`: record with the count set: `WaxDeckBeat::beat().count == wax_count`, also in the 5 ms before a beat, where
  Mixxx's line comes sooner.
- [x] `BpmControlTest.BeatsKnowTheirPlaceInTheBar`: grid of constant tempo, its first marker on the third line: counts before and after it.
- [x] `BpmControlTest.ThisIsTheOne`: pressed near a line: the first marker's bar goes through it, the lines stay; pressed 0.4 of a beat after a line: the
  lines move by half a beat, and the nearest is the one; pressed twice at the same place: nothing changes the second time; a locked grid stays.

### Task 2: it starts on the 1 and stops at the end of the bar

**Produces:**
`bool WaxEncore::startOnOne(const Loop&, double seconds, bool isGlued, Playing*)`: true if it starts with the next buffer, from there;
`bool WaxEncore::endsBar(const Loop&, double seconds, const Playing&)`: true if the next buffer is the one it fades out over;
`int WaxEncore::beatsLeft() const`: what either of them is waiting for.
The buffer in which a sampler fades in or out ends before the quiet in front of the hit.

- [x] `StartsOnTheOne...`: leader with a count at any place, buffers of 128, 256 and 2048 frames, loop at another tempo, at half and at double: the
  loop's one and the leader's meet within 0.1 ms, and the first buffer ends at most a buffer before the cue and never after it.
- [x] `JustAfterTheOneItStartsAtOnce`: 0.2 beats late: at once and in phase. 0.3: with the next bar.
- [x] `WithNobodyThereItStartsAtOnce`, `IfTheLeaderStopsItDoesNotWait`.
- [x] `EndsWithTheBar`: the buffer it fades out over ends before the leader's 1, by its own hits; 0.2 beats after the 1: at once.
- [x] `LeadsAsSoonAsTheRecordIsGone`: the partner's tempo is 0: `isAlong()` is false in that buffer, and if the beat is back in time within 8 s it goes
  along again.
- [x] In `WaxSamplerTest` with Mixxx's own player: hits of a loop that starts on the 1 over a song are where the song's are, nothing before the cue is
  louder than its own lead-in, and after the end of the bar nothing is heard.

### Task 3: a copy, and a throw that is not decided yet

**Produces:** `enum class WaxThrow::How { Throw, Copy, Open }`; `bool to(int sampler, double level, How)`; `void decide(How)`;
`bool handOver(int sampler, int number, WaxCatcher*)`; numbers are unique in the process; `WaxStoredLoop` gets `source` (0 the deck's loop, 1 to 4 a pad's);
`WaxDeck::loopArrived(const WaxStoredLoop&, WaxCatcher*)`; `bool WaxDeck::isWanted(const WaxStoredLoop&) const`.

- [x] `ACopyLeavesTheLoopOnTheDeck`, `ATapIsAThrowFromTheFirstMoment` (the parcel is sent before anybody decides), `HeldItIsACopy`,
  `TheVeryLoopIsHandedOver`, `AfterAnotherLoopItIsNot`.

### Task 4: a pad takes

**Produces:** `class WaxTake`: `bool begin(WaxGrid&, double heard, int beats, std::int64_t oldest, int sampler, double level)`, `void enough()`,
`void drop()`, `void again(const WaxGrid&)`, `void recordEnds(std::int64_t at)`, `void process(const WaxGrid&, const CSAMPLE*, int frames)`,
`State state() const` (`None, Filling, Storing`), `double fill() const`, `int beats() const`, `Why why()` (and forgets it).

- [x] `TakesTheBarNearestToThePress`: 1.9 beats after a 1: from that; 2.1: from the next. The sound is the same as `WaxLoop::fromHere()` gives, bit for bit.
- [x] `WithoutAOneThePressSaysIt`, and the second pad goes by that; `OneOrTwoBeatsFromTheNearestBeat`.
- [x] `ThatIsEnough`: pressed after 5, 7, 11 and 13 beats of 16: 4, 8, 8 and 16.
- [x] `TheNeedleGoesUp`: after 3, 5 and 9 beats of 16: nothing, 4 and 8. The reason is 3.
- [x] `AnotherTrackBegins`: the beat goes, and comes back at another tempo: dropped, the reason is 2. The same tempo: goes on.
- [x] `TheRecordIsHeardAsWithout`: the deck's output with four pads that take equals the input.
- [x] `ItBeginsAgainFromTheRightOne`.

### Task 5: the pads

**Produces:** the controls above; `WaxSampler::setDeck(WaxDeck*)`, `WaxSampler::goOn()` (from `EngineDeck::updateActiveState()`, for empty samplers too);
`class WaxPad` (state, lamp, countdown, reasons; no Mixxx in it).

- [x] `WaxPadTest`: every row of the design's table, the lamp's pattern in each state, the countdown, refused for 0.72 s.
- [x] `WaxLoopLoaderTest` with a record on thru: press, taken, ready, press, plays from the 1 in time with the record, press, stops, SHIFT, empty.
- [x] Two presses in one buffer; ejected while about to start; a track dragged in while taking; `take` off while taking; thru off while taking.
- [x] Tap and hold while the deck loops; a tap on the pad that holds that very loop.
- [x] ACTIVE lit is the mapping's (`cue_gotoandplay`), and goes on as it was.

### Task 6: CUE is the 1 for everything

**Produces:** `double WaxDeck::shiftOf(int id) const` (beats since it was cut), `Beat::said`, `WaxCompany::Member::isSourceOf(int id)`.

- [x] A loop of this record that plays: its sound goes on, its count is the new one, its next start is from the new 1. One that is ready: the same.
- [x] A loop from elsewhere that goes along: jumps by whole beats, within a buffer, and its one is on the new 1.
- [x] Half a beat: the first changes its lines only, the second jumps by half a beat.
- [x] A track's 1 moves: loops that go along with it jump.
- [x] The new place of its 1 is saved with the loop's track.

### Task 7: over its own record it goes by its sound

**Produces:** `class WaxTwin`; `double WaxCompany::Member::farther(int id, double at, double tempo)`: so many of the loop's frames farther on than `at` it
would have to be; 0 if nobody knows.
The way of the bench (12 kHz, 49 taps, first difference, one second four times a second, 12 ms either way; believed if the peak is over 0.02 and
1.25 times the next one after 4 looks; half of what is off is made up for each time; what the grid jumps is taken back; unsure, it goes back to the grid
in 10 s).

- [x] `WaxTwinTest`: a made-up record and a loop that is 1, 3 and 8 ms off: found to 0.1 ms after 4 looks; noise: nothing is said; the grid jumps by 4 ms:
  what is said stays; unsure: back to the grid.
- [x] A loop that starts over its own record is there from its first hit, with 65 frames for the decks' EQ if that is on.
- [x] The bench with the real classes, 24 tracks: the aim is met.

### Task 8: what stays

- [x] The level is kept with the loop's track: over a restart, and when it is loaded from the library.
- [x] What was dropped while it was stored is not loaded, and its file is gone.
- [x] No folder, no room: reason 4, and the record plays on.

### Task 9: the strip

**Produces:** the widget `<WaxPad>` with `<Group>`, `<Name>`, the four colours from QSS (`qproperty-`); one row in `decks.xml` over the full width.

- [x] Rendered in a test: each state, the four schemes. A touch writes `wax_pad`, and with the panel's shift key `wax_pad_clear`.
- [x] A deck with a track: its overview, and only filled pads take width.
- [x] Pictures of the real skin in the container, before and after.

### Task 10: the mapping

In djm-t1-linux, for `DJM-T1_Custom` only.

- [x] With `take` on and ACTIVE not lit: a pad writes `wax_pad` 1 and 0, SHIFT + pad `wax_pad_clear`; the light is `wax_pad_lamp`. Off, or in a Mixxx without
  the control: as before, byte for byte the same calls.
- [x] ACTIVE lit: a pad with a loop or a sample as before; an empty one as above.
- [x] TRIM and the faders write `wax_mixer_trim` and `wax_mixer_fader`.
- [x] SHIFT + ACTIVE in hot cue mode: `beats_downbeat_here`; on thru `wax_count_set` 1.

### Task 11: options, docs, manual

- [x] options > records > "pads take"; `docs/live-loop.md`, `docs/live-loop-build.md` (controls, promises), the manual (its page 6 is the card for the pads).

### Task 12: the box

- [x] Time the key lock on the Pi with `nice -n 19 chrt -i 0`, and set how many loops may have it (six, and two begin with one buffer).
- [x] All wax tests, all of the mapping's; a review of the whole branch by somebody who has not seen it; the package. Then ask the owner.
