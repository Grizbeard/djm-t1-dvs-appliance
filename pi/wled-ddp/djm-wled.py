#!/usr/bin/python3
"""Light a WLED strip from the DJM-T1: a test of driving LEDs from the mixer.

    djm-wled.py --host 192.168.0.45              follow the mixer
    djm-wled.py --host 192.168.0.45 --demo       a 10 s sweep, no MIDI needed
    aseqdump -p "Pioneer DJM-T1" | djm-wled.py --host 192.168.0.45 --stdin

What the strip shows, all at once:

    crossfader          its colour: deck 1's fully left, deck 2's fully right,
                        a blend between (the skin's deck colours, green and cyan)
    CH1 / CH2 faders    its brightness: the higher of the two
    hot cue / sampler   a white flash that fades in a quarter of a second
    pads

Until a control moves it assumes the crossfader in the middle and the faders
up. SHIFT does not matter: the shifted crossfader and faders count too.

The frames go out as DDP (UDP port 4048), which WLED takes with no setup,
framed byte for byte as lanterna's bench sends them
(tools/lanterna-bench/src/shared/ddp.ts): RGB, at most 480 pixels a packet,
PUSH on the last packet of a frame, sequence 1-15. WLED shows them for as long
as they keep coming. On SIGTERM or Ctrl-C this sends one black frame and stops;
after its realtime timeout (2.5 s unless changed) WLED goes back to whatever it
showed before.

The mixer is read through aseqdump (alsa-utils), as one more subscriber to the
djm_midi bridge's sequencer port, so Mixxx is not disturbed. aseqdump does not
notice the bridge restarting (a replug gives it a new client), so the bridge
is looked up every two seconds and aseqdump restarted when it has changed.

--host and --leds may come from DJM_WLED_HOST and DJM_WLED_LEDS instead. With
no LED count, the WLED is asked for it (GET /json/info, read-only). With no host,
the network is searched for one (mDNS). Exit status 3: no WLED to light.

SPDX-License-Identifier: MIT
"""

import argparse
import json
import math
import os
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import threading
import time
import urllib.request

# DDP, as lanterna-bench/src/shared/ddp.ts and WLED's udp.cpp have it.
DDP_PORT = 4048
DDP_MAX_DATA = 1440             # bytes of pixels a packet: 480 RGB pixels
FLAG_VER1 = 0x40
FLAG_PUSH = 0x01
TYPE_RGB24 = 0x0B
DEST_DISPLAY = 1

# The mixer's MIDI (external/djm-t1-linux/docs/midi-map.md), all on channel 1.
# With SHIFT held the same controls send their number + 64. The crossfader's
# mirror, CC 24, is ignored.
CROSSFADER = (0x17, 0x57)                       # CC 23, SHIFT 87
FADERS = ((0x15, 0x55), (0x16, 0x56))           # CH1 CC 21/85, CH2 CC 22/86
PADS = "27-42"                                  # hot cue and sampler pads, both decks

# Beats, from the panel link (pi/panel-link): control changes on channel 16 of
# ALSA's Midi Through port, one a beat, whoever found it - Mixxx for a track,
# djmt1-bpm for a record.
THROUGH = "Midi Through"
BEAT_CHANNEL = 16
BEATS = {0x21: 0, 0x22: 1}                      # controller: deck
BEAT_LOST_S = 2.5                               # no beat for this long: stand still
BEAT_DIM = 0.45                                 # how far the strip falls between beats

# The skin's deck colours (skin/tools/palettes/btop.json, roles deck12 and
# deck34: the waveform colours of deck 1 and deck 2).
DECK1 = "93d64a"
DECK2 = "42c9d6"

FLASH_S = 0.25          # a pad's flash fades out over this long
BRIDGE_CHECK_S = 2.0    # how often to look for a restarted bridge
FIND_S = 5.0            # how long to keep trying a WLED that does not answer
MDNS = ("224.0.0.251", 5353)
WLED_SERVICE = "_wled._tcp.local"
DEMO_SWEEP_S = 2.0      # one pass of the demo's sweep along the strip


