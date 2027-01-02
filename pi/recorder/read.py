#!/usr/bin/env python3
"""read.py FILE...: what the audio thread slept on, from the recordings of ./recorder

Every 5.33 ms it waits for the sound card (do_sys_poll). Any other sleep is one that it did not choose, and together
with its work of that buffer it has about 4.3 ms.

SPDX-License-Identifier: MIT
"""
import collections
import gzip
import re
import sys

LINE = re.compile(r"\s*(.+)-(\d+)\s+\[(\d+)\] \S+ ([\d.]+): (.*)")
# What is the same in every sleep, and says nothing.
DULL = {"schedule", "__schedule", "schedule_timeout", "io_schedule", "schedule_hrtimeout_range",
        "schedule_hrtimeout_range_clock", "schedule_preempt_disabled", "trace_event_raw_event_sched_switch"}


def read(path):
    """[(time, event, name of who did it, [kernel functions])], in the order of time"""
    events = []
    with (gzip.open if path.endswith(".gz") else open)(path, "rt", errors="replace") as file:
        for line in file:
            m = LINE.match(line)
            if m and m[5].startswith("<stack"):
                continue
            if m:
                events.append((float(m[4]), m[5], m[1].strip(), []))
            elif "=>" in line and events:
                events[-1][3].append(re.sub(r"\+0x.*", "", line.split("=>")[1].strip()))
    return sorted(events, key=lambda e: e[0])


def sleeps(events):
    """[(how long in ms, since when, who ended it, [kernel functions])], and [(since when, how long it ran in ms)]"""
    woken = [re.search(r" pid=(\d+) ", e[1]) for e in events if e[1].startswith("sched_waking")]
    if not any(woken):
        return [], []
    thread = collections.Counter(m[1] for m in woken if m).most_common(1)[0][0]
    asleep, awake, off, on, by = [], [], None, None, "?"
    for time, what, who, where in events:
        if what.startswith("sched_waking") and f" pid={thread} " in what:
            by = who
        elif what.startswith("sched_switch"):
            if f"next_pid={thread} " in what + " ":
                if off:
                    asleep.append(((time - off[0]) * 1e3, off[0], by, off[1]))
                on, off = time, None
            elif f"prev_pid={thread} " in what:
                if on is not None:
                    awake.append((on, (time - on) * 1e3))
                off, by = (time, [f for f in where if f not in DULL]), "?"
    return asleep, awake


def main(paths):
    for path in paths:
        events = read(path)
        asleep, awake = sleeps(events)
        if not asleep:
            print(f"{path}: the audio thread is not in it")
            continue
        print(f"{path}: {events[-1][0] - events[0][0]:.1f} s; it ran {max(a[1] for a in awake):.2f} ms at a time at most")
        kinds = collections.defaultdict(list)
        for ms, since, by, where in asleep:
            kinds[" < ".join(where[:5]) or "?"].append((ms, since, by))
        for where, them in sorted(kinds.items(), key=lambda k: -max(k[1])[0]):
            ms, since, by = max(them)
            print(f"  {len(them):6} times, {ms:7.3f} ms at most (at {since:.3f}, ended by {by}): {where}")
        moved = collections.Counter()
        for _, what, who, _ in events:
            m = re.match(r"mm_migrate_pages: nr_succeeded=(\d+) .*reason=(\w+)", what)
            if m:
                moved[f"{who}, {m[2]}"] += int(m[1])
        for who, pages in moved.most_common():
            print(f"  memory was moved: {pages} pages by {who}")


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(sys.argv[1:])
