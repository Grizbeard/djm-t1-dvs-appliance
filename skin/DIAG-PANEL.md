# Diagnostics page for Terminal-wide: proposal and first implementation

Status, 21 December 2026: implemented on the branch `skin/diag-panel`, skin
only, **not deployed and not seen on the real panel, or in any Mixxx at
all.** Everything below marked *verified* was checked against the Mixxx
source in the fork checkout (`appliance/integration-skin`, at
`df107af`), not by running it. `generate.py --check` passes and every changed
XML and SVG file parses; that is all the testing there has been.

## What it is for

The playing pages have no meters on purpose (Terminal-wide README: "There is
no mixer and there are no level meters"): the DJM-T1 does the mixing and has
its own. This page is the opt-in exception, for the questions the mixer cannot
answer when something is wrong:

- Is Mixxx sending anything to the mixer, and is it clipping before it gets
  there?
- Is the timecode reaching Mixxx's decoder, and in what shape?
- Is vinyl control on, in which mode, and is it following the platter?
- Which effect units are actually in the path of which deck?
- Is the audio engine keeping up (xruns)?

Nothing on the page writes to the mix. Every widget is display-only except
*back* and the two *scope* buttons, which only switch the scope drawing on.

## Where it lives

**options → troubleshooting → diagnostics → meters.** It replaces the options
page until its *back* button is tapped, exactly as the Wi-Fi panel does, on
`[TerminalWide],diag_panel` (not persisted, so it never opens by itself).

Not a fifth tab, for two reasons:

1. **Width.** On the decks page the tab bar is only as wide as the waveform
   column. Five 128px tabs, their 2px margins, the 112px clock and the 112px
   spacer that balances it come to about 890px; the waveform column is
   `1920 - 2 × deck width` less the frames, so a fifth tab stops fitting once
   the deck columns are set to 520px or wider (the options page offers up to
   600). Four tabs already fill 760px.
2. **Reach.** A troubleshooting page should not be one stray tap from the
   decks in the middle of a set.

The options page's two columns are full to the panel's height, so the entry
is a third, 400px column headed *troubleshooting*.

## Layout

1920 × 480. The tab bar (44px) stays at the top, inside the options page's
8/12px margins; the page's own header is 52px; the body gets about 370px. Each
deck panel is 620px, the centre about 650px. One character below is about
16px across and 24px down.

```
┌──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┐
│                                            decks  browse  fx  [options]                                        09:20 │
├──────────────────────────────────────────────────────────────────────────────────────────────────────────────────────┤
│[< back] diagnostics  hz 48000  ms 10.7  dsp 0.23  xruns 0  [no xrun]  vinyl boost x1.0                               │
├──────────────────────────────────────┬────────────────────────────────────────┬──────────────────────────────────────┤
│tc scope     │deck 1        [tc ok]   │ effect units                           │deck 2        [tc ok]   │tc scope     │
│┌──────────┐ │[input][vinyl][rel][scr]│ unit     decks  mix  slots             │[input][vinyl][rel][scr]│┌──────────┐ │
││    ▀     │ │[track] [thru]  [main]  │ fx 1 [on] [1][2] 1.00 [1]echo [2]...   │[track] [thru]  [main]  ││    ▀     │ │
││  ╭───╮   │ │level, before fader, fx │ fx 2 [on] [1][2] 0.50 [1]filter [2]    │level, before fader, fx ││  ╭───╮   │ │
││  │ + │   │ │L ▮▮▮▮▮▮▮▯▯▯▯ [clip]    │ fx 3 [on] [1][2] 1.00 [1]     [2]      │L ▮▮▮▮▮▮▮▯▯▯▯ [clip]    ││  │ + │   │ │
││  ╰───╯   │ │R ▮▮▮▮▮▮▯▯▯▯▯ [clip]    │ fx 4 [on] [1][2] 1.00 [1]     [2]      │R ▮▮▮▮▮▮▯▯▯▯▯ [clip]    ││  ╰───╯   │ │
│└──────────┘ │  -40 -30  -20 -15      │ master (placeholder: usb in 5/6)       │  -40 -30  -20 -15      │└──────────┘ │
│[scope off]  │speed +0.12  vc 1.001   │ L ▯▯▯▯▯▯▯▯▯▯▯▯▯▯▯ [clip]               │speed -0.40  vc 0.996   │[scope off]  │
│             │bpm  128.0   rpm 33     │ R ▯▯▯▯▯▯▯▯▯▯▯▯▯▯▯ [clip]               │bpm  93.0    rpm 33     │             │
│             │pregain x1.00           │   -40 -30  -20 -15                     │pregain x1.00           │             │
│             │                        │ [not set up] [out of mix]              │                        │             │
│             │                        │                                        │                        │             │
└──────────────────────────────────────┴────────────────────────────────────────┴──────────────────────────────────────┘
  deck 1 panel 620px:                    centre ~650px:                           deck 2 panel, mirrored
  scope 212 | state ~390                 effects table, master                    state | scope
```

The scopes sit at the outer edges, where the decks are on the decks page.

### Space it actually has (computed, not measured)

| Region | Needs | Has |
|---|---|---|
| deck state column | 304px tall (3 × 36 rows, 24 caption, 2 × 26 meters, 18 scale, 3 × 34 readouts) | ≈354px inside the panel's frame |
| deck state column | 388px wide (meter row: 28 caption + 288 bar + 8 + 64 clip) | ≈390px. **Tight**: 2px to spare |
| scope column | 272px tall (24 + 204 + 44) | ≈354px |
| centre | 316px tall | ≈366px |
| centre fx row | 256px fixed + 3 slots | ≈630px: each slot's effect name gets ~90px, about 8 characters at 18px |
| options third column | caption (~160px at 24px) + 200px button | 400px |

## Files

| File | What |
|---|---|
| `Terminal-wide/diag.xml` | the page |
| `Terminal-wide/templates/diag_deck.xml` | a deck's state, meters and numbers |
| `Terminal-wide/templates/diag_scope.xml` | a deck's timecode scope and its on/off |
| `Terminal-wide/templates/diag_meter.xml`, `diag_meter_scale.xml` | one meter channel with clip light; the dB marks under a pair |
| `Terminal-wide/templates/diag_fx_row.xml`, `diag_fx_slot.xml` | one effect unit's row |
| `Terminal-wide/templates/diag_flag.xml`, `diag_readout.xml` | a read-only state word; a caption and number |
| `Terminal-wide/options.xml` | the *troubleshooting* column, and the wrapper that hides the rest of the options page while the diagnostics page is open |
| `Terminal-wide/skin.xml` | `[TerminalWide],diag_panel` and `diag_scope_touch` (both 0, not persisted) |
| `Terminal-wide/style.qss` | geometry and type for `#Diag*` |
| `tools/templates/style.qss.in` | colours for `#Diag*` (regenerated into the four `style_*.qss`) |
| `tools/templates/scheme.xml.in` | `DiagDir` per scheme |
| `tools/generate.py` | `build_diag_images`: `diag/<scheme>/vu_lit.svg`, `vu_back.svg`, `vu_scale.svg`, `scope_back.svg`, `scope_tick.svg` |

The meters needed images: `<VuMeter>` draws only a lit image over an unlit
one. They are SVG (verified: `Paintable` loads SVG through `QSvgRenderer`,
and `OpenGLTexture2D::setData(Paintable)` renders it to an image at its
default size for the GLSL meter), generated from each palette so the four
schemes match: lit blocks in `vu_low` / `vu_mid` / `vu_high`, unlit in
`block_hi`, marks in `fg_dim`. The images are the widgets' exact size
(288 × 18, 200 × 200), and `PathBack`'s default FIXED mode fixes the meter
widget to that size, so nothing is stretched.

## What each element reads

✔ verified in the Mixxx source; ✘ not verified (assumed); nothing has been
seen working.

### Header

| Element | Binds to | Notes |
|---|---|---|
| hz | `[App],samplerate` | ✔ |
| ms | `[App],output_latency_ms` | ✔ control exists; ✘ what the PortAudio/ALSA path on the Pi reports in it |
| dsp | `[App],audio_latency_usage` | ✔ fraction of each callback period spent in the engine (`SoundDevicePortAudio::updateAudioLatencyUsage`); near 1 = about to miss a deadline. ✘ written by the backend the Pi uses (PortAudio writes it; the fork also has a PipeWire path that does) |
| xruns | `[App],audio_latency_overload_count` | ✔ control exists (EngineMixer); counts since start |
| xrun / no xrun | `[App],audio_latency_overload` | ✔ |
| vinyl boost | `[VinylControl],gain` | ✔ linear factor from Preferences > Vinyl Control (SoundManager creates it) |

### Each deck

| Element | Binds to | Notes |
|---|---|---|
| tc ok/warn/err | `[ChannelN],vinylcontrol_status` | ✔ the deck header's widget, reused. **Weaker than the deck README says**: `VinylControlXwax` sets 1 when vinyl control is switched on *and* when the signal disappears; 2 only blinks at the end of the record; 3 is never set in this Mixxx. "tc ok" means "vinyl control is on", not "timecode locked" |
| input / no input | `[ChannelN],input_configured` | ✔ a Vinyl Control input is assigned to this deck in Sound Hardware |
| vinyl | `[ChannelN],vinylcontrol_enabled` | ✔ |
| abs / rel / const | `[ChannelN],vinylcontrol_mode` | ✔ |
| scratch | `[ChannelN],vinylcontrol_scratching` | ✔ control exists; ✘ when exactly the decoder sets it |
| track / no track | `[ChannelN],track_loaded` | ✔ (EngineBuffer) |
| thru / thru on | `[ChannelN],passthrough` | ✔ alarm treatment when on: with control vinyl it sends the timecode tone to the mixer channel |
| main / main off | `[ChannelN],main_mix` | ✔ alarm when off: Mixxx applies effect units only to channels in Main (AGENTS.md; `EngineMixer::processChannels` adds a channel to a crossfader bus only when `isMainMixEnabled()`) |
| L / R bars | `[ChannelN],vu_meter_left` / `_right` | see *What the deck meter measures* |
| clip | `[ChannelN],peak_indicator_left` / `_right` | ✔ 1 for 500ms after any sample in the buffer is over full scale (`SampleUtil::sumAbsPerChannel`, `CSAMPLE_PEAK`) |
| speed | `rate_ratio` via `<NumberRate>` | ✔ same as the deck's own rate readout, ±% |
| vc | `[ChannelN],vinylcontrol_rate` | ✔ signed speed ratio from the decoder: ≈1.000 at the record's speed, negative backwards, **0.000 with no timecode** (`VinylControlXwax`, no-pitch branch). The best lock indicator a skin has |
| bpm | `[ChannelN],bpm` | ✔ |
| rpm | `[ChannelN],vinylcontrol_speed_type` | ✔ 33.33 or 45, shown as 33 / 45 |
| pregain | `[ChannelN],pregain` | ✔ linear factor; ✘ whether ReplayGain shows in it (EnginePregain applies ReplayGain separately; the meter includes both) |
| timecode scope | `<Spinny>` on `[ChannelN]` | see *DVS signal* |
| scope on/off | `[ChannelN],vinylcontrol_signal_enabled` | ✔ toggle; starts from Preferences > Vinyl Control > "Show Signal Quality in Skin" (`[VinylControl],show_signal_quality`, read when the decoder is created) |

### Centre

| Element | Binds to | Notes |
|---|---|---|
| fx n on | `[EffectRack1_EffectUnitN],enabled` | ✔ |
| decks 1 / 2 | `…,group_[Channel1]_enable` / `group_[Channel2]_enable` | ✔ (`EffectChain`) |
| mix | `…,mix` | ✔ 0..1 |
| slot 1–3 lit | `[EffectRack1_EffectUnitN_EffectM],enabled` | ✔ |
| slot names | `<EffectName>` with `EffectUnit` / `Effect` | ✔ widget and tags; ✘ what it shows for an empty slot (probably blank) |
| master L / R / clip | `[Auxiliary1],vu_meter_left` / `_right`, `peak_indicator_*` | placeholder: zero until USB in 5/6 is set up as Auxiliary 1 (below) |
| not set up / aux 1 input | `[Auxiliary1],input_configured` | ✔ |
| out of mix / in mix: feedback | `[Auxiliary1],main_mix` | ✔ the safety check for the master plan |

## What the deck meter measures (verified in source)

`[ChannelN],vu_meter*` is updated at the end of `EngineDeck::process`
(`src/engine/channels/enginedeck.cpp`), after the track (or with *thru*, the
phono input) has been through pregain (with ReplayGain) and the deck's EQ
(the only pre-fader effect stage: `EqualizerEffectChain` is `Prefader`;
standard units and the quick effect are `Postfader`). Mixxx's channel volume,
the crossfader gain and the effect units come later, applied in place to the
same buffer by `ChannelMixer::applyEffectsInPlaceAndMixChannels`, and the
deck output to USB out 1/2 or 3/4 (`EngineMixer::getDeckBuffer`) is that later
buffer.

So the bar is **what Mixxx sends to the mixer, less the effect units**: an echo
tail or a filter sweep does not show on it, and neither does a clip the
effects cause. The volume fader is never mapped on the appliance (stays 1);
the crossfader gain at centre is 1 in additive mode and 0.71 in constant-power
mode (`EngineXfader::getXfadeGains`), which the bar does not show either.
A true post-everything deck meter needs C++ (below).

The scale is Mixxx's, not dBFS. `EngineVuMeter` shows
`log10(32767 × a / 1000 + 1)` of the mean absolute sample *a* over ~1/30s,
clamped at 1, which it reaches at *a* ≈ 0.275 (about −11 dB average). A loud
master sits near the top of the bar most of the time. The marks under the bar
(−40, −30, −20, −15) are dB of that average level, placed with the same
formula (`generate.py`, `vu_parameter`); the hot zone starts at −15. **The
clip light, not the bar, says whether a sample went over.**

## The master meter

The master is the DJM-T1's analogue mix. Mixxx does not see it, so every
option is either a stand-in or needs a settings change.

### (a) `[Main],vu_meter`: not useful

Main is unassigned in Sound Hardware. `[Main],vu_meter` is only updated inside
`if (mainEnabled)` in `EngineMixer::process`, and `[Main],enabled` is forced to
1 only when a Main, Headphones or Booth output is connected; otherwise it is
whatever was persisted (✘ unknown on the Pi), so the meter may sit at zero.
Where it does run, it shows the sum of Mixxx's three crossfader buses (both
decks after Mixxx's fader, crossfader and effects, plus the samplers) times
Mixxx's main gain: *Mixxx's share of the mix*, with both decks counted at full
whatever the DJM's faders and crossfader are doing, and none of the mixer's
EQ, trims or master level. It would look like a master meter and not be one.

### (b) USB in 5/6 as a metering-only Auxiliary input: recommended

The MIDI bridge sets the mixer's USB 5/6 input source to REC OUT (`0x030a`),
which may carry the master mix. **Unverified**: the one capture so far, with
the master silent, read digital zero, which fits both "REC OUT is the master"
and "REC OUT is nothing".

Set up as Auxiliary 1, Mixxx would meter it in `EngineAux::process`, which
updates `[Auxiliary1],vu_meter*` whenever the input is configured and
delivering buffers. That is independent of whether the aux is mixed anywhere
(verified: `EngineMixer::processChannels` puts every *active* channel in
`m_activeChannels` and calls `process()` on it; whether it also joins a
crossfader bus, the headphones or talkover is decided separately).

**The danger is a feedback loop.** An aux defaults to orientation centre. If
it joined Main, it would be mixed into the centre bus → USB out 5/6 → the
mixer's master return → master → REC OUT → USB in 5/6 → the aux again: a loop
with the mixer's master level in it and a few milliseconds of latency, which
at unity gain or above runs away. What keeps the aux out of every Mixxx mix
(verified in `processChannels` and `Auxiliary`):

| Guard | Default | Persisted? | Effect |
|---|---|---|---|
| `[Auxiliary1],main_mix` = 0 | 0 (`EngineAux` constructor) | no | not added to any crossfader bus |
| `[Auxiliary1],mute` = 1 | 0 | no | excluded from buses *and* talkover even if main_mix becomes 1 |
| `[Auxiliary1],talkover` = 0 | 0 | no | talkover goes to Main/record only, but keep it off |
| `[Auxiliary1],pfl` = 0 | 0 | no | headphones (unassigned) |
| `[Auxiliary1],orientation` = 0 (left) | 1 (centre) | yes | if it ever is mixed, it lands on the left bus, which goes to no output |
| `[Auxiliary1],volume` = 0 | 1 | no | zero gain into any bus; the meter is before the fader, so it still reads |

None of these change the meter: it is taken in `process()`, before fader,
mute and routing. The defaults already keep the aux out (main_mix 0), so the
loop needs something to set main_mix to 1: a controller mapping, another skin,
or a script. The belt-and-braces version asserts mute, main_mix and volume at
every start.

**The settings change** (not made; for whoever does it, with Mixxx stopped as
AGENTS.md describes, and the kept copy `soundconfig.kiosk.xml` updated too,
or the kiosk will restore the old one when it next has to):

1. In `~/.mixxx/soundconfig.xml`, under the DJM-T1 `<SoundDevice>`, an input
   `<input type="Auxiliary" index="0" channel="4" channel_count="2"/>`
   (`channel` is 0-based; ✘ check it against how the two Vinyl Control inputs
   are written there, and that the device exposes six input channels to
   Mixxx). Or Preferences > Sound Hardware > Input > Auxiliary 1 → channels
   5–6.
2. In `mixxx.cfg`: `[Auxiliary1] orientation 0`.
3. The guards that are not persisted, asserted at every start, in one of:
   - the skin, as non-persisted attributes in `skin.xml` (the form README
     calls the one that reliably reaches a control Mixxx has already made):
     `[Auxiliary1],mute` 1, `[Auxiliary1],main_mix` 0, `[Auxiliary1],volume` 0;
   - or the DJM-T1_Custom mapping's `init`, which runs earlier (controllers
     start before the skin on the Pi).
   Doing both is reasonable. The skin page's *in mix: feedback* flag shows the
   one that matters.