def log(msg):
    print(msg, file=sys.stderr, flush=True)


# ------------------------------------------------------------------- DDP

def next_seq(seq):
    """DDP sequence numbers run 1 to 15; 0 means "none" on the wire."""
    return 1 if seq >= 15 else seq + 1


def ddp_packets(rgb, seq, offset=0):
    """RGB bytes as DDP packets, byte for byte as lanterna's buildDdpPackets:
    a 10-byte header (flags, sequence, data type, destination, big-endian byte
    offset and length), then at most DDP_MAX_DATA bytes of pixels. Only a
    frame's last packet carries PUSH, which is when WLED shows the frame."""
    out = []
    for sent in range(0, len(rgb), DDP_MAX_DATA):
        chunk = bytes(rgb[sent:sent + DDP_MAX_DATA])
        flags = FLAG_VER1 | (FLAG_PUSH if sent + len(chunk) >= len(rgb) else 0)
        out.append(struct.pack(">BBBBIH", flags, seq & 0x0F, TYPE_RGB24,
                               DEST_DISPLAY, offset + sent, len(chunk)) + chunk)
    return out


class DdpSender:
    def __init__(self, addr):
        self.addr = addr
        self.sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self.seq = 15           # so that the first frame goes out as 1
        self.frames = self.packets = self.errors = 0
        self._error_logged = None

    def send(self, rgb):
        self.seq = next_seq(self.seq)
        for pkt in ddp_packets(rgb, self.seq):
            try:
                self.sock.sendto(pkt, self.addr)
                self.packets += 1
            except OSError as exc:      # no network for a moment: keep going
                self.errors += 1
                now = time.monotonic()
                if self._error_logged is None or now - self._error_logged > 30:
                    self._error_logged = now
                    log(f"cannot send to {self.addr[0]}: {exc}")
        self.frames += 1

    def close(self):
        self.sock.close()


# ------------------------------------------------------------------- MIDI in

# aseqdump prints one event a line, after the source port:
#   128:0   Control change          0, controller 23, value 64
#   128:0   Note on                 0, note 27, velocity 127
#   128:0   Note off                0, note 27
# Channels are 0-based. A note-on with velocity 0, which is how this mixer
# releases a button, is printed as a note-off with no velocity.
_EVENT = re.compile(
    r"(Note on|Note off|Control change)\s+(\d+),\s*(?:note|controller)\s+(\d+)"
    r"(?:,\s*(?:velocity|value)\s+(\d+))?")


def parse_aseqdump(line):
    """One aseqdump line as (kind, channel 1-16, number, value), kind being
    "cc", "note_on" or "note_off"; None for anything else."""
    m = _EVENT.search(line)
    if not m:
        return None
    what, channel, number, value = m.groups()
    if what == "Control change":
        if value is None:
            return None
        kind = "cc"
    else:
        kind = "note_on" if what == "Note on" and value not in (None, "0") else "note_off"
    return kind, int(channel) + 1, int(number), min(int(value or 0), 127)


def parse_notes(text):
    """'27-42', '27,31,35' or 'none' as a set of note numbers."""
    notes = set()
    if text.strip().lower() in ("", "none"):
        return notes
    for part in text.split(","):
        lo, _, hi = part.strip().partition("-")
        notes.update(range(int(lo), int(hi or lo) + 1))
    return notes


_CLIENT = re.compile(r"^client (\d+): '(.*)' \[([^\]]*)\]")


def parse_aconnect(text, name):
    """(client, pid) of the sequencer client called NAME in `aconnect -l`
    output, a user client (the djm_midi bridge) before a kernel one."""
    found = None
    for line in text.splitlines():
        m = _CLIENT.match(line)
        if not m or m.group(2) != name:
            continue
        fields = dict(f.split("=", 1) for f in m.group(3).split(",") if "=" in f)
        hit = (int(m.group(1)), fields.get("pid"))
        if fields.get("type") == "user":
            return hit
        found = found or hit
    return found


def find_bridge(name):
    try:
        out = subprocess.run(["aconnect", "-l"], capture_output=True, text=True,
                             timeout=5).stdout
    except (OSError, subprocess.SubprocessError):
        return None
    return parse_aconnect(out, name)


