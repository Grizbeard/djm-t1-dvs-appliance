#!/usr/bin/env python3
"""djm-stems: take sampled loops apart into drums, bass and vocals, in the background.

    djm-stems.py [FOLDER]       do what is wanted there, and go when there has been nothing for a minute
    djm-stems.py --where        which folder that is if none is given

Mixxx and this program talk through files in FOLDER, which is ".parts" inside the folder of the loops:

    NAME.want       from Mixxx: the full path of the loop NAME.wav
    NAME.wav        the answer, frame for frame with the loop: drums, bass, vocals, left and right each
    NAME.failed     or one line that says why there is none (on a full card the .want itself, by this name)

The answer appears when it is whole, and then the .want goes. If Mixxx deletes the .want first,
nobody wants it any more: the work stops and nothing is left behind. The newest .want comes first.

SPDX-License-Identifier: MIT
"""
import contextlib
import fcntl
import math
import os
import sys
import tempfile
import threading
import time
import wave

os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")      # numpy's, which would wait in four threads for nothing
import numpy as np  # noqa: E402

MODEL = os.environ.get("DJM_STEMS_MODEL", os.path.expanduser("~/.local/share/djm-stems/htdemucs.onnx"))
MODEL_RATE = 44100
WINDOW = 343980             # frames that the model takes at once: 7.8 s
WANTED = (0, 1, 3)          # of the four parts it finds: drums, bass, (other,) vocals
THREADS = 2                 # of the four cores

BEFORE = 8192               # frames of the loop's end that its file has before its start (WaxRound::kBefore)
FADE = 4096                 # windows overlap by at least this much
ROOM = WINDOW - FADE
FASTER = 1.08               # a loop may go in this much faster if that saves a window: 20 kHz still fit
# How much a frame counts where several windows have it. Near its edges the model errs most.
TRUST = np.minimum(np.arange(1, WINDOW + 1), np.arange(WINDOW, 0, -1)) / WINDOW

LINGER_S = 60.0             # so long it waits for more to do, with the model in memory
LOOK_S = 0.5


class Unwanted(Exception):
    """Mixxx has deleted the .want: nobody needs these parts any more."""


class Failed(Exception):
    """Why a loop has no parts, in words for whoever looks at the panel."""


def log(msg):
    print(msg, file=sys.stderr, flush=True)


# ---- The sound. A loop is a round: what comes before its start is its end, here and at every step.