**Before trusting it**: with a deck playing and the DJM's master up, the aux
bars must move with the master fader (and, if REC OUT is pre-master-fader on
this mixer, ✘ they will not, and the meter is of the mix before the master
level). Then confirm *out of mix* stays quiet after a restart.

**Risks that remain**: a mapping or future skin setting `[Auxiliary1],main_mix`
to 1 (the guard is mute, so assert it); someone assigning Main or the left bus
to an output later (orientation left then puts the aux on it); REC OUT turning
out to include the master return, so the master meter also shows Mixxx's
samplers, which is right for a master meter but means its level depends on
Mixxx too.

### (c) A bus meter for the samplers: possible only with C++

There is no level control for a crossfader bus: `EngineVuMeter` exists for
Main and for each channel, not for `[BusLeft]`, `[BusCenter]` or `[BusRight]`.
A skin could show the eight samplers' own `[SamplerN],vu_meter`, which are
pre-fader and pre-effects like the decks'. A small core patch (below) would
meter the centre bus after its effects, exactly what goes to USB out 5/6. It is
Mixxx's contribution to the master return, not the master, so it complements
(b) rather than replacing it.

## DVS signal

### Possible now, skin only (all on the page)

- **The scope.** A `<Spinny>` with no record art draws two things for vinyl
  control (verified, `WSpinnyBase` / `WSpinnyGLSL`): xwax's monitor image of
  the decoder input, the same picture as Preferences > Vinyl Control's signal
  box (a clean timecode is a ring, a dead input a dot, hum a smear), tinted
  from red to green by the decoder's timecode quality
  (`onVinylSignalQualityUpdate`, hue `120 × quality`); and its foreground,
  turned with the play position. It draws the scope only while
  `vinylcontrol_enabled` and `vinylcontrol_signal_enabled` are both 1, hence
  the *scope* button. The tint is fixed by Mixxx, so on the monochrome
  schemes it is the one colour on the page.
