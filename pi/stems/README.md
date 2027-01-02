# Stems: drums, bass and vocals of a sampled loop

`djm-stems` takes loops apart that were sampled from a record. It works in the background, on two
of the four cores and at the lowest priority, and needs no network. Nothing of it runs until Mixxx
wants something, and a minute after the last loop it is gone again. What it is for, and what the DJ
sees of it, is in [the design](../../docs/superpowers/specs/2026-12-31-loop-parts-design.md).

## The files it talks through

They are in the folder `.parts` inside the folder of the loops (`Loops`, beside Mixxx's folder for
recordings). It is a hidden one, because Mixxx would list the parts as tracks if it found them when
it scans the library. `NAME` is the loop's file without `.wav`.

| File | from | |
|---|---|---|
| `NAME.want` | Mixxx | text: the full path of the loop's file |
| `NAME.wav` | the program | the parts: 6 channels (drums, bass, vocals, left and right each), 24 bit, at the loop's own rate, frame for frame with the loop's file |
| `NAME.failed` | the program | one line that says why there are none (on a full card the `.want` itself, by this name) |

- What is left over ("other") is the loop less these three.
- Mixxx writes the `.want` when the loop's file is complete. The newest one comes first.
- An answer appears when it is whole; then its `.want` goes.
- **To take a request back**, or to throw the parts away, delete the `.want` first and then the
  `.wav` and the `.failed`. In this order nothing can be left over, whatever the program is doing.
  It stops within half a second.
- Parts that are there already, and newer than the loop, are not made again.
- After a `.failed`, a new `.want` is a new try. A loop that takes the whole program down gets a
  `.failed` too, and is not tried again by itself.

## How long it takes

The model hears 7.8 s at once, and that takes the box 13 s (measured on 31 December 2026, without a
dropout). A short loop is played to it round and round, a long one in several windows:

| Loop | | on the box |
|---|---|---|
| up to 8.3 s | 16 beats from 116 bpm on | 13 s |
| up to 16.6 s | 16 beats from 58 bpm on | 26 s |
| up to 24.9 s | | 39 s |
| up to 33 s | the longest that Mixxx makes has 27 s | 52 s |

While somebody plays it is a little more: 16 to 17 s for 8 beats, twice on 1 January 2027 with a record
on thru.

The first loop also has to wait until the model is read from the card. The program needs 1.1 GB of
memory, 1.3 GB for the longest loops, and 0.6 GB while it waits for more (measured with Debian 13 on
another ARM computer, not on the box).

**The lowest priority is not as low as it sounds.** It counts among the user's services. But between
all of those and the kiosk's session, where Mixxx is, the kernel shares a busy core half and half,
whatever the priorities. That is one more reason for only two cores. (If it should ever be heard:
`Delegate=` and then `Delegate=pids memory` in a drop-in for `user@.service`, and a reboot, make the
priorities count across the two as well. Tried with Debian 13 in a container, not on the box.)

## By hand

```sh
cd ~/Music/Mixxx/Loops                          # or where install.sh said
realpath "NAME.wav" > ".parts/NAME.want"         # and it begins
sudo journalctl _SYSTEMD_USER_UNIT=djm-stems.service -f
ffmpeg -i ".parts/NAME.wav" -af "pan=stereo|c0=c4|c1=c5" vocals.wav      # c0 c1 drums, c2 c3 bass
```

On another computer, with the model from the address below:

```sh
DJM_STEMS_MODEL=htdemucs.onnx uvx --with numpy --with onnxruntime python djm-stems.py Loops/.parts
```

## Install

`scp -r pi/stems griz@djm-t1.local:/tmp/`, then `bash /tmp/stems/install.sh` there. The first time
it downloads 345 MB and takes 460 MB on the card, in `~/.local/share/djm-stems`. Run it again if
Mixxx's folder for recordings has changed. `install.sh --uninstall` takes it all away again, but for
the parts that are ready.

**Not on a read-only card:** once `pi/lean/readonly.sh` has run, all this would land in memory and be
gone at the next boot, so `install.sh` refuses. Run it before that.

Tests: `~/.local/share/djm-stems/venv/bin/python -m unittest` in this folder, or on another computer
`uvx --with numpy --with onnxruntime python -m unittest`. They need neither the model nor the network.

## The model, and its licence

It is `htdemucs`, that is Demucs v4 by Meta, as
[an ONNX file by smank](https://huggingface.co/smank/htdemucs-onnx) that was made with the Mixxx
team's own fork of Demucs. `install.sh` takes one fixed version and checks its SHA-256.

- The **code** of Demucs is under the MIT licence.
- The **weights**, which are what is in the file, are not so clear. The page of the ONNX file says
  "MIT". Meta's repository says "Demucs is released under the MIT license" and nothing about the
  weights. The author's [own repository](https://github.com/adefossez/demucs), which is the
  maintained one now, says: "The license of the weights is not clear: MusDB contains some data that
  were only usable for research purpose."

So the model is not in this repository. Look at this again before a card with the model on it goes
to somebody else, or anything with it is sold.

It runs in [ONNX Runtime](https://onnxruntime.ai) 1.32.0 (MIT licence), with numpy 2.6.0 (BSD).

## Other splitters, measured

On 2 January 2027, over the 50 clips of 7 seconds in the test half of [MUSDB18-7](https://zenodo.org/records/3270814), whose true
stems are known: the median of 10 log10(stem² / (stem - found)²), in dB. 3 dB more is half the error. The computing is processor time for one
clip on a Mac (M5, no graphics chip), the memory the most that the process had.

| | vocals | drums | bass | other | computing | memory |
|---|---|---|---|---|---|---|
| **this one**, `htdemucs`, as `djm-stems.py` runs it | 8.8 | 9.9 | 9.2 | 5.2 | 1 (4.9 s) | 2.0 GB there, half of one on the box |
| `htdemucs_ft`, four of them, one for each stem | 8.5 | 9.9 | 9.2 | 5.3 | 9, at least 4 | 2.3 GB |
| `BS-Roformer-SW`, with guitar and piano counted as other | 11.6 | 11.1 | 8.5 | 7.8 | 5.3 | 2.1 GB |
| [Stem Fission](https://github.com/facebookresearch/stem-fission) v1-Small, by Meta, December 2026, MIT | 12.3 | 12.7 | 11.0 | 8.8 | 14 | 9.4 GB |

- The second and third ran in [audio-separator](https://github.com/nomadkaraoke/python-audio-separator) 0.49.2. What a model has learned
  from is not always published: the last two may know some of these songs.
- `htdemucs_ft` is not worth its time. Stem Fission is the best at everything, and too big for the box. On the Mac's graphics chip it
  needs about 6 s for a clip, so the Mac could send better stems after the box has made its own.
- On a loop of the owner's the last two found 3 dB more bass than this one, which leaves it in *other*.
- **Drums further apart** (kick, snare, toms, hi-hat, ride, crash): `MDX23C-DrumSep` by aufr33 and jarredou does it in the same program, for
  about 4.6 times the computing. A model as big as this one is [drumsep by inagoy](https://huggingface.co/splitzo/drumsep/blob/main/README.md),
  as an ONNX file; not tried.
