# Mixxx core patches

Terminal-wide loads on stock Mixxx 2.5+, but several of the things it does
need core changes that are not upstream yet. They are here so this repository
stands on its own: without them the skin still runs, and the list below says
what you lose.

These are the `src/` parts of commits on a Mixxx working branch. Three of those
commits also changed the Terminal skin that lives in the Mixxx tree; that half
is not here, which is why two subjects mention a skin whose files the patch
does not touch.

## Applying

Against Mixxx `main` at
`5adc3efebf33918b1e46bb4b0f5e342d8c39655e` (*Merge pull request #17002 from
mixxxdj/sync-branch-2.6-to-main*):

```bash
cd /path/to/mixxx
git checkout -b terminal-wide 5adc3efebf33918b1e46bb4b0f5e342d8c39655e
git am /path/to/mixxx-terminal-wide/patches/*.patch
```

All but 0024, 0029, 0032, 0035 and 0051 are small, and they touch quiet corners, so
they usually rebase onto a newer `main` without trouble. (0024 is 22,000 lines,
0029 14,500, 0032 3,700, 0035 2,200 and 0051 3,100, nearly all of them in files of
their own.) Nothing here is required to *build*: drop any patch you do not want and
the rest still apply, but for 0026 to 0029, 0031 to 0044, 0046 to 0053 and 0056,
which go on from 0024 and from each other (0033 from 0025 as well). Of 0054 that
goes for the test only.

## What each one is for