class Mixer:
    """The controls the light follows, as the mixer last reported them."""

    def __init__(self, flash_notes):
        self.crossfader = 64
        self.faders = [127, 127]
        self.flash_at = None
        self.flash_notes = flash_notes
        self.beats = [None, None]               # per deck: (last beat, beat length)
        self.lock = threading.Lock()

    def apply(self, event, now):
        kind, channel, number, value = event
        with self.lock:
            if channel == BEAT_CHANNEL:
                if kind == "cc" and number in BEATS and value == 1:
                    self.beat(BEATS[number], now)
            elif kind == "cc":
                if number in CROSSFADER:
                    self.crossfader = value
                for i, numbers in enumerate(FADERS):
                    if number in numbers:
                        self.faders[i] = value
            elif kind == "note_on" and number in self.flash_notes:
                self.flash_at = now

    def beat(self, deck, now):
        last, length = self.beats[deck] or (None, 0.5)
        if last is not None:
            gap = now - last
            if gap < 0.2:                       # the same beat told twice
                return
            if gap < 1.2:
                length += 0.5 * (gap - length)
        self.beats[deck] = (now, length)

    def moving(self, now):
        """(deck, how far into its beat, 0-1) for the deck the crossfader favours,
        or the other one if only that has a beat and can be heard; else None."""
        with self.lock:
            first = 0 if self.crossfader < 64 else 1
            hard_over = self.crossfader in (0, 127)
            for deck in (first,) if hard_over else (first, 1 - first):
                if self.beats[deck] and now - self.beats[deck][0] < BEAT_LOST_S:
                    at, length = self.beats[deck]
                    return deck, min(1.0, max(0.0, now - at) / length)
        return None

    def snapshot(self):
        with self.lock:
            return self.crossfader, max(self.faders), self.flash_at


def read_events(fd, handle, stop, give_up=None):
    """Hand the events in the aseqdump lines arriving on FD to HANDLE, until
    the end of input ("eof"), STOP is set ("stop") or GIVE_UP(), asked twice a
    second, says so ("give up"). Reads the descriptor itself, never holding a
    Python file object's lock, so the program can exit at any moment."""
    pending = b""
    while not stop.is_set():
        ready, _, _ = select.select([fd], [], [], 0.5)
        if ready:
            chunk = os.read(fd, 4096)
            *lines, pending = (pending + chunk).split(b"\n")
            if not chunk:
                lines = [pending]
            for line in lines:
                event = parse_aseqdump(line.decode("ascii", "replace"))
                if event:
                    handle(event)
            if not chunk:
                return "eof"
        if give_up and give_up():
            return "give up"
    return "stop"


class StdinReader(threading.Thread):
    """aseqdump-formatted lines from stdin. At the end of input the last
    state holds until the program is stopped."""

    def __init__(self, handle, stop):
        super().__init__(daemon=True, name="stdin")
        self.handle, self.stop = handle, stop

    def run(self):
        if read_events(sys.stdin.fileno(), self.handle, self.stop) == "eof":
            log("end of input; holding the last state")


