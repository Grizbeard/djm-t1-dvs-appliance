# The MIDI bridge that tells of SHIFT

`djm_midi` (external/djm-t1-linux, `midi/`) carries the mixer's buttons and knobs to Mixxx, and the lights back. The mixer's SHIFT sends
no MIDI of its own, only other numbers for what is pressed with it, and two quick presses lock it. With a button that sticks that happens by
itself, and then every button means something else. The mixer's HID reports do say whether it is on. Since January 2027 the bridge reads that and
sends note 127 on channel 16, which the mixer does not use. The mapping passes it on as `[Wax],shift`, and the panel shows it.

```sh
export PI=griz@djm-t1.local             # unless ~/.ssh/config has a djm-t1
pc/deploy-extras.sh bridge              # compiled on the Mac, put beside the one of the package djm-midi
pc/deploy-extras.sh bridge stock        # that one again
```

Either way the kiosk sees within seconds that the bridge is another one, and starts Mixxx again, which holds on to the port of the one that was
there when it started: some 20 seconds without sound, and thru is off.

The package is not touched. One file points the service `djm-midi-kernel` to the new program in `~/.local/bin`:
`~/.config/systemd/user/djm-midi-kernel.service.d/bridge.conf`. If the new one does not find the mixer, `install.sh` removes that file at once and
starts the old one.
