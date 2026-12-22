"""Tests for djm-wled.py: python3 -m unittest discover -s pi/wled-ddp -v

No mixer, no WLED and no ALSA needed: the DDP framing is checked against
packets made by lanterna's own code, the MIDI parser against aseqdump's output
format, and the program end to end against a UDP socket on this machine.

SPDX-License-Identifier: MIT
"""

import hashlib
import http.server
import importlib.util
import json
import math
import os
import shutil
import signal
import socket
import struct
import subprocess
import sys
import tempfile
import threading
import time
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "djm-wled.py")

sys.dont_write_bytecode = True
_spec = importlib.util.spec_from_file_location("djm_wled", SCRIPT)
djm = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(djm)


def ramp(leds):
    """The frame lanterna's ddp.test.ts uses: byte i is i & 0xff."""
    return bytes(i & 0xFF for i in range(leds * 3))


# Made by lanterna's buildDdpPackets (lanterna 745b1b2,
# tools/lanterna-bench/src/shared/ddp.ts, run under Node 24) for ramp(leds):
# (leds, seq, offset) -> [(first 10 bytes, length, sha256 of the packet)].
LANTERNA_PACKETS = {
    (10, 3, 0): [
        ("41030b0100000000001e", 40,
         "5fa02a287035e51750ccb6da664cd726a8c30ee1fc6c5b26286e0fdf9109039a")],
    (5, 1, 300): [
        ("41010b010000012c000f", 25,
         "f713e532cfd95583aa231bb9a3ba7565bd30f048bd27dfb3add2afb61bd32aae")],
    (481, 7, 0): [
        ("40070b010000000005a0", 1450,
         "61dbc4de9b6850c1b8f830b37525e632934ff407d5c602cde58cd5380d765db7"),
        ("41070b01000005a00003", 13,
         "27be1736d0ac5fe52b93ffd5bb945b3416e5da2f7e37dbc6232dff98018b1d10")],
    (502, 1, 0): [
        ("40010b010000000005a0", 1450,
         "4c0e4a2258c79b647c137ec5a5a64de8bbe03cbe1060629cdac6730ae6485004"),
        ("41010b01000005a00042", 76,
         "35958a480c78950225a309f91c7e8342d797b8dab62fb8ec9c2b986dcc7997ad")],
    (1000, 9, 0): [
        ("40090b010000000005a0", 1450,
         "8fd438f79dda3c65e651c5ca82d953188c9278ea0cb135294c907a53d84d7d93"),
        ("40090b01000005a005a0", 1450,
         "a6ca81403ca41d24a065a8f7ab770444456c0888f88e76be10cb1e74b888b15a"),
        ("41090b0100000b400078", 130,
         "de1a7d46549fe1900e3c0609987a2053e1cfec7bf228b7cd52c5b5502f923ce9")],
    (0, 1, 0): [],
}
# The same code's whole packets, for the small cases.
LANTERNA_TEN_LEDS_SEQ3 = ("41030b0100000000001e000102030405060708090a0b0c0d0e0f"
                          "101112131415161718191a1b1c1d")
LANTERNA_481_TAIL = "41070b01000005a00003a0a1a2"


class DdpFraming(unittest.TestCase):
    def test_packets_are_byte_for_byte_lanterna_s(self):
        for (leds, seq, offset), want in LANTERNA_PACKETS.items():
            with self.subTest(leds=leds, seq=seq, offset=offset):
                got = djm.ddp_packets(ramp(leds), seq, offset)
                self.assertEqual(
                    [(p[:10].hex(), len(p), hashlib.sha256(p).hexdigest()) for p in got],
                    want)

    def test_small_packets_whole(self):
        self.assertEqual(djm.ddp_packets(ramp(10), 3)[0].hex(), LANTERNA_TEN_LEDS_SEQ3)
        self.assertEqual(djm.ddp_packets(ramp(481), 7)[1].hex(), LANTERNA_481_TAIL)

    def test_push_only_on_the_last_packet_and_one_sequence_per_frame(self):
        pkts = djm.ddp_packets(ramp(1000), 9)
        self.assertEqual([p[0] for p in pkts], [0x40, 0x40, 0x41])
        self.assertEqual({p[1] for p in pkts}, {9})
        self.assertEqual(sum(len(p) - 10 for p in pkts), 3000)

    def test_sequence_runs_1_to_15_from_the_first_frame(self):
        seq, seen = 15, []        # where DdpSender starts
        for _ in range(20):
            seq = djm.next_seq(seq)
            seen.append(seq)
        # lanterna's nextSeq from 15, 20 times:
        self.assertEqual(seen, list(range(1, 16)) + [1, 2, 3, 4, 5])