class BridgeReader(threading.Thread):
    """The mixer's MIDI, through aseqdump on the djm_midi bridge's port. Once
    the stop event is set it ends aseqdump and itself within half a second."""

    def __init__(self, name, handle, stop):
        super().__init__(daemon=True, name="aseqdump")
        self.name, self.handle, self.stop = name, handle, stop
        self.proc = None
        self._waiting_logged = False

    def run(self):
        while not self.stop.is_set():
            if re.fullmatch(r"\d+:\d+", self.name):
                port, bridge = self.name, None      # a fixed port: nothing to watch
            else:
                bridge = find_bridge(self.name)
                if bridge is None:
                    if not self._waiting_logged:
                        log(f"waiting for the sequencer client '{self.name}' (aconnect -l)")
                        self._waiting_logged = True
                    self.stop.wait(BRIDGE_CHECK_S)
                    continue
                port = f"{bridge[0]}:0"
                through = find_bridge(THROUGH)
                if through:                         # the beats
                    port += f",{through[0]}:0"
            self._waiting_logged = False
            self.follow(port, bridge)
            self.stop.wait(1.0)

    def follow(self, port, bridge):
        # Its own session: a Ctrl-C meant for this program is not aseqdump's.
        try:
            self.proc = subprocess.Popen(["aseqdump", "-p", port],
                                         stdout=subprocess.PIPE,
                                         stderr=subprocess.DEVNULL,
                                         start_new_session=True)
        except OSError as exc:
            log(f"cannot run aseqdump: {exc}")
            return
        log(f"reading '{self.name}' at {port}")
        next_check = time.monotonic() + BRIDGE_CHECK_S

        def bridge_changed():
            nonlocal next_check
            if bridge is None or time.monotonic() < next_check:
                return False
            next_check = time.monotonic() + BRIDGE_CHECK_S
            return find_bridge(self.name) != bridge

        try:
            why = read_events(self.proc.stdout.fileno(), self.handle, self.stop,
                              bridge_changed)
        finally:
            self.close()
        if why == "eof" and not self.stop.is_set():
            log("aseqdump stopped; looking for the mixer again")
        elif why == "give up":
            log("the mixer's MIDI bridge restarted; reconnecting")

    def close(self):
        proc, self.proc = self.proc, None
        try:
            proc.terminate()
            proc.wait(timeout=2)
        except subprocess.TimeoutExpired:
            proc.kill()
            proc.wait()
        except OSError:
            pass
        proc.stdout.close()


# ------------------------------------------------------------------- frames

def parse_colour(text):
    text = text.strip().lstrip("#")
    if not re.fullmatch(r"[0-9a-fA-F]{6}", text):
        raise argparse.ArgumentTypeError(f"not a colour: {text!r} (want RRGGBB)")
    return tuple(int(text[i:i + 2], 16) for i in (0, 2, 4))


def gamma_table(gamma):
    """Screen colour (0-255) to LED drive. WLED passes realtime data through
    without gamma correction by default, and an LED's light is linear in its
    drive, so without this a colour looks paler on the strip than on screen."""
    return bytes(round(255 * (i / 255) ** gamma) for i in range(256))


