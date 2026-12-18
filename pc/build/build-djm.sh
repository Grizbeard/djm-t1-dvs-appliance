#!/bin/bash
# Build the DJM-T1's two Linux pieces from djm-t1-linux on the PC, as packages:
#
#   djm-midi                       the MIDI bridge (djm_midi --no-audio), its
#                                  user service and the mixer's udev rule
#   djmt1-audio-<kernel>           the kernel sound driver, built for exactly
#                                  one kernel: the card holds that kernel, and
#                                  a kernel update means rebuilding this
#
#   wsl -d Debian -u root -- bash build-djm.sh
#
# KERNEL picks the kernel (default: the newest linux-headers-*-rpi-2712 in the
# Raspberry Pi archive); the provisioning script installs the same one.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
# The appliance branch: the driver and bridge, with the mapping that rides on
# them. The submodule in external/ pins the same branch.
REPO=${REPO:-$(source_repo "$PROJECTS/djm-t1-linux" https://github.com/Grizbeard/djm-t1-linux.git)}
BRANCH=${BRANCH:-appliance}
SRC=/src/djm-t1-linux
LOG=$ROOT/build/djm-build.log

[ -x "$ROOT/usr/bin/apt-get" ] || { echo "run setup-buildenv.sh first" >&2; exit 1; }
mkdir -p "$ROOT/src" "$ROOT/build" "$OUT"
: >"$LOG"

echo "==> source: $BRANCH"
sync_source "$REPO" "$BRANCH" djm-t1-linux
hash=$(git -c safe.directory='*' -C "$ROOT$SRC" rev-parse --short=8 HEAD)
stamp=$(date -u +%Y%m%d%H%M)

# Depends: line for the ELF files under a staging directory.
shlibs() {
    inroot bash -c "
        set -e; d=\$(mktemp -d); mkdir \$d/debian
        printf 'Source: x\n\nPackage: x\nArchitecture: any\n' >\$d/debian/control
        cd \$d
        dpkg-shlibdeps -O --ignore-missing-info \$(find $1 -type f -perm -u+x) 2>/dev/null |
            sed -n 's/^shlibs:Depends=//p'
        rm -rf \$d"
}

echo "==> djm-midi"
inroot apt-get install -y -qq --no-install-recommends libusb-1.0-0-dev libasound2-dev >>"$LOG" 2>&1
inroot make -C "$SRC/midi" clean djm_midi >>"$LOG" 2>&1 || { tail -20 "$LOG"; exit 1; }
stage=/stage/djm-midi
rm -rf "${ROOT:?}$stage"
install -Dm755 "$ROOT$SRC/midi/djm_midi" "$ROOT$stage/usr/bin/djm_midi"
# The user service the bench Pi runs, pointed at the packaged binary. The audio
# comes from the kernel driver, so the bridge runs MIDI only.
sed 's|/usr/local/bin/djm_midi|/usr/bin/djm_midi|' \
    "$ROOT$SRC/midi/systemd/djm-midi-kernel.service" |
    install -Dm644 /dev/stdin "$ROOT$stage/usr/lib/systemd/user/djm-midi-kernel.service"
# Raw USB access for the bridge. (The bench Pi's copy of this rule also asked
# for a djm-t1-arm.service that no longer exists; that half is left out.)
install -Dm644 /dev/stdin "$ROOT$stage/usr/lib/udev/rules.d/70-djm-t1.rules" <<'EOF'
# Pioneer DJM-T1 (08e4:015e): the MIDI bridge (djm_midi) opens the mixer's raw
# USB device as the logged-in user.
SUBSYSTEM=="usb", ATTR{idVendor}=="08e4", ATTR{idProduct}=="015e", MODE="0660", GROUP="audio", TAG+="uaccess"
EOF
mkdir -p "$ROOT$stage/DEBIAN"
cat >"$ROOT$stage/DEBIAN/control" <<EOF
Package: djm-midi
Version: 0~$stamp+g$hash
Architecture: arm64
Maintainer: Grizbeard <justin.morken@gmail.com>
Section: sound
Priority: optional
Depends: $(shlibs "$stage/usr/bin")
Description: Pioneer DJM-T1 MIDI bridge for the appliance
 djm_midi from djm-t1-linux ($BRANCH at $hash): arms the mixer and bridges its
 MIDI to the ALSA sequencer. Enable per user: systemctl --user enable
 djm-midi-kernel.service.
EOF
inroot dpkg-deb --root-owner-group -Zxz --build "$stage" /build/out.deb >/dev/null
mv "$ROOT/build/out.deb" "$OUT/djm-midi_0~${stamp}+g${hash}_arm64.deb"
ls -lh "$OUT/djm-midi_0~${stamp}+g${hash}_arm64.deb"

echo "==> djmt1-audio kernel module"
if [ -z "${KERNEL:-}" ]; then
    KERNEL=$(inroot apt-cache search --names-only '^linux-headers-[0-9].*-rpi-2712$' |
        awk '{print $1}' | sed 's/^linux-headers-//' | sort -V | tail -1)
fi
echo "    kernel $KERNEL"
inroot apt-get install -y -qq --no-install-recommends kmod "linux-headers-$KERNEL" >>"$LOG" 2>&1 ||
    { tail -20 "$LOG"; exit 1; }
kdir=/usr/src/linux-headers-$KERNEL
inroot make -C "$kdir" M="$SRC/kernel" clean >>"$LOG" 2>&1 || true
inroot make -C "$kdir" M="$SRC/kernel" modules >>"$LOG" 2>&1 || { tail -30 "$LOG"; exit 1; }
inroot modinfo "$SRC/kernel/djmt1_audio.ko" | grep -E '^(vermagic|alias)' | head -3
pkg="djmt1-audio-$KERNEL"
stage=/stage/$pkg
rm -rf "${ROOT:?}$stage"
install -Dm644 "$ROOT$SRC/kernel/djmt1_audio.ko" \
    "$ROOT$stage/usr/lib/modules/$KERNEL/updates/djmt1_audio.ko"
mkdir -p "$ROOT$stage/DEBIAN"
cat >"$ROOT$stage/DEBIAN/control" <<EOF
Package: $pkg
Version: 0.1~$stamp+g$hash
Architecture: arm64
Maintainer: Grizbeard <justin.morken@gmail.com>
Section: kernel
Priority: optional
Depends: linux-image-$KERNEL
Description: Pioneer DJM-T1 kernel sound driver for $KERNEL
 djmt1_audio from djm-t1-linux ($BRANCH at $hash), built on the PC for this one
 kernel. udev loads it when the mixer is plugged in.
EOF
printf '#!/bin/sh\nset -e\ndepmod -a %s\n' "$KERNEL" >"$ROOT$stage/DEBIAN/postinst"
cp "$ROOT$stage/DEBIAN/postinst" "$ROOT$stage/DEBIAN/postrm"
chmod 755 "$ROOT$stage/DEBIAN/postinst" "$ROOT$stage/DEBIAN/postrm"
inroot dpkg-deb --root-owner-group -Zxz --build "$stage" /build/out.deb >/dev/null
mv "$ROOT/build/out.deb" "$OUT/${pkg}_0.1~${stamp}+g${hash}_arm64.deb"
ls -lh "$OUT/${pkg}_0.1~${stamp}+g${hash}_arm64.deb"
