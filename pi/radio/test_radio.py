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
        with urllib.request.urlopen(f"{self.url}/{name}.mp3", timeout=5) as r:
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

    def test_each_stream_is_its_own_source_and_evened_out(self):
        for name, hz in (("deck1", 440), ("deck2", 1000), ("mix", 220)):
            pitch, level = self.heard(self.listen(name, 3), 0.5)
            self.assertAlmostEqual(pitch, hz, delta=3, msg=name)
            self.assertAlmostEqual(level, -16, delta=2, msg=name)       # from -51 to -23 dBFS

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

    def encode(self, pcm, first="1"):
        return subprocess.run([self.enc, first], input=pcm, capture_output=True, check=True).stdout

    def test_silence_is_not_turned_up_and_a_burst_is_held_down(self):
        self.assertLess(self.heard(self.encode(tones(3, (0.0001, 0, 0))))[1], -70)
        loud = self.encode(tones(4, (0.01, 0, 0)) + tones(1, (0.9, 0, 0)))
        pcm = subprocess.run(["ffmpeg", "-v", "error", "-i", "-", "-f", "f32le", "-ac", "2", "-"],
                             input=loud, capture_output=True, check=True).stdout
        peak = max(abs(v) for v in struct.unpack(f"<{len(pcm) // 4}f", pcm))
        self.assertLess(peak, 1.05)


if __name__ == "__main__":
    unittest.main()
