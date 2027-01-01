# Panel link: buttons on the panel that act on the Pi

A Mixxx skin button can only set a Mixxx control; it cannot run a command. This
connects such controls to the Pi:

```
options page ─ [TerminalWide],wled_tap ─▶ T1 panel link mapping ─ MIDI Through ─▶ djm-panel.py
      ▲                                                                              │ systemctl --user
      └────── [TerminalWide],wled_state ◀─ the mapping ◀─ MIDI Through ◀─ its state ──┘ start/stop djm-wled
```

"Midi Through" is a loopback port ALSA always has, so it is there before Mixxx
starts (Mixxx only looks for controllers then). Nothing sent on it reaches the
mixer, and the DJM-T1 mapping is not involved.

For now there is one button: **options > lights > wled strip** ([pi/wled-ddp](../wled-ddp)).
It shows what the light is doing, not what was asked for:

| Text | Meaning |
|---|---|
| off / on | the light service is stopped / has found the strip and is sending |
| looking | started, looking for the strip (about 5 s at most) |
| no strip | the strip does not answer; press to try again |
| error | the service failed: `~/.local/bin/djm-wled status` |
| no link | Mixxx does not hear `djm-panel`, or the mapping is off |

The light is off after a reboot. Under it, **effect** steps through the light's effects and
**phone radio** switches [pi/radio](../radio) on and off.

## The tempo of an ordinary record

With thru on, or no track on the deck, the deck's bpm box says **wax** and shows the
tempo of the record that is playing; 0.0 means it is not sure. The lamp under the word
blinks on each beat, and more faintly on whatever it hears before it has a tempo. A tap
on the box, or SHIFT + CH CUE (TAP) on the mixer, makes it forget and listen again (about
8 s). It also lets go by itself: after three seconds of silence, after 30 s without a
beat, or when a different tempo has clearly fitted better for ten. `djm-panel` runs
`djmt1-bpm` (djm-t1-linux, `bpm/`) on the driver's monitor PCM and passes the number on.
It needs two things on the Pi, and without them the box simply reads 0.0:

- the driver from djm-t1-linux branch `bpm/detector`, with `monitor=1` added to
  `/etc/modprobe.d/djmt1_audio.conf`;
- `djmt1-bpm`, built there with `make -C bpm`, in `~/.local/bin`.

While it listens it keeps the driver loaded: stop `djm-panel` before `rmmod`.

On 57 tracks it was not tuned on, 84 % read within 0.5 bpm of Mixxx's own analysis
(89 % allowing for half or double tempo), with a first reading a median of 7 s into the track
(one in ten took 24 s or more). Of the seconds it showed a tempo, 6 in 100 were plainly wrong
(more than 2 % off, not half or double).

Breakbeats read as well as the rest: 14 breaks and big beat tracks, started from six places
each, were within 1 % of Mixxx for 90 % of the time, had no tempo for 9 % and a wrong one for
1 %. The first 15 to 30 s after the needle goes down can be wrong; a tap starts it again.
It reads 75-150 bpm, so drum and bass at 174 shows as 87. On the Pi it uses about 1 % of one core.
**Not yet tried on a real music record.**

## Its key

Where a track shows its key, a record shows a dim **~8A** once `djmt1-bpm` has one: usually
after about a minute, and for one record in ten never. It is a hint. On 58 tracks it was
not tuned on it agreed with Mixxx 59 % of the time and was mixable with Mixxx's key 74 %;
one in six showed a key that would clash. It says the key as it sounds, pitch fader included.
**Not yet tried on a real record.**

**options > records > key hint** switches it off: `djmt1-bpm` then does not listen for it
(the tempo starts afresh, about 8 s). It costs 0.3 % of one core of the Pi, for both decks;
tempo and beats cost 1.1 %.

## SYNC to a record

**It is off until switched on:** options > records > vinyl sync. Off, SYNC is
Mixxx's own whatever is playing. It is Mixxx's sync either way: this only makes the record
lead, by steering Mixxx's internal clock.

With an ordinary record on one deck and a track on the other, SYNC on the track's deck
follows the record: its tempo, and its beat. **Hold SYNC for a third of a second** to
keep it on; a short press only takes the tempo, once. Both are how SYNC works anyway.
With no record in play nothing here does anything, and SYNC between two tracks is Mixxx's
own.

1. Start the record on thru (or on PHONO, with no track on that deck) and wait for its bpm.
2. Load the track on the other deck and hold SYNC. It takes the record's tempo.
3. Press play **on the beat, at the phrase**. It finds the beat, not the one.