class AseqdumpLines(unittest.TestCase):
    # As aseqdump prints them (alsa-utils seq/aseqdump/aseqdump.c, raw view).
    def test_control_change(self):
        self.assertEqual(
            djm.parse_aseqdump("128:0   Control change          0, controller 23, value 64"),
            ("cc", 1, 23, 64))

    def test_note_on(self):
        self.assertEqual(
            djm.parse_aseqdump("128:0   Note on                 0, note 27, velocity 127"),
            ("note_on", 1, 27, 127))

    def test_release_printed_without_velocity(self):
        # The mixer releases a button with note-on velocity 0; aseqdump prints
        # that as a note-off with no velocity.
        self.assertEqual(djm.parse_aseqdump("128:0   Note off                0, note 27"),
                         ("note_off", 1, 27, 0))

    def test_other_forms_of_release(self):
        for line in ("128:0   Note off                0, note 27, velocity 64",
                     "128:0   Note on                 0, note 27, velocity 0"):
            with self.subTest(line=line):
                self.assertEqual(djm.parse_aseqdump(line)[0], "note_off")

    def test_channel_is_one_based(self):
        self.assertEqual(
            djm.parse_aseqdump(" 20:0   Control change         15, controller 1, value 2")[1], 16)

    def test_hand_typed_line_without_the_source(self):
        self.assertEqual(djm.parse_aseqdump("Control change 0, controller 23, value 0\n"),
                         ("cc", 1, 23, 0))

    def test_everything_else_is_ignored(self):
        for line in ("Waiting for data. Press Ctrl+C to end.",
                     "Source  Event                  Ch  Data",
                     "128:0   Pitch bend              0, value 100",
                     "128:0   Program change          0, program 3",
                     "  0:1   Port subscribed            128:0 -> 129:0",
                     "", "garbage"):
            with self.subTest(line=line):
                self.assertIsNone(djm.parse_aseqdump(line))


class Aconnect(unittest.TestCase):
    LISTING = """\
client 0: 'System' [type=kernel]
    0 'Timer           '
    1 'Announce        '
\tConnecting To: 128:0
client 14: 'Midi Through' [type=kernel]
    0 'Midi Through Port-0'
client 128: 'Pioneer DJM-T1' [type=user,pid=812]
    0 'DJM-T1 MIDI 1   '
\tConnecting To: 129:0
\tConnected From: 129:0
client 129: 'Mixxx' [type=user,pid=990]
    0 'Mixxx           '
"""

    def test_finds_the_bridge_and_its_pid(self):
        self.assertEqual(djm.parse_aconnect(self.LISTING, "Pioneer DJM-T1"), (128, "812"))

    def test_absent(self):
        self.assertIsNone(djm.parse_aconnect(self.LISTING, "Nothing"))

    def test_user_client_before_a_kernel_one(self):
        listing = ("client 24: 'Pioneer DJM-T1' [type=kernel,card=2]\n" + self.LISTING)
        self.assertEqual(djm.parse_aconnect(listing, "Pioneer DJM-T1"), (128, "812"))

    def test_newer_fields_in_the_brackets(self):
        self.assertEqual(djm.parse_aconnect(
            "client 130: 'Pioneer DJM-T1' [type=user,UMP-MIDI1,pid=77]\n",
            "Pioneer DJM-T1"), (130, "77"))


GREEN, CYAN = djm.parse_colour(djm.DECK1), djm.parse_colour(djm.DECK2)
FLAT = djm.gamma_table(1.0)


def cc(number, value):
    return ("cc", 1, number, value)


