# What was added on 21 and 22 December 2026

The first two days with the new owner: the DVS dropout found and fixed, less delay, and a
set of things around ordinary records. It is all on the branch `day-one` of this repository, with
its part of djm-t1-linux on the branch `day-one` of
[booherbg/djm-t1-linux](https://github.com/booherbg/djm-t1-linux/tree/day-one):

```sh
git clone -b day-one --recurse-submodules https://github.com/Grizbeard/djm-t1-dvs-appliance.git
```

| What | On the panel | Where |
|---|---|---|
| [The mixer no longer goes silent](#the-dropout) | | djm-t1-linux `kernel/`, [pi/driver](../pi/driver) |
| [Less delay](#delay) | | `soundconfig.xml`, driver options |
| [Tempo of an ordinary record](#ordinary-records), with a beat lamp | the deck's bpm box says **wax** | djm-t1-linux `bpm/`, [pi/panel-link](../pi/panel-link) |
| Its key, as a hint | dim **~8A** under the time; options > records > key hint | the same |
| [SYNC to a record](../pi/panel-link/README.md#sync-to-a-record) | options > records > vinyl sync (off by default) | pi/panel-link |
| Thru leaves the loaded track alone | the deck's track buttons go dead | mapping studio (`thru_guard`), skin |
| [House lights](../pi/wled-ddp) that hear the music | options > lights and radio | pi/wled-ddp |
| [Phone radio](../pi/radio) | options > lights and radio | pi/radio |
| [Diagnostics page](../skin/DIAG-PANEL.md) | options > diagnostics | skin |
| Mixxx's settings from a Mac | | [pc/mac](../pc/mac), `pi/kiosk/mixxx-config-mode` |
| The driver rebuilds itself for a new kernel | | [pi/driver](../pi/driver) |
| Checks to run around an update | | djm-t1-linux `tests/` |

## The dropout

About a minute into a session the decks would stop following their records and thru would go
quiet, until something restarted Mixxx. The mixer keeps its own time and expects the computer to
follow; the audio driver sent exactly 48 samples a millisecond regardless. The mixer's
buffer ran short, and **at 5 samples short its firmware muted its USB audio**: packets kept
arriving, on time and without errors, full of zeros. That is why nothing in Mixxx or in the logs
showed it, and why every restart looked like a cure.

Sessions nobody touched, about 100 s each: 5 of 6 went silent without following the clock, 0 of
12 with it. Since then one session ran over four hours. The details are in djm-t1-linux,
`kernel/README.md`, *Following the mixer's clock*.

## Delay

Mixxx's buffer went from 1024 to 256 frames and the driver's queue from 32 to 4 ms. From needle to
sound that is about 18 ms instead of about 100, **worked out from the buffer sizes, not measured**.
128 frames gave dropouts while a track loaded. The first track loaded in a session can still
cause one click, so load it before putting a record on thru.

## Ordinary records

```
DJM-T1 ─ USB ─ djmt1_audio ─┬─ device 0 ─ Mixxx (vinyl control, thru, decks)
                            └─ device 1, a copy (monitor=1) ─ dsnoop "djm_tap" ─┬─ djmt1-bpm ─ djm-panel ─┐
                                                                                ├─ djm-mp3 ─ djm-radio ─ a phone
                                                                                └─ djm-bands ─ the WLED   │
Mixxx ─ the T1 panel link mapping ◀──────────── ALSA "Midi Through" ─────────────────────────────────────┘
```

Mixxx holds the soundcard for itself, so the driver offers a second, read-only copy of what
the mixer sends. Everything else listens to that copy: if one of those programs hangs or
crashes, Mixxx's sound is not affected (tested by freezing and killing them, and with all four
cores busy). They talk to the panel through ALSA's Midi Through port, never through the mixer.

What it costs the Pi: tempo and beats 1.1 % of one core for both decks, the key 0.3 %, the
radio about 2 % while somebody listens.

How good it is, on 57 and 58 of the owner's tracks that were not used for tuning:

- **Tempo:** 84 % within 0.5 bpm of Mixxx's analysis, 89 % allowing for half or double, usually
  after about 7 s. Wrong for about 6 % of the time it shows a number. Breakbeats read as well as
  the rest (they did not at first); their first 15 to 30 s can be wrong.
- **Key:** the same as Mixxx's for 59 %, mixable for 74 %, after about a minute.

## Putting it on a Pi

From this repository, with `PI=griz@djm-t1.local` if there is no `djm-t1` in `~/.ssh/config`:

```sh
git submodule update --init
pc/deploy-extras.sh driver              # then reboot the Pi
pc/deploy-extras.sh                     # tempo, radio, lights, panel link
pc/deploy.sh                            # skin and mapping; restarts Mixxx
```

Mixxx's buffer is `latency="3"` in `~/.mixxx/soundconfig.xml`, changed only while Mixxx is not
running (AGENTS.md).

**Back out:** each part can be left out or switched off by itself (`systemctl --user disable
--now djm-panel`, `djm-radio off`, `djm-wled off`, vinyl sync and key hint on the options page).
`pc/deploy.sh` keeps what it replaces in `~/.cache/deploy-<time>/` on the Pi. The driver as it was
is in `~/djm-t1-backups/driver-20261221/`, but going back to it brings the dropout back.

## Is it well?

- On the Pi: `driver-check`, and `tests/pi/dvs-health` from djm-t1-linux.
- On the computer, before deploying: djm-t1-linux `tests/run-offline.sh`, and
  `python3 -m unittest` in `pi/panel-link`, `pi/wled-ddp` and `pi/radio`.
- `/proc/asound/DJMT1Audio/stats` records every dropout with its time, until the next reboot.

## Not proven yet

- SYNC to a record has only followed a simulated one. Its timing has to be set by ear.
- The key hint has not heard a real music record yet.
- `update-kernel` has not been used for a real kernel update.
- What else is open: [backlog.md](backlog.md).
