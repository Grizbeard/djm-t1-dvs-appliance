"""Tests for the radio: python3 -m unittest, from this directory. The sound card is a
script that plays a tone in real time; the encoder is built if LAME is here."""
import glob
import math
import os
import re
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LAME = next(iter(glob.glob("/opt/homebrew/lib/libmp3lame.dylib") + glob.glob("/usr/lib/*/libmp3lame.so.0")), None)


def tones(seconds, levels=(0.01, 0.1, 0.004), hz=(440, 1000, 220)):
    """Six channels: deck 1, deck 2, master, each a tone at its own pitch and level."""
    out = bytearray()
    for i in range(int(seconds * 48000)):
        for f, a in zip(hz, levels):
            v = int(a * math.sin(2 * math.pi * f * i / 48000) * 8388607)
            out += (v & 0xFFFFFF).to_bytes(3, "little") * 2
    return bytes(out)


@unittest.skipUnless(LAME and shutil.which("cc") and shutil.which("ffmpeg"), "needs cc, LAME and ffmpeg")
class Radio(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="radio.")
        cls.enc = os.path.join(cls.dir, "djm-mp3")
        subprocess.run(["cc", "-O2", "-o", cls.enc, os.path.join(HERE, "djm_mp3.c"), LAME, "-lm"], check=True)
        cls.second = os.path.join(cls.dir, "second.raw")
        with open(cls.second, "wb") as f:
            f.write(tones(1))
        card = os.path.join(cls.dir, "card")
        with open(card, "w") as f:
            f.write(f"#!{sys.executable}\nimport sys,time\nb=open({cls.second!r},'rb').read()\n"
                    "t=time.monotonic()\nwhile 1:\n for i in range(0,len(b),17280):\n"
                    "  sys.stdout.buffer.write(b[i:i+17280]); sys.stdout.flush(); t+=0.02\n"
                    "  time.sleep(max(0,t-time.monotonic()))\n")
        os.chmod(card, 0o755)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            cls.port = s.getsockname()[1]
        cls.log = os.path.join(cls.dir, "log")
        with open(cls.log, "w") as f:
            cls.proc = subprocess.Popen(
                [sys.executable, os.path.join(HERE, "djm-radio.py")], stderr=f,
                env=dict(os.environ, DJM_RADIO_PORT=str(cls.port), DJM_RADIO_RECORD=card,
                         DJM_RADIO_ENCODE=cls.enc))
        cls.url = f"http://127.0.0.1:{cls.port}"
        for _ in range(50):
            try:
                urllib.request.urlopen(cls.url + "/", timeout=1).read()
                break
            except OSError:
                time.sleep(0.1)

    @classmethod
    def tearDownClass(cls):
        cls.proc.send_signal(signal.SIGTERM)
        cls.proc.wait(timeout=8)
        shutil.rmtree(cls.dir)

    def listen(self, name, seconds):
        got, end = b"", time.monotonic() + seconds
        with urllib.request.urlopen(f"{self.url}/{name if '.' in name else name + '.mp3'}", timeout=5) as r:
            self.assertEqual(r.headers["Content-Type"], "audio/mpeg")
            while time.monotonic() < end:
                got += r.read(1024)
        return got

    def heard(self, mp3, skip=0.0):
        """(pitch in Hz, RMS in dBFS) of an MP3's left channel."""
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-ss", str(skip), "-f", "s16le", "-ac", "1",
                              "-ar", "48000", "-"], input=mp3, capture_output=True, check=True).stdout
        x = struct.unpack(f"<{len(pcm) // 2}h", pcm)
        ups = sum(1 for a, b in zip(x, x[1:]) if a < 0 <= b)
        return ups * 48000 / len(x), 20 * math.log10(math.sqrt(sum(v * v for v in x) / len(x)) / 32768)

    def test_each_stream_is_its_own_source_and_as_loud_as_that(self):
        # The mixer sends the mix out about 10 dB softer than the decks: that much is made up for.
        for name, hz, is_ in (("deck1", 440, -43), ("deck2", 1000, -23), ("mix", 220, -51 + 10)):
            pitch, level = self.heard(self.listen(name, 3), 0.5)
            self.assertAlmostEqual(pitch, hz, delta=3, msg=name)
            self.assertAlmostEqual(level, is_, delta=1, msg=name)

    def test_a_listener_can_have_it_louder_and_nobody_else_does(self):
        with urllib.request.urlopen(self.url + "/deck1.mp3", timeout=5) as other:
            for gain, is_ in (("6", -37), ("12", -31), ("18", -25), ("0", -43)):
                pitch, level = self.heard(self.listen(f"deck1.mp3?gain={gain}&173", 2), 0.5)
                self.assertAlmostEqual(pitch, 440, delta=3, msg=gain)
                self.assertAlmostEqual(level, is_, delta=1, msg=gain)
            self.assertAlmostEqual(self.heard(other.read(100000), 0.5)[1], -43, delta=1)
        # On top of what the mix gets anyway.
        self.assertAlmostEqual(self.heard(self.listen("mix.mp3?gain=12", 2), 0.5)[1], -51 + 10 + 12, delta=1)

    def test_louder_comes_in_a_few_steps_only(self):
        """Each one is encoded by itself: nobody is to start a hundred of them."""
        for bad in ("7", "24", "-6", "6.0", "x", "", "6&gain=12"):
            with self.assertRaises(urllib.error.HTTPError, msg=bad) as e:
                urllib.request.urlopen(f"{self.url}/mix.mp3?gain={bad}", timeout=5)
            self.assertEqual(e.exception.code, 404, bad)
            e.exception.close()

    def test_it_starts_quickly_and_keeps_to_real_time(self):
        self.listen("deck1", 1)
        t = time.monotonic()
        with urllib.request.urlopen(self.url + "/deck1.mp3", timeout=5) as r:
            r.read(16000)                                               # half a second of sound
            self.assertLess(time.monotonic() - t, 0.4)
            n, t = 0, time.monotonic()
            while time.monotonic() - t < 3:
                n += len(r.read(1024))
        self.assertLess(n, 256 * 125 * 4.5)
        self.assertGreater(n, 256 * 125 * 2.5)

    def test_page_and_unknown_addresses(self):
        page = urllib.request.urlopen(self.url + "/").read().decode()
        self.assertTrue(set(re.findall(r'value="(\w+)"', page)) >= {"mix", "deck1", "deck2"})
        for gain in re.findall(r'name="g" value="(\w*)"', page) or self.fail("the page has no boost"):
            with urllib.request.urlopen(f"{self.url}/mix.mp3?gain={gain}", timeout=5) as r:
                self.assertEqual(r.status, 200, gain)               # what it offers is there
        for bad in ("/deck3.mp3", "/../djm-radio.py", "/x"):
            with self.assertRaises(urllib.error.HTTPError) as e:
                urllib.request.urlopen(self.url + bad)
            self.assertEqual(e.exception.code, 404)
            e.exception.close()

    def logged(self, what):
        """The lines of the log with WHAT in them, as soon as there is one."""
        for _ in range(30):
            with open(self.log) as f:
                lines = [x for x in f.read().splitlines() if what in x]
            if lines:
                break
            time.sleep(0.1)
        return lines

    def test_a_player_says_how_it_is_doing_and_the_log_has_it(self):
        def say(text):
            with urllib.request.urlopen(self.url + "/say", data=text, timeout=5) as r:
                return r.status
        self.assertEqual(say(b"playing at 3.1 s, 4.0 s ahead, volume 1"), 204)
        self.assertEqual(self.logged("3.1 s"), ["127.0.0.1 says: playing at 3.1 s, 4.0 s ahead, volume 1"])
        self.assertEqual(say(b"one\ntwo\x1b[2J" + b"z" * 5000), 204)          # it is only one line, and not a long one
        (line,) = self.logged("two")
        self.assertTrue(line.startswith("127.0.0.1 says: one two [2Jzzz"), line[:60])
        self.assertLess(len(line), 330)

    def test_the_log_has_what_listens(self):
        ask = urllib.request.Request(self.url + "/deck1.mp3", headers={"User-Agent": "Pocket/1.0"})
        with urllib.request.urlopen(ask, timeout=5) as r:
            r.read(1024)
        self.assertEqual(self.logged("Pocket"), ["deck1: 127.0.0.1 listening, Pocket/1.0"])

    def encode(self, pcm, *how):
        return subprocess.run([self.enc, *(how or ("1",))], input=pcm, capture_output=True, check=True).stdout

    def samples(self, mp3):
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-af", "pan=mono|c0=c0", "-f", "f32le", "-"],
                             input=mp3, capture_output=True, check=True).stdout
        return struct.unpack(f"<{len(pcm) // 4}f", pcm)

    def test_a_quiet_passage_stays_as_quiet_as_it_is_on_the_record(self):
        x = self.samples(self.encode(tones(3, (0.2, 0, 0)) + tones(9, (0.004, 0, 0)) + tones(3, (0.2, 0, 0))))

        def level(at):                                                  # of half a second, dBFS
            part = x[int(at * 48000):int((at + 0.5) * 48000)]
            return 20 * math.log10(math.sqrt(sum(v * v for v in part) / len(part)))
        for at, is_ in ((0.5, -17), (2.3, -17), (3.5, -51), (7, -51), (11, -51), (12.3, -17), (14, -17)):
            self.assertAlmostEqual(level(at), is_, delta=0.5, msg=f"at {at} s")

    def test_what_has_no_room_is_held_down_and_does_not_crack(self):
        x = self.samples(self.encode(tones(2, (0.1, 0, 0)) + tones(1, (0.9, 0, 0)), "1", "256", "10"))
        self.assertLess(max(map(abs, x)), 1.05)
        self.assertGreater(max(map(abs, x)), 0.9)


