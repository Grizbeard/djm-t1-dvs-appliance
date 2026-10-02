# Lean build: Pi OS Lite, Mixxx built on the PC, read-only root

The bench Pi runs the full Raspberry Pi OS Desktop install with the kiosk layered
on top. This is the plan for replacing it with a build that has only what the
appliance uses, can be rebuilt from scratch by script, and survives being
unplugged mid-set. It goes onto a second SD card, so the current card stays a
working fallback until the new one has proved itself.

Decided 2026-10-01:

| Question | Decision |
|---|---|
| Base | Raspberry Pi OS **Lite** (64-bit, trixie) plus one provisioning script |
| Remote access | SSH and Raspberry Pi Connect (with screen sharing) |
| Building Mixxx | On the PC, shipped to the Pi as `.deb` packages; no compilers on the Pi |
| Network | Wi-Fi stays, for future streaming; the session must not wait for it |
| Power cuts | Read-only system partition; Mixxx's state on a separate data partition |
| When Mixxx keeps crashing | Fall back to a text login on the panel, not a desktop |

## What the current card has (audit, 2026-10-01)

- 1,879 packages, 16 GB used: Chromium, Firefox, VLC, Thonny, Geany, CUPS, the
  user guide, RealVNC, and the full compiler toolchain that builds Mixxx in
  `~/mixxx` (6.2 GB).
- About 30 enabled system services. On the boot's critical path:
  `cloud-init` (0.9 s, Imager's first-boot setup, long since done) and
  NetworkManager (3.2 s): lightdm waits for `network.target`, so the kiosk does
  too. Session at 11 s after power-on; graphical target at 6.9 s of userspace.
- Running for nothing: desktop portals (~100 MB), Xwayland (83 MB; Mixxx itself
  is a native Wayland client, `libqwayland-generic`), udisks2 and gvfs
  (replaced by `pi/usb-media`), cups, rpcbind/nfs, bluetooth.
- `apt-daily` downloads package lists at boot (1.6 s of SD traffic). There is
  no `unattended-upgrades`, so nothing installs by itself.
- Mixxx uses ALSA directly (`soundconfig.xml` api="ALSA"); PipeWire still runs
  and holds `/dev/snd/seq`.
- The panel lights 4.3 s into the kernel, because its drivers
  (`drm_rp1_dsi`, `panel_waveshare_dsi_v2`, `waveshare_panel_regulator` and the
  DesignWare I2C, regmap and backlight modules) are not in the initramfs. The
  firmware adds ~3.8 s before the kernel, including an unexplained 1.3 s after
  its fan check, and cannot draw on a DSI panel at all.
- Every library Mixxx links (220) comes from a Debian or Pi OS package.
- Hand-made pieces the scripts don't cover yet: `/etc/udev/rules.d/99-djm-t1.rules`
  (its second rule wants a `djm-t1-arm.service` that no longer exists),
  `cpu-governor.service`, `~/.config/systemd/user/djm-midi-kernel.service`,
  `i2c-dev` in `modules-load.d`, the DKMS `djmt1_audio` module, `~/.local/bin/glances`.

## Layout of the new card

```
p1  /boot/firmware   FAT32, 512 MB   read-only in normal running
p2  /                ext4,  ~8 GB    read-only lower layer under an overlay;
                                     writes go to RAM and vanish at reboot
p3  /data            ext4,  the rest read-write, noatime; fsck'd at boot
      mixxx/         -> ~/.mixxx      settings, library DB, analysis, mappings
      music/         -> ~/Music
      journal/       -> /var/log/journal (capped), so a crash's log survives
      nm/            -> NetworkManager connections (Wi-Fi added at a gig sticks)
      connect/       -> Raspberry Pi Connect's sign-in
```

An unplug can at worst cost the last seconds of `/data` writes; the system
itself is never being written, so it cannot be corrupted. USB drives already
mount read-only.

Updates go through one script (`appliance-update`) that opens the lower layer
for writing, installs new `.deb`s or files, and reboots, rather than by
switching the overlay off and on by hand.

## Software on the card

Kept from Lite, or installed by the provisioning script:

- Session: `greetd` autologin straight into the labwc kiosk session, replacing
  lightdm. When the supervisor gives up after repeated crashes it ends the
  session, and greetd shows a text login on the panel (`agreety`).
- labwc, kanshi, swaybg, wlr-randr, wlrctl, grim; no Xwayland, no portals.
- Mixxx, the `djm_midi` bridge and the `djmt1_audio` kernel module, as `.deb`s
  from the PC. The kernel is held at the version the module was built for;
  a kernel update is a deliberate rebuild on the PC.
- The appliance pieces that already have installers: kiosk supervisor, splash,
  USB media, status light and fan, Terminal-wide skin, DJM-T1_Custom mapping.
- NetworkManager (Wi-Fi), avahi (`djm-t1.local`), OpenSSH, `rpi-connect` (the
  full one, which brings wayvnc), python3-gi-cairo for the splash, DejaVu fonts,
  Terminus console font, exFAT/NTFS/HFS+ tools for visiting drives.
- Not installed or disabled: cloud-init after first boot, apt timers,
  PipeWire, bluetooth, cups, udisks2.
- Boot: panel drivers in the initramfs, network off the session's critical
  path, CPU governor `performance`, verbose console as today.

## Building on the PC

The PC has no Linux environment yet. Plan:

1. **WSL 2 with Debian** (the user installs it: it changes Windows features
   and needs a reboot).
2. In it, an **arm64 Pi OS trixie chroot** (debootstrap + qemu-user-static, with
   the Raspberry Pi apt repository), so the build links against exactly the
   package versions the card has. Builds run under emulation, across the PC's
   22 threads, with ccache.
3. Outputs, all `.deb`:
   - `mixxx-appliance`: Mixxx from `appliance/integration-skin`, through CPack,
     dependencies worked out from its libraries;
   - `djm-midi`: the bridge from `djm-t1-linux`;
   - `djmt1-audio-modules-<kernel>`: the module built against that exact kernel's
     headers.

Cross-compiling without emulation would be faster, but Qt 6 cross builds are
fiddly. Emulation first; switch only if build times hurt.

## Order of work

1. **User:** install WSL 2 Debian on the PC; flash the second card with Pi OS
   Lite 64-bit (same Imager settings: hostname `djm-t1`, user `griz`, SSH key,
   Wi-Fi) and, before its first boot, put it in the PC so its boot partition
   can be set up not to grow the root partition over the whole card.
2. Build pipeline on the PC; first `.deb`s.
3. `pi/lean/provision.sh`: from a fresh Lite card to a working kiosk, then copy
   `~/.mixxx` and `~/Music` over from the current card.
4. Data partition and read-only root; `appliance-update`.
5. Boot tuning and measurement; power-cut tests (pull the plug mid-playback,
   repeatedly).