def mixer_frame(state, leds, now, colour_a, colour_b, table, moving=None):
    """The whole strip in one colour: the crossfader's blend of the two deck
    colours, scaled by the faders, washed towards white by a pad's flash. With a
    beat (MOVING, from Mixer.moving) it jumps up on each one and falls back, and a
    bright wave runs along it once a beat, one way for deck 1, the other for 2."""
    crossfader, fader, flash_at = state
    x, level = crossfader / 127, fader / 127
    flash = 0.0 if flash_at is None else max(0.0, 1 - (now - flash_at) / FLASH_S)

    def pixel(share):
        return bytes(table[round((a + (b - a) * x) * level * share * (1 - flash) + 255 * flash)]
                     for a, b in zip(colour_a, colour_b))

    if moving is None:
        return pixel(1.0) * leds
    deck, phase = moving
    low = BEAT_DIM + (1 - BEAT_DIM) * (1 - phase) ** 3
    frame = bytearray(pixel(low) * leds)
    width = max(2, leds // 8)
    start = round(phase * (leds + width)) - width
    for i in range(max(0, start), min(leds, start + width)):
        lift = math.sin(math.pi * (i - start + 0.5) / width)
        at = 3 * (i if deck == 0 else leds - 1 - i)
        frame[at:at + 3] = pixel(low + (1 - low) * lift)
    return bytes(frame)


def demo_frame(leds, t, colour_a, colour_b, table):
    """A white band sweeping from the first LED to the last every two seconds,
    over a dim gradient from deck 1's colour to deck 2's."""
    head = (t / DEMO_SWEEP_S) % 1.0 * leds
    width = max(3.0, leds / 10)
    out = bytearray()
    for i in range(leds):
        x = i / max(1, leds - 1)
        glow = max(0.0, 1 - abs(i - head) / width)
        out += bytes(table[round((a + (b - a) * x) * 0.35 * (1 - glow) + 255 * glow)]
                     for a, b in zip(colour_a, colour_b))
    return bytes(out)


# ------------------------------------------------------------------- WLED

class NoStrip(Exception):
    """No WLED to light. The message says why."""


def resolve(host, port):
    """The WLED's IPv4 address and port."""
    return socket.getaddrinfo(host, port, socket.AF_INET, socket.SOCK_DGRAM)[0][4]


def led_count_from_info(data):
    count = json.loads(data)["leds"]["count"]
    if not isinstance(count, int) or count <= 0:
        raise ValueError(f"leds.count is {count!r}")
    return count


def ask_led_count(host):
    """leds.count from the WLED's /json/info (a GET: nothing is changed)."""
    with urllib.request.urlopen(f"http://{host}/json/info", timeout=2) as r:
        return led_count_from_info(r.read())


def dns_name(data, pos):
    """(name, position after it), following RFC 1035's compression pointers."""
    labels, after = [], None
    for _ in range(128):                    # a packet can point round in circles
        n = data[pos]
        if n >= 0xC0:
            after = after or pos + 2
            pos = (n & 0x3F) << 8 | data[pos + 1]
        elif n:
            labels.append(data[pos + 1:pos + 1 + n].decode("utf-8", "replace"))
            pos += 1 + n
        else:
            return ".".join(labels), after or pos + 1
    raise ValueError("a DNS name without an end")


def mdns_query(service):
    name = b"".join(bytes([len(l)]) + l.encode() for l in service.split(".")) + b"\0"
    # One question, type PTR, class IN with the "answer me directly" bit.
    return struct.pack(">6H", 0, 0, 1, 0, 0, 0) + name + struct.pack(">HH", 12, 0x8001)


def mdns_instances(data, service, sender):
    """{name: IPv4 address} of the service's instances in one mDNS answer. A WLED
    answers for itself, so without an address record it is the sender."""
    _, flags, questions, *records = struct.unpack(">6H", data[:12])
    if not flags & 0x8000:
        return {}
    pos = 12
    for _ in range(questions):
        pos = dns_name(data, pos)[1] + 4
    names, target, address = [], {}, {}
    for _ in range(sum(records)):
        name, pos = dns_name(data, pos)
        kind, _, _, size = struct.unpack(">HHIH", data[pos:pos + 10])
        pos += 10
        if kind == 12 and name.lower() == service:
            names.append(dns_name(data, pos)[0])
        elif kind == 33:
            target[name.lower()] = dns_name(data, pos + 6)[0].lower()
        elif kind == 1 and size == 4:
            address[name.lower()] = socket.inet_ntoa(data[pos:pos + 4])
        pos += size
    return {n[:-len(service) - 1]: address.get(target.get(n.lower()), sender)
            for n in names if n.lower().endswith("." + service)}


def browse_wleds(seconds=3.0):
    """{name: IPv4 address} of the WLEDs that answer on this network."""
    found = {}
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.IPPROTO_IP, socket.IP_MULTICAST_TTL, 255)
        end = time.monotonic() + seconds
        ask_at = 0.0
        while (left := end - time.monotonic()) > 0:
            if time.monotonic() >= ask_at:  # multicast gets lost on Wi-Fi: ask again
                sock.sendto(mdns_query(WLED_SERVICE), MDNS)
                ask_at = time.monotonic() + 1.0
            sock.settimeout(min(left, 0.25))
            try:
                data, (sender, _) = sock.recvfrom(9000)
                found.update(mdns_instances(data, WLED_SERVICE, sender))
            except (socket.timeout, ValueError, IndexError, struct.error):
                pass
    return found


