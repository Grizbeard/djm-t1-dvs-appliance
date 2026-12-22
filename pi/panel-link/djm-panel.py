#!/usr/bin/env python3
"""djm-panel: does on the Pi what buttons on the panel's options page ask for.

A Mixxx skin button cannot run a command. The T1 panel link mapping turns a press
into a MIDI message on ALSA's "Midi Through" port; this service hears it there,
acts, and answers with the state the button should show. That is the WLED light
(pi/wled-ddp) and its effect, and the radio (pi/radio): two user services it starts
and stops.

It also tells the panel the tempo of an ordinary record, which djmt1-bpm works out
from the driver's monitor PCM (djm-t1-linux, bpm/ and monitor=1). Without either of
those there is simply no tempo.

All messages are control changes on channel 16 (T1-Panel-scripts.js has the other
side). Through repeats this program's own answers back to it; they use controller
numbers it does not act on.

SPDX-License-Identifier: MIT
"""
import os
import queue
import re
import signal
import subprocess
import sys
import threading
import time

PORT = "Midi Through"
LIGHT, RADIO = "djm-wled.service", "djm-radio.service"
LIGHT_CONF = os.path.expanduser("~/.config/djm-wled.env")
PANEL_CONF = os.path.expanduser("~/.config/djm-panel.env")
EFFECTS = ["plasma", "flow", "meter", "spectrum", "beat"]   # as the panel's button counts them
CC_LIGHT, CC_ASK = 0x10, 0x11       # from the panel
CC_RESET = 0x12                     # from the panel: start deck 1 or 2's tempo again
CC_RADIO, CC_EFFECT = 0x13, 0x14    # from the panel: radio on or off; the next effect
CC_KEY_ON = 0x15                    # from the panel: listen for the key, or do not
CC_LIGHT_STATE = 0x20               # to the panel
CC_RADIO_STATE, CC_EFFECT_STATE, CC_KEY_STATE = 0x23, 0x24, 0x27
CC_BEAT = 0x20                      # + deck: 1 a beat, 2 a hit before there is a tempo
CC_KEY = 0x24                       # + deck: 1-12 for 1A-12A, 13-24 for 1B-12B, 0 not known
OFF, ON, LOOKING, NO_STRIP, ERROR = range(5)
EXIT_NO_STRIP = 3                   # djm-wled.py's exit status when no WLED answers

HEARTBEAT_S = 5.0                   # the panel shows "no link" after 12 s of silence
WATCH_S = 0.5                       # how often to look while something is changing
WATCH_FOR_S = 15.0

MONITOR = "/proc/asound/DJMT1Audio/pcm1c"
RECORD = ["arecord", "-q", "-D", "hw:DJMT1Audio,1", "-c", "6", "-f", "S24_3LE",
          "-r", "48000", "-t", "raw", "--period-size=240", "--buffer-size=9600"]
# With the radio (pi/radio) installed the stream is shared with it, through its tap.
TAP_CONF = os.path.expanduser("~/.local/share/djm-radio/djm-tap.conf")
DETECTOR = os.path.expanduser("~/.local/bin/djmt1-bpm")
BEATS = ["--beats", "--beat-lead", "40"]    # 40 ms is about what the way to the panel takes
detector = None                     # the running djmt1-bpm, for resets
again = threading.Event()           # it was ended to start with other options
BPM_REPEAT_S = 4.0                  # the panel clears a tempo it has not heard for 12 s

LINE = re.compile(r"Control change\s+(\d+), controller (\d+), value (\d+)")


def log(msg):
    print(msg, file=sys.stderr, flush=True)


def parse(line):
    """(controller, value) for a control change on channel 16, else None.
    aseqdump counts channels from 0."""
    m = LINE.search(line)
    if not m or int(m[1]) != 15:
        return None
    return int(m[2]), int(m[3])


def run(*cmd):
    return subprocess.run(cmd, capture_output=True, text=True, timeout=20)


def unit_state(show):
    """A button's state, from `systemctl show`'s KEY=VALUE lines."""
    p = dict(l.split("=", 1) for l in show.splitlines() if "=" in l)
    if p.get("LoadState") == "not-found":
        return ERROR
    active = p.get("ActiveState")
    if active in ("active", "reloading"):
        return ON
    if active == "activating":
        return LOOKING
    if active == "failed":
        return NO_STRIP if p.get("ExecMainStatus") == str(EXIT_NO_STRIP) else ERROR
    return OFF