class MixerFrames(unittest.TestCase):
    def setUp(self):
        self.mixer = djm.Mixer(djm.parse_notes(djm.PADS))

    def frame(self, now=100.0, leds=3):
        return djm.mixer_frame(self.mixer.snapshot(), leds, now, GREEN, CYAN, FLAT)

    def test_crossfader_left_is_deck_1_right_is_deck_2(self):
        self.mixer.apply(cc(23, 0), 0)
        self.assertEqual(self.frame(), bytes(GREEN) * 3)
        self.mixer.apply(cc(23, 127), 0)
        self.assertEqual(self.frame(), bytes(CYAN) * 3)

    def test_crossfader_middle_blends(self):
        self.mixer.apply(cc(23, 64), 0)
        mid = self.frame(leds=1)
        for c, a, b in zip(mid, GREEN, CYAN):
            self.assertTrue(min(a, b) <= c <= max(a, b))
        self.assertNotIn(mid, (bytes(GREEN), bytes(CYAN)))

    def test_crossfader_with_shift_counts_and_its_mirror_does_not(self):
        self.mixer.apply(cc(87, 0), 0)
        self.assertEqual(self.frame(), bytes(GREEN) * 3)
        self.mixer.apply(cc(24, 127), 0)
        self.assertEqual(self.frame(), bytes(GREEN) * 3)

    def test_brightness_is_the_higher_fader(self):
        self.mixer.apply(cc(23, 0), 0)
        self.mixer.apply(cc(21, 0), 0)
        self.mixer.apply(cc(22, 0), 0)
        self.assertEqual(self.frame(), bytes(9))
        self.mixer.apply(cc(86, 127), 0)            # CH2 with SHIFT held
        self.assertEqual(self.frame(), bytes(GREEN) * 3)
        self.mixer.apply(cc(22, 0), 0)
        self.mixer.apply(cc(21, 127), 0)
        self.assertEqual(self.frame(), bytes(GREEN) * 3)

    def test_untouched_mixer_is_centred_and_up(self):
        self.assertEqual(self.mixer.snapshot(), (64, 127, None))

    def test_a_pad_flashes_white_and_fades(self):
        self.mixer.apply(cc(21, 0), 0)
        self.mixer.apply(cc(22, 0), 0)
        self.mixer.apply(("note_on", 1, 27, 127), 100.0)
        self.assertEqual(self.frame(now=100.0), b"\xff" * 9)
        half = self.frame(now=100.0 + djm.FLASH_S / 2)
        self.assertTrue(all(120 <= c <= 135 for c in half), half)
        self.assertEqual(self.frame(now=100.0 + djm.FLASH_S), bytes(9))

    def test_releases_and_other_buttons_do_not_flash(self):
        self.mixer.apply(("note_off", 1, 27, 0), 100.0)
        self.mixer.apply(("note_on", 1, 3, 127), 100.0)     # PLAY A
        self.assertIsNone(self.mixer.snapshot()[2])

    def beat(self, deck, now):
        self.mixer.apply(("cc", 16, 0x20 + deck, 1), now)

    def frame_at(self, now, leds=80):
        f = djm.mixer_frame(self.mixer.snapshot(), leds, now, GREEN, CYAN, FLAT, self.mixer.moving(now))
        return [sum(f[i:i + 3]) for i in range(0, len(f), 3)]

    def test_moves_with_the_beat_and_stands_still_without(self):
        self.mixer.apply(cc(23, 0), 0)
        still = self.frame_at(0.0)
        self.assertEqual(len(set(still)), 1)
        for n in range(4):
            self.beat(1, 10 + n * 0.5)
        on, between = self.frame_at(11.5), self.frame_at(11.8)
        self.assertGreater(min(on), 0.95 * still[0])                    # full on the beat
        self.assertLess(min(between), 0.6 * still[0])                   # and down after it
        self.assertGreater(min(between), 0.3 * still[0])                # never dark
        self.assertGreater(max(between), 0.9 * still[0])                # but for the wave
        self.assertEqual(self.frame_at(11.5 + 3), still)                # the beat is gone

    def test_the_wave_runs_one_way_for_each_deck(self):
        for deck, fader, forwards in ((1, 0, True), (2, 127, False)):
            self.setUp()
            self.mixer.apply(cc(23, fader), 0)
            for n in range(4):
                self.beat(deck, n * 0.5)
            peaks = [max(range(80), key=self.frame_at(1.5 + t).__getitem__) for t in (0.2, 0.3, 0.4)]
            self.assertEqual(peaks == sorted(peaks), forwards)
            self.assertEqual(len(set(peaks)), 3)

    def test_only_a_deck_that_can_be_heard_moves_it(self):
        self.mixer.apply(cc(23, 127), 0)            # hard over to deck 2
        self.beat(1, 1.0)
        self.assertIsNone(self.mixer.moving(1.1))
        self.mixer.apply(cc(23, 100), 0)            # deck 1 is in the mix
        self.assertEqual(self.mixer.moving(1.1)[0], 0)
        self.beat(2, 1.2)
        self.assertEqual(self.mixer.moving(1.3)[0], 1)

    def test_a_beat_told_twice_counts_once_and_hits_do_not(self):
        self.beat(1, 1.0)
        self.beat(1, 1.05)
        self.assertEqual(self.mixer.beats[0][0], 1.0)
        self.mixer.apply(("cc", 16, 0x22, 2), 1.0)
        self.assertIsNone(self.mixer.beats[1])

    def test_no_flash_notes(self):
        mixer = djm.Mixer(djm.parse_notes("none"))
        mixer.apply(("note_on", 1, 27, 127), 1.0)
        self.assertIsNone(mixer.snapshot()[2])

    def test_gamma(self):
        table = djm.gamma_table(2.2)
        self.assertEqual((table[0], table[255]), (0, 255))
        self.assertEqual(list(table), sorted(table))
        self.assertEqual(table[128], 56)
        self.assertEqual(list(FLAT), list(range(256)))

    def test_demo_sweeps(self):
        early = djm.demo_frame(100, 0.0, GREEN, CYAN, FLAT)
        later = djm.demo_frame(100, djm.DEMO_SWEEP_S / 2, GREEN, CYAN, FLAT)
        self.assertEqual(len(early), 300)
        brightest = lambda f: max(range(100), key=lambda i: sum(f[3 * i:3 * i + 3]))
        self.assertEqual(brightest(early), 0)
        self.assertEqual(brightest(later), 50)


