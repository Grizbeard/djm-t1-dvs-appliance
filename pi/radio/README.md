# Radio: listen to the mixer on a phone

`djm-radio on`, then open **http://djm-t1.local:8000/** on anything on the same network and
press play. The phone's screen stays on while the page plays in front. `djm-radio off` ends it,
and so does a reboot.

- **the mix**: the mixer's master (REC OUT, USB 5/6), after the faders and crossfader,
  whether it went through Mixxx or not.
- **deck 1, deck 2**: that turntable by itself, before the faders.

Nothing is done to the sound: a quiet intro is as quiet as on the record, and its hum too. The
decks are as loud as they come in; the mix is 10 dB louder than the mixer sends it out, all the
time, because it does that so much softer than the decks. Only a peak that has no room is held down,
for as long as it lasts; without a boost that can be the mix, if the mixer is driven very hard. (Until
31 December 2026 the level was evened out, by up to 36 dB. The owner chooses records by ear with this.)
Other players can open
`/mix.mp3`, `/deck1.mp3` and `/deck2.mp3` directly (256 kb/s MP3). It runs two to three seconds
behind the needle in a browser, so it is for listening, not for mixing.

**Too quiet, and the trim is in another room?** *Boost it* on the page makes everything 6, 12 or
18 dB louder, for this listener only and by the same amount all the time. It is off when the page
is opened. In other players: `/mix.mp3?gain=12`. A loud record has no room for that: its peaks
are held down then, so it is not the record as it is any more.

There is no password: anyone on the network can listen while it is on. Addresses that are
not private are refused.

**It stops when the phone sleeps, or with another app in front?** Android puts the browser to
sleep then, about a minute later (Brave, 2026-12-31: 53, 65, 71 and 65 s), and cuts its
connection. The page begins again by itself, live, as soon as the phone lets it. To go on
listening meanwhile, set the browser's battery use to "Unrestricted" in the phone's settings
(not tried yet), or open `/mix.mp3` in a player such as VLC. Dictating, or another app that
plays, pauses the radio; it goes on when they are done.

**It plays, but nothing is heard?** The page has two more ways under the buttons: *another way*
(through the browser's own mixer) and *just the stream* (the MP3 by itself).

The page tells the box what the player is doing, every 5 s while it plays, and what kind of
browser it is; the box writes that to its log and nowhere else:
`sudo journalctl _SYSTEMD_USER_UNIT=djm-radio.service -g says`.

## How

`arecord` on the tap, `djm-mp3` (LAME, which Mixxx already brings along) and a small web
server, each stream only while somebody listens. The tap (`djm-tap.conf`) is ALSA's dsnoop on
the driver's monitor stream (`monitor=1`), so that the tempo detector, the lights and the
radio can all listen. Mixxx's own streams are not involved.

Install: `scp -r pi/radio griz@djm-t1.local:/tmp/`, then `bash /tmp/radio/install.sh` there.
Tests: `python3 -m unittest` in this folder, and `node --test test_page.mjs` for the page (in a
real Chrome).
