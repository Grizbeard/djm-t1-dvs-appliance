# Radio: listen to the mixer on a phone

`djm-radio on`, then open **http://djm-t1.local:8000/** on anything on the same network and
press play. It should go on with the phone locked. `djm-radio off` ends it, and so does a reboot.

- **the mix**: the mixer's master (REC OUT, USB 5/6), after the faders and crossfader,
  whether it went through Mixxx or not.
- **deck 1, deck 2**: that turntable by itself, before the faders.

The level is evened out (up to 36 dB), so a quiet master is no problem. Other players can
open `/mix.mp3`, `/deck1.mp3` and `/deck2.mp3` directly (256 kb/s MP3). It runs two to three
seconds behind the needle in a browser, so it is for listening, not for mixing.

There is no password: anyone on the network can listen while it is on. Addresses that are
not private are refused.

**It plays, but nothing is heard?** On an Android phone with Bluetooth headphones (Brave,
2026-12-31) the page said "Live" and nothing came out; on the phone's own speaker it did, and
so did other pages on the headphones. Why is not known yet. The page has two more ways under
the buttons: *another way* (through the browser's own mixer) and *just the stream* (the MP3 by
itself). The page tells the box what the player is doing, every 5 s while it plays, and what
kind of browser it is; the box writes that to its log and nowhere else:
`sudo journalctl _SYSTEMD_USER_UNIT=djm-radio.service -g says`.

## How

`arecord` on the tap, `djm-mp3` (LAME, which Mixxx already brings along) and a small web
server, each stream only while somebody listens. The tap (`djm-tap.conf`) is ALSA's dsnoop on
the driver's monitor stream (`monitor=1`), so that the tempo detector, the lights and the
radio can all listen. Mixxx's own streams are not involved.

Install: `scp -r pi/radio griz@djm-t1.local:/tmp/`, then `bash /tmp/radio/install.sh` there.
Tests: `python3 -m unittest` in this folder.
