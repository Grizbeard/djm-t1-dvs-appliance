#!/usr/bin/env python3
"""djm-panel: does on the Pi what buttons on the panel's options page ask for.

A Mixxx skin button cannot run a command. The T1 panel link mapping turns a press
into a MIDI message on ALSA's "Midi Through" port; this service hears it there,
acts, and answers with the state the button should show. For now it knows one
thing: the WLED light (pi/wled-ddp), which it starts and stops as the user
service djm-wled.service.

All messages are control changes on channel 16 (T1-Panel-scripts.js has the other
side). Through repeats this program's own answers back to it; they use controller
numbers it does not act on.

SPDX-License-Identifier: MIT
"""
import queue
import re
import signal
import subprocess
import sys
import threading
import time

PORT = "Midi Through"
UNIT = "djm-wled.service"
CC_LIGHT, CC_ASK = 0x10, 0x11       # from the panel
CC_LIGHT_STATE = 0x20               # to the panel
OFF, ON, LOOKING, NO_STRIP, ERROR = range(5)
EXIT_NO_STRIP = 3                   # djm-wled.py's exit status when no WLED answers

HEARTBEAT_S = 5.0                   # the panel shows "no link" after 12 s of silence
WATCH_S = 0.5                       # how often to look while something is changing
WATCH_FOR_S = 15.0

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


def light_state(show):
    """The button's state, from `systemctl show`'s KEY=VALUE lines."""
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


def read_light():
    return light_state(run("systemctl", "--user", "show", UNIT, "-p", "LoadState",
                           "-p", "ActiveState", "-p", "ExecMainStatus").stdout)


def set_light(on):
    run("systemctl", "--user", "reset-failed", UNIT)    # forget an earlier "no strip"
    r = run("systemctl", "--user", "--no-block", "start" if on else "stop", UNIT)
    if r.returncode:
        log(f"systemctl {'start' if on else 'stop'} {UNIT}: {r.stderr.strip()}")


def tell(state):
    r = run("aseqsend", "-p", PORT, "BF", f"{CC_LIGHT_STATE:02X}", f"{state:02X}")
    if r.returncode:
        log(f"aseqsend: {r.stderr.strip()}")


def main():
    stop = threading.Event()
    asked = queue.Queue()
    for sig in (signal.SIGTERM, signal.SIGINT):
        signal.signal(sig, lambda *_: (stop.set(), asked.put(None)))

    dump = subprocess.Popen(["aseqdump", "-p", PORT], stdout=subprocess.PIPE, text=True)

    def listen():
        for line in dump.stdout:
            event = parse(line)
            if event and event[0] in (CC_LIGHT, CC_ASK):
                asked.put(event)
        asked.put(None)                                 # aseqdump ended

    threading.Thread(target=listen, daemon=True).start()
    log(f"listening on '{PORT}'")

    said, watch_until = None, 0.0
    while True:
        state = read_light()
        if state != said:
            log("light: " + ("off", "on", "looking for the strip", "no strip found", "error")[state])
            said = state
        tell(state)
        busy = state == LOOKING or time.monotonic() < watch_until
        try:
            event = asked.get(timeout=WATCH_S if busy else HEARTBEAT_S)
        except queue.Empty:
            continue
        if event is None:
            break
        if event[0] == CC_LIGHT:
            set_light(event[1] >= 64)
            watch_until = time.monotonic() + WATCH_FOR_S

    dump.terminate()
    if stop.is_set():
        return 0
    log("aseqdump ended")                               # systemd starts us again
    return 1


if __name__ == "__main__":
    sys.exit(main())