- **The platter mark** (`scope_tick.svg`) goes round at 33 or 45 when vinyl
  control is following the record, and stops when it is not.
- **vc** (`vinylcontrol_rate`): 0.000 means no usable timecode, whatever the
  tc light says.
- **thru + the deck meter**: the phono level reaching Mixxx (fader down).
- Mode, scratch state, input configured, rpm, vinyl boost.

Not possible from a skin: the timecode quality as a number or bar (it exists
only inside the report the scope listens to), the decoder's position, and
xwax's own signal-level estimate.

Two side effects of the spinny, worth knowing:

- **A touch on it scratches the deck** (`WSpinnyBase::mousePressEvent` sets
  `scratch_position_enable`). The group around each scope is disabled through
  a `BindProperty enabled` connection to `[TerminalWide],diag_scope_touch`,
  held at 0. `QWidget::event` drops mouse input to a disabled widget, and the
  spinny's GL window forwards its events with `QApplication::sendEvent`, so
  this should hold. ✘ No skin in the Mixxx tree binds `enabled`, and this has
  not been tried: **test it with a track loaded and vinyl control off, and do
  not ship the page until it passes.**
- It registers as a signal-quality listener when shown (and when
  `vinylcontrol_signal_enabled` changes), and the processor then copies a
  100 × 100 report every 66ms. Negligible, ✘ not measured on the Pi.