class Settings(unittest.TestCase):
    def test_notes(self):
        self.assertEqual(djm.parse_notes("27-30,40"), {27, 28, 29, 30, 40})
        self.assertEqual(djm.parse_notes("none"), set())

    def test_colour(self):
        self.assertEqual(djm.parse_colour("#93D64A"), (0x93, 0xD6, 0x4A))
        with self.assertRaises(Exception):
            djm.parse_colour("green")

    def test_led_count_from_wled_info(self):
        # The shape of a real /json/info (WLED 0.14 on; trimmed).
        info = b'{"ver":"16.0.1","leds":{"count":502,"pwr":120,"fps":0,"lc":1},"live":false}'
        self.assertEqual(djm.led_count_from_info(info), 502)
        for bad in (b'{"leds":{"count":0}}', b'{"leds":{}}', b'not json'):
            with self.subTest(bad=bad), self.assertRaises(Exception):
                djm.led_count_from_info(bad)


class FakeWled:
    """A UDP socket on this machine that puts DDP packets back into frames."""

    def __init__(self):
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.sock.bind(("127.0.0.1", 0))
        self.port = self.sock.getsockname()[1]

    def frame(self, timeout=2.0):
        """(pixels, packets) of the next whole frame; None if none came."""
        self.sock.settimeout(timeout)
        packets = []
        try:
            while True:
                pkt = self.sock.recv(2048)
                packets.append(pkt)
                if pkt[0] & djm.FLAG_PUSH:
                    return b"".join(p[10:] for p in packets), packets
        except socket.timeout:
            return None

    def until(self, test, timeout=2.0):
        end = time.monotonic() + timeout
        while time.monotonic() < end:
            got = self.frame(timeout=max(0.01, end - time.monotonic()))
            if got and test(got[0]):
                return got[0]
        return None

    def close(self):
        self.sock.close()


def reap(proc):
    if proc.poll() is None:
        proc.kill()
    proc.wait()
    for pipe in (proc.stdin, proc.stdout, proc.stderr):
        if pipe:
            pipe.close()


# Stand-ins for alsa-utils, for the test that reads "the mixer" through them.
FAKE_ACONNECT = """#!/bin/bash
cat "$FAKE_DIR/aconnect.out"
"""
FAKE_ASEQDUMP = """#!/bin/bash
echo "$*" >>"$FAKE_DIR/aseqdump.calls"
echo "$$" >>"$FAKE_DIR/aseqdump.pids"
echo "Waiting for data. Press Ctrl+C to end."
echo "Source  Event                  Ch  Data"
cat "$FAKE_DIR/events"
exec sleep 30
"""


