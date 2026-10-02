#!/bin/bash
# Turn a fresh Raspberry Pi OS Lite (64-bit, trixie) card into the appliance:
# the plan is docs/lean-build.md. Safe to re-run.
#
#   ./provision.sh DEBS_DIR     # on the Pi, as the appliance user (sudo inside)
#
# DEBS_DIR holds the packages built on the PC by pc/build/: mixxx-appliance,
# djm-midi and djmt1-audio-<kernel>. The card must not be read-only yet (the
# data partition and overlay come afterwards, from readonly.sh).
set -euo pipefail
cd "$(dirname "$0")"
REPO=$(cd ../.. && pwd)
DEBS=$(cd "${1:?usage: provision.sh DEBS_DIR}" && pwd)
USER_NAME=$(id -un)
BOOT=/boot/firmware
STAMP=$(date +%Y%m%d-%H%M%S)

step() { printf '\n==> %s\n' "$*"; }
backup() { [ -e "$1" ] && sudo cp -a "$1" "$1.bak-$STAMP"; return 0; }

grep -q "Raspberry Pi 5" /proc/device-tree/model ||
    { echo "this needs a Raspberry Pi 5" >&2; exit 1; }
if dpkg-query -W -f='${Status}' lightdm 2>/dev/null | grep -q "ok installed"; then
    echo "lightdm is installed: this is the Desktop image, not Lite" >&2
    exit 1
fi
if findmnt -no FSTYPE / | grep -q overlay; then
    echo "the root is the read-only overlay; update through appliance-update" >&2
    exit 1
fi

kdeb=$(ls "$DEBS"/djmt1-audio-*_arm64.deb 2>/dev/null | sort -V | tail -1)
[ -n "$kdeb" ] && ls "$DEBS"/mixxx-appliance_*_arm64.deb "$DEBS"/djm-midi_*_arm64.deb >/dev/null ||
    { echo "$DEBS needs mixxx-appliance, djm-midi and djmt1-audio packages" >&2; exit 1; }
KERNEL=$(dpkg-deb -f "$kdeb" Package | sed 's/^djmt1-audio-//')
echo "kernel for the sound driver: $KERNEL (running $(uname -r))"

step "Partitions: system ${ROOT_SIZE:=8G}, the rest for /data"
# Before anything is installed: Lite's root is the image's 2.3 GB, nearly
# full, because the first boot was kept from growing it over the whole card.
# sfdisk keeps the start of partition 2 and the disk identifier, so the
# PARTUUIDs that cmdline.txt and fstab name do not change. readonly.sh puts
# /data to use.
DISK=/dev/mmcblk0
SYS=/sys/block/mmcblk0
if [ ! -b "${DISK}p3" ]; then
    [ "$(findmnt -no SOURCE /)" = "${DISK}p2" ] ||
        { echo "expected the root on ${DISK}p2" >&2; exit 1; }
    echo ",$ROOT_SIZE" | sudo sfdisk --quiet --no-reread --no-tell-kernel -N 2 "$DISK"
    sudo partx -u --nr 2 "$DISK"
    sudo resize2fs "${DISK}p2"
    # Partition 3 starts exactly where 2 now ends. Left to choose, sfdisk takes
    # the first free gap, which on a Pi OS image is the few MB before the boot
    # partition, and makes a 7 MB /data.
    start=$(( $(cat $SYS/mmcblk0p2/start) + $(cat $SYS/mmcblk0p2/size) ))
    echo "$start,,L" | sudo sfdisk --quiet --no-reread --no-tell-kernel -N 3 "$DISK"
    sudo partx -a --nr 3 "$DISK"
    sudo udevadm settle
    sudo mkfs.ext4 -q -L data "${DISK}p3"
fi
# A card that reports more than it holds (no-name "32 GB" cards are often 4-8 GB
# underneath) fails here or later in ways that look like anything but the
# card: on 2026-10-02 one corrupted its root as provisioning wrote past ~8 GB.
# Reading the end of /data catches cards that error there. Some fakes return
# junk instead, and writing at the end to be sure could wrap round onto the
# system partition, so the real defence is a genuine card.
p3_start=$(cat $SYS/mmcblk0p3/start)
[ "$p3_start" -gt "$(cat $SYS/mmcblk0p2/start)" ] ||
    { echo "/data (${DISK}p3) is not after the system partition" >&2; exit 1; }
sudo dd if="${DISK}p3" of=/dev/null bs=1M iflag=direct \
    skip=$(( $(cat $SYS/mmcblk0p3/size) / 2048 - 16 )) count=16 status=none ||
    { echo "cannot read the end of the card: is it the capacity it claims?" >&2; exit 1; }
lsblk -o NAME,SIZE,FSTYPE,LABEL "$DISK"
df -h / | tail -1