| Patch | Without it |
|---|---|
| 0001 RGB overview honours the skin's waveform colours | the overview keeps Mixxx's own colours while the waveform follows the scheme |
| 0002 skins can override the library sidebar icons | the sidebar keeps Mixxx's built-in orange icons |
| 0003 skin-provided icons drawn without the selection tint | an overridden icon is tinted when its row is selected |
| 0004 tree-item icons go through the same override | playlists, crates and history keep the built-in icons |
| 0005 per-scheme icon directory (`library/<scheme>/`) | all four schemes share one icon set, so three of them get the wrong hue |
| 0006 `<UseCueColor>` and `<TrackTableBackgroundColorOpacity>` | the monochrome schemes get a stray coloured hotcue marker and a track-colour wash |
| 0007 vertical waveform rotation | **the *two columns* lane arrangement renders wrong** — the one functional loss; stay on *two rows* |
| 0008 clear the long-press pixmap | coloured fringing around a button held down |
| 0009 delete a chain preset from its unit | the fx page can save presets but not remove one |
| 0010 `WKey` honours the skin's alignment | the deck's key reads centred instead of from the left |
| 0011 gap between the key colour bar and the key text | the bar and the first glyph butt together |
| 0013 library device lists follow mounts | a USB drive plugged in or pulled mid-session only shows up in (or leaves) Computer > Removable Devices, Rekordbox and Serato when that node is collapsed and expanded again |
| 0014 numbered library favorites for controllers | SHIFT + the DJM-T1's effect buttons do nothing: DJM-T1_Custom binds them to `[Library],favorite_N_*`, which do not exist, so there is no jumping straight to a stored crate, playlist, folder or Rekordbox/Serato playlist |
| 0015 `[App],shutdown` asks, then quits | the options page's *shut down* button does nothing, so a panel with no keyboard has no way to quit Mixxx or, on the appliance, turn the box off |
| 0016 bars on the beat grid, numbered | every beat line looks the same: no wider, brighter line on each bar's first beat, no bar numbers along the top of the waveform, and no `beats_downbeat_earlier`/`_later` to move where bar 1 starts |
| 0017 `[Library],HonorExternalMetadata` | grids and cues changed in Serato or Rekordbox after Mixxx first saw a track stay as Mixxx first read them (not a skin feature; the appliance sets it in `mixxx.cfg`) |
| 0018 `<OnScreenKeyboard>` | no keyboard comes up when the browse page's search line is tapped, so a panel with no keyboard cannot search; the page is otherwise unchanged |
| 0019 key text in the chosen notation | a Serato or Rekordbox crate shows its keys as the other software wrote them, often "Am" next to "8A", whatever notation Mixxx is set to (not a skin feature; the appliance sets `[Key],KeyNotation` to Lancelot) |
| 0020 key colours from key text | a Serato or Rekordbox crate's keys have no colour bar beside them |
| 0021 Serato track lengths | no track in a Serato crate shows its length (not a skin feature) |
| 0022 `<WifiSettings>` and a full keyboard | the options page's *wi-fi → networks* opens an empty page, so a panel with no keyboard has no way to join a new Wi-Fi network |
| 0023 sample rate published before vinyl decoders start | on a 48 kHz interface such as the DJM-T1, control records play tracks 8% slow (not a skin feature) |
| 0024 a record on passthrough gets a beat, a loop and a waveform | there is no [live loop](../../docs/live-loop.md): on *thru* the deck shows no beat count and no waveform of the record, the loop knob and the hot cue pads do nothing to it, no loop can be sliced or thrown to a sampler, and the switches for it do not appear on the options page. SYNC to a record goes by the [panel link](../../pi/panel-link/) alone |
| 0025 the Filter effect is silent at both ends | with the filter knob all the way to the left a kick is still heard, about 20 dB quieter |
| 0026 the needle is up when the groove's hiss is gone | the needle in the hand counts as music, and what the box knew of the last record goes on for the next one |
| 0027 the next track on the same side has a tempo of its own | with the needle down from one track to the next, one in ten to one in five of the next ones is not read right for more than a minute, and its loops have the wrong length |
| 0028 tapped along, a record has a beat at the third tap | a new record has its beat after 6 to 20 seconds, and tapping along on CUE or the hot cue pads only says which beat is the one |
| 0029 loops of a record in the sampler's pads, their parts, and split cue | the sampler's pads take nothing from a record on *thru* but the loop its deck is playing, and start and stop on the nearest beat instead of the bar. There is no strip of pads along the bottom (`<WaxPad>`), nothing takes a loop's drums, bass or vocals away ([pi/stems](../../pi/stems/) has nobody to ask it), SHIFT + ACTIVE does not say which beat of a track is the one, and no channel is split between the ears |
| 0030 Rubber Band: no gap in the sound when the first track is loaded | with key lock on *faster* (Rubber Band) and a buffer of 5.3 ms, the first track loaded after a start, on any deck, makes a short gap in everything that Mixxx plays. It needs none of the others |
| 0031 a pad of the sampler in the headphones only | with the headphone CUE of a channel held whose fader is down, a pad plays in the room like any other, and the right one of the two buttons beside *cue: split, pads* does nothing |
| 0032 the pads after their first evening | a pad's loop stops at the end of the bar and never at once, and one press too many with SHIFT empties it. A stem can only be cut, not ring out, and its page cannot be opened before the stems are there. The pads do not say what a press with SHIFT would do, and most of the switches on the options page's *sampler pads* do nothing |
| 0033 the filter of a DJ mixer | *dj* for the filter knob on the options page does nothing: it is Mixxx's own, 12 dB an octave, and silent at both ends |
| 0034 every sampler has a quick effect of its own | there is no filter for one loop: *filter knob, in the stems* on the options page does nothing |
| 0035 live stems, an experiment | there are no [live stems](../../docs/live-stems.md): no row for them on the options page, and no buttons on the deck for a record without its vocals or its drums. With it, but without the file of its network, it is the same |
| 0036 a loop that starts at once has its sound at once | with *at once* for the start of a loop on the options page, one that starts in the middle of a bar for the first time can be silent for a moment. And a tick is heard when *record tools* is switched off while the vocals or the drums are left out |
| 0037 effects go by the record's beat | on *thru* an echo or a flanger goes by the beat of the track that is loaded under the record |
| 0038 a pad says how fast its loop is, and whom it goes by | no pad shows a tempo |
| 0039 a SYNC that does nothing is counted | on *thru* the deck does not say why SYNC does nothing |
| 0040 nobody goes by a track that is not heard | SYNC on one deck takes its tempo from the track that is loaded under the record on the other |
| 0041 who leads, and how the others go with them | nothing says what is locked: no blue, no orange, no *lead* |
| 0042 a hand on a record is noticed without a loop, too | after a push by hand the beat is off for 6 to 15 seconds: too long to put two records in time by looking at it |
| 0043 whoever goes by a record is told that a hand has moved it | a track on SYNC stays a quarter of a beat beside the record after a bigger push. And a pad that goes along with nobody says that it leads |
| 0044 the beats are found again after a move of the pitch fader | after a big one they are off by up to a fifth, for up to 18 seconds once somebody has counted |
| 0045 a loop that ends where its file does goes on | about once in half an hour a pad that plays stops all by itself. It needs none of the others |
| 0046 a pad goes along when its record is moved a little | a loop over its own record is 30 ms off for ten seconds after a small push |