# In place of LAME: what djm-mp3 would have it encode, as it is.
PLAIN = """
#include <string.h>
typedef struct lame_global_struct { int x; } lame_t;
static lame_t it;
lame_t *lame_init(void) { return &it; }
#define SET(name) int name(lame_t *g, int v) { (void)g; (void)v; return 0; }
SET(lame_set_in_samplerate) SET(lame_set_num_channels) SET(lame_set_brate) SET(lame_set_mode)
SET(lame_set_quality) SET(lame_set_bWriteVbrTag) SET(lame_set_disable_reservoir)
int lame_init_params(lame_t *g) { (void)g; return 0; }
int lame_encode_flush(lame_t *g, unsigned char *o, int n) { (void)g; (void)o; (void)n; return 0; }
int lame_encode_buffer_ieee_float(lame_t *g, const float *l, const float *r, int n, unsigned char *o, int size)
{
	(void)g; (void)r; (void)size;
	memcpy(o, l, n * sizeof(*l));
	return n * sizeof(*l);
}
"""


@unittest.skipUnless(shutil.which("cc"), "needs cc")
class Limiter(unittest.TestCase):
    """What the encoder gets to hear of a drummer."""

    @classmethod
    def setUpClass(cls):
        cls.dir = tempfile.mkdtemp(prefix="radio.")
        cls.plain = os.path.join(cls.dir, "plain")
        with open(cls.plain + ".c", "w") as f:
            f.write(PLAIN)
        subprocess.run(["cc", "-O2", "-o", cls.plain, os.path.join(HERE, "djm_mp3.c"), cls.plain + ".c", "-lm"], check=True)
        beat = 23500                                                    # frames: 122.6 bpm
        cls.drums = []
        for i in range(8 * beat):
            kick, snare = i % beat / 48000, (i + beat) % (2 * beat) / 48000
            cls.drums.append(0.7 * math.exp(-kick * 9) * math.sin(2 * math.pi * 52 * kick + 3 * (1 - math.exp(-kick * 40)))
                             + 0.25 * math.exp(-snare * 25) * math.sin(2 * math.pi * 1900 * snare * (1 + snare))
                             + 0.05 * math.sin(2 * math.pi * 110 * i / 48000))
        peak = max(map(abs, cls.drums))
        cls.drums = [0.95 * v / peak for v in cls.drums]

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.dir)

    def play(self, db):
        raw = b"".join(struct.pack("<i", int(v * 8388607))[:3] + bytes(15) for v in self.drums)
        pcm = subprocess.run([self.plain, "1", "256", str(db)], input=raw, capture_output=True, check=True).stdout
        return struct.unpack(f"<{len(pcm) // 4}f", pcm)

    def test_as_it_comes_in_nothing_is_done_to_it(self):
        x = self.play(0)
        self.assertGreater(len(x), 7 * 23500)
        self.assertLess(max(abs(a - b) for a, b in zip(x, self.drums)), 1e-6)

    def test_louder_no_peak_is_cut_off(self):
        for db in (6, 10, 12, 18):
            x = self.play(db)
            gain = 10 ** (db / 20)
            cut = sum(1 for v in x if abs(v) >= 0.98999)
            self.assertLess(cut, 3 * 8, f"{db} dB: so many samples are at the limit")
            self.assertGreater(max(map(abs, x)), 0.97, f"{db} dB")
            # Never louder than asked for, and between the hits as loud as that, or nearly.
            self.assertLess(max(abs(a) - abs(b) * gain for a, b in zip(x, self.drums)), 1e-5)
            if db == 6:
                i = 7 * 23500 - 2400                                    # 50 ms before the next one
                self.assertAlmostEqual(x[i] / self.drums[i] / gain, 1, delta=0.15)


if __name__ == "__main__":
    unittest.main()