step "First boot is over: cloud-init stays off from now on"
# Imager's settings (user, SSH key, Wi-Fi, hostname) were applied by cloud-init
# on the first boot. Left on, it costs ~0.9 s of every boot on the critical path.
sudo touch /etc/cloud/cloud-init.disabled

step "Packages"
sudo apt-get update -qq
# The kernel the sound driver was built for, held before anything else is
# upgraded, so nothing newer arrives: a kernel update is a deliberate rebuild
# of djmt1-audio on the PC.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "linux-image-$KERNEL"
for p in linux-image-rpi-2712 linux-image-rpi-v8 "linux-image-$KERNEL"; do
    dpkg-query -W "$p" >/dev/null 2>&1 && sudo apt-mark hold "$p" >/dev/null
done
sudo DEBIAN_FRONTEND=noninteractive apt-get full-upgrade -y -qq
newest=$(ls -1 /lib/modules | grep -- '-rpi-2712$' | sort -V | tail -1)
if [ "$newest" != "$KERNEL" ]; then
    echo "the newest installed kernel is $newest, but the sound driver is for $KERNEL:" >&2
    echo "rebuild it on the PC with KERNEL=$newest pc/build/build-djm.sh" >&2
    exit 1
fi
PKGS=(
    # the session: labwc and the tools the supervisor and splash use
    labwc kanshi swaybg wlr-randr wlrctl grim greetd qt6ct
    python3-gi python3-gi-cairo gir1.2-gtk-3.0 fonts-dejavu-core
    # the console, the network, remote access
    console-setup avahi-daemon rpi-connect
    # visiting DJs' drives, the status light's overlay, the data partition
    ntfs-3g device-tree-compiler alsa-utils cloud-guest-utils parted overlayroot
)
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends "${PKGS[@]}"
# The PC-built packages; apt pulls in what they depend on.
sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    "$(ls "$DEBS"/mixxx-appliance_*_arm64.deb | sort -V | tail -1)" \
    "$(ls "$DEBS"/djm-midi_*_arm64.deb | sort -V | tail -1)" "$kdeb"

step "Services: off what the appliance does not use"
# Package-list downloads at boot and during a set; bluetooth; waiting for the
# network before anything that needs it. Wi-Fi itself stays.
sudo systemctl disable --now apt-daily.timer apt-daily-upgrade.timer man-db.timer \
    2>/dev/null || true
sudo systemctl disable --now bluetooth.service hciuart.service 2>/dev/null || true
sudo systemctl disable NetworkManager-wait-online.service 2>/dev/null || true
# Wi-Fi power saving off: with it, SSH over Wi-Fi is slow to answer and
# djm-t1.local lookups go missing. The box runs on mains power.
sudo install -Dm644 /dev/stdin /etc/NetworkManager/conf.d/wifi-powersave-off.conf <<'EOF'
[connection]
# 2 = off
wifi.powersave = 2
EOF
sudo install -m644 /dev/stdin /etc/systemd/system/cpu-governor.service <<'EOF'
[Unit]
Description=Pin CPU governor to performance
After=multi-user.target

[Service]
Type=oneshot
RemainAfterExit=yes
ExecStart=/bin/sh -c 'for g in /sys/devices/system/cpu/cpu*/cpufreq/scaling_governor; do echo performance > "$g"; done'

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable cpu-governor.service

step "Real-time audio for the audio group"
# Mixxx's audio thread asks for SCHED_FIFO; without an rtprio limit the request
# is quietly refused. The desktop card only granted this to a pipewire group
# the user was never in.
printf '@audio - rtprio 95\n@audio - memlock unlimited\n@audio - nice -19\n' |
    sudo install -m644 /dev/stdin /etc/security/limits.d/95-audio.conf
for g in audio video render input plugdev i2c gpio; do
    getent group "$g" >/dev/null && sudo usermod -aG "$g" "$USER_NAME"
done

step "Boot: verbose console, turned for the panel; the panel driver in the initramfs"
backup "$BOOT/cmdline.txt"
new=$(python3 - "$BOOT/cmdline.txt" <<'EOF'
import sys
toks = open(sys.argv[1]).read().split()
drop = {"quiet", "splash", "resize"}
toks = [t for t in toks if t not in drop and not t.startswith(("fbcon=rotate:", "ds=nocloud"))]
toks += [a for a in ("fbcon=rotate:3", "logo.nologo") if a not in toks]
print(" ".join(toks))
EOF
)
if [ "$(printf '%s\n' "$new" | wc -l)" != 1 ] || ! grep -q 'root=' <<<"$new"; then
    echo "refusing to write a malformed cmdline.txt: $new" >&2
    exit 1
fi
printf '%s\n' "$new" | sudo tee "$BOOT/cmdline.txt" >/dev/null
echo "    $new"
backup "$BOOT/config.txt"
grep -q '^dtoverlay=vc4-kms-dsi-waveshare-panel-v2' "$BOOT/config.txt" ||
    printf '\n[all]\n# Waveshare 8.8-DSI-TOUCH-A, 480x1920, turned to landscape by kanshi.\ndtoverlay=vc4-kms-dsi-waveshare-panel-v2,8_8_inch_a\n' |
    sudo tee -a "$BOOT/config.txt" >/dev/null