def read_units():
    """(light, radio)"""
    show = run("systemctl", "--user", "show", LIGHT, RADIO, "-p", "LoadState",
               "-p", "ActiveState", "-p", "ExecMainStatus").stdout
    light, _, radio = show.partition("\n\n")
    return unit_state(light), unit_state(radio)


def set_unit(unit, on):
    run("systemctl", "--user", "reset-failed", unit)    # forget an earlier "no strip"
    r = run("systemctl", "--user", "--no-block", "start" if on else "stop", unit)
    if r.returncode:
        log(f"systemctl {'start' if on else 'stop'} {unit}: {r.stderr.strip()}")


def read_effect(text):
    """The light's effect in its settings, as a number for the panel."""
    names = re.findall(r"^DJM_WLED_EFFECT=(\w+)", text, re.M)
    return EFFECTS.index(names[-1]) if names and names[-1] in EFFECTS else EFFECTS.index("beat")


def with_setting(text, name, value):
    new, n = re.subn(rf"^{name}=.*$", f"{name}={value}", text, flags=re.M)
    return new if n else (text.rstrip("\n") + f"\n{name}={value}\n").lstrip("\n")


def conf(path):
    try:
        with open(path) as f:
            return f.read()
    except OSError:
        return ""


def save(path, name, value):
    text = with_setting(conf(path), name, value)
    with open(path + ".new", "w") as f:
        f.write(text)
    os.replace(path + ".new", path)


def wants_key(text):
    """Whether to listen for a record's key: yes, unless switched off."""
    return not re.search(r"^DJM_KEY=off$", text, re.M)


def set_key(on):
    if on == wants_key(conf(PANEL_CONF)):
        return
    save(PANEL_CONF, "DJM_KEY", "on" if on else "off")
    log(f"key detection: {'on' if on else 'off'}")
    again.set()
    if detector and detector.poll() is None:
        detector.terminate()            # follow_bpm starts it with the new options


def next_effect(lit):
    now = EFFECTS[read_effect(conf(LIGHT_CONF))]
    name = EFFECTS[(EFFECTS.index(now) + 1) % len(EFFECTS)]
    save(LIGHT_CONF, "DJM_WLED_EFFECT", name)
    log(f"effect: {name}")
    if lit and "beat" in (now, name):       # drawn by somebody else: start over
        run("systemctl", "--user", "--no-block", "restart", LIGHT)
    elif lit:
        run("systemctl", "--user", "kill", "--signal=HUP", "--kill-whom=main", LIGHT)


def tell(light, radio, effect, key):
    r = run("aseqsend", "-p", PORT, "BF", f"{CC_LIGHT_STATE:02X}", f"{light:02X}",
            "BF", f"{CC_RADIO_STATE:02X}", f"{radio:02X}", "BF", f"{CC_EFFECT_STATE:02X}", f"{effect:02X}",
            "BF", f"{CC_KEY_STATE:02X}", f"{int(key):02X}")
    if r.returncode:
        log(f"aseqsend: {r.stderr.strip()}")


def bpm_message(line):
    """(deck, the three bytes for the panel) from a line of djmt1-bpm, or None."""
    p = line.split()
    if len(p) != 5 or p[0] not in ("1", "2") or p[1] == "key":
        return None
    try:
        # 0: something plays, but no tempo to stand behind. 1: no record there at all.
        value = (round(float(p[2]) * 50) if p[1] == "locked" else
                 1 if p[1] in ("silent", "timecode") else 0)
    except ValueError:
        return None
    value = min(max(value, 0), 0x3FFF)
    return int(p[0]), (0xDF + int(p[0]), value & 0x7F, value >> 7)


def beat_message(line):
    """The three bytes for a beat or hit line of djmt1-bpm, or None."""
    p = line.split()
    if len(p) != 3 or p[0] not in ("1", "2") or p[1] not in ("beat", "hit"):
        return None
    return 0xBF, CC_BEAT + int(p[0]), 1 if p[1] == "beat" else 2


def key_message(line):
    """(deck, three bytes) for a key line of djmt1-bpm (`1 key 8A 0.74 -12`), or None."""
    m = re.fullmatch(r"([12]) key (?:(\d+)([AB])|-) [\d.]+ -?\d+", line.strip())
    if not m:
        return None
    value = int(m[2]) + (12 if m[3] == "B" else 0) if m[2] else 0
    return int(m[1]), (0xBF, CC_KEY + int(m[1]), value if value <= 24 else 0)