### With a small C++ change

The repository's rule: a Mixxx change is a commit on `appliance/
integration-skin` *and* a numbered patch in `skin/patches/` with a row in its
README. The next free numbers are 0024 onwards. None of this is done; scoped
only.

| Patch | Change | Size | Gives the skin |
|---|---|---|---|
| 0024 *Publish vinyl timecode quality as a control* | `VinylControlControl` makes a read-only `[ChannelN],vinylcontrol_quality` (0..1); `VinylControlXwax` sets it through a `ControlProxy` in `establishQuality()` and zeroes it in the no-pitch branch, as it already does `m_fTimecodeQuality` | ~20 lines | a real "locked" light and a quality bar (a `<VuMeter>` on it), and a mapping could light a mixer LED from it |
| 0025 *A skin widget for the vinyl signal scope* | register `VinylControlSignalWidget` (the preferences' scope) as a legacy skin tag, e.g. `<VinylScope><Channel>1</Channel></VinylScope>`, adding a listener for that deck's input on show and removing it on hide, with its colours taken from the stylesheet (`qproperty-`) instead of hard-coded green and HSV | ~80 lines | the scope without a GL window, without scratch-on-touch, in the scheme's colours |
| 0026 *Meter the crossfader buses* | three `EngineVuMeter`s in `EngineMixer` for `[BusLeft]`, `[BusCenter]`, `[BusRight]`, fed from `m_outputBusBuffers` after the bus effects (outside `if (mainEnabled)`) | ~25 lines | an exact meter of USB out 5/6 (samplers) |
| 0027 *Meter what a deck output sends* (optional) | a second `EngineVuMeter` per deck, `[ChannelN],output_vu_meter*`, run on the channel buffer after `applyEffectsInPlaceAndMixChannels` | ~30 lines | the deck bars including effect units and fader, i.e. exactly USB out 1/2 and 3/4 |

0024 is the most useful per line: it is the piece the deck header has been
claiming to show all along.

## Deploying and testing

Nothing here has been deployed. When it is:

1. From the repository root, after committing (the deploy copies the working
   tree, but commit anyway):
   `pc/deploy.sh --skin-only` (Windows Git Bash: with `SSH=` / `SCP=` set as
   the script's header says). It copies the skin through tar, keeps the old
   one in `~/.cache/deploy-<time>/` on the Pi, and restarts Mixxx with
   `mixxx-kiosk restart`.
2. Open options → troubleshooting → diagnostics → meters on the panel, or by
   pointer over ssh as AGENTS.md describes (`wlrctl pointer move -4000 -4000;
   wlrctl pointer move X Y; wlrctl pointer click left`).
3. Screenshot over ssh after every step:
   ```sh
   ssh djm-t1 'XDG_RUNTIME_DIR=/run/user/1000 WAYLAND_DISPLAY=wayland-0 grim /tmp/s.png'
   scp djm-t1:/tmp/s.png .
   ```
   The skin's failures are silent (a widget at 0×0, a wrong attribute), so
   look at it. After the restart, `~/.mixxx/mixxx.log` (complete only once
   Mixxx has exited; the previous session is `mixxx.log.1`) lists skin
   warnings: look for `Skin parsing failed` lines naming `diag`.

What to check, in order:

- [ ] The options page still fits: three columns, nothing clipped, wi-fi and
      shut down unchanged.
- [ ] The page opens and *back* closes it; options reopens on its settings
      after a restart.
- [ ] The deck state column is not clipped on the right (2px spare on paper).
- [ ] Meters are 288 × 18 and show blocks, not a white or black box (a
      `VuMeter` under 2px or with a missing image draws nothing).
- [ ] With a track playing: the bars move; with the deck's pregain up, clip
      lights. With an effect unit on, the bars do *not* change (expected).
- [ ] **Scratch-on-touch**: track loaded, vinyl off, finger on a scope: the
      track must not move. If it does, the `enabled` binding did not take;
      remove the scopes before shipping.
- [ ] Vinyl on, control record playing, *scope on*: a ring in the scope,
      green; lift the needle: a dot, red, and vc goes to 0.000 while the tc
      light stays *ok*.
- [ ] The platter mark turns at the record's speed.
- [ ] The effects table matches the fx page as units are switched there.
- [ ] Each of the four schemes (Preferences > Interface): meters and scope
      ring in the scheme's colours.
- [ ] xruns stays put during normal play; dsp well under 1.

## Not verified

Everything about how it looks and behaves on the panel. In particular:

- that the page renders at all, and fits the sizes computed above;
- that `BindProperty enabled` disables the scopes for touch;
- the GLSL meter and spinny with SVG images on the Pi's GPU (the code path is
  verified; the result is not);
- font rendering of the SVG scale's numbers (QtSvg with the skin's font stack;
  the launch wordmark uses the same stack and does render on the panel);
- what `output_latency_ms`, `audio_latency_usage` and the overload controls
  read with the Pi's audio backend;
- what `[Main],enabled` is on the Pi (only matters for option (a));
- whether REC OUT on USB in 5/6 carries the master, whether it is pre- or
  post-master-fader, and the channel numbering for the soundconfig entry;
- that no mapping or other code sets `[Auxiliary1],main_mix`.