grep -q '^disable_splash=1' "$BOOT/config.txt" ||
    printf '\n[all]\ndisable_splash=1\n' | sudo tee -a "$BOOT/config.txt" >/dev/null
sudo sed -i -e 's/^FONTFACE=.*/FONTFACE="Terminus"/' -e 's/^FONTSIZE=.*/FONTSIZE="16x32"/' \
    /etc/default/console-setup
# Loaded from the root filesystem, the panel's drivers come up 4.3 s into the
# kernel; from the initramfs, about as soon as the GPU driver does.
for m in i2c_designware_core i2c_designware_platform regmap_i2c backlight \
         waveshare_panel_regulator panel_waveshare_dsi_v2 drm_rp1_dsi; do
    grep -qx "$m" /etc/initramfs-tools/modules || echo "$m" | sudo tee -a /etc/initramfs-tools/modules >/dev/null
done

step "Session: greetd logs straight into the kiosk; a text login if it ends"
sudo install -m755 "$REPO/pi/kiosk/mixxx-kiosk-session" /usr/local/bin/mixxx-kiosk-session
backup /etc/greetd/config.toml
sudo tee /etc/greetd/config.toml >/dev/null <<EOF
# The appliance (pi/lean/provision.sh). At boot, the kiosk session as
# $USER_NAME with no login; if it ever ends (Mixxx would not stay up), a text
# login on the panel.
[terminal]
vt = 1

[initial_session]
command = "/usr/local/bin/mixxx-kiosk-session"
user = "$USER_NAME"

[default_session]
command = "agreety --cmd /bin/bash"
user = "_greetd"
EOF
sudo systemctl disable getty@tty1.service 2>/dev/null || true
sudo systemctl enable greetd.service
sudo systemctl set-default graphical.target

step "The kiosk: supervisor, splash, labwc and panel configuration"
install -Dm755 "$REPO/pi/kiosk/mixxx-kiosk" "$HOME/.local/bin/mixxx-kiosk"
install -Dm755 "$REPO/pi/kiosk/kiosk-splash" "$HOME/.local/bin/kiosk-splash"
install -Dm644 "$REPO/pi/kiosk/splash-logo.svg" "$HOME/.local/share/kiosk-splash/logo.svg"
install -d "$HOME/.config/labwc-kiosk"
install -m644 "$REPO/pi/kiosk/labwc/autostart" "$REPO/pi/kiosk/labwc/rc.xml" "$HOME/.config/labwc-kiosk/"
# The desktop card's environment, less what Lite does not have: no Xwayland
# (Mixxx is a native Wayland client) and no PiXtrix cursor theme. qt6ct gives
# Mixxx's dialogs the skin's palette, as on the desktop card.
grep -v -E '^(WLR_XWAYLAND|XAUTHORITY|XCURSOR_THEME)=' "$REPO/pi/kiosk/labwc/environment" \
    >"$HOME/.config/labwc-kiosk/environment"
printf 'QT_QPA_PLATFORM=wayland\nQT_QPA_PLATFORMTHEME=qt6ct\n' >>"$HOME/.config/labwc-kiosk/environment"
install -Dm644 /dev/stdin "$HOME/.config/kanshi/config" <<'EOF'
profile {
	output DSI-2 enable scale 1.000000 mode 480x1920@60.125 position 0,0 transform 90
}
EOF
# Mixxx's dialogs: the skin's Btop palette, the flat Fusion style and 16pt text,
# as pi/kiosk/install.sh sets up on the desktop card (in a font Lite has).
install -Dm644 "$REPO/pi/kiosk/qt6ct/btop.conf" "$HOME/.config/qt6ct/colors/btop.conf"
install -Dm644 /dev/stdin "$HOME/.config/qt6ct/qt6ct.conf" <<EOF
[Appearance]
color_scheme_path=$HOME/.config/qt6ct/colors/btop.conf
custom_palette=true
style=Fusion

[Fonts]
general="DejaVu Sans,16,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
fixed="DejaVu Sans Mono,16,-1,5,400,0,0,0,0,0,0,0,0,0,0,1"
EOF

step "The DJM-T1's MIDI bridge, as a user service"
systemctl --user daemon-reload
systemctl --user enable djm-midi-kernel.service

step "USB drives, status light and fan"
"$REPO/pi/usb-media/install.sh"
"$REPO/pi/status-light/install.sh"

step "initramfs, with the panel drivers"
sudo update-initramfs -u -k "$KERNEL"

echo
echo "Done. Next: copy ~/.mixxx and ~/Music over from the old card, then reboot."
[ "$(uname -r)" = "$KERNEL" ] || echo "The reboot also moves to kernel $KERNEL (running $(uname -r))."
