# Loop parts: implementation plan

> Native execution (one session, TDD), as with the sampler loops; one independent review of the whole branch at the end.

**Goal:** drums, bass, vocals and other of a sampled loop, on and off from its pads.

**Spec:** [the design](../specs/2026-12-31-loop-parts-design.md). The program that takes loops apart is there already: `pi/stems`.

**Architecture:** `WaxParts` (one for each sampler) turns what the player reads from the loop's file into the loop less what is off, frame for frame,
in `CachingReader::read`. `WaxPartsLoader` (main thread) asks `pi/stems` for the parts, waits for them, reads them in a worker thread and hands them
over; it also deletes them. `WaxSamplerPad` turns a hold into the page of the four parts, and `WWaxPad` draws it.

## Global constraints

- All parts on: the sound is not touched, bit for bit. Switch off (`[Wax],parts` 0): as before, and no file is written.
- The audio thread neither allocates nor frees nor waits.
- Files: `Loops/.parts/NAME.want|.wav|.failed` (`pi/stems/README.md`). Take back: `.want` first.
- `NAME.wav`: 6 channels (drums, bass, vocals; left, right), as many frames as the loop's file. Other = loop less the three.
- Nothing here may run on the decks or touch another sample than a loop.

## Tasks

- [x] **1. `WaxParts`** (`src/engine/wax/waxparts.h/.cpp`, `waxparts_test.cpp`)
  - `enum Part { Drums, Bass, Vocals, Other }`; `struct Sound { SINT frames; std::vector<float> samples; }`; `static std::unique_ptr<Sound> read(const QString& path, SINT frames)`
  - `void give(std::unique_ptr<const Sound>)` (main thread; `nullptr`: none), `void goOn()` (audio thread, before every buffer), `bool areReady() const`
  - `void apply(SINT firstFrame, SINT frames, CSAMPLE* pStereo, bool isReversed)`
  - controls `[SamplerN],wax_part_1` to `_4` (1 = heard), `[SamplerN],wax_parts` (0 none, 1 being made, 2 ready, 3 failed)
  - tests: all on is bit for bit; each one off is the loop less it; only one is that one; none is silence; 5 ms fade without a jump over any buffer size; outside the file; backwards; reads what `pi/stems` writes and refuses anything else; whatever was given is freed, and never in the audio thread
- [x] **2. Where the player reads** (`CachingReader::setParts`, `EngineBuffer::setParts`, `WaxSampler`): end to end with a loop in a sampler: vocals off is the loop less the vocals, also where it goes round
- [x] **3. `WaxPartsLoader`** (`src/mixer/waxpartsloader.h/.cpp`), wired into `WaxLoopLoader`, switch `[Wax],parts`: writes `.want`, takes the answer, `.failed`, deletes in the right order, the same loop in two pads, switch off and on, what is left over at the end
- [x] **4. The page** (`WaxSamplerPad`, `[ChannelN],wax_parts_of`): hold, tap, held for longer, SHIFT, back, the tap that counts when it is let go
- [x] **5. `WWaxPad`**: the letters, the page, the touch that leads back
- [x] **6. Mapping and skin:** SELECT leads back; the switch on the options page
- [x] **7. The real program** with the real Mixxx in the container; its installer in `pc/deploy-extras.sh`
- [x] **8. Docs:** `live-loop.md`, `live-loop-build.md`, HANDOVER, README, the manual (its page 6 is the card for the pads)
