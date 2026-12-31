#!/usr/bin/env python3
"""djm-radio: listen to the DJM-T1 on a phone, over the local network.

    http://djm-t1.local:8000/            a page with a play button
    http://djm-t1.local:8000/mix.mp3     the mixer's master (REC OUT)
    .../deck1.mp3, .../deck2.mp3         a turntable by itself, before the faders
    .../mix.mp3?gain=6                   louder for this listener: 6, 12 or 18 dB

Any browser, VLC or internet radio app will play the streams. Each one is encoded
only while somebody listens. The audio is the driver's monitor stream, shared with
the tempo detector (djm-tap.conf), so Mixxx is not involved.

It answers only addresses on private networks. There is no password: whoever is on
the Wi-Fi can listen while it is on.

SPDX-License-Identifier: MIT
"""
import http.server
import ipaddress
import os
import queue
import signal
import socket
import subprocess
import sys
import threading
import time
import urllib.parse
from collections import deque

HERE = os.path.dirname(os.path.abspath(__file__))
SHARE = os.environ.get("DJM_RADIO_SHARE", HERE)
PORT = int(os.environ.get("DJM_RADIO_PORT", "8000"))
KBPS = int(os.environ.get("DJM_RADIO_KBPS", "256"))
# Its first USB channel, and how many dB louder it is made. A deck comes in with its peaks near
# full scale; the mixer sends out the mix some 10 dB softer. Nothing else is done to the sound,
# unless a listener wants a quiet record louder by one of the steps (dB).
SOURCES = {"mix": ("5", 10), "deck1": ("1", 0), "deck2": ("3", 0)}
GAINS = ("0", "6", "12", "18")
RECORD = os.environ.get("DJM_RADIO_RECORD", "arecord -q -D djm_tap -c 6 -f S24_3LE "
                        "-r 48000 -t raw --period-size=240 --buffer-size=9600").split()
ENCODE = os.environ.get("DJM_RADIO_ENCODE", os.path.join(HERE, "djm-mp3"))
TAP_CONF = "/usr/share/alsa/alsa.conf:" + os.path.join(SHARE, "djm-tap.conf")

START_WITH_S = 1.0          # sound a new listener gets at once, so play starts quickly
BEHIND_S = 6.0              # a listener this far behind is dropped; its player comes back
LINGER_S = 10.0             # keep encoding this long after the last one leaves
MAX_LISTENERS = 12


def log(msg):
    print(msg + "\n", file=sys.stderr, end="", flush=True)     # in one piece: more than one thread logs


def one_line(text, most):
    """TEXT from outside, fit for the log."""
    return " ".join("".join(c if c.isprintable() else " " for c in text).split())[:most]


def gain_in(query):
    """The step that ?gain= asks for, or None if that is not one."""
    said = urllib.parse.parse_qs(query, keep_blank_values=True).get("gain", GAINS[:1])
    return said[0] if len(said) == 1 and said[0] in GAINS else None


class Station:
    """One source, as loud as it is or louder: recorded and encoded once, however many listen."""

    def __init__(self, source, gain):
        self.name = source if gain == "0" else f"{source} +{gain} dB"
        self.channel, louder = SOURCES[source]
        self.louder = str(louder + int(gain))
        self.lock = threading.Lock()
        self.listeners = set()
        self.recent = deque()           # the last second, for whoever comes next
        self.thread = None

    def join(self):
        q = queue.Queue(maxsize=int(BEHIND_S * KBPS * 125 / 1024) + 64)
        with self.lock:
            for chunk in self.recent:
                q.put_nowait(chunk)
            self.listeners.add(q)
            if self.thread is None:
                self.thread = threading.Thread(target=self.run, daemon=True, name=self.name)
                self.thread.start()
        return q

    def leave(self, q):
        with self.lock:
            self.listeners.discard(q)

    def send(self, chunk):
        with self.lock:
            self.recent.append(chunk)
            while sum(map(len, self.recent)) > START_WITH_S * KBPS * 125:
                self.recent.popleft()
            for q in list(self.listeners):
                try:
                    q.put_nowait(chunk)
                except queue.Full:
                    self.listeners.discard(q)
                    while not q.empty():
                        q.get_nowait()
                    q.put_nowait(None)      # hang up

    def run(self):
        log(f"{self.name}: on")
        wanted = time.monotonic()
        while True:
            env = dict(os.environ, ALSA_CONFIG_PATH=TAP_CONF)
            rec = subprocess.Popen(RECORD, stdout=subprocess.PIPE, env=env)
            enc = subprocess.Popen([ENCODE, self.channel, str(KBPS), self.louder],
                                   stdin=rec.stdout, stdout=subprocess.PIPE)
            rec.stdout.close()
            fd = enc.stdout.fileno()
            while True:
                chunk = os.read(fd, 1024)
                if not chunk:
                    break                   # Mixxx is restarting, or the mixer is off
                self.send(chunk)
                if self.listeners:
                    wanted = time.monotonic()
                elif time.monotonic() - wanted > LINGER_S:
                    break
            for p in (rec, enc):
                p.terminate()
                p.wait()
            enc.stdout.close()
            with self.lock:
                if not self.listeners and time.monotonic() - wanted > LINGER_S:
                    self.recent.clear()
                    self.thread = None
                    log(f"{self.name}: off, nobody is listening")
                    return
            if not self.listeners:
                time.sleep(0.5)
                continue
            wanted = time.monotonic()
            time.sleep(1)