def find_strip(host, port, leds, stop, browse=browse_wleds, ask=ask_led_count):
    """((address, port), LED count) of the strip to light, or NoStrip.

    A host that is set is the only one used: if it does not answer, another WLED
    that happens to be on the network is somebody else's light. Without one, the
    network is searched, and the answer has to be a single WLED."""
    if not host:
        found = browse()
        if not found:
            raise NoStrip("no WLED answers on this network")
        if len(found) > 1:
            raise NoStrip("more than one WLED here, set DJM_WLED_HOST to the right one: "
                          + ", ".join(f"{n} ({a})" for n, a in sorted(found.items())))
        name, host = next(iter(found.items()))
        log(f"found the WLED '{name}' at {host}")
    error, give_up = None, time.monotonic() + FIND_S
    while error is None or time.monotonic() < give_up:
        try:
            addr = resolve(host, port)
            return addr, leds or ask(addr[0])
        except Exception as exc:            # not resolved, off, not a WLED, odd JSON
            error = exc
            if stop.wait(1.0):
                break
    raise NoStrip(f"{host} does not answer ({error})")


def notify_ready():
    """Tell systemd (Type=notify) that the light is running."""
    path = os.environ.get("NOTIFY_SOCKET")
    if path:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(b"READY=1", "\0" + path[1:] if path[0] == "@" else path)


# ---------------------------------------------------- the WLED's own audio effects

# What `--effect` may be besides "beat": (WLED effect, palette, speed, intensity).
# Calm ones; the WLED app can switch to any other of its audio effects while the
# light is on.
EFFECTS = {
    "flow": ("Pixelwave", "Rainbow", 200, 100),
    "plasma": ("Plasmoid", "Rainbow", 60, 70),
    "meter": ("Gravcentric", "Rainbow", 110, 140),
    "spectrum": ("Freqwave", "Rainbow", 200, 128),
}
SHORTEST = 20               # segments with fewer LEDs (a lantern, a relay) are left alone
BANDS = os.path.expanduser("~/.local/bin/djm-bands")
TAP_CONF = os.path.expanduser("~/.local/share/djm-radio/djm-tap.conf")
RECORD = ["arecord", "-q", "-D", "djm_tap", "-c", "6", "-f", "S24_3LE", "-r", "48000",
          "-t", "raw", "--period-size=240", "--buffer-size=9600"]


def before_file():
    return os.path.join(os.environ.get("XDG_RUNTIME_DIR", "/tmp"), "djm-wled-before.json")


def wled_get(host, what):
    with urllib.request.urlopen(f"http://{host}/json/{what}", timeout=4) as r:
        return json.loads(r.read())


def wled_set(host, state):
    req = urllib.request.Request(f"http://{host}/json/state", json.dumps(state).encode(),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=4) as r:
        r.read()


LOOKS = ("on", "bri", "fx", "pal", "sx", "ix", "col")       # what a segment shows


def same_look(a, b):
    segs = {s["id"]: s for s in b.get("seg", [])}
    return a["on"] == b["on"] and a["bri"] == b["bri"] and all(
        s["id"] in segs and all(s.get(k) == segs[s["id"]].get(k) for k in LOOKS)
        for s in a["seg"])


def borrow(host, effect):
    """Show EFFECT on the strip, having written down what it showed before. What is
    already written down stays: then the last run ended without giving it back."""
    path = before_file()
    if not os.path.exists(path):
        state = wled_get(host, "state")
        with open(path + ".new", "w") as f:
            json.dump({"host": host, "state": state}, f)
        os.replace(path + ".new", path)
    with open(path) as f:
        state = json.load(f)["state"]
    fx, pal, speed, intensity = EFFECTS[effect]
    fx, pal = wled_get(host, "effects").index(fx), wled_get(host, "palettes").index(pal)
    wled_set(host, {"on": True, "bri": state["bri"] or 128, "transition": 7, "seg": [
        {"id": s["id"], "on": True, "bri": 255, "fx": fx, "pal": pal, "sx": speed, "ix": intensity,
         "col": [[255, 255, 255], [0, 0, 0], [0, 0, 0]]}
        for s in state["seg"] if s["stop"] - s["start"] >= SHORTEST]})


