#!/usr/bin/env python3
"""Set keys in a mixxx.cfg. Only while Mixxx is not running: it rewrites the
file when it exits.

    mixxx_cfg.py --check FILE SECTION KEY VALUE [SECTION KEY VALUE ...]
    mixxx_cfg.py --set   FILE SECTION KEY VALUE [...]      keeps FILE.bak-<time>

--check exits 0 if every key already has its value, 1 if not.
SPDX-License-Identifier: MIT
"""
import os
import shutil
import sys
import time


def get(text, section, key):
    here = None
    for line in text.splitlines():
        if line.startswith("[") and line.rstrip().endswith("]"):
            here = line.strip()
        elif here == section and line.split(" ", 1)[0] == key:
            return line.split(" ", 1)[1].strip() if " " in line else ""
    return None


def put(text, section, key, value):
    out, here, done = [], None, False
    for line in text.splitlines():
        if line.startswith("[") and line.rstrip().endswith("]"):
            here = line.strip()
            out.append(line)
            if here == section and not done and get(text, section, key) is None:
                out.append(f"{key} {value}")
                done = True
        elif here == section and line.split(" ", 1)[0] == key:
            out.append(f"{key} {value}")
            done = True
        else:
            out.append(line)
    if not done:
        out += ["", section, f"{key} {value}"]
    return "\n".join(out) + "\n"


def main(argv):
    if len(argv) < 6 or argv[1] not in ("--check", "--set") or len(argv) % 3:
        print(__doc__, file=sys.stderr)
        return 2
    path, wanted = argv[2], list(zip(*[iter(argv[3:])] * 3))
    with open(path, encoding="utf-8", errors="surrogateescape") as f:
        text = f.read()
    if all(get(text, s, k) == v for s, k, v in wanted):
        return 0
    if argv[1] == "--check":
        return 1
    shutil.copy2(path, f"{path}.bak-{time.strftime('%Y%m%d-%H%M%S')}")
    for s, k, v in wanted:
        text = put(text, s, k, v)
    with open(path + ".new", "w", encoding="utf-8", errors="surrogateescape") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    shutil.copymode(path, path + ".new")
    os.replace(path + ".new", path)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