class EndToEnd(unittest.TestCase):
    def setUp(self):
        self.wled = FakeWled()
        self.addCleanup(self.wled.close)

    def run_djm(self, args, env_host=None, path=None, extra_env=None, **kw):
        env = {k: v for k, v in os.environ.items() if not k.startswith("DJM_WLED")}
        env["PYTHONDONTWRITEBYTECODE"] = "1"
        if env_host:
            env["DJM_WLED_HOST"] = env_host
        if path:
            env["PATH"] = path + os.pathsep + env["PATH"]
        env.update(extra_env or {})
        proc = subprocess.Popen([sys.executable, SCRIPT] + args, env=env, text=True,
                                stderr=subprocess.PIPE, **kw)
        self.addCleanup(reap, proc)
        return proc

    def drain(self):
        """The last frame that arrives before the sender goes quiet."""
        last = None
        while (got := self.wled.frame(timeout=0.3)) is not None:
            last = got[0]
        return last

    def test_follows_the_bridge_through_aseqdump_and_a_restart(self):
        fake = tempfile.TemporaryDirectory()
        self.addCleanup(fake.cleanup)
        d = fake.name
        for name, text in (("aconnect", FAKE_ACONNECT), ("aseqdump", FAKE_ASEQDUMP)):
            with open(os.path.join(d, name), "w") as f:
                f.write(text)
            os.chmod(os.path.join(d, name), 0o755)

        def mixer(client, pid, crossfader):
            with open(os.path.join(d, "aconnect.out"), "w") as f:
                f.write("client 14: 'Midi Through' [type=kernel]\n"
                        f"client {client}: 'Pioneer DJM-T1' [type=user,pid={pid}]\n"
                        "    0 'DJM-T1 MIDI 1   '\n")
            with open(os.path.join(d, "events"), "w") as f:
                f.write(f"{client}:0   Control change          0, controller 23, "
                        f"value {crossfader}\n")

        mixer(128, 812, 0)
        proc = self.run_djm(["--host", "127.0.0.1", "--port", str(self.wled.port),
                             "--leds", "2", "--fps", "50", "--gamma", "1"],
                            path=d, extra_env={"FAKE_DIR": d})
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(GREEN) * 2))
        mixer(130, 999, 127)            # the bridge restarted: a new client
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(CYAN) * 2, timeout=8))
        with open(os.path.join(d, "aseqdump.calls")) as f:
            self.assertEqual(f.read().split("\n")[:2], ["-p 128:0,14:0", "-p 130:0,14:0"])

        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(timeout=5), 0)
        self.assertEqual(self.drain(), bytes(6))
        self.assertIn("restarted; reconnecting", proc.stderr.read())
        with open(os.path.join(d, "aseqdump.pids")) as f:
            pids = [int(p) for p in f.read().split()]
        self.assertEqual(len(pids), 2)
        for pid in pids:                # both aseqdumps ended with the program
            with self.assertRaises(ProcessLookupError):
                os.kill(pid, 0)

    def test_follows_aseqdump_lines_and_ends_black(self):
        proc = self.run_djm(["--host", "127.0.0.1", "--port", str(self.wled.port),
                             "--leds", "4", "--fps", "50", "--gamma", "1", "--stdin"],
                            stdin=subprocess.PIPE)

        def send(line):
            proc.stdin.write(line + "\n")
            proc.stdin.flush()

        send("128:0   Control change          0, controller 23, value 0")
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(GREEN) * 4))
        send("128:0   Control change          0, controller 23, value 127")
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(CYAN) * 4))
        send("128:0   Control change          0, controller 21, value 0")
        send("128:0   Control change          0, controller 22, value 0")
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(12)))
        send("128:0   Note on                 0, note 31, velocity 127")
        self.assertIsNotNone(self.wled.until(lambda f: min(f) > 200))
        send("128:0   Note off                0, note 31")
        self.assertIsNotNone(self.wled.until(lambda f: f == bytes(12)))

        proc.send_signal(signal.SIGTERM)
        self.assertEqual(proc.wait(timeout=5), 0)
        self.assertEqual(self.drain(), bytes(12))
        self.assertIn("the last frame black", proc.stderr.read())

    def test_demo_on_a_502_led_wled(self):
        start = time.monotonic()
        proc = self.run_djm(["--port", str(self.wled.port), "--leds", "502",
                             "--demo", "0.6"], env_host="127.0.0.1")
        frames = []
        while (got := self.wled.frame(timeout=1.5)) is not None:
            frames.append(got)
        self.assertEqual(proc.wait(timeout=5), 0)
        self.assertLess(time.monotonic() - start, 4)

        self.assertTrue(10 <= len(frames) <= 30, len(frames))
        for i, (pixels, packets) in enumerate(frames):
            self.assertEqual(len(pixels), 1506)
            self.assertEqual([p[:10].hex()[0:2] + p[:10].hex()[4:] for p in packets],
                             ["400b010000000005a0", "410b01000005a00042"])
            self.assertEqual({p[1] for p in packets}, {i % 15 + 1})
        self.assertGreater(len({pixels for pixels, _ in frames[:-1]}), 5)
        self.assertEqual(frames[-1][0], bytes(1506))
        self.assertIn("demo for 0.6 s: 502 LEDs", proc.stderr.read())