def give_back():
    """Put the strip back as it was. True if there is nothing left to give back."""
    path = before_file()
    try:
        with open(path) as f:
            saved = json.load(f)
    except (OSError, ValueError):
        return True
    host, state = saved["host"], saved["state"]
    for _ in range(3):
        try:
            if state.get("ps", -1) > 0 and state["on"]:
                wled_set(host, {"ps": state["ps"]})
                time.sleep(1.0)
            if not same_look(state, wled_get(host, "state")):
                wled_set(host, {"on": state["on"], "bri": state["bri"], "transition": state["transition"],
                                "seg": [{k: s[k] for k in ("id", *LOOKS) if k in s} for s in state["seg"]]})
            os.unlink(path)
            log("the strip is as it was before")
            return True
        except (OSError, ValueError, KeyError) as exc:
            log(f"cannot give the strip back yet: {exc}")
            time.sleep(1.0)
    return False


def chosen_effect(now):
    """The effect in the settings file, if it is one of the WLED's own; else NOW."""
    try:
        with open(os.path.expanduser("~/.config/djm-wled.env")) as f:
            names = re.findall(r"^DJM_WLED_EFFECT=(\w+)", f.read(), re.M)
    except OSError:
        return now
    return names[-1] if names and names[-1] in EFFECTS else now