| 0047 a loop that was kept comes in on the next one | the hot cue pads of a deck on *thru* count, but keep no loops. It takes 0047 to 0049, 0051 and 0052 for that |
| 0048 a loop that was kept can be kept again, shortened, thrown, and taken back | see 0047 |
| 0049 four buttons that keep the loops of a record | see 0047 |
| 0050 a turntable that is switched off does not pull the loops of the pads down | a pad that goes along with a record runs down with it for a moment when the turntable is switched off |
| 0051 the hot cue buttons of a deck on passthrough keep its loops | see 0047 |
| 0052 `<WaxCue>` | see 0047. And the deck does not show the count either, for that is where it is now |
| 0053 what is in the samplers is written down three seconds after it has changed | after the plug has been pulled the samplers have what they had when Mixxx last ended by itself |
| 0054 what a player stretches with is made before there is any sound | the first track of every deck and every sampler takes the audio thread a millisecond more |
| 0055 Mixxx stays in memory | the sound can be interrupted when the system moves memory about, and when a piece of the program has to be read from the card. Two settings of the system belong to it, which come with the package of this branch ([why](../../docs/live-loop-build.md#what-the-audio-thread-must-not-wait-for)). It needs none of the others |
| 0056 a line in the log when the sound was interrupted | nobody can tell afterwards when that was |
| 0057 a switch stays where it was put even if somebody pulls the plug | what was switched on the options page since the start is as it was before after the plug has been pulled. It needs none of the others |
| 0058 SIGTERM ends Mixxx the proper way | when the mixer has been switched off and on while a track plays, Mixxx asks on the panel whether it may exit, and after 30 s the kiosk kills it whatever the answer was: nothing is saved, not even a new hot cue. With the patch it starts again within a second, and all is saved. It needs none of the others |
| 0059 Mixxx ends with its main window | if another window is open at a shut down, the panel gets black around it and the Pi stays on. It needs none of the others |
| 0060 what SHIFT means is settled when the finger comes down | a hot cue button that is held with SHIFT to drop the loop which it is just getting, while that loop is let go of: the next press of it is the end of Mixxx |
| 0061 which one a loop comes in on is settled when it is asked for | a loop that waits comes in in the middle of a bar if the beats turn out to be some milliseconds from where they were, or the pitch fader is moved. And one of one or two beats goes out before the bar is over |
| 0062 what is to come in still does if the loop before it is stopped | a loop that was asked for never comes if the needle is lifted or the sampler is stopped before it is in |
| 0063 nothing ticks in the echo of a loop that makes room for the next | it does, three quarters of a beat after a loop was asked for a little late |
| 0064 what is kept is never half of one loop and half of another | it is, within half a second after a loop was over and another one asked for |
| 0065 the sampler that has a loop knows it again, also if it was kept | one hears the same loop twice if a hot cue button plays it and the pad that has it too is tapped |
| 0066 no report of the scan at the start over a full screen | if the stick with the music is not in, or has something new on it, a window comes up at the start, and the panel does not react until somebody has pressed its OK. It needs none of the others |
| 0067 with SHIFT a third of a second empties a pad, or brings it back | both take 0.8 s, which is longer than it needs: a quick tap lasts 0.15 s |
| 0068 a stored loop is on the card before the samplers' bank names it | if somebody pulls the plug within half a minute after a pad has taken a loop, Mixxx can start with a box that says it could not load a track, and the panel waits for its OK |
| 0069 what counts frames stops at long ago | nothing that anybody hears: after a night on passthrough three counters run over |

0007, 0013 to 0069 cost features. The rest are cosmetic, and the skin is built to
degrade quietly without them.

There is no 0012 here. It was wet-only effect units, for post-fader effects
returns sent to the master past the hardware mixer's faders, and it is kept with
the skin and mapping that used it on the `post-fader-fx` branch of this
repository (and of djm-t1-linux). The number stays unused so that 0013 keeps the
name it is known by elsewhere.