def dns_label(name):
    return b"".join(bytes([len(l)]) + l.encode() for l in name.split(".")) + b"\0"


def record(name, kind, data):
    return name + struct.pack(">HHIH", kind, 1, 120, len(data)) + data


class FindingTheStrip(unittest.TestCase):
    SERVICE = "_wled._tcp.local"

    def answer(self, with_address=True):
        """An mDNS answer as an ESP32 sends it: names after the first are pointers."""
        head = dns_label(self.SERVICE)                      # at offset 12
        instance = b"\x08digquad1" + b"\xc0\x0c"
        out = struct.pack(">6H", 0, 0x8400, 0, 1, 0, 2 if with_address else 1)
        out += record(head, 12, instance)
        host = dns_label("digquad1.local")
        out += record(instance, 33, struct.pack(">HHH", 0, 0, 80) + host)
        if with_address:
            out += record(host, 1, bytes([192, 168, 0, 45]))
        return out

    def test_reads_an_answer(self):
        self.assertEqual(djm.mdns_instances(self.answer(), self.SERVICE, "10.0.0.9"),
                         {"digquad1": "192.168.0.45"})

    def test_an_answer_without_an_address_is_the_sender(self):
        self.assertEqual(djm.mdns_instances(self.answer(False), self.SERVICE, "10.0.0.9"),
                         {"digquad1": "10.0.0.9"})

    def test_the_query_itself_is_not_an_answer(self):
        self.assertEqual(djm.mdns_instances(djm.mdns_query(self.SERVICE), self.SERVICE, "x"), {})

    def test_a_name_that_points_at_itself_ends(self):
        with self.assertRaises(ValueError):
            djm.dns_name(b"\xc0\x00", 0)

    def find(self, host, found, ask=lambda h: 502, leds=0):
        stop = threading.Event()
        stop.wait = lambda t: True                          # one try, no waiting
        return djm.find_strip(host, 4048, leds, stop, browse=lambda: found, ask=ask)

    def test_one_wled_on_the_network_is_used(self):
        self.assertEqual(self.find(None, {"digquad1": "127.0.0.1"}), (("127.0.0.1", 4048), 502))

    def test_two_are_not_guessed_between(self):
        with self.assertRaisesRegex(djm.NoStrip, "bar .*digquad1"):
            self.find(None, {"digquad1": "127.0.0.1", "bar": "127.0.0.2"})

    def test_none_found(self):
        with self.assertRaisesRegex(djm.NoStrip, "no WLED"):
            self.find("", {})

    def test_a_set_host_that_is_off_is_not_swapped_for_another(self):
        def off(host):
            raise OSError("timed out")
        with self.assertRaisesRegex(djm.NoStrip, "127.0.0.1 does not answer"):
            self.find("127.0.0.1", {"kitchen": "127.0.0.2"}, ask=off)

    def test_a_given_led_count_needs_no_answer(self):
        def never(host):
            raise AssertionError("asked")
        self.assertEqual(self.find("127.0.0.1", {}, ask=never, leds=9), (("127.0.0.1", 4048), 9))


