# Live loop: how it is made

What it does and how to switch it off: [live-loop.md](live-loop.md). This is for whoever works on it.

Mixxx's `EngineDeck` copies the input to its output while a deck is on thru. A `WaxDeck` sits on that line: it keeps
the last 43 s in memory, a thread finds the beat in it with `djmt1-bpm`'s own code, a grid holds the beat and the count, and a
loop plays from the memory instead of the input. Everything is measured in frames of that one memory, so beat, loop
and picture cannot drift apart the way messages from another program do. A loop can be stored as a file and go on in a
sampler; from then on it is a track like any other to Mixxx, and a `WaxSampler` beside that sampler sees to its time. The pads of the
samplers take such loops by themselves, unheard, start them with the bar, and can leave parts of them out.

## Where it is

Three repositories, a branch `live-loop` in each. Mixxx's is on the owner's Mac only, and all of it is in the patches 0024 to 0069 (below).

| | |
|---|---|
| Mixxx: the loop | `src/engine/wax/`: `WaxHistory` (the memory), `WaxTracker` (the thread), `WaxMatch` (compares the record with its loop, on that thread), `WaxGrid` (beat and count), `WaxHand` (notices that a hand has moved the record), `WaxLoop`, `WaxSlicer` (which of its beats the four pads play), `WaxFade` (from one sound to another), `WaxEcho` (how something rings out), `WaxPeaks` and `WaxLane` (for the picture), `WaxDeck` (all of them, and the controls). `EngineDeck` calls it. `waveformrendererwax` draws the lane. Tests `src/test/wax*` |
| Mixxx: loops in the hot cue pads | `WaxCues` (what a press does, and what is kept), `WaxLoop::recall()` (one comes in), `WaxPartner` (the beat of another deck, as far as it is one to go by) and `WaxSteady` (whether its tempo has changed as a pitch fader changes it, or as a hand does), `WaxEvents` (presses, in their order), `src/widget/wwaxcue` (the skin's `<WaxCue>`) and `waxpicture` (a small picture of a loop, here and on the strip) |
| Mixxx: the throw | `WaxThrow` (the deck's side of it), `WaxCatcher` (the sampler as the deck sees it), `WaxRound` and `WaxShelf` (one round of the loop, as a file), `src/mixer/waxlooploader` (makes a track of the file and loads it, on the main thread), `WaxSampler` (the sampler's side), `WaxEncore`, `WaxPace`, `WaxCompany` and `WaxDeckBeat` (a loop played another time: when it starts, how it keeps up, with whom, and what a deck's beat is). In Mixxx's own code: `EngineBuffer::playExactlyFrom()`, `isCached()` and `keepCached()` |
| Mixxx: the pads | `WaxTake` (what a pad takes from the record), `WaxPad` (what it shows), `WaxSamplerPad` (what a press does), `WaxGiven` (the loops that a deck has given away, and where their one is), `WaxTwin` and `WaxTwins` (hear how far a loop is off its own record), `src/mixer/waxstoredloop` (reads a loop's file again), `src/widget/wwaxpad` (the skin's `<WaxPad>`: a field of the strip). All of them together, with all of Mixxx but its windows: `src/test/waxpads_test.cpp` |
| Mixxx: the parts | `WaxParts` (a loop less what is off), `WaxHandover` (from the main thread to the audio thread and back), `src/mixer/waxpartsloader` (asks for the parts, and gets them). In Mixxx's own code: `CachingReader::read()` lets `WaxParts` have what it has read |
| Mixxx: the record without its vocals | `WaxLiveParts`, `WaxLiveEar`, `WaxLiveFilter`, `WaxLiveNet` and `waxproduct`: [live-stems.md](live-stems.md#how-it-works) |
| Mixxx: the headphones | `WaxSplit`, called at the end of `EngineMixer::process()` (split cue, and a pad in the place of a deck), and `WaxListen` (which pad that is) |
| djm-t1-linux | `bpm/`: the detector, also as a library (`djmt1_bpm.h`). Mixxx has a copy in `lib/djmt1-bpm`; **change it here and copy it over**. The mapping: `tools/mapping-studio/mapping_studio/banks.py`, `profiles/djm-t1-custom.json` |
| this one | the skin (`deck.xml`, `options.xml`, `waveform.xml`, the strip in `pads.xml`), `pi/stems` (takes loops apart), `pi/panel-link` (SYNC), `pi/kiosk` (which Mixxx), `pc/build/mac-mixxx.sh`, `pc/deploy-extras.sh`. The designs, with what was decided by whom: `docs/superpowers/specs/2026-12-31-*` |

Mixxx's branch, from the appliance's own and [the patches](../skin/patches/README.md):

```sh
git -C ../mixxx switch -c live-loop origin/appliance/integration-skin
git -C ../mixxx am "$PWD"/skin/patches/002[4-9]-*.patch "$PWD"/skin/patches/00[3-6]?-*.patch
```

0024 is the whole branch in one commit as it was on the morning of 31 December 2026, and 0029 the pads, the parts and split cue in another. 0030 has nothing to do with records: it is for Rubber Band. 0031 is a pad in the headphones.
0032 is what came after the first evening with the pads, 0033 the filter of a DJ mixer, 0034 a filter for each sampler, 0035 live stems,
0036 what a review of those found. 0037 to 0041 show what is locked and how fast everything is, 0042 to 0044 and 0046 are about the beat after a hand
on the record or on its fader, and 0045 has nothing to do with records: it is for any loop that ends where its file does.
0047 to 0049, 0051 and 0052 are the loops in the hot cue pads, 0060 to 0065 what a review of those found, 0050 is for a turntable that is switched off, 0053 writes down what is in the
samplers and 0057 what was switched, 0058 and 0059 are how Mixxx ends, 0066 is how it starts without the music, and 0054 to 0056 are about what [the audio thread must not wait for](#what-the-audio-thread-must-not-wait-for).
A change after that is a patch of its own.

## Rules

- **Off is as before.** With `[Wax],enabled` at 0 a deck on thru puts out the very same samples, bit for bit, and no wax thread
  runs. Each feature has its own switch too. Switched off under a loop, the record first takes over within 5 ms.
- **The box's own Mixxx stays.** This one is `mixxx-appliance-live` in `/opt/mixxx-live`; `mixxx-kiosk use stock` goes back. The
  skin, the mapping and the panel link have to work in both. They ask for `[Wax],present`, which is 1 here and does not exist
  there. (Ask for no other control of ours: a skin makes any control it names, so it would be there, at 0.)
- On the audio thread: no allocation, no lock, no log, no file. At most 0.1 ms a buffer on the Pi, both decks. Only the filter of the
  [live stems](live-stems.md) takes as much again for a deck on which one of them is lit.
- Never write to a track: no beat grid, cue, loop or setting of the track that is loaded behind thru. Only the loops' own files
  have what we give them, once, when they are made.
- Of a sample that is not one of our loops, `WaxSampler` knows nothing and changes nothing. With `[Wax],throw` or `enabled` at 0
  that goes for the loops too.
- What the DJ says about the beat is about what is heard. Under a loop that is the loop, and the record too if it is in time with
  it (the same tempo, within 0.1 of a beat). If not, the record's own count is forgotten, and it goes on with the loop's
  when it takes over.
- Mixxx is compiled with `-ffast-math`: no NaN or infinity as a signal.

## What must not go wrong

Each has its test in `src/test/wax*_test.cpp`.

1. The needle is lifted or the record changed under a loop: the loop plays on; letting go ends in silence or the new
   record, without a bang. It does not grow past where the needle was lifted, and neither the lift nor the silence after it
   goes round in it.
2. Loop pressed without a sure tempo or with the needle up, or SHIFT + loop before enough was heard: refused visibly, the
   sound untouched. The tempo of the record before is not a tempo.
3. Thru switched off, or the input lost, while looping: the loop ends and the deck is an ordinary deck again.
4. The pitch slider moved while looping: more than 2 % of bending would be heard, so then the loop echoes out instead.
5. Nothing ticks, stutters or swells: every way in, round and out is faded, the echo's too, and never in the middle of a hit. A fade is
   as loud as its two sides.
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
10. A loop that is thrown is never heard twice, and there is never a hole: the deck plays it until the sampler is ready, and is quiet
    from the very frame on which the sampler goes on with it, with the needle down or up. If there is no file, no sampler, no
    answer for 10 s, or something else in the slot by now, the loop just stays where it is.
11. The floor is never left in silence by mistake: if the sampler is stopped while the record is quiet, the record is back within the buffer.
    Nor is it surprised: a record that was changed or held under the loop before the throw stays quiet as well, until the
    needle is lifted or the knob is pushed.
12. A loop that comes back is in time from its first hit, and nobody goes along with somebody who goes along: two that did
    would wander off together. Nor does anybody go by one that nobody hears; by a deck that only the DJ hears (its fader is known to be
    down) no pad begins to go as long as anything else plays. `[SamplerN],wax_leads` says which loop can be gone by, and
    the panel link asks that too.
13. A sampler is as it was before once a loop has left it: its speed, key lock, repeat, SYNC and volume.
14. Whatever is done with the four pads, to everybody else it is the same loop: its place, length and speed, the lamp, the count, where the
    record comes back, what a sampler gets. And once they are let go of it sounds the same again, sample by sample.
15. While the samplers' pads take, what is heard is what would be heard without, bit for bit. And a loop that a pad has taken is the same as one that
    the deck has made and thrown.
16. A press never makes anything louder than the record was with its fader up, and nothing starts by itself: not a loop that has just become whole,
    unless its pad was pressed for that meanwhile, and not one that was loaded again after a start.
17. With all four parts on, a sampler plays the loop itself, bit for bit. Parts that do not fit the loop's file are not used.
18. The room never hears a split. A fader that nobody has spoken of is up, and so is one that is not exactly at 0.
19. A pad plays until somebody stops it. Its loop ends where its file does, and a buffer may end on that very frame: to `EngineBuffer` that
    was the end of the track (once in half an hour or so), until it asked whether the reader is at the end as well.
20. A loop that comes back from a hot cue pad takes the place of what is heard, and is never on top of it. It comes in on a one, in step from its first
    hit, and there is no hole and no bang, whatever was there: the record, a loop of it, another one that was kept, or a loop that is just leaving.
    What is kept stays as it was made: a slice, a shorter loop or a hand on the record changes nothing in it.
21. Only its pitch fader changes the tempo of what goes by another deck. A hand on that platter, its motor switched off, a scratch or a jump is
    not heard in the loop: less than 0.6 % where the turntable stops within two seconds.

It is made for 48 kHz, which is what the box runs at. At 44.1 kHz it works, but the detector hears tempos from 69 to 138 only
(not 75 to 150), and a change of the rate has the picture's filters worked out on the audio thread.

The picture is made from the sound as it comes in. A lane switched on under a loop therefore has nothing to show of that loop,
only of the record under it and of the next one.

## Controls

| Control | |
|---|---|
| `[Wax]` `enabled`, `loop`, `lane`, `expected_beats`, `pads` | the switches; kept by Mixxx; 1 to begin with |
| `[Wax],slices` | what the four pads do while a loop plays: 0 nothing, 1 repeat, 2 jump, 3 chop; kept; 1 to begin with |
| `[Wax],exit` | leaving a loop: 0 echo, 1 fade, 2 cut; kept |
| `[Wax],follow` | 1: the loop stays glued to the record; 0: it goes on as it was made; kept; 1 to begin with |
| `[Wax],present` | always 1 |
| `[ChannelN],wax_can_loop`, `wax_can_count` | 1 while the deck is on thru and the switches allow it: whose are the buttons? |
| `[ChannelN],wax_loop_size`, `wax_loop_halve`, `wax_loop_double` | 1, 2, 4, 8 or 16 beats; kept |
| `[ChannelN],wax_loop_from_here` | plain push: start; when looping: let go at the end of the bar |
| `[ChannelN],wax_loop_last` | SHIFT + push: the last beats at once; when looping: back on the next beat |
| `[ChannelN],wax_loop_state` | 0 off, 1 waiting or filling, 2 looping, 3 leaving, 4 refused (half a second), 5 thrown: it plays in a sampler, and the deck is quiet |
| `[ChannelN],wax_count`, `wax_bar` | 1 to 4 and the bar, of what is heard; 0 without a beat |
| `[ChannelN],wax_count_set`, `wax_count_set_1` to `_4` | the nearest beat is that one |
| `[ChannelN],wax_can_slice` | 1 while the pads are the loop's, and do not count: it is whole, the deck plays it and not a sampler, and `slices` is not 0. Also from 80 ms before that, and until half a second after it |
| `[ChannelN],wax_slice_1` to `_4` | 1 when the pad is pressed, 0 when it is let go of |
| `[ChannelN],wax_slice` | which of the four is heard, pressed or not; 0 while the pads are not the loop's |
| `[Wax],cue_loops` | whether the hot cue pads keep loops; kept; 1 to begin with. It needs `pads`, `loop` and `enabled` |
| `[ChannelN],wax_can_cue` | 1 while the deck is on thru and they do. Then a press is `wax_cue_N`, whatever it means, and neither `wax_slice_N` nor `wax_count_set_N` |
| `[ChannelN],wax_cue_1` to `_4`, `wax_cue_shift_1` to `_4` | 1 when the pad is pressed, 0 when it is let go of; and the same with SHIFT |
| `[ChannelN],wax_cue_1_state` to `wax_cue_4_state` | as `wax_pad_state` below: 0 empty, 1 about to be kept, 2 ready, 3 about to come in, 4 playing, 5 about to go, 6 refused. So are `wax_cue_N_beats`, `_in`, `_lamp`, `_held` and `_last` as those of a sampler's pad |
| `[ChannelN],wax_beats_half`, `_double`, `_halve`, `_nudge`, `_reset` | half a beat over; twice or half the tempo; ms; listen again |
| `[ChannelN],wax_bpm`, `wax_beat_distance` | tempo and place in the beat of what is heard (the loop's while looping, as fast as it is going) |
| `[ChannelN],wax_pushed` | another number whenever a hand has moved the record, or Mixxx finds that it was none. Not if only the detector has changed its mind. It is there before the beat is in its new place, so a script reads that first and this after it |
| `[ChannelN],wax_lock`, `[SamplerN],wax_lock` | how it goes together with whoever leads (`WaxCompany::Standing`), a track as well as a record: 0 it does not, or nobody else plays, 1 it is as fast, 2 its beats come with theirs, 3 it leads itself. What is over in 0.15 s is not said |
| `[ChannelN],sync_refused` | one more every time somebody presses SYNC, or sync leader, on a deck that is on passthrough: Mixxx does nothing then, and the panel says why |
| `[ChannelN],wax_apart` | ms the loop is ahead of the record; 0 while the record's beat is not known |
| `[ChannelN],wax_in_line` | the lamp: 0 no loop is playing, 1 the record has no beat (it stands, or the needle is up), 2 it would not come back in time, 3 it would |
| `[Wax],throw` | the switch for all that follows; kept; 1 to begin with |
| `[ChannelN],wax_can_throw` | 1 while there is a loop that can be thrown, also one that is still filling |
| `[ChannelN],wax_throw` | write the number of a sampler: throw it there |
| `[ChannelN],wax_throw_level` | written just before that: how loud, 1 being as it leaves the deck. It goes with this loop, and is back at 1 at once |
| `[ChannelN],wax_throwing` | the sampler it is on its way to, or 0. The pad blinks |
| `[ChannelN],wax_thrown` | the sampler that plays it in place of the deck, or 0 |
| `[SamplerN],wax_loop` | how many beats the loop in there has; 0 if it is something else, or nothing |
| `[SamplerN],wax_loop_bpm`, `wax_bpm` | how fast the loop was made, and how fast it goes; or, while it does not play, how fast it would go if it were started now |
| `[SamplerN],wax_goes_by` | whom it goes by, or would: 1 and 2 the decks, −1 and on the samplers, 0 nobody |
| `[SamplerN],wax_leads` | 1 while others can go by it: it plays, is not turned down to nothing, no deck leads it, and it goes along with nobody, or with somebody who has just gone. 0 with `throw` or `enabled` off |
| `[SamplerN],wax_beats_half` | 1: its beats are half way between its lines. When that changes, a loop that plays jumps by half a beat. 0 again as soon as something else is loaded |
| **The pads** | |
| `[Wax],take` | the switch; kept; 1 to begin with. It needs `throw` and `enabled` |
| `[Wax],pad_start`, `pad_stop` | 0 with the bar, 1 at once; kept; 0 and 1 to begin with |
| `[Wax],filter` | which filter the knob on a deck is: 0 Mixxx's own, 1 the one of `DjFilter` (`src/effects/backends/builtin`); kept; 1 to begin with. Nothing to do with records: it is for tracks too |
| `[Wax],filter_loop` | 1: while the buttons of a deck are the parts of a loop, its filter knob is for that loop; kept; **0** to begin with. The engine does nothing with it: every sampler has a quick effect of its own (`EffectsManager::addSampler()`, disabled until somebody turns it), and the mapping decides which one the knob turns |
| `[Wax],shift` | 1 while the mixer's SHIFT is on, held or locked. Whoever knows it writes it, for the pictures: the bridge reads it from the mixer's HID reports, and the mapping passes it on. The bridge says it again every 2 s while it is on, for a Mixxx that was started since. A button, or MIDI could not set it |
| `[ChannelN],wax_can_take` | 1 while the samplers of that deck can take from its record |
| `[SamplerN],wax_pad` | 1 when its pad is pressed, 0 when it is let go of: a button of the mixer, or a finger on the screen |
| `[SamplerN],wax_pad_shift` | the same with SHIFT. What plays stops, what does not has to be held for 0.3 s to be gone |
| `[SamplerN],wax_pad_held` | how far that is, 0 to 1 |
| `[SamplerN],wax_pad_last` | 1 while it is empty and what was in it last can come back |
| `[SamplerN],wax_pad_clear` | empty it at once. No button does that any more; for scripts and tests |
| `[SamplerN],wax_pad_state` | 0 empty, 1 taking, 2 ready, 3 about to start, 4 playing, 5 about to stop, 6 refused (for a moment), 7 a sample that is no loop, 8 it stands for a part of another one's loop, 9 it plays, and only the DJ hears it, 10 as 8, and the parts are still on their way |
| `[SamplerN],wax_pad_why` | why it was refused: 1 no beat, 2 the beat was lost, 3 the needle was up too soon, 4 it could not be kept, 5 the deck's loop is just on its way to another pad; for the headphones 6 that channel's fader is up, 7 nobody has said where it is; 8 it has no parts; 9 with SHIFT it has to be held |
| `[SamplerN],wax_pad_lamp` | its light. The mixer's lights and the strip go by it |
| `[SamplerN],wax_pad_cued` | 1 as long as the DJ has it in the headphones, whether the room hears it (then the state is 4 or 5) or not (9) |
| `[SamplerN],wax_pad_beats`, `_fill`, `_in` | beats of what is in there or coming; how much of that is there, 0 to 1; so many beats until it starts or stops |
| `[SamplerN],wax_pad_from`, `_length` | while it takes: which piece of the record, in frames of the deck's `WaxLane`, for the picture |
| `[ChannelN],wax_mixer_trim`, `wax_mixer_fader` | what the mixer's own knobs do to that channel, as a factor. The mapping writes them. Trim is 1 until the mixer has said otherwise, the fader −1: then nobody knows, and the mapping writes that as well when it starts and when it ends |
| `[ChannelN],beats_downbeat_here` | the nearest beat of a *track* is the first of a bar. Pressed between two of them, its lines move by half a beat. Saved with the track. Not with a record on thru |
| `[ChannelN],beat_count`, `beat_count_moved` | which beat of its bar a track is at, 1 to 4, as its waveform draws it; another number whenever somebody has said where the bars are |
| **The parts** | |
| `[Wax],parts` | the switch; kept; 1 to begin with. It needs `take` |
| `[SamplerN],wax_parts` | 0 none, 1 somebody is at work on them, 2 ready, 3 it could not be done |
| `[SamplerN],wax_part_1` to `_4` | 1: heard. Drums, bass, vocals, other |
| `[Wax],parts_change` | how a part goes: 0 cut, 1 fade, 2 echo; kept; 2 to begin with |
| `[ChannelN],wax_parts_of` | the sampler whose parts the four pads of this deck are, or 0. Anybody may write it: that leads there and back |
| **Live stems** ([live-stems.md](live-stems.md)) | |
| `[Wax],live_parts` | the switch; kept; **0** to begin with |
| `[Wax],live_net` | 1: the network is there, `live-parts.net` beside `mixxx.cfg`. Looked up when Mixxx starts |
| `[ChannelN],wax_live_ready` | 1 while the deck is on thru, the switch is on and the network has been read: whose is the row of the title? |
| `[ChannelN],wax_no_vocals`, `wax_only_vocals`, `wax_no_drums`, `wax_only_drums` | one of them is 1, or none. The one pressed last counts, and all are 0 when `wax_live_ready` is |
| **Split cue** | |
| `[Wax],split` | the switch; kept; **0** to begin with |
| `[ChannelN],wax_can_split` | 1: the fader is down and the room hears something; 2: the switch is on and nobody has said where the fader is; else 0 |
| `[ChannelN],wax_split` | 1 while it is split. A button: pressed, it goes on or off for as long as the fader stays down |
| **A pad in the headphones** | |
| `[Wax],listen` | the switch; kept; 1 to begin with. It needs `take` |
| `[ChannelN],wax_listen` | 1 while the headphone CUE of that channel is held. The mapping writes it, and 0 when it starts and when it ends. Only for decks 1 and 2 |

## What the grid believes

The detector's beat is a few milliseconds loose. In 115 minutes of the owner's music it changed its mind 52 times; 48 of
those lasted 3 s or more, and 40 of the 48 were a quarter or half a beat, to within 0.04. So (`waxgrid.cpp`, everything in beats
of the detector's own):

- **Nobody has said anything:** a small error is eased in, and any other place is taken after 3 s.
- **The DJ has, or a loop runs:** a quarter or half a beat off is its mistake, and ignored. An odd place that stays for 8 s means
  that a hand has moved the record, and is taken. Another tempo is not believed for 20 s.
- **Open:** for the first 20 s of a beat it is believed as if nobody had said anything, also under a loop. Whatever the DJ says
  ends that.
- **A hand that moves a record without a loop** the detector hears of after up to ten seconds, and two records are put in time with one
  little push after another. So `WaxHand` gives `WaxMatch` (see the next section) something to compare the record with: itself, its last
  two bars, as if that were a loop, with newer ones every four bars, or after one if the tempo is known better by then. Where the beats
  *are* is still for the detector to say, and that has a tenth of its usual weight for that long. What was moved in the last 3 s is
  added to what it says, for it has not heard of that yet: half of a small push it has after 3.1 s. Every move is made at once: a quarter
  of what is missing at each look, four times a second, as long as that is under 0.04 of a beat. Farther away it is a jump, if four looks in
  a row say so, two if it is more than 0.1, six if it is more than 0.2. More than 0.4 nobody believes: too much music sounds the same half a
  beat on. If the detector then finds that the *tempo* has changed by more than 1 %, all that was said in the last 4.3 s is taken back: with
  the pitch fader far away the comparison is led astray. While a pad takes a loop nobody is asked.
- **After a move of the pitch fader** the detector's place is off by as much as it heard of that late or early: up to a fifth of a beat after a
  big one, and once the DJ has counted it took 12 s more until that was put right. So the two bars from *before* the move are kept and
  compared with the record at its new speed. What a move of that size can explain (three times as many beats as the speed has changed by,
  and 0.04) is believed after four looks in a row, about a second after the tempo is known. From then on only bars are compared that were
  heard since.
- **All of this together,** on 128 songs, left alone for three minutes each, pushed every 15 to 25 s, and with the fader moved:

  | | the detector alone | and the hand |
  |---|---|---|
  | pushed by 0.04 to 0.28 of a beat: within 0.04 again (half / nine in ten) | 6.3 / 10.0 s | 3.0 / 7.2 s |
  | pushed by 0.012 to 0.042: within 0.025 again | 1.8 / 4.7 s | 0.5 / 2.5 s |
  | the same: within 0.012 again | 4.3 / 7.2 s | 1.3 / 8.2 s |
  | fader by 0.3 to 6 %, in the first 5 s, then to 10 s, then to 17 s: more than 0.06 off | 44, 12, 7 % | 34, 10, 8 % |
  | left alone: more than 0.06 off | 2.6 % | 2.8 % |

  And once the DJ has counted, with the fader moved by 2 to 9 %, and with the bars from before that or without:

  | | without them | with them |
  |---|---|---|
  | 4.5 to 6.5 %: more than 0.06 off, 7.5 to 10 s later, then to 15 s | 23, 17 % | 9, 5 % |
  | 6.5 to 9 %: the same | 40, 32 % | 13, 9 % |
  | how far off 7 to 9 s later (half / four in five) | 16 / 33 ms | 2.5 / 10 ms |

  Left alone it is the songs with a drummer that are moved, by 0.05 of a beat or so, 26 times an hour over all of them. How much alike the
  record and its past are at the new place does not tell a hand from a change in the music: that was tried. Farther than 9 % the fader is too
  much for it: half of them are still wrong after 15 s.
- **The needle is up** ([how it knows](#when-the-needle-is-up)). Then everything is forgotten, tempo, place and count, and the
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
- **Tapped along** (`waxtaps`): three or more in a row that are 0.25 to 1.25 s apart and even are a tempo, a line through all of them.
  The first says which number it is, the next ones only that they are the next beats: on CUE they are all "the one". The detector is
  told (`djmt1_beats_tap`), finds the beats near the taps in what it has heard, and answers at once; for 9 s it is taken at its word.
  A tempo that is known already is not tapped any better: at the same, twice or half of it only the place is new, and not even that
  if it is within 0.1 of a beat, for a hand is early as a rule. Another tempo altogether takes a fourth tap.
- **Half or double tempo** (SHIFT + hot cue 2 or 3): the beat that was counted last stays a beat and keeps its number. If nobody has
  counted, the one stays the one. A loop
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

"Off the beat" here means away from where the detector has the beat for most of that song. The grid saved with the same files has it
somewhere else in 13 of the 81: half a beat over in 8, a quarter in 2, 0.12 to 0.16 of a beat in 3. **Who is right shows in where the
kicks and the claps are.** Of the 8 the detector is, in 5 ("Steam", "The Answer", "Walk in Space", "Mwaki", "Dancing Queen"): there the saved
grid has its lines between the kicks. It is right in 2 ("Nasty Dancer", "Disco Down"), and "Dark Lady" can be counted either way. In both that are a
quarter apart ("Higher State Of Consciousness", "Limit to Your Love") it is the detector. Where the two agree, both are on the kicks.
So the detector is over in 2 or 3 of 81, and the lines of a track in 7. (Those grids are Serato's: nearly all of the
files carry one in their tags, and Mixxx takes it over instead of looking itself. That was only noticed on 2 January 2027.)

The grid cannot know when it is over; the DJ hears it. With hot cue 1 pressed where the saved grid has the beat, 30 ms loose, this many went there:

| from the detector's beat | songs | after one press, before / now | after four |
|---|---|---|---|
| half a beat | 8 | 0 / 6 | 0 / 5 |
| a quarter | 2 | 0 / 0 | 0 / 2 |
| nothing | 68 | 66 / 67 | 68 / 68 |

The two that one press does not move are "Dark Lady", where the detector wanders between three places, and "Dancing Queen",
0.36 apart and played by hand. The third after four presses is "Mwaki": two of them in a row came 65 and 45 ms late.

`pi/panel-link` keeps a synced track's place through all of these: it goes by how far the track was from the beat before,
not by the beat numbers.

## When the needle is up

At first that was a quarter of a second below −60 dBFS. It was wrong both ways (31 December 2026, on the box): the owner had the
needle in the hand for six seconds, and that rumbled and clicked as loud as quiet music; and a stop in the music can be quieter.

**A groove hisses, all the time.** Also in a stop, between two tracks and in the run-out. A needle in the air does not, whatever
the hand does. So Mixxx and the detector listen above 4 kHz, 10 ms at a time (`djmt1_needle.h`, one file for both): no hiss, less
than −95 dBFS, in 24 of the last 34 blocks, and the needle is up.

| | |
|---|---|
| the owner lifts the needle or holds the record, 11 times | noticed every time, after 0.22 to 0.36 s |
| 537 tracks of 93 genres with the hiss of a groove under them, 40 hours, each with a stop of 6 s in it | never up by mistake |
| the needle up at the end of each | noticed every time, after 0.27 s in the median, 0.32 s at the most |

**A stop in the music is something else.** The same track may go on, or the next one on that side. A second is a stop when there
is nothing but the groove in it: 33 dB below the music's peaks, above 300 Hz. On the owner's records the music is at −28 to −37 dBFS
there, and the groove between two tracks at −72 to −81. The detector then holds the tempo and the count goes on. When music comes,
the old tempo is tried first, but on the new music alone; if it does not fit, or another fits a third better, the other is taken as
soon as on a new record.

Before that it stood by the old tempo, and took what fitted within 8 % of it. The next track's tempo is often near a part of the
old one: a drum and bass track at 87.4 after a house track at 122.7 was read as 116.5, which is four thirds of 87.4, for as long
as it was watched, and the loops were a third too short. The figures for all of this are in djm-t1-linux, `bpm/README.md`.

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

## How a loop is sliced

`WaxSlicer` says which beat is to be heard, and knows nothing of sound. It counts in beats of the loop's own, from where it first began and
on through every round. So whatever it says is on the beat, and without a pad it is the beat that would have been.

`WaxLoop` plays that. `m_voice` stays the loop's own place, which goes on in silence, and which everybody else goes by: the grid, the glue,
the lamp, the picture's bar numbers, the throw. `m_over` is by how much more what is heard is ahead of it, in whole frames, and 0 without a pad.
When its own place goes round, or the loop gets another length, `m_over` takes that up and nobody hears it.

**Where a beat is cut.** Not on its line: hits are early and late, and the quiet before one is 10 ms long. As soon as the loop has closed,
`measure()` looks for the hit at each of its beats and for the quietest moment before it, one beat in each buffer, the way `settle()` does it for
the start of the loop. A change is made in that quiet before the hit it goes to, or before the one that came after what was heard, whichever is
earlier; so every hit is heard from its start, and stays where it is in time. That may be up to 20 ms after the beat's line, and until then all is
as it was before that line (`ahead()`). The fade is 8 ms, or 40 where there is no hit.

What comes next is a question of the place, not of the beat's number (`quietAfter()`). At the loop's end it is the record's own next hit, as long as the
sound has not gone round; from there on it is the loop's first. A repeat of the last beat never gets to hear that one, and a loop that has just
started over does, with the same number.

The loop's own join is the same thing. The first look is at the record's next hit after it: if that begins before the join would be over, the
loop goes round so much sooner (`m_early`), from the second round on. A sampler gets the same join, which is why a loop can be thrown only
50 ms after it has closed.

On 100 s from each of 127 songs, 13 of them with drummers, with loops of 2, 4 and 16, all three ways and the pads pressed at random, 28,042 cuts
were made at a beat, the loop's own joins among them. In 1,278 a pad was pressed or let go of less than 8 ms before the hit, or after it had begun.
Then there is no time, and in 985 of those the start of a hit is missing or a bit of the next one is heard; the touch came 13 ms after the hit had
begun as a rule, and 42 ms at most. Of the other 26,764, 9 took the start off a hit and none let the next one begin: 1 in 3,000, and 1 in 2,732 with
the drummers. Cut evenly, on the beats' numbers, it would be 1 in 7 (13.5 to 16.2 %), and up to 1 in 5 with a drummer. The loop's own join let the
next hit in 314 times in 11,120 when it was always made at the end (in 51 of the songs), and 0 times in 10,759 as it is now.

**When.** Pressed no more than 80 ms before a beat, a pad waits for it. Else it is heard at once: as far into its beat as the loop is into the
present one, over 15 ms, or over as little as 5 if a hit is about to come there, or in the place it leaves. If that would not be over before the
next change is due, it goes straight to where that one goes. And if it is so little before its beat that the fade there cannot be whole, that is
shorter, and over when it would have been. All of it is worked out anew in every buffer (`nextTurn()`), from what the slicer says and from where
the sound is, so the glue in the middle of a repeat needs nothing of its own.

Two things do. The same beat of the loop has another number in every round, and when the loop gets longer that is no longer so: what is held
gets the number that it has in this round (`WaxSlicer::renumber()`). And when the DJ moves the beats, a nudge moves only the lines, so what is held goes
on; but after half a beat the pads are other beats, and all of them are let go of.

A pad is pressed and let go of on the main thread or a controller's, and a buffer may have several of these, in an order that matters. So they go
through one number: four bits each, sixteen of them (`m_padEvents`). What the pads are for is the deck's own business, `wax_can_slice`, so that the
mapping needs no rules about loops. It remembers only which pads it has pressed, because the mixer says of a button that is let go of what it
is then, with SHIFT or after SELECT, not what it was.

A pad that is pressed a moment too soon or too late must not count: then the one would be somewhere else, and everything that goes by the bar with it.
So for the last 80 ms before the loop closes the presses stay in `m_padEvents`, for its first beat, and for half a second after it is over they do
nothing.

**How it was tested,** besides `waxslicer_test` and `waxloopslice_test`: two loops of the same record with the same buttons, one of them with
pads pressed at random as well. To the other parts of Mixxx the two must be the same loop at any moment, and to the ear soon after the pads are
let go of. In 12,000 sessions of a minute and a half, with 1,788,000 presses in all, they were, to within one frame, and nothing ticked. Only when
the size was changed twice within 15 ms could one of the two leave out the size in between. (It takes that many: an earlier fault, one tick when a
loop grows just where it starts over, came up once in 6,000.)

## How a loop gets into a hot cue pad, and back

`WaxCues` has the four pads, and `WaxDeck` asks it before every buffer what is to be done. A press means what the pad finds when the finger comes down
(`meaning()`); if that is no longer so when it comes up, nothing happens. While a loop can be sliced, a tap counts when the finger comes up, for until
then it may be a hold. Everywhere else it counts at once.

**Keeping.** As soon as the loop is whole, its frames go to the tracker's thread as a throw's do, and come back as a `WaxRound`: one round with its join
faded in. Nobody waits for that, and until it has been read no other loop is begun in that place of the memory (`WaxLoop::hold()`). A round that is still
heard is not given back before it has faded out (`isUsing()`). One that was kept can be kept again in another pad, made shorter, or thrown to a sampler.

**Coming in.** `WaxLoop::recall()` says which round, and where its one is. While the record or a loop of it is heard, `plan()` puts it on the next one
of the beats it goes by, at their tempo; while another loop is heard, `entry()` works out in every buffer where that one's next one is. It begins with the
quiet before the hit, in the same fade as a loop's own join. Up to a quarter of a beat late it comes in at once, where it would be. From the first frame on it is
*the* loop of the deck: lamp, count, slices, throw, `letGo()` and the picture need to know nothing of where it is from, but that it is read between
the frames, at its own speed (`Voice::ratio`).

**What a press means is settled once.** On which beat a loop comes in is decided when it is asked for, and after that only if the beats themselves are
others (`Coming::notBefore`, `WaxGrid::epoch()`). Worked out anew in every buffer, a press a little more than a quarter of a beat late was in time as
soon as the beats turned out to be five milliseconds from there, and the loop was in, in the middle of the bar. So with SHIFT: whether the button is to
be emptied or to have back what was in it is settled when the finger comes down, not when it has been held for long enough.

**A loop is the same one wherever it is from.** A throw compares what the deck plays with what the sampler has: which loop of the record it was
(`Sound::origin`), which part of that (`since`), and how long. All three stay with it in a hot cue button.

**Whose beats it goes by** is settled in `WaxDeck::findGuide()`, in this order:

| | |
|---|---|
| it takes the place of a loop of the record that is on | the record's grid: glued as any loop is, at most 2 % beside it |
| it comes in in place of the record, and that has a beat | the same |
| ... and that has none, or the needle is up | `WaxPartner`: who leads, by `WaxCompany`, as for a sampler's pad |
| nobody plays | its own tempo, at once |
| that one is gone, or it was no pitch fader | it goes on as it was, and stays alone. A deck that is only cued must not pull at what the floor hears |

With a partner the tempo is not held to 2 %, for both are heard all the time: `setWithOthers()` has the loop go along wherever the fader goes, by 4 % in a second,
and its usual tempo is then that one (`m_usual`). Its lead, which is the piece of quiet before the first hit, is as much shorter as it is faster.

**How it was tested:** `waxcues_test`, `waxrecall_test`, `waxpartner_test` and `waxevents_test` by themselves, with records whose every frame says where it is from;
`waxdeckcues_test` with the deck around it and the real detector; and `waxpads_test` with all of Mixxx but its windows. In these tests lines of the
code were then broken on purpose, one at a time, and a test written for each that nobody had noticed.

## How a loop gets into a sampler

Three threads have to do with it, and none of them waits for another.

1. **Audio.** `wax_throw` is written. As soon as the loop is whole, `WaxThrow` says what there is to store (`Parcel`: which frames of the
   memory). Until it is told that they have been read, no other loop is begun that would need the same place.
2. **The tracker's thread** makes a `WaxRound` of it: one round with its join faded in already, and the last 8192 frames of it once more
   before its start, because that is what Mixxx fades from when a loop goes round. `WaxShelf` stores that as a WAV of 24 bits in `../Loops`,
   seen from the folder for recordings.
3. **The main thread** (`WaxLoopLoader`) makes a track of the file: artist *Live loops*, a beat grid of one tempo, locked, a loop
   from start to end, the main cue on the one, and a ReplayGain that adds up to nothing. If the sampler is still empty it loads the
   track. Once that is there it sets `pregain`, takes key lock, `repeat` and SYNC off, and tells the deck.
4. **Audio** again: the sampler gets ready to play from the next beat (`WaxCatcher::prepare()`, asked in every buffer until the
   file has been read there). In the buffer before that beat the deck's loop fades out and the sampler, going from the very next
   frame of the loop, fades in, both in a straight line. The two are the same sound, so the sum is that sound.

From then on the deck's loop goes on without being heard, so the picture, the lamp, the glue and SYNC go on, and the
sampler is told how fast it is going, no more than every 1024 frames. In 40,000 buffers at changing speeds the two were never
more than 4 frames apart, and there was no drift.

It ends when the needle is up (the deck is free, the sampler goes on as fast as it was), when the record is brought back (it
begins anew on the bar, as a cut, whatever `[Wax],exit` says), or when the sampler is stopped or gets something else (the record is back
at once).

**What a loop changes about a sampler is put back when it leaves it:** a song is loaded over it, it is emptied, or Mixxx ends (which
remembers key lock). That is done before Mixxx resets what it is told to for a new track. The volume knob goes back by as much as it was
turned for the loop, so what the DJ has done with it since stays. Which file is a loop of ours shows in its folder and its name,
and where the loop is in it follows from its length. Not from the loop that the track has: there Mixxx keeps what a deck has made
of it the last time.

**A deck is 65 frames behind a sampler** (1.35 ms) with the box's settings: the EQ that Mixxx has on its decks (full kill, corners at 250 Hz
and up) holds everything back by that much, and a sampler has none. So at the change the loop comes 1.35 ms early once, and for some
milliseconds the two do not add up: at most 3.7 dB too soft for 5 to 10 ms with 1024 frames a buffer, 2 to 3 ms with the box's 256. A loop in a sampler
is as much ahead of a track that it goes along with. Nobody hears either, so nothing is done about it. But a loop over the record that it is
from is another matter: there the EQ is [heard and made up for](#a-loop-over-its-own-record). The mixer has the EQ on this
box; with Mixxx's own switched off, the 1.35 ms would be gone from everything that the decks play.

## How a loop comes back

**From its pad** it waits for the one of whoever leads, below. **Anything else** starts it on the nearest beat:
`WaxSampler` looks before every buffer whether its sampler has started, or was moved, and then `WaxEncore` asks `WaxCompany` who of
all decks, records and free loops has played the longest, and shifts the start to the nearest place that is in time with that,
at most half a beat either way. It does not matter who started it: ACTIVE with a pad, the ▶ on the panel, or the mouse. `playExactlyFrom()`
is there because `quantize`, which is on for the samplers, would move the start once more.

Mixxx puts the main cue on a line of the beat grid, and that can be a little before the first frame of the loop. A jump from a loop to a
place outside makes Mixxx end the loop: it would play one more round and stop. So every start is brought into the loop, where its end
comes before its start. The slot keeps a whole beat around the cue in memory, to be able to start anywhere there at once, and what
comes before the loop: a player remembers 13.7 s, and a longer loop would have lost that when it goes round. With `pad_start` at 1 it may
have to start anywhere in its first bar, and so it keeps the place where that would be now as well.

A loop that is turned down to nothing (the knob's last 64th, −40 dB) is to everybody else like one that is stopped. Turned up again it
starts anew, in time with whoever it is by then. Only if a deck leads it does that go on, because its record waits for it.

After that `WaxPace` keeps it in time as `WaxLoop::follow()` does a loop on a deck: only by its speed, at most 2 % beside the other's
tempo, closer than 3 ms being close enough. It is given up at 0.15 of a beat, or as soon as the other's tempo is more than
6 % off what it was two seconds ago (`WaxSteady`): nobody moves a pitch fader like that, it is a hand or the motor's brake. Then the loop goes on as fast as it
was two seconds ago. With the first rule alone a turntable that was switched off took the loop along for a moment, by 3 % if it stops within a second and by 6 in
four; now it is 0.3 and 1.3. It is taken up again when both the place and the tempo are right. After 8 s
without, another one is looked for that is in time already, and if there is none it goes on alone, for good.

**Half a beat over.** All of this goes by lines: the loop's own, which come from the live detector, and those of a track, which come from
Mixxx's analysis. If one of the two is half a beat over, the loop comes back between the kicks, neatly. With `wax_beats_half` the
loop's beats are half way between its lines, for itself, for whoever goes along with it, and for the panel link; and what is playing jumps
by half a beat, the way that leaves its one closer to where it was pressed. So to everybody else nothing has moved but the sound. On the
bench, over a track with its lines on the hats: kicks 248 ms apart before the press, 0 ms after it and after the next start.

Mixxx's own SYNC is not used, for two reasons. It knows nothing of records. And a sampler that is synced counts as a playing deck in it: two
decks and a sampler are then a different thing from two decks.

**Key lock** is switched on when the tempo differs by more than 0.6 % (a tenth of a semitone), and is not switched off while the loop
plays, because that would be heard. With the box's setting (Rubber Band, faster) hits stay where they belong to within 1.2 ms nine
times out of ten. It costs time, though. Every loop that comes back at another tempo has its own, and this is what Rubber Band alone takes of a
buffer of 5.33 ms on the box (31 December, beside Mixxx playing, at the lowest priority):

| loops of 48 kHz | while they play, 99 % | when they begin, or go round, all with the same buffer |
|---|---|---|
| 1 | 0.3 ms | 0.8 to 1.0 ms |
| 4 | about 1.0 | 3.2 to 4 |
| 8 | 2.1, at worst 4.1 | 6.8 to 8.6: more than there is |

A file of 44.1 kHz takes twice as long. So `WaxCompany` sees to it that what begins with one buffer takes no more than 2.6 ms (two with
256 frames, one with 128), and that there are never more than six; whoever has to wait for that begins a buffer later and is put where it
belongs by then. The seventh loop plays without: in time, but higher or lower. `[Wax],follow` at 0 is the way out: then none needs any.

**The first one of a process** took 6 ms, because Rubber Band has FFTW make its plans then, and Mixxx makes it in the real-time thread: a gap at the
first track after every start. The plans last as long as there is a stretcher, so `EngineBufferScaleRubberBand` keeps one from the start. The others then take
less than 1 ms to make.

The volume knob (SHIFT + AUTO LOOP) turns `pregain`, the knob that the panel shows for each sampler. In the mapping
(`banks.py`), a loop that was turned down to nothing is as loud as it was made the next time that it is started: on a pad there
is no telling why nothing is heard.

`pi/panel-link` lets a track SYNC to a sampler that says `wax_leads`. Its README has the numbers.

Not looked after: a loop that is played backwards. It would start anew in every buffer. Nothing on this box plays a sampler
backwards.

## What a pad does

**It takes** with a loop of its own. `WaxTake` has a `WaxLoop` that fills from the same memory as the deck's, plays into a buffer that nobody hears, and
hands its sound over by a `WaxThrow`, to the same thread, shelf and loader as a throw. So a loop from a pad is cut, joined, stored and loaded by the code that
does it for the deck's, and is the same (rule 15). Each deck has four of them; with the deck's own, 11 MB each. It begins with the nearest bar by the count (`WaxGrid`), which may be half over
already. If the needle goes up it keeps the whole bars that there are; if the beat is lost for good, and not only for a break, it drops what it has. When the DJ says
something about the beats it begins again from the right place, as long as nothing has been stored.

**Who sees what is pressed.** A press is one control, `wax_pad`, for the mixer's button and for the screen alike, and goes through a queue like that of the
slices. What it does is decided on the audio thread (`WaxSamplerPad`), before anybody plays the next buffer, from what is in the sampler at that moment. The
mapping knows nothing of it but its light. `WaxPad` turns the state into what is shown; there is nothing of Mixxx in it, so all of it is tested by itself.

**It waits for the one.** Whoever plays has a `WaxPace::Beat`: tempo, place in the beat, and now the number of the beat in its bar, or 0 if nobody knows. For a
record that is the count (`WaxGrid::count()`), for a loop the beats since its one, and for a track the bars that its waveform draws (`beat_count`, from the first marker of its
grid, as patch 0016 draws them). `WaxEncore::startOnOne()` starts the sampler in the buffer in which the leader's one comes, from the quiet before the loop's own
one, so that its first hit is whole; `endsBar()` stops it in the quiet before the next one. A player fades in and out over one buffer, and that is where these fades are.

**Who leads** is whoever has played the longest and goes along with nobody. When that one is gone the loop leads from that very buffer on (before, it was 8 s until
others could go by it, and a second pad that was pressed meanwhile started out of step). One that others go by keeps its own time when it is started again.

**CUE is the one for all of them.** `WaxGiven` keeps for each loop of the record on the deck by how many beats its one is wrong. What is of this record
only gets another name for its beats: nothing that is heard moves, and the main cue of its track goes there when the loader has a moment. Loops from
elsewhere that go along with the deck jump by whole beats, and `WaxPace::Beat::said` is how they know.

**How loud a loop is** is kept in the comment of its track (`level 0.750`), beside its beats. A volume knob belongs to the slot, not to what is in it, and
it would be lost with the first restart.

## A loop over its own record

The same kick twice, some milliseconds apart, sounds hollow, and the beats of the detector are no better than some milliseconds. `WaxMatch` steers the deck's loop
by comparing hits. For a loop in a sampler there is something better to go by: it *is* the record, so the two waveforms are the same.

`WaxTwin` compares the last second of what the deck was heard to play with what the loop has at that place: below 5 kHz, every fourth sample, 12 ms either way, four times a second.
One look says little, because one bar is not the same as the next, and a bass line can be alike one period further on. What the drums have in common stays.
So it adds up what the last eight looks have in common, and is sure if one place is 1.25 times as good as any that is not beside it; more than 2 ms from
where it was said to be, it has to be five times as good as the average. It then goes half of the way at each look.

`WaxTwins` does that for all loops of the record that is on, also for those that wait: so it is known when they are started, and the first hit is right. It
hears the deck behind its EQ (`EngineDeck` calls `WaxDeck::heard()`), so what that holds back is in it. What it says goes to `WaxPace` by way of
`WaxCompany::Member::farther()`, on top of the beats. If the sound says nothing, the loop goes by the beats, as before.

When the deck's beats are suddenly somewhere else, either they were wrong and the loop must stay, or the record has been moved and the loop must go along.
The sound cannot say which if it was by more than 12 ms. `WaxGrid::displaced()` can: it adds up how far the record itself was moved, by a hand or because the
fader was noticed late, and not what only corrects its beats. After a push of 35 ms (on the bench) the pad is with its record again within a second of its being
known, and after one of 70 ms within four.

On the bench with the classes themselves, the box's EQ, and a record that drifts by up to 0.1 % (24 of the owner's songs; in 5 of them the pad went by a beat
elsewhere than the record has it, a quarter or a half off, which is the detector's mistake; the figures are from the other 19, from 3 s after the loop was taken):

| off by | half of the time | nine tenths | within 1 ms | 2 ms | 5 ms |
|---|---|---|---|---|---|
| by the beats alone | 1.01 ms | 3.14 ms | | | |
| by the sound | 0.38 ms | 1.44 ms | 84 % | 93 % | 99.6 % |

It is sure for 71 % of the time, and then right within 1.4 ms in 99 % of it. Before, a pad was 1.6 ms ahead of its record all the time, by the EQ.

## The parts

**Another program takes the loops apart** ([pi/stems](../pi/stems/README.md)): it needs a gigabyte of memory and threads of its own, and Mixxx must not stumble. The two talk
through files in `Loops/.parts`: Mixxx writes `NAME.want`, the program answers with `NAME.wav` or `NAME.failed`, and Mixxx deletes them, the `.want`
first. `WaxPartsLoader` looks every half a second, only while something is wanted, and reads one file at a time on a thread of its own. When nothing has
been answered for 90 s it says that there are no parts (3), and goes on looking: an answer counts whenever it comes.

**Mixxx plays the loop less what is off,** not the sum of what is on: `out = g_other · loop + Σ (g_part − g_other) · part`, for the three that are stored. With all of them on
that is the loop, bit for bit, and it is not even computed. It is done where the sampler reads its file (`CachingReader::read()`), so tempo, key lock, the loop's join and
its fades come after it and need to know nothing. A part goes on or off within 240 frames, 5 ms, at the place where it is heard (`parts_change` 0), or within a beat (1).

**As an echo** (2) it is off within 5 ms too, and rings out: what it was for the last beat comes back after three quarters of a beat, half as loud each time, without its
lowest and highest notes, and is gone after four beats. That is `WaxEcho`, the same that the deck's loop leaves with. Nobody knows beforehand that a part goes off, so its
last beat is fetched from the parts frame by frame, each as the echo needs it, with 5 ms of fade at both ends. A part that goes off while others still ring is
added to them. What was read twice, as a player does at the loop's end, gets the very same echo: `WaxParts` remembers the last frames with theirs.

The parts are floats in memory, 9 MB for 8 s. `WaxHandover` gives them to the audio thread, which neither waits for them nor frees them.

## Split cue

`WaxSplit::process()` comes at the very end of `EngineMixer::process()`: the headphones, the buses, the recording, the meters and the deck's own twin have had the
decks' sound by then, and nobody reads it any more but the outputs to the mixer. It looks at the two faders. When one of them has been at 0 for a second and
the other deck or the samplers have been louder than −50 dB within the last ten, that deck's output becomes its own mono on the left and the others' on
the right, over 10 ms. The first message that the fader is not at 0 takes it back over 5 ms.

It is not known how long the mixer takes to tell of its fader. With a buffer of 5.3 ms and the way through the bridge it should be some 20 ms until the
split is gone, in which a fader hardly opens.

## A pad in the headphones

The DJ holds a channel's CUE and presses a pad. `WaxListen`, one for all, knows which sampler that is and in the place of which deck, and says why not:
the mapping has to have said that the fader is at 0. It asks for that in every buffer, and once the answer is no it stays no until the next press.
With both CUE buttons held it is the deck whose fader is down.

**Whose a press is** is decided when it is pressed, not when the audio thread looks at it (`WaxSamplerPad::slotPad()` puts a `Listen` or a `Press` into the queue): CUE let
go of within the same 5 ms must not make it one for the room.

**It starts at once, and in the bar:** `WaxEncore::startInBar()` is `startOnOne()` for which it is never too late. A sample begins at its cue. From the next
press on, or when there is no answer any more, it stops as a pad that is emptied does, with its fade of one buffer.

**Never in the room.** From the buffer in which it starts `EngineMixer` leaves that sampler out of every bus, and until one buffer *after* it has stopped:
if the main thread has stopped it, because something else is loaded there, the fade comes in the next buffer. (At first it did not wait, and those 10 ms went
to the room: the test `WhateverEndsItTheRoomHearsNothing`.) A sampler that the room hears already stays where it is, and is only copied. Two more tests
press the pads, CUE, the fader and the switches at random and compare every buffer: what the room gets, what the headphones get, and what either should.

`WaxSplit` gets its sound and puts it in the place of the deck's, over 5 ms and back, divided by the mixer's TRIM if that is above 1. It does so before it
splits: so with split cue on, the loop is on the left and the room on the right.

**The pads say so beforehand.** 0.3 s after CUE went down `WWaxPad` has *listen* in place of a full pad's word, or what is in the way of it
(`WaxListen::whyNot()`, the same answer that a press would get). That is there because of the one thing nobody can see otherwise: whether the mixer has
told the box of CUE at all. The wait is for those who tap CUE for its light: then the word never changes. A fader that moves does not make the pads
paint themselves. The one that is in the headphones says *listening*, by `wax_pad_cued`: the word is for the headphones, the light for the room.

**Nobody goes by it:** `wax_leads` is 0, and `WaxCompany` takes it for a leader only if the room hears nobody, as it does with a deck that is only cued.

Measured in the real program with the real mapping, on the stand-in mixer, from the button to what goes into the mixer's three stereo inputs: its
kicks are 0 to 1 ms from the record's; the samplers' bus is all zeros meanwhile; and a loop that the room hears too is the same in both, bit for bit.

## What the audio thread must not wait for

The box plays buffers of 256 frames, 5.33 ms, and there are two of them. From the moment at which the audio thread is woken it has about
4.3 ms. If it takes longer, the driver counts an interruption (`capture.xruns` in `/proc/asound/DJMT1Audio/stats`), both streams begin
anew, and that is heard.

**It is not computing that takes too long.** On the box itself, 1 January 2027: the whole engine with two decks and eight pads, at the
lowest priority beside the Mixxx that ran there, each thing that a DJ can do six times. In ms:

| | usual | at most |
|---|---|---|
| one deck on thru, two | 0.05, 0.08 | 0.13, 0.17 |
| eight pads, ready | 0.14 | 0.34 |
| eight pads play | 0.26 | 0.9 |
| something begins or ends: a pad, its parts with an echo, a loop, the filter, thru, the needle | | 0.35 to 0.75 |
| a pad begins with key lock | | 1.3 |
| six pads play with key lock | 1.8 | 2.5, once 3.1 |

With the processor's caches emptied before every buffer little takes twice as long (one deck 0.09, eight pads that play 0.44), and much as long
as before (six pads with key lock 1.85).

**It is memory.** In the evening of 1 January the sound was interrupted once while the owner played, 20 s after a loop had been taken apart. Nobody
was recording then, but a recording of what the kernel did with the audio thread caught the next ones in the act. The kernel moves pages about to have its free memory in
large pieces ("compaction"). It takes up to 1900 pages away at once, 30 MB, copies them, and puts them back, and whoever touches one of
them waits until then: up to 7.8 ms. It does so ahead of need, and on this box it soon believes there is need: Raspberry Pi OS divides the
memory into eight nodes (`numa=fake=8`), and with pages of 16 KB a large piece is one of 32 MB. Each loop that was taken apart made
it move 21,000 to 31,000 pages.

What is done about it:

1. The package brings two settings of the kernel, `/usr/lib/sysctl.d/60-mixxx-appliance-live.conf`. `vm.compaction_proactiveness = 0`: nothing
   ahead of need. Taking a loop apart then moved no page at all, twice out of twice. `vm.compact_unevictable_allowed = 0`: locked
   memory stays where it is, whatever the need.
2. Mixxx locks its memory (`src/util/memorylock.h`), all that it uses, and only that. Tried on the box with 48 MB of a small program, in a memory full of
   holes, and the kernel told to tidy up: of 3072 pages it moved 1700 to 2000, with the lock alone 1700 to 2200, and with the lock and the second
   setting none, three times out of three. They are not swapped out either. Qt's JavaScript, in which the mapping runs, gives memory back
   in a way that does not work with locked memory; the box's Qt (6.8.2) knows that, and clears it itself.
3. Mixxx reads its own code at the start, and that of the libraries that the audio thread uses. Otherwise a page of it is read when it is first
   needed: up to 4 ms each on the bench, 8 times in three and a half minutes of random hands. Now not once in five.
4. Each player makes its stretchers before there is any sound, and not with its first track (1.3 ms). And one that begins
   clears as much of its memory as it needs, and not all of it (1.3 MB).

**To see it:** Mixxx writes a line with "interrupted" into its log, at most two in a second. For what the kernel did, see
[pi/recorder](../pi/recorder/README.md). Until this version is on the box, anything that fills its memory can interrupt the sound, also a `find /`
over ssh.

Mixxx's own threads are not in each other's way: in five minutes of random hands the audio thread never waited more than 0.3 ms for another one
of them, but for the moment at which Mixxx is closed.

## Building and trying it on a Mac

```sh
pc/build/mac-mixxx.sh image            # once
pc/build/mac-mixxx.sh build            # Mixxx and its tests
pc/build/mac-mixxx.sh test 'Wax*:WWaxPad*'   # these; without an argument all of Mixxx's
pc/build/mac-mixxx.sh deb              # the package
```

It works on the Mixxx checkout `../mixxx`, or `MIXXX=folder`. A Raspberry Pi 5 takes 1.9 times as long as an M5 for this
code (measured with `djmt1-bpm` on both).