def reset_tempo(deck):
    if detector and detector.poll() is None and deck in (1, 2):
        detector.send_signal(signal.SIGUSR1 if deck == 1 else signal.SIGUSR2)
        log(f"deck {deck}: tempo reset")


def send(data):
    run("aseqsend", "-p", PORT, *(f"{b:02X}" for b in data))


def follow_bpm(stop):
    """Pass the detector's tempo on, and start it again whenever it ends: arecord
    gives up when Mixxx is not recording, as while it restarts."""
    global detector
    told = False
    while not stop.is_set():
        if not (os.path.exists(MONITOR) and os.access(DETECTOR, os.X_OK)):
            if not told:
                log("no vinyl tempo: needs the driver's monitor=1 and " + DETECTOR)
                told = True
            stop.wait(30)
            continue
        told = False
        cmd, env = list(RECORD), dict(os.environ)
        if os.path.exists(TAP_CONF):
            cmd[cmd.index("hw:DJMT1Audio,1")] = "djm_tap"
            env["ALSA_CONFIG_PATH"] = "/usr/share/alsa/alsa.conf:" + TAP_CONF
        rec = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, env=env)
        options = (["--key"] if wants_key(conf(PANEL_CONF)) else []) + BEATS
        detector = det = subprocess.Popen([DETECTOR, *options], stdin=rec.stdout, stdout=subprocess.PIPE, text=True)
        rec.stdout.close()                              # the detector's now
        sent, at = {}, {}
        for line in det.stdout:
            if stop.is_set():
                break
            beat = beat_message(line)
            if beat:
                send(beat)
                continue
            key = key_message(line)
            if key:
                send(key[1])
                continue
            msg = bpm_message(line)
            if not msg:
                continue
            deck, data = msg
            if sent.get(deck) != data or time.monotonic() - at[deck] > BPM_REPEAT_S:
                send(data)
                sent[deck], at[deck] = data, time.monotonic()
        for proc in (rec, det):
            proc.terminate()
            proc.wait()
        det.stdout.close()
        stop.wait(0.1 if again.is_set() else 3)
        again.clear()


def main():
    stop = threading.Event()
    asked = queue.Queue()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: (stop.set(), asked.put(None)))

    dump = subprocess.Popen(["aseqdump", "-p", PORT], stdout=subprocess.PIPE, text=True)

    def listen():
        for line in dump.stdout:
            event = parse(line)
            if event and event[0] in (CC_LIGHT, CC_ASK, CC_RESET, CC_RADIO, CC_EFFECT, CC_KEY_ON):
                asked.put(event)
        asked.put(None)                                 # aseqdump ended

    threading.Thread(target=listen, daemon=True).start()
    threading.Thread(target=follow_bpm, args=(stop,), daemon=True).start()
    log(f"listening on '{PORT}'")

    said, watch_until = None, 0.0
    while True:
        light, radio = read_units()
        if (light, radio) != said:
            words = ("off", "on", "starting", "no strip found", "error")
            log(f"light: {words[light]}, radio: {words[radio]}")
            said = light, radio
        tell(light, radio, read_effect(conf(LIGHT_CONF)), wants_key(conf(PANEL_CONF)))
        busy = LOOKING in (light, radio) or time.monotonic() < watch_until
        try:
            event = asked.get(timeout=WATCH_S if busy else HEARTBEAT_S)
        except queue.Empty:
            continue
        if event is None:
            break
        if event[0] in (CC_LIGHT, CC_RADIO, CC_EFFECT):
            if event[0] == CC_EFFECT:
                next_effect(light in (ON, LOOKING))
            else:
                set_unit(LIGHT if event[0] == CC_LIGHT else RADIO, event[1] >= 64)
            watch_until = time.monotonic() + WATCH_FOR_S
        elif event[0] == CC_KEY_ON:
            set_key(event[1] >= 64)
        elif event[0] == CC_RESET:
            reset_tempo(event[1])

    dump.terminate()
    if stop.is_set():
        return 0
    log("aseqdump ended")                               # systemd starts us again
    return 1


if __name__ == "__main__":
    sys.exit(main())
