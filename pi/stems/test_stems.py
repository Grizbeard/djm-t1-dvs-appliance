"""Tests for djm-stems.py: python3 -m unittest, from this directory. They need numpy, and onnxruntime
for a few, but neither the model nor the network: the model is a function, and here it is one with a
known answer.

SPDX-License-Identifier: MIT
"""
import base64
import errno
import fcntl
import importlib.util
import io
import os
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("djm_stems", os.path.join(HERE, "djm-stems.py"))
stems = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(stems)

BIT = 2.0 ** -23                                    # the smallest step of 24 bits
SHARES = np.array([0.4, 0.25, 0.2, 0.15])           # drums, bass, other, vocals


def music(frames, rate=48000, up_to=20000.0, seed=1):
    """2 x FRAMES of noise that goes round without a join, with nothing in it above UP_TO Hz."""
    rng = np.random.default_rng(seed)
    n = int(up_to * frames / rate)
    spectrum = np.zeros((2, frames // 2 + 1), complex)
    spectrum[:, 1:n] = rng.normal(size=(2, n - 1)) + 1j * rng.normal(size=(2, n - 1))
    sound = np.fft.irfft(spectrum, frames)
    return 0.5 * sound / np.abs(sound).max()


def shares(sound, _wanted):
    """A model that finds a fixed share of everything in each part."""
    return SHARES[:, None, None].astype(np.float32) * sound


# The smallest models with Demucs' input and outputs. QUICK is shares(): Unsqueeze, and Mul by its four numbers. SLOW
# is the same, but a Loop counts to 50 million first. Made with onnx.helper, opset 17.
QUICK = (
    "CAgSADq4AQoYCgNtaXgKA29uZRIBbSIJVW5zcXVlZXplChkKAW0KBnNoYXJlcxIHc291cmNlcyIDTXVsEgFnKgwIARAHOgEBQgNvbmUqJAgBCAQI"
    "AQgBEAEiEM3MzD4AAIA+zcxMPpqZGT5CBnNoYXJlc1ogCgNtaXgSGQoXCAESEwoCCAEKAggCCgkSB3NhbXBsZXNiKAoHc291cmNlcxIdChsIARIX"
    "CgIIAQoCCAQKAggCCgkSB3NhbXBsZXNCBAoAEBE=")
SLOW = (
    "CAgSADr4AgqxAQoFdHJpcHMKAAoGc2hhcmVzEgFzIgRMb29wKpQBCgRib2R5MogBChAKAWMSAWQiCElkZW50aXR5ChAKAXgSAXkiCElkZW50aXR5"
    "EgFiWgsKAWkSBgoECAcSAFoLCgFjEgYKBAgJEgBaGwoBeBIWChQIARIQCgIIAQoCCAQKAggBCgIIAWILCgFkEgYKBAgJEgBiGwoBeRIWChQIARIQ"
    "CgIIAQoCCAQKAggBCgIIAaABBQoYCgNtaXgKA29uZRIBbSIJVW5zcXVlZXplChQKAW0KAXMSB3NvdXJjZXMiA011bBIBZyoMCAEQBzoBAUIDb25l"
    "Kg8QBzoEgOHrF0IFdHJpcHMqJAgBCAQIAQgBEAEiEM3MzD4AAIA+zcxMPpqZGT5CBnNoYXJlc1ogCgNtaXgSGQoXCAESEwoCCAEKAggCCgkSB3Nh"
    "bXBsZXNiKAoHc291cmNlcxIdChsIARIXCgIIAQoCCAQKAggCCgkSB3NhbXBsZXNCBAoAEBE=")


class TakeApart(unittest.TestCase):
    def test_the_parts_are_in_time_with_the_loop_frame_for_frame(self):
        # 3, 7.5, 10.7 and 20 s; at 44.1 kHz the odd ones would not have a whole number of frames
        for frames in (144000, 144001, 360000, 360052, 513600, 513617, 960000, 960007):
            with self.subTest(frames=frames):
                loop = music(frames)
                drums, bass, vocals = stems.take_apart(loop, 48000, shares)
                for part, share in ((drums, 0.4), (bass, 0.25), (vocals, 0.15)):
                    self.assertEqual(part.shape, loop.shape)
                    self.assertLess(np.abs(part - share * loop).max(), BIT)
                self.assertLess(np.abs(loop - drums - bass - vocals - 0.2 * loop).max(), BIT)

    def test_nothing_jumps_where_windows_meet_nor_where_the_loop_begins_again(self):
        # A model that finds the more the later it comes in its window: 0.2 of it at first, 0.8 at last.
        drift = np.linspace(0.2, 0.8, stems.WINDOW, dtype=np.float32)
        for seconds in (3, 7.5, 7.7, 8.2, 10.7, 20):
            with self.subTest(seconds=seconds):
                frames = round(seconds * 48000)
                wave_ = 0.5 * np.sin(2 * np.pi * np.arange(frames) / frames)        # once up and down
                parts = stems.take_apart(np.stack([wave_, wave_]), 48000, lambda x, _: np.stack([x * drift] * 4))
                steps = np.abs(np.diff(parts, axis=2, append=parts[:, :, :1])).max()
                self.assertLess(steps, 1e-4)        # 0.01 to 0.1 if they do not fade; the wave's own are 2e-5

    def test_the_ends_of_the_window_meet_where_the_loop_is_quiet(self):
        # 16 beats at 125 bpm just fill the window. Every beat has a kick, and the first comes at once.
        frames, beat = 368640, 23040
        t = np.maximum(0, np.arange(beat) / 48000 - 0.012)
        kick = np.sin(2 * np.pi * 60 * t) * t / 0.02 * np.exp(-t / 0.02)
        loop = np.tile(kick, (2, 16))

        def weak_at_its_edges(sound, wanted):
            found = shares(sound, wanted)
            found[..., :3000] = found[..., -3000:] = 0
            return found
        drums = stems.take_apart(loop, 48000, weak_at_its_edges)[0]
        self.assertLess(np.abs(drums - 0.4 * loop).max(), 0.001)

    def test_the_model_runs_no_more_often_than_it_must(self):
        # Every run is 13 s on the box. One window holds 7.7 s of a loop, and 8.3 s if it goes in a little faster.
        for beats, bpm, most in ((1, 128, 1), (16, 128, 1), (16, 124, 1), (16, 120, 1), (16, 116, 1), (16, 90, 2),
                                 (16, 60, 2), (16, 36, 4)):
            with self.subTest(beats=beats, bpm=bpm):
                runs = []
                loop = music(round(beats * 60 / bpm * 48000))
                drums = stems.take_apart(loop, 48000, lambda x, w: runs.append(1) or shares(x, w))[0]
                self.assertEqual(len(runs), most)
                self.assertLess(np.abs(drums - 0.4 * loop).max(), BIT)       # and up to 20 kHz nothing is lost

    def test_the_model_gets_every_loop_equally_loud(self):
        for level in (1.0, 0.001):
            with self.subTest(level=level):
                given = []
                loop = level * music(144000)
                drums = stems.take_apart(loop, 48000, lambda x, w: given.append(x) or shares(x, w))[0]
                (x,) = given
                self.assertEqual((x.shape, x.dtype), ((2, 343980), np.float32))
                self.assertAlmostEqual(float(x.std()), 1, delta=0.02)
                self.assertLess(np.abs(drums - 0.4 * loop).max(), level * BIT)

    def test_an_offset_is_in_none_of_the_parts(self):
        # Turned on or off, a part with an offset would thump. What is left over keeps it.
        loop = music(144000)
        drums, bass, vocals = stems.take_apart(loop + [[0.1], [-0.02]], 48000, shares)
        for part, share in ((drums, 0.4), (bass, 0.25), (vocals, 0.15)):
            self.assertLess(np.abs(part - share * loop).max(), BIT)

    def test_what_the_model_cannot_hear_is_left_over_and_not_mirrored(self):
        t = np.arange(360052) / 360052                                      # 7.5 s
        low, high = (np.stack([0.3 * np.sin(2 * np.pi * n * t)] * 2) for n in (7501, 172525))     # 1 and 23 kHz
        for part, share in zip(stems.take_apart(low + high, 48000, shares), (0.4, 0.25, 0.15)):
            self.assertLess(np.abs(part - share * low).max(), BIT)

    def test_the_model_hears_the_end_of_the_loop_before_its_start(self):
        # A model whose drums are an echo, 0.1 s later: what is at the loop's end must echo at its start.
        def echo(sound, _):
            late = np.zeros((4, *sound.shape), np.float32)
            late[0, :, 4410:] = sound[:, :-4410]
            return late
        for frames in (24000, 132300, 330750, 390000, 882000):
            with self.subTest(frames=frames):
                loop = np.zeros((2, frames))
                loop[:, -2400:] = 0.5 * np.sin(np.pi * np.arange(2400) / 2400) ** 2
                drums = stems.take_apart(loop, 44100, echo)[0]
                self.assertGreater(drums[0, 4410 - 1200], 0.45)

    def test_loops_of_any_length_and_rate(self):
        for frames, rate in ((1, 48000), (2, 48000), (3, 48000), (100, 48000), (4801, 48000), (24000, 48000),
                             (330798, 44100), (500000, 44100), (720001, 96000), (96000, 32000)):
            with self.subTest(frames=frames, rate=rate):
                loop = music(frames, rate, up_to=min(20000, 0.45 * rate)) if frames > 99 else np.zeros((2, frames))
                drums = stems.take_apart(loop, rate, shares)[0]
                self.assertEqual(drums.shape, loop.shape)
                self.assertLess(np.abs(drums - 0.4 * loop).max(), BIT)


class Files(unittest.TestCase):
    """The folder that Mixxx and the program share."""

    def setUp(self):
        self.loops = tempfile.mkdtemp(prefix="loops.")
        self.addCleanup(shutil.rmtree, self.loops)
        self.parts, self.note = os.path.join(self.loops, "parts"), os.path.join(self.loops, "note")
        os.mkdir(self.parts)
        self.said = []                                                      # the log
        log = unittest.mock.patch.object(stems, "log", self.said.append)
        log.start()
        self.addCleanup(log.stop)

    def loop(self, name, sound=None, rate=48000):
        """A loop as Mixxx stores it: the 8192 frames that come before its start in the round, and then all of it."""
        sound = music(48000) if sound is None else sound
        path = os.path.join(self.loops, name + ".wav")
        rounds = np.tile(sound, 2 + 8192 // max(1, sound.shape[1]))
        numbers = np.round(rounds[:, rounds.shape[1] - 8192 - sound.shape[1]:] * 2 ** 23).astype("<i4")
        with wave.open(path, "wb") as f:
            f.setparams((len(sound), 3, rate, 0, "NONE", None))
            f.writeframes(np.ascontiguousarray(numbers.T).view(np.uint8).reshape(-1, 4)[:, :3].tobytes())
        return path

    def want(self, name, *loop):
        path = self.loop(name, *loop)
        with open(os.path.join(self.parts, name + ".want"), "w") as f:
            f.write(path)

    def work(self, model=shares):
        stems.work(self.parts, model, self.note, linger=0.02, look=0.01)

    def numbers(self, path):
        """What is in a WAV of 24 bits (channels x frames), and its rate."""
        with wave.open(path) as f:
            self.assertEqual(f.getsampwidth(), 3)
            data = np.frombuffer(f.readframes(f.getnframes()), np.uint8).reshape(-1, 3).astype(int)
            data = data[:, 0] + 256 * data[:, 1] + 65536 * data[:, 2]
            return np.where(data < 2 ** 23, data, data - 2 ** 24).reshape(-1, f.getnchannels()).T, f.getframerate()

    def test_the_parts_lie_beside_the_loop_frame_for_frame(self):
        self.want("a", music(100001))
        self.work()
        self.assertEqual(os.listdir(self.parts), ["a.wav"])
        loop, _ = self.numbers(os.path.join(self.loops, "a.wav"))
        parts, rate = self.numbers(os.path.join(self.parts, "a.wav"))
        self.assertEqual((rate, parts.shape), (48000, (6, 8192 + 100001)))
        for at, share in ((0, 0.4), (2, 0.25), (4, 0.15)):                  # drums, bass, vocals
            self.assertLessEqual(np.abs(parts[at:at + 2] - share * loop).max(), 1.5)
        self.assertLessEqual(np.abs(loop - parts[0:2] - parts[2:4] - parts[4:6] - 0.2 * loop).max(), 2)
        self.assertTrue(np.array_equal(parts[:, :8192], parts[:, -8192:]))

    def test_loops_that_are_not_as_usual(self):
        for name, sound, rate in (("shorter than what comes before it", music(5000), 48000),
                                  ("much shorter", music(300), 48000),
                                  ("mono", music(30000)[:1], 48000),
                                  ("silent", np.zeros((2, 30000)), 48000),
                                  ("44.1 kHz", music(30001, 44100), 44100)):
            with self.subTest(name):
                self.want(name, sound, rate)
                self.work()
                loop, _ = self.numbers(os.path.join(self.loops, name + ".wav"))
                parts, had = self.numbers(os.path.join(self.parts, name + ".wav"))
                self.assertEqual((had, parts.shape), (rate, (6, loop.shape[1])))
                self.assertLessEqual(np.abs(parts[:2] - 0.4 * loop).max(), 1.5)

    def test_a_part_that_is_too_loud_for_24_bits_is_cut_off_there(self):
        loop = 1.9 * music(48000)
        self.want("a", loop)
        self.work(lambda sound, _: np.stack([1.5 * sound] * 4))
        parts, _ = self.numbers(os.path.join(self.parts, "a.wav"))
        self.assertLessEqual(np.abs(parts[:2, 8192:] - np.clip(1.5 * loop * 2 ** 23, -2 ** 23, 2 ** 23 - 1)).max(), 2)

    def test_the_newest_loop_comes_first(self):
        for name, age in (("b", 30), ("c", 10), ("a", 20)):
            self.want(name, music(4800 + age))
            os.utime(os.path.join(self.parts, name + ".want"), (1e9 - age, 1e9 - age))
        order = []

        def note(sound, wanted):
            order.append(sorted(set("abc") - {n[0] for n in os.listdir(self.parts) if n.endswith(".want")}))
            return shares(sound, wanted)
        self.work(note)
        self.assertEqual(order, [[], ["c"], ["a", "c"]])
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.wav", "c.wav"])

    def test_what_nobody_wants_any_more_is_left_at_once(self):
        # 20 s are three windows. Mixxx deletes the .want during the second.
        self.want("long", music(960000))
        runs = []

        def emptied(sound, wanted):
            runs.append(wanted())
            if len(runs) == 2:
                os.unlink(os.path.join(self.parts, "long.want"))
                self.want("next", music(4800))
                self.assertFalse(wanted())
            return shares(sound, wanted)
        self.work(emptied)
        self.assertEqual(runs, [True, True, True])                          # the third is for the next loop
        self.assertEqual(os.listdir(self.parts), ["next.wav"])

    def test_not_wanted_in_the_last_moment_it_leaves_nothing_either(self):
        self.want("a")
        put = os.replace

        def emptied(source, target):
            os.unlink(os.path.join(self.parts, "a.want"))
            put(source, target)
        with unittest.mock.patch("os.replace", emptied):
            self.work()
        self.assertEqual(os.listdir(self.parts), [])

    def test_the_file_appears_when_it_is_whole(self):
        self.want("a")
        write, seen = stems.write_parts, []

        def watched(file, *how):
            write(file, *how)
            seen.extend(n for n in os.listdir(self.parts) if n.endswith((".wav", ".failed")))
        with unittest.mock.patch.object(stems, "write_parts", watched):
            self.work()
        self.assertEqual((seen, os.listdir(self.parts)), ([], ["a.wav"]))

    def failed(self, name):
        """Why it has no parts: one line for whoever looks at the panel."""
        with open(os.path.join(self.parts, name + ".failed")) as f:
            text = f.read()
        self.assertRegex(text, r"\A[^\n]{8,200}\n\Z")
        self.assertTrue(text[:-1].isprintable(), text)
        return text[:-1]

    def test_a_loop_that_cannot_be_read_says_why_and_the_next_goes_on(self):
        self.want("good")
        os.utime(os.path.join(self.parts, "good.want"), (1, 1))             # so that it is the last
        self.want("nothing", np.zeros((2, 0)))
        self.want("six", np.zeros((6, 48000)))
        for name, data in (("gone", None), ("empty", b""), ("text", b"This is not music."),
                           ("cut", b"RIFF$\0\0\0WAVEfmt ")):
            self.want(name)
            path = os.path.join(self.loops, name + ".wav")
            os.unlink(path)
            if data is not None:
                with open(path, "wb") as f:
                    f.write(data)
        self.work()
        bad = ("nothing", "six", "gone", "empty", "text", "cut")
        self.assertEqual(sorted(os.listdir(self.parts)), sorted([n + ".failed" for n in bad] + ["good.wav"]))
        for name, why in (("nothing", "no loop"), ("six", "6 channels"), ("gone", "gone"), ("text", "no WAV"),
                          ("empty", "no WAV")):
            self.assertIn(why, self.failed(name))
        self.assertEqual(sorted(line.split(":")[0] for line in self.said), sorted([*bad, "good"]))

    def test_a_model_that_fails_says_why_and_the_next_goes_on(self):
        for name in "ab":
            self.want(name)

        def fails_first(sound, wanted):
            if not any(n.endswith(".failed") for n in os.listdir(self.parts)):
                raise RuntimeError("[ONNXRuntimeError] : 6 :\n\n  bad allocation\x07" + 900 * " and so on")
            return shares(sound, wanted)
        self.work(fails_first)
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.failed"])
        self.assertIn("bad allocation", self.failed("b"))

    def test_too_little_memory_is_called_that(self):
        for e in (MemoryError(), RuntimeError("[ONNXRuntimeError] : 6 : RUNTIME_EXCEPTION : Non-zero status code returned "
                                              "while running Softmax node. Name:'/crosstransformer/layers.0/self_attn/"
                                              "Softmax' Status Message: std::bad_alloc")):
            self.want("a")
            self.work(unittest.mock.Mock(side_effect=e))
            self.assertEqual(self.failed("a"), "there was not enough memory")

    def test_what_a_crash_left_unfinished_goes_and_nothing_else(self):
        for name in ("a.unfinished", "b.wav", "c.failed", "notes.txt", "._d.want"):
            open(os.path.join(self.parts, name), "w").close()
        self.work()
        self.assertEqual(sorted(os.listdir(self.parts)), ["._d.want", "b.wav", "c.failed", "notes.txt"])

    def test_the_folder_may_come_later(self):
        os.rmdir(self.parts)
        self.work()                                                         # nothing to do, and no complaint

        def mixxx_makes_it():
            os.mkdir(self.parts)
            self.want("a")
        later = threading.Timer(0.1, mixxx_makes_it)
        later.start()
        stems.work(self.parts, shares, self.note, linger=1, look=0.01)
        later.join()
        self.assertEqual(os.listdir(self.parts), ["a.wav"])

    def test_it_goes_when_there_has_been_nothing_to_do_for_a_while(self):
        for name in "abc":
            self.want(name, music(4800))
        begun = time.monotonic()

        def slow(sound, wanted):
            time.sleep(0.15)
            return shares(sound, wanted)
        stems.work(self.parts, slow, self.note, linger=0.2, look=0.01)
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.wav", "c.wav"])
        self.assertGreater(time.monotonic() - begun, 3 * 0.15 + 0.2)        # it waits from the last one on

    def test_a_request_that_vanishes_while_it_is_looked_at(self):
        os.symlink(os.path.join(self.parts, "nowhere"), os.path.join(self.parts, "a.want"))     # listed, but not there
        self.want("b")
        self.work()
        self.assertIn("b.wav", os.listdir(self.parts))

    def test_an_empty_request_means_the_loop_of_that_name(self):
        self.want("a")
        open(os.path.join(self.parts, "a.want"), "w").close()               # seen before Mixxx had written it
        self.work()
        self.assertEqual(os.listdir(self.parts), ["a.wav"])

    def test_asked_again_it_tries_again(self):
        self.want("a")
        open(os.path.join(self.parts, "a.failed"), "w").close()
        self.work()
        self.assertEqual(os.listdir(self.parts), ["a.wav"])

    def test_what_is_there_already_is_not_done_again(self):
        self.want("a")
        self.work()
        with open(os.path.join(self.parts, "a.want"), "w") as f:
            f.write(os.path.join(self.loops, "a.wav"))
        self.work(None)                                                     # there is no model to ask
        self.assertEqual(os.listdir(self.parts), ["a.wav"])

    def test_another_loop_of_the_same_name_is_done_anew(self):
        # It shows in its length, or else in its age: the parts were there before it.
        for old, new, time_ in ((music(5000), music(6000), 1e10), (music(5000), music(5000, seed=2), 1e9)):
            self.want("a", old)
            self.work()
            os.utime(os.path.join(self.parts, "a.wav"), (time_, time_))
            self.want("a", new)
            self.work()
            parts, _ = self.numbers(os.path.join(self.parts, "a.wav"))
            self.assertLessEqual(np.abs(parts[:2, 8192:] - 0.4 * new * 2 ** 23).max(), 2)

    def test_a_loop_that_took_the_program_down_is_not_tried_again(self):
        for name in "ab":
            self.want(name)
        end = subprocess.run([sys.executable, "-c",
                              "import os, sys, test_stems as t; t.stems.work(sys.argv[1], "
                              "lambda *_: os.kill(os.getpid(), 9), sys.argv[2], linger=1, look=0.01)",
                              self.parts, self.note], cwd=HERE, env=dict(os.environ, PYTHONDONTWRITEBYTECODE="1"))
        self.assertEqual((end.returncode, sorted(os.listdir(self.parts))), (-9, ["a.want", "b.want"]))
        self.work()
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.failed"])
        self.failed("b")
        self.want("b")                                                      # asked again it is
        self.work()
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.wav"])

    def test_on_a_full_card_a_loop_has_failed_too(self):
        """Files can still be made there, and renamed, but nothing fits into them."""
        class Full(io.FileIO):
            def write(self, _):
                raise OSError(errno.ENOSPC, os.strerror(errno.ENOSPC))

        def full(path, mode="r", **how):
            return (Full if str(path).endswith(".unfinished") else open)(path, mode, **how)
        for name in "ab":
            self.want(name)
        with open(self.note, "w") as f:                                     # b took the program down, before that
            f.write(os.path.join(self.parts, "b.want"))
        with unittest.mock.patch.object(stems, "open", full, create=True):
            self.work()
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.failed", "b.failed"])
        self.assertIn("No space left", "".join(self.said))

        def takes_it_back(sound, _wanted):
            os.unlink(os.path.join(self.parts, "a.want"))
            return shares(sound, _wanted)
        self.want("a")
        with unittest.mock.patch.object(stems, "open", full, create=True):
            self.work(takes_it_back)
        self.assertEqual(os.listdir(self.parts), ["b.failed"])              # nobody wanted it any more
        self.want("a")
        self.work()                                                         # there is room again
        self.assertEqual(sorted(os.listdir(self.parts)), ["a.wav", "b.failed"])

    def test_only_one_works_at_a_time(self):
        self.want("a")
        other = threading.Thread(target=self.work)
        with open(self.note, "a") as f:
            fcntl.flock(f, fcntl.LOCK_EX)
            other.start()
            time.sleep(0.2)
            self.assertEqual(os.listdir(self.parts), ["a.want"])
        other.join()
        self.assertEqual(os.listdir(self.parts), ["a.wav"])


class Where(unittest.TestCase):
    """The folder is Loops/.parts beside the recordings, as Mixxx has it (WaxLoopLoader)."""

    def where(self, settings):
        with tempfile.TemporaryDirectory() as home:
            if settings is not None:
                os.mkdir(os.path.join(home, ".mixxx"))
                with open(os.path.join(home, ".mixxx", "mixxx.cfg"), "w", encoding="utf-8") as f:
                    f.write(settings)
            said = subprocess.run([sys.executable, os.path.join(HERE, "djm-stems.py"), "--where"], capture_output=True,
                                  check=True, env=dict(os.environ, HOME=home, PYTHONUTF8="1")).stdout.decode()
            return said.replace(home, "~")

    def test_it_is_where_mixxx_looks(self):
        for settings, folder in (
                (None, "~/Music/Mixxx/Loops/.parts"),
                ("[Library]\nDirectory /not/this\n\n[Recording]\nBitrate 320\n", "~/Music/Mixxx/Loops/.parts"),
                ("[Recording]\nDirectory \n", "~/Music/Mixxx/Loops/.parts"),
                ("[Recording]\nBitrate 320\nDirectory /data/My Müsic/Recordings\n[Else]\nDirectory /no\n",
                 "/data/My Müsic/Loops/.parts"),
                ("[Recording]\nDirectory /data/recordings/\n", "/data/Loops/.parts")):
            with self.subTest(settings=settings):
                self.assertEqual(self.where(settings), folder + "\n")


@unittest.skipUnless(importlib.util.find_spec("onnxruntime"), "needs onnxruntime")
class Model(unittest.TestCase):
    """What runs the model, with a tiny one in the place of the real."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="model.")
        self.addCleanup(shutil.rmtree, self.dir)

    def model(self, data):
        path = os.path.join(self.dir, "model.onnx")
        with open(path, "wb") as f:
            f.write(base64.b64decode(data))
        return path

    def test_it_gives_the_four_parts_of_what_it_gets(self):
        sound = music(343980).astype(np.float32)
        found = stems.Demucs(self.model(QUICK))(sound, lambda: True)
        self.assertEqual(found.shape, (4, 2, 343980))
        self.assertLess(np.abs(found - shares(sound, None)).max(), 1e-6)

    def test_it_stops_in_the_middle_when_nobody_wants_it_any_more(self):
        until = time.monotonic() + 0.3
        begun = time.monotonic()
        with self.assertRaises(stems.Unwanted):
            stems.Demucs(self.model(SLOW))(np.zeros((2, 343980), np.float32), lambda: time.monotonic() < until)
        self.assertLess(time.monotonic() - begun, 1.5)

    def test_without_the_model_it_says_so(self):
        with self.assertRaisesRegex(stems.Failed, "install.sh"):
            stems.Demucs(os.path.join(self.dir, "none.onnx"))(np.zeros((2, 343980), np.float32), lambda: True)

    def test_the_program_itself(self):
        files = Files("test_the_parts_lie_beside_the_loop_frame_for_frame")
        files.setUp()
        self.addCleanup(files.doCleanups)
        files.want("a", music(360000))
        files.want("b", music(1000))
        os.unlink(os.path.join(files.loops, "b.wav"))
        program = subprocess.Popen([sys.executable, os.path.join(HERE, "djm-stems.py"), files.parts],
                                   stderr=subprocess.PIPE, text=True,
                                   env=dict(os.environ, DJM_STEMS_MODEL=self.model(QUICK), XDG_RUNTIME_DIR=self.dir))
        try:
            said = sorted(program.stderr.readline() for _ in range(2))
            self.assertEqual(sorted(os.listdir(files.parts)), ["a.wav", "b.failed"])
            self.assertRegex(said[0], r"^a: 7\.5 s, taken apart in \d+\.\d s$")
            self.assertRegex(said[1], r"^b: .*gone$")
            # Whatever else the box has to do comes first, for every thread of it.
            threads = [int(t) for t in os.listdir(f"/proc/{program.pid}/task")] if sys.platform == "linux" else [program.pid]
            for thread in threads:
                self.assertEqual(os.getpriority(os.PRIO_PROCESS, thread), 19)
                if sys.platform == "linux":
                    self.assertEqual(os.sched_getscheduler(thread), os.SCHED_IDLE)
        finally:
            program.terminate()
            program.communicate()


if __name__ == "__main__":
    unittest.main()