def run_native(host, address, effect, stop):
    """The WLED draws, this only tells it what the music sounds like."""
    borrow(host, effect)
    log(f"{EFFECTS[effect][0]} on the WLED, listening to the mixer's master")
    changed = threading.Event()             # SIGHUP: another of the WLED's own effects
    signal.signal(signal.SIGHUP, lambda *_: changed.set())
    notify_ready()
    env = dict(os.environ, ALSA_CONFIG_PATH="/usr/share/alsa/alsa.conf:" + TAP_CONF)
    while not stop.is_set():
        rec = subprocess.Popen(RECORD, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        bands = subprocess.Popen([BANDS, address], stdin=rec.stdout)
        rec.stdout.close()
        while bands.poll() is None and not stop.wait(0.2):
            if changed.is_set():
                changed.clear()
                effect = chosen_effect(effect)
                try:
                    borrow(host, effect)
                    log(f"now {EFFECTS[effect][0]}")
                except (OSError, ValueError, KeyError) as exc:
                    log(f"cannot change the effect: {exc}")
        for p in (rec, bands):
            p.terminate()
            p.wait()
        stop.wait(1.0)                      # Mixxx is restarting: listen again
    give_back()


# ------------------------------------------------------------------- main

def parse_args(argv):
    env = os.environ
    p = argparse.ArgumentParser(
        description="Light a WLED strip over DDP from the DJM-T1's crossfader, "
                    "channel faders and pads.")
    p.add_argument("--host", default=env.get("DJM_WLED_HOST"),
                   help="the WLED's address or name (default: $DJM_WLED_HOST; "
                        "without either, the one WLED on the network)")
    p.add_argument("--port", type=int, default=DDP_PORT,
                   help=f"its DDP port (default {DDP_PORT})")
    p.add_argument("--leds", type=int, default=env.get("DJM_WLED_LEDS") or "0",
                   help="LEDs to drive (default: $DJM_WLED_LEDS, else ask the WLED)")
    p.add_argument("--effect", default=env.get("DJM_WLED_EFFECT") or "beat",
                   choices=["beat", *EFFECTS],
                   help="beat: drawn here, from the mixer's controls and the beat (default). "
                        "The others are the WLED's own audio effects")
    p.add_argument("--restore", action="store_true",
                   help="only put the strip back as it was before an audio effect")
    p.add_argument("--fps", type=float, default=40.0,
                   help="frames a second, 1-60 (default 40)")
    src = p.add_mutually_exclusive_group()
    src.add_argument("--demo", type=float, nargs="?", const=10.0, metavar="SECONDS",
                     help="no MIDI: a sweep along the strip for SECONDS (default 10)")
    src.add_argument("--stdin", action="store_true",
                     help="read aseqdump-formatted lines from stdin, not the mixer")
    p.add_argument("--midi-port", default="Pioneer DJM-T1",
                   help="sequencer client to read (default 'Pioneer DJM-T1'), "
                        "or client:port")
    p.add_argument("--colour-a", "--color-a", type=parse_colour, default=DECK1,
                   help=f"crossfader fully left (default {DECK1}, deck 1)")
    p.add_argument("--colour-b", "--color-b", type=parse_colour, default=DECK2,
                   help=f"crossfader fully right (default {DECK2}, deck 2)")
    p.add_argument("--flash-notes", type=parse_notes, default=PADS,
                   help=f"notes that flash the strip white, or 'none' (default {PADS})")
    p.add_argument("--gamma", type=float, default=2.2,
                   help="LED gamma (default 2.2; 1 if the WLED corrects realtime data)")
    p.add_argument("-v", "--verbose", action="store_true",
                   help="log every control the light follows")
    # argparse runs string defaults through type= too: the env values, the
    # colours and the pads arrive converted.
    args = p.parse_args(argv)
    if args.leds < 0:
        p.error("--leds must be positive")
    args.fps = min(60.0, max(1.0, args.fps))
    return args


def main(argv=None):
    args = parse_args(argv)
    if args.restore:
        return 0 if give_back() else 1
    mixing = args.demo is None and not args.stdin
    if mixing and not (shutil.which("aseqdump") and shutil.which("aconnect")):
        log("aseqdump and aconnect are needed to read the mixer: "
            "sudo apt install alsa-utils (or use --demo / --stdin)")
        return 2

    stop = threading.Event()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: stop.set())

    try:
        addr, leds = find_strip(args.host, args.port, args.leds, stop)
    except NoStrip as exc:
        if stop.is_set():
            return 0                        # stopped before there was anything to send
        log(str(exc))
        return 3
    if not args.leds:
        log(f"{args.host or addr[0]} has {leds} LEDs")

    if mixing and args.effect != "beat":
        if not (os.access(BANDS, os.X_OK) and os.path.exists(TAP_CONF)):
            log(f"{args.effect} needs {BANDS} and pi/radio's tap; drawing the beat instead")
        else:
            try:
                run_native(addr[0], addr[0], args.effect, stop)
                return 0
            except (OSError, ValueError, KeyError) as exc:
                log(f"the WLED would not show {args.effect} ({exc}); drawing the beat instead")
                give_back()
    else:
        give_back()                         # left over from a run that was cut off

    sender = DdpSender(addr)
    mixer = Mixer(args.flash_notes)
    table = gamma_table(args.gamma)

    def handle(event):
        mixer.apply(event, time.monotonic())
        if args.verbose:
            log("%s ch%d %d = %d" % event)

    reader = None
    if args.stdin:
        reader = StdinReader(handle, stop)
    elif mixing:
        reader = BridgeReader(args.midi_port, handle, stop)
    if reader:
        reader.start()

    per_frame = -(-3 * leds // DDP_MAX_DATA)
    what = (f"demo for {args.demo:g} s" if args.demo is not None else
            "following stdin" if args.stdin else f"following '{args.midi_port}'")
    log(f"{what}: {leds} LEDs to {addr[0]}:{addr[1]} at {args.fps:g} fps, "
        f"{per_frame} packet(s) a frame")

    notify_ready()
    period = 1 / args.fps
    start = next_at = time.monotonic()
    while not stop.is_set():
        now = time.monotonic()
        if args.demo is not None:
            if now - start >= args.demo:
                break
            frame = demo_frame(leds, now - start, args.colour_a, args.colour_b, table)
        else:
            frame = mixer_frame(mixer.snapshot(), leds, now, args.colour_a,
                                args.colour_b, table, mixer.moving(now))
        sender.send(frame)
        next_at += period
        delay = next_at - time.monotonic()
        if delay < -period:                 # fell behind: no catching up in a burst
            next_at, delay = time.monotonic(), 0
        time.sleep(max(0.0, delay))

    stop.set()
    sender.send(bytes(3 * leds))            # black; WLED takes over after its timeout
    took = time.monotonic() - start
    errors = f", {sender.errors} send errors" if sender.errors else ""
    log(f"stopped after {took:.1f} s: {sender.frames} frames, {sender.packets} packets"
        f"{errors}; the last frame black")
    if reader:
        reader.join(timeout=2)              # it ends aseqdump itself
    sender.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