The lamp under the track's `bpm` is lit when it is on the beat, dim while it gets there or
holds on without one. The track is only ever run a little fast or slow, by 3 % at most,
never moved. Nothing is written to it: no beatgrid, no cues.

- **Where the beat is, the DJ says.** `djmt1-bpm` moves its beat by a quarter or a half
  about once a minute on real music, so what gets corrected is the distance to the nearest
  quarter of a beat: a start up to 60 ms off at 120 bpm is put right, a worse one is not.
  SYNC held on a track that is *already playing* has only `djmt1-bpm` to go by, and more
  often ends up beside the beat.
- **The pitch fader** is followed up to 8 %, but `djmt1-bpm` hears it 4 to 5 s late:
  after a quick 4 % the two are apart by up to 190 ms and back together after 15 s. Ride it
  gently, or not at all in a blend.
- **No beat to hear** (a breakdown, a tap on the box): the track keeps the last tempo and
  picks up again when the beat returns. The same if the tempo jumps somewhere else, which
  is another record or a mistake: a playing track is not dragged after it. SYNC off and
  held again takes the new tempo.
- **Needle up, thru off, a track put on the record's deck:** it lets go, and the track
  plays on at its tempo. To follow another record, press SYNC again.
- A tempo more than 15 % from the track's own, its half or its double is not followed.
- With `quant` off a hot cue lands where it was pressed and the track stays off by that
  much; with it on, the jump keeps the beat.
- SYNC turns vinyl control off on its deck, as always: a track on a control record cannot
  follow.
- Pitch bends (SHIFT + FX ASSIGN) move the track against the record, and it stays there.

### The timing has to be set by ear

**options > records > track later**, 3 ms a press, minus for earlier. It is
kept. What it adds to is worked out for Mixxx's 256-frame buffer and the driver's 4 x 1 ms;
only the last line but one is measured:

| ms | |
|---|---|
| 25 | a beat's message arrives this long before the needle reaches the beat (`--beat-lead 40`, less 5 ms frames, the way in, starting `aseqsend`, Mixxx looking every 5 ms) |
| +18 | later, a record on thru is heard; on PHONO +1 |
| -13 | the clock is read this long before that moment is heard |
| -4 | `djmt1-bpm`'s beat is this long after the hit, Mixxx's grid line right on it (medians of 127 of the owner's tracks, as Mixxx itself decodes them; tracks differ by a few ms, live drummers by more) |
| **27** | thru (PHONO 10), and 1 ms for the rounding |

A different buffer size changes it, and so may keylock. If the record is on PHONO while
thru is on, it is 17 ms out.

(It was 47 and 30 at first, which made the track 21 ms late. The hits had been looked up in
the MP3s as ffmpeg decodes them, and Mixxx starts an MP3 at another sample.)

### With the Mixxx that loops records

The Mixxx of [the live loop](../../docs/live-loop.md) has the beat of a record on thru itself,
and of the loop while one runs. With `[Wax],present` and `[Wax],enabled` at 1, the bpm box, the
lamp and SYNC go by that alone. Of `djm-panel` only the faint blinks before there is a tempo are
left, and its word that there is no record any more:

- no messages in between, so nothing to work out but the 5 ms between its beat and a grid line;
- SYNC to a loop is SYNC to something that does not drift. When it is let go, the track is
  taken back to the record: by whole beats, so a track whose own grid was half a beat over stays
  as it was;
- **a hand on the record is no mistake.** That Mixxx hears it 2 to 3 s later and says so
  (`wax_pushed`), and the track goes after it, however far that was, 3 % faster or slower at most.
  In the model it is back within 10 ms 7 s after a push of 45 ms, 9 s after one of 90 and 12 s after
  one of 190. By `djmt1-bpm` alone it would go to the nearest quarter of a beat, as above, and stay
  there beside the record;
- **a changed record is noticed at once.** That Mixxx forgets the tempo as soon as the needle is up,
  and has the next one after 7 s or so; until then the box reads 0.0 and a playing track keeps its
  tempo. `djmt1-bpm` alone stands by the old one through 3 s of silence and well into the new record.
  In the model, a change in 1.5 s to a record 3.7 % faster leaves the track between 121.9 and 122.1;
  with both sources mixed it was pulled from 122 to 130 for a while. If the new record is within 1 %
  the track takes its tempo, but moves to its beat only if that is within 8 % of a beat;
- **a loop in a sampler** is something to follow too, one thrown there just now or one played again
  later. SYNC takes the record on the other deck if there is one, then a track that plays there,
  as ever, and only then the first sampler with a loop to go by (`[SamplerN],wax_leads` 1: it
  plays, is not turned down to nothing, and goes by nobody itself). A track that follows a loop
  stays with it when it is thrown to a sampler and the needle goes up, also when the next record
  comes down. It is over when that sampler stops or is turned down to nothing: the track keeps its
  tempo. If the record is brought back instead, it is the record's again.
  In the model a track is within 10 ms of such a loop 3 to 5 s after SYNC, and from then on within
  1.5 ms. If the DJ moves the loop over by half a beat (`[SamplerN],wax_beats_half`), the track does
  not go after it;
- **two tracks with SYNC on, and such a loop:** the clock is steered for the one that plays, or for the
  first of the two. The other goes by the clock, as Mixxx has it: it can be stopped, loaded or put on
  thru, and nothing of that is heard in the one that plays. When the first one leaves, the other stays
  where the DJ has it, even if that is beside the beat (then its lamp stays dim). A track that is
  started goes to the nearest quarter of a beat, as ever;
- a tap on the bpm box starts Mixxx's count again as well.

A record on PHONO does not pass through Mixxx, and goes by `djm-panel` as before.

### How

[InternalClock] is made the explicit sync leader and only its `bpm` is written. Its
`beat_distance` is only read: Mixxx sets it from the deck whenever that starts, and from then
on the two run on the same tempo. Turning SYNC off makes Mixxx stand the clock down; otherwise
`sync_leader` is written 0 twice, once to make the clock an ordinary leader and once to let a
deck lead.

Checked against a model of those parts of Mixxx (`node sync_model.js T1-Panel-scripts.js`),
with the real detector listening to made-up drums with 0.2 % wow: 95 % of beats within 4 ms once
settled, 4 to 5 s after a start 40 ms off. With 103 real tracks as the record and play pressed
on the beat, 94 were followed, 85 of them steadily (typically within 4 ms of their usual place,
80 on the beat, 5 beside it), and 9 wandered: live drummers, and tracks whose own grid is
wrong.

Also run inside Mixxx's own engine, one song as the record and the same one as the track, so
that the sound itself says how far apart they are: about 5 ms at most once it has settled (9 at
worst, on four songs), and no more than that when a loop starts or ends. After a quick 3 % on
the pitch fader it took 13 s to get there. What that leaves out is the sound card, the mixer
and the needle. **Not yet heard by anyone.**

## Install

```sh
scp -r pi/panel-link griz@djm-t1.local:/tmp/
ssh griz@djm-t1.local 'bash /tmp/panel-link/install.sh'
```

The first run edits `mixxx.cfg`, so it closes and restarts Mixxx (not while a deck is
playing) and keeps `mixxx.cfg.bak-<time>`. It sets `[Controller] midi_through_enabled`
and `Midi_Through_Port-0`, and points the port at `T1-Panel.midi.xml`. The button is in
the Terminal-wide skin (`pc/deploy.sh --skin-only`).

Look at it: `journalctl --user-unit djm-panel -n 20`, and
`aseqdump -p "Midi Through"` for the messages.

## Messages (control changes on channel 16, but for the tempo)

| Direction | Controller | Value |
|---|---|---|
| panel to Pi | 0x10 | light: 127 on, 0 off |
| panel to Pi | 0x11 | asks for the state |
| panel to Pi | 0x12 | start deck 1 or 2's tempo again |
| panel to Pi | 0x13, 0x14 | the radio: 127 on, 0 off; the light's next effect |
| panel to Pi | 0x15 | listen for a record's key: 127 yes, 0 no |
| Pi to panel | 0x21, 0x22 | deck 1, deck 2: 1 a beat, 2 a hit before there is a tempo. The mapping sends 1 as well, for the beats of a track Mixxx plays; `djm-wled` moves the strip on them |
| Pi to panel | 0x20 | light: 0 off, 1 on, 2 looking, 3 no strip, 4 error; every 5 s, or twice a second while it changes |
| Pi to panel | 0x23, 0x24 | the radio, as 0x20; the light's effect: 0 plasma, 1 flow, 2 meter, 3 spectrum, 4 beat |
| Pi to panel | 0x25, 0x26 | deck 1, deck 2: the record's key, 1-12 for 1A-12A, 13-24 for 1B-12B, 0 not known |
| Pi to panel | 0x27 | whether it listens for the key |
| Pi to panel | pitch bend, channel 1 = deck 1, channel 2 = deck 2 | tempo in fiftieths of a bpm; 0 not sure, 1 no record there |

Another button is a control in `skin.xml`, a controller number here, and a branch in
`djm-panel.py`. "Restart Mixxx" and "restart Pi" (docs/backlog.md) would fit.

Tests: `python3 -m unittest` in this folder (the mapping's part needs Node).