STATIONS = {(source, gain): Station(source, gain) for source in SOURCES for gain in GAINS}


class Handler(http.server.BaseHTTPRequestHandler):
    server_version = "djm-radio"

    def is_near(self):
        near = ipaddress.ip_address(self.client_address[0].split("%")[0].removeprefix("::ffff:")).is_private
        if not near:
            self.send_error(403)
        return near

    def do_HEAD(self):
        self.do_GET()

    def do_POST(self):
        """The page says how its player is doing: "I hear nothing" can have many reasons, and the
        phone is the only one that knows whether it plays."""
        if not self.is_near():
            return
        if self.path != "/say":
            self.send_error(404)
            return
        length = self.headers.get("Content-Length", "")
        said = self.rfile.read(min(int(length), 1000)) if length.isdecimal() else b""
        log(f"{self.client_address[0]} says: {one_line(said.decode(errors='replace'), 300)}")
        self.close_connection = True        # what is left of it is not read
        self.send_response(204)
        self.end_headers()

    def do_GET(self):
        if not self.is_near():
            return
        path, _, query = self.path.partition("?")
        if path == "/":
            with open(os.path.join(SHARE, "page.html"), "rb") as f:
                body = f.read()
            self.reply("text/html; charset=utf-8", len(body))
            if self.command == "GET":
                self.wfile.write(body)
        elif path.endswith(".mp3") and (station := STATIONS.get((path[1:-4], gain_in(query)))):
            self.stream(station)
        else:
            self.send_error(404)

    def reply(self, kind, length=None):
        self.send_response(200)
        self.send_header("Content-Type", kind)
        self.send_header("Cache-Control", "no-store")
        if length is not None:
            self.send_header("Content-Length", str(length))
        else:
            self.send_header("icy-name", "DJM-T1")
            self.send_header("Connection", "close")
        self.end_headers()

    def stream(self, station):
        if self.command == "HEAD":
            self.reply("audio/mpeg")
            return
        if sum(len(s.listeners) for s in STATIONS.values()) >= MAX_LISTENERS:
            self.send_error(503, "Full")
            return
        self.close_connection = True
        self.connection.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.connection.settimeout(10)
        q = station.join()
        log(f"{station.name}: {self.client_address[0]} listening, "
            + one_line(self.headers.get("User-Agent", "no name"), 200))
        try:
            self.reply("audio/mpeg")
            while (chunk := q.get()) is not None:
                self.wfile.write(chunk)
        except (OSError, ValueError):       # gone: closed the page, left the Wi-Fi
            pass
        finally:
            station.leave(q)
            log(f"{station.name}: {self.client_address[0]} left")

    def log_message(self, *_):
        pass


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = True


def notify_ready():
    path = os.environ.get("NOTIFY_SOCKET")
    if path:
        with socket.socket(socket.AF_UNIX, socket.SOCK_DGRAM) as sock:
            sock.sendto(b"READY=1", "\0" + path[1:] if path[0] == "@" else path)


def main():
    server = Server(("0.0.0.0", PORT), Handler)
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: threading.Thread(target=server.shutdown).start())
    log(f"on the air at http://{socket.gethostname()}.local:{server.server_address[1]}/")
    notify_ready()
    server.serve_forever(poll_interval=0.2)
    return 0


if __name__ == "__main__":
    sys.exit(main())