def resampled(sound, frames):
    """One round of a loop (its last axis) with FRAMES frames instead of as many as it has. Everything below half
    the lower rate stays, and stays where it is: there and back gives the same frames again."""
    had = sound.shape[-1]
    if frames == had:
        return sound
    keep = (min(had, frames) + 1) // 2
    spectrum = np.zeros((*sound.shape[:-1], frames // 2 + 1), complex)
    spectrum[..., :keep] = np.fft.rfft(sound)[..., :keep]
    return np.fft.irfft(spectrum, frames) * (frames / had)


def quietest(sound, starts):
    """How far to move windows that begin at STARTS, so that they meet where the loop is quietest."""
    frames = sound.shape[1]
    both = min(WINDOW - frames // len(starts), frames)      # so many frames are in one and in the next
    power = np.sum(sound ** 2, axis=0)
    until = np.cumsum(np.concatenate([[0.0], power, power[:both]]))
    there = (until[both:] - until[:-both])[:frames]
    return int(np.argmin(sum(np.roll(there, -start) for start in starts)))


def take_apart(loop, rate, model, wanted=lambda: True):
    """The drums, bass and vocals (3 x 2 x frames) of LOOP, which is one round (2 x frames).

    MODEL(sound, wanted) finds four parts (4 x 2 x WINDOW) in 2 x WINDOW frames at 44.1 kHz. It gets the loop
    round and round, as often as it fits, or a longer one in several windows; all that is found is faded together.
    In a round of whole frames the rate is not quite 44.1 kHz, by a few millionths, and that does no harm: the way
    back is the same way."""
    frames = loop.shape[1]
    round_ = max(1, round(frames * MODEL_RATE / rate))
    windows = math.ceil(round_ / (ROOM * FASTER))
    round_ = min(round_, windows * ROOM)
    sound = resampled(loop, round_)
    sound = sound - sound.mean(axis=1, keepdims=True)       # an offset is in none of the parts: it would thump
    loud = sound.std() + 1e-8
    starts = [i * round_ // windows for i in range(windows)]
    first = quietest(sound, starts)
    parts, trust = np.zeros((3, 2, round_)), np.zeros(round_)
    for start in starts:
        if not wanted():
            raise Unwanted
        at = (first + start + np.arange(WINDOW)) % round_
        found = model((sound[:, at] / loud).astype(np.float32), wanted)
        trust += np.bincount(at, TRUST, round_)
        for part, which in enumerate(WANTED):
            for side in range(2):
                parts[part, side] += np.bincount(at, found[which, side] * TRUST, round_)
    parts *= loud / trust
    return np.array([resampled(part, frames) for part in parts])        # one by one, which needs less memory


class Demucs:
    """The model, as take_apart() needs it. It is loaded when there is something to do."""

    def __init__(self, path):
        self.path = path
        self.session = None

    def load(self, ort):
        if not os.path.exists(self.path):
            raise Failed(f"there is no model at {self.path}: run pi/stems/install.sh")
        how = ort.SessionOptions()
        how.intra_op_num_threads, how.inter_op_num_threads = THREADS, 1
        how.add_session_config_entry("session.intra_op.allow_spinning", "0")    # who waits, sleeps
        how.enable_cpu_mem_arena = False        # or it would keep a gigabyte while it waits, and not half of one
        how.enable_mem_pattern = False
        how.log_severity_level = 4              # what goes wrong is in the exception
        self.session = ort.InferenceSession(self.path, how, providers=["CPUExecutionProvider"])

    def __call__(self, sound, wanted):
        import onnxruntime as ort               # here, so that a loop can say it if this is missing
        if self.session is None:
            self.load(ort)
        how = ort.RunOptions()
        how.log_severity_level = 4
        done = threading.Event()

        def watch():
            while not done.wait(LOOK_S / 2):
                if not wanted():
                    how.terminate = True
                    return
        watcher = threading.Thread(target=watch, daemon=True)
        watcher.start()
        try:
            return self.session.run(None, {self.session.get_inputs()[0].name: sound[None]}, how)[0][0]
        except Exception:
            if how.terminate:
                raise Unwanted from None
            raise
        finally:
            done.set()
            watcher.join()


# ---- The files

def read_loop(path):
    """Its rate, and one round of it: 2 x frames."""
    try:
        with wave.open(path) as f:
            channels, width, rate = f.getnchannels(), f.getsampwidth(), f.getframerate()
            data = f.readframes(f.getnframes())
    except FileNotFoundError:
        raise Failed("the loop's file is gone") from None
    except (wave.Error, EOFError) as e:
        raise Failed(f"the loop's file is no WAV that can be read: {str(e) or 'it ends too early'}") from None
    if channels > 2 or width < 2:
        raise Failed(f"the loop has {channels} channels of {8 * width} bits, and not two of 24")
    frames = len(data) // (channels * width)
    if frames <= BEFORE:
        raise Failed(f"there is no loop in its file: only {frames} frames")
    numbers = np.zeros((frames * channels, 4), np.uint8)
    numbers[:, 4 - width:] = np.frombuffer(data, np.uint8, frames * channels * width).reshape(-1, width)
    sound = numbers.view("<i4").reshape(-1, channels).T / 2 ** 31
    return rate, np.broadcast_to(sound, (2, frames))[:, BEFORE:]        # mono is the same on both sides


def write_parts(file, parts, rate):
    """Six channels of 24 bits: drums, bass and vocals, left and right each. As in the loop's file, the end comes
    before the start too."""
    frames = parts.shape[2]
    at = np.arange(-BEFORE, frames) % frames
    numbers = np.empty((len(at), 6), "<i4")
    for i, sound in enumerate(parts.reshape(6, frames)):
        numbers[:, i] = np.clip(np.round(sound[at] * 2 ** 23), -2 ** 23, 2 ** 23 - 1)
    with wave.open(file, "wb") as f:
        f.setparams((6, 3, rate, 0, "NONE", None))
        f.writeframes(numbers.view(np.uint8).reshape(-1, 4)[:, :3].tobytes())


def are_parts(path, of, rate, frames):
    """Whether the file PATH has the parts of the loop OF."""
    try:
        with wave.open(path) as f:
            return (f.getparams()[:4] == (6, 3, rate, BEFORE + frames)
                    and os.path.getmtime(path) >= os.path.getmtime(of))
    except (OSError, wave.Error, EOFError):
        return False


def delete(path):
    """Whether it was still there."""
    try:
        os.unlink(path)
    except FileNotFoundError:
        return False
    return True


def files(folder, kind):
    """Those whose names end with KIND, the newest first."""
    found = []
    try:
        for entry in os.scandir(folder):
            if entry.name.endswith(kind) and not entry.name.startswith("."):
                try:
                    found.append((entry.stat().st_mtime_ns, entry.path))
                except FileNotFoundError:       # it was, a moment ago
                    pass
    except FileNotFoundError:                   # Mixxx makes the folder when it first needs it
        pass
    return [path for _, path in sorted(found, reverse=True)]


def put(want, kind, write):
    """The answer to WANT: a file beside it that appears when it is whole. Says whether it was still wanted."""
    unfinished, answer = want[:-5] + ".unfinished", want[:-5] + kind
    try:
        with open(unfinished, "wb") as f:
            write(f)
            f.flush()
            os.fsync(f.fileno())                # whole on the card too, if somebody pulls the plug
        os.replace(unfinished, answer)
    finally:
        delete(unfinished)
    if delete(want):
        return True
    delete(answer)                              # Mixxx was quicker
    return False


def fail(want, why):
    why = " ".join("".join(c if c.isprintable() else " " for c in why).split())[:200]
    try:
        put(want, ".failed", lambda f: f.write(why.encode() + b"\n"))
    except OSError:                             # the card is full: this needs no room, and the log says why
        with contextlib.suppress(FileNotFoundError):    # nobody wants it any more
            os.replace(want, want[:-5] + ".failed")
    return why


def serve(want, model):
    """Take the loop apart that WANT asks for, or say why not. Returns what came of it, for the log."""
    begun = time.monotonic()
    folder, name = os.path.split(want[:-5])
    delete(want[:-5] + ".failed")
    try:
        with open(want, "rb") as f:             # empty: Mixxx is just writing it
            path = os.fsdecode(f.read().strip()) or os.path.join(folder, "..", name + ".wav")
        rate, loop = read_loop(path)
        if are_parts(want[:-5] + ".wav", path, rate, loop.shape[1]):
            delete(want)
            return "its parts are there already"
        parts = take_apart(loop, rate, model, lambda: os.path.exists(want))
        if not put(want, ".wav", lambda f: write_parts(f, parts, rate)):
            raise Unwanted
        return f"{loop.shape[1] / rate:.1f} s, taken apart in {time.monotonic() - begun:.1f} s"
    except Unwanted:
        return "not wanted any more"
    except Failed as e:
        return fail(want, str(e))
    except Exception as e:
        short = isinstance(e, MemoryError) or "bad_alloc" in str(e)
        return fail(want, "there was not enough memory" if short else f"{type(e).__name__}: {e}")


def work(folder, model, note, linger=LINGER_S, look=LOOK_S):
    """Answer every .want in FOLDER, until there has been none for LINGER seconds. The file NOTE has the one it
    is at: if there is one in it at the start, that loop has taken the program down, and is not tried again."""
    with open(note, "ab+") as at:
        fcntl.flock(at, fcntl.LOCK_EX)          # one at a time: a second one waits here
        at.seek(0)
        fell = os.fsdecode(at.read())
        at.truncate(0)
        if os.path.exists(fell):
            fail(fell, "the program was stopped in the middle of it: too little memory?")
        for path in files(folder, ".unfinished"):
            delete(path)
        idle = time.monotonic()
        while time.monotonic() - idle < linger:
            wants = files(folder, ".want")
            if not wants:
                time.sleep(look)
                continue
            at.write(os.fsencode(wants[0]))
            at.flush()
            log(f"{os.path.basename(wants[0])[:-5]}: {serve(wants[0], model)}")
            at.truncate(0)
            idle = time.monotonic()


def parts_folder():
    """Loops/.parts beside the folder for recordings, wherever Mixxx has that (its WaxLoopLoader does the same)."""
    recordings, group = "", ""
    try:
        with open(os.path.expanduser("~/.mixxx/mixxx.cfg"), encoding="utf-8", errors="surrogateescape") as f:
            for line in f:
                key, _, value = line.strip().partition(" ")
                if key.startswith("["):
                    group = key
                elif (group, key) == ("[Recording]", "Directory"):
                    recordings = value.strip()
    except FileNotFoundError:
        pass
    recordings = recordings or os.path.expanduser("~/Music/Mixxx/Recordings")
    return os.path.normpath(os.path.join(recordings, "../Loops/.parts"))


def main(argv):
    if argv[1:] == ["--where"]:
        print(parts_folder())
        return 0
    if len(argv) > 2 or argv[-1].startswith("-"):
        print(__doc__, file=sys.stderr)
        return 2
    os.nice(19)
    if hasattr(os, "SCHED_IDLE"):
        os.sched_setscheduler(0, os.SCHED_IDLE, os.sched_param(0))      # every thread from here on has it too
    note = os.path.join(os.environ.get("XDG_RUNTIME_DIR") or tempfile.gettempdir(), "djm-stems.now")
    work(argv[1] if argv[1:] else parts_folder(), Demucs(MODEL), note)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