class NativeEffects(unittest.TestCase):
    """Borrowing the strip for one of the WLED's own effects, and giving it back."""

    def setUp(self):
        test = self
        self.state = {"on": True, "bri": 211, "ps": 37, "transition": 7, "seg": [
            {"id": 0, "start": 0, "stop": 2, "on": True, "bri": 255, "fx": 1, "pal": 2, "sx": 3, "ix": 4, "col": [[1, 2, 3]]},
            {"id": 1, "start": 2, "stop": 502, "on": True, "bri": 255, "fx": 65, "pal": 11, "sx": 5, "ix": 6, "col": [[9, 9, 9]]}]}
        self.preset = json.loads(json.dumps(self.state))
        self.posts = []

        class Fake(http.server.BaseHTTPRequestHandler):
            def answer(self, body):
                body = json.dumps(body).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.answer({"/json/state": test.state, "/json/effects": ["Solid"] * 129 + ["Pixelwave", "Plasmoid", "Gravcentric", "Freqwave"],
                             "/json/palettes": ["Default", "Rainbow"]}[self.path])

            def do_POST(self):
                new = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                test.posts.append(new)
                if "ps" in new:
                    test.state = json.loads(json.dumps(test.preset))
                for k in ("on", "bri"):
                    test.state[k] = new.get(k, test.state[k])
                for seg in new.get("seg", []):
                    test.state["seg"][seg["id"]].update(seg)
                self.answer({"success": True})

            def log_message(self, *_):
                pass
        self.server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Fake)
        threading.Thread(target=self.server.serve_forever, daemon=True).start()
        self.addCleanup(self.server.server_close)
        self.addCleanup(self.server.shutdown)
        self.host = f"127.0.0.1:{self.server.server_port}"
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        old = djm.before_file
        djm.before_file = lambda: os.path.join(d.name, "before.json")
        self.addCleanup(setattr, djm, "before_file", old)
        self.addCleanup(setattr, djm.time, "sleep", djm.time.sleep)
        djm.time.sleep = lambda s: None

    def test_borrow_and_give_back(self):
        was = json.loads(json.dumps(self.state))
        djm.borrow(self.host, "flow")
        self.assertEqual(self.state["seg"][1]["fx"], 129)
        self.assertEqual(self.state["seg"][0], was["seg"][0])       # two LEDs: not ours
        djm.borrow(self.host, "plasma")                             # again, without giving back
        self.assertTrue(djm.give_back())
        self.assertEqual(self.state, was)
        self.assertFalse(os.path.exists(djm.before_file()))
        n = len(self.posts)
        self.assertTrue(djm.give_back())                            # nothing left to do
        self.assertEqual(len(self.posts), n)

    def test_a_look_that_is_not_the_preset_comes_back_too(self):
        self.state["seg"][1]["fx"] = 99
        self.state["bri"] = 20
        was = json.loads(json.dumps(self.state))
        djm.borrow(self.host, "meter")
        self.assertTrue(djm.give_back())
        self.assertEqual(self.state, was)

    def test_a_strip_that_was_off_goes_off_again(self):
        self.state["on"] = False
        djm.borrow(self.host, "flow")
        self.assertTrue(self.state["on"])
        self.assertTrue(djm.give_back())
        self.assertFalse(self.state["on"])


@unittest.skipUnless(shutil.which("cc"), "no C compiler")
class Bands(unittest.TestCase):
    def packets(self, hz, level, seconds=1.0):
        with tempfile.TemporaryDirectory() as d:
            exe = os.path.join(d, "djm-bands")
            subprocess.run(["cc", "-O2", "-Wall", "-Werror", "-o", exe, os.path.join(HERE, "djm_bands.c"), "-lm"], check=True)
            pcm = b"".join(bytes(12) + (int(level * math.sin(2 * math.pi * hz * i / 48000) * 8388607) & 0xFFFFFF).to_bytes(3, "little") * 2
                           for i in range(int(48000 * seconds)))
            out = subprocess.run([exe, "-"], input=pcm, capture_output=True, check=True).stdout
        self.assertEqual(len(out) % 44, 0)
        return [struct.unpack("<6s2xffBx16s2xff", out[i:i + 44]) for i in range(0, len(out), 44)]

    def test_a_tone_lights_its_own_band_at_any_level(self):
        for hz, band in ((100, 1), (1000, 7), (4000, 13)):
            for level in (0.5, 0.005):
                p = self.packets(hz, level)[-1]
                self.assertEqual(p[0], b"00002\0")
                self.assertEqual(max(range(16), key=p[4].__getitem__), band, (hz, level))
                self.assertGreater(p[4][band], 200)
                self.assertAlmostEqual(p[6], hz, delta=24)

    def test_silence_is_dark_and_50_a_second(self):
        ps = self.packets(1000, 0.00005)
        self.assertEqual(len(ps), 50)
        self.assertEqual((ps[-1][1], max(ps[-1][4])), (0.0, 0))


if __name__ == "__main__":
    unittest.main()
