#!/bin/bash
# The PC side of the lean build (docs/lean-build.md): an arm64 Raspberry Pi OS
# trixie root filesystem inside WSL, against which the appliance's packages are
# built, so they link against exactly the Debian and Raspberry Pi package
# versions the card runs. arm64 programs in it (apt, dpkg-shlibdeps, the small
# DJM-T1 builds) run under qemu's user-mode emulation; Mixxx is cross-compiled
# with the PC's own compiler instead (build-mixxx.sh, pi-arm64.cmake), which
# is many times faster.
#
#   wsl -d Debian -u root -- bash setup-buildenv.sh     # safe to re-run
#
# ROOT (default /srv/pi-arm64) is created on WSL's own ext4 disk: building
# through /mnt/c would be many times slower, and Windows checkouts carry CRLF
# line endings.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
SUITE=trixie
RPI_KEYRING=/usr/share/keyrings/raspberrypi-archive-keyring.gpg
# "Raspberry Pi Archive Signing Key", as on every Pi OS install.
RPI_KEY_FPR=CF8A1AF502A2AA2D763BAE7E82B129927FA3303E

echo "==> host: emulation and bootstrap tools"
apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
    qemu-user-static binfmt-support mmdebstrap arch-test ca-certificates curl gpg \
    git >/dev/null
# qemu-user-static registers its handlers with the "F" flag, so the emulator is
# opened at registration and works inside the chroot without being copied in.
systemctl restart systemd-binfmt 2>/dev/null || true
grep -q '^flags: .*F' /proc/sys/fs/binfmt_misc/qemu-aarch64 ||
    { echo "qemu-aarch64 is not registered with binfmt_misc" >&2; exit 1; }

echo "==> host: Raspberry Pi archive key"
# From the keyring package Pi OS itself installs, not the .gpg.key on the web:
# that one's self-signature is SHA-1, which trixie's apt has refused since
# 2026-02-01 ("Signing key ... is not bound"). The package's copy is re-signed.
KEYRING_DEB=raspberrypi-archive-keyring_2025.1+rpt1_all.deb
tmp=$(mktemp -d)
curl -fsSL "http://archive.raspberrypi.com/debian/pool/main/r/raspberrypi-archive-keyring/$KEYRING_DEB" \
    -o "$tmp/k.deb"
dpkg-deb -x "$tmp/k.deb" "$tmp/x"
key=$(find "$tmp/x/usr/share/keyrings" -name 'raspberrypi-archive-keyring.*' | head -1)
fpr=$(gpg --show-keys --with-colons "$key" | awk -F: '/^fpr/{print $10; exit}')
if [ "$fpr" != "$RPI_KEY_FPR" ]; then
    rm -rf "$tmp"
    echo "unexpected Raspberry Pi key fingerprint: $fpr" >&2
    exit 1
fi
install -m644 "$key" "$RPI_KEYRING"
rm -rf "$tmp"

if [ ! -x "$ROOT/usr/bin/apt-get" ]; then
    echo "==> $ROOT: arm64 $SUITE, Debian plus the Raspberry Pi archive"
    # A bootstrap that failed part-way leaves a directory mmdebstrap refuses.
    # Clear it, but never with anything mounted inside it.
    if [ -e "$ROOT" ]; then
        if findmnt -rn -o TARGET | grep -q "^$ROOT/"; then
            echo "$ROOT has filesystems mounted inside it; unmount them first" >&2
            exit 1
        fi
        rm -rf --one-file-system "$ROOT"
    fi
    mmdebstrap --architectures=arm64 --variant=apt \
        --include=ca-certificates,raspberrypi-archive-keyring \
        "$SUITE" "$ROOT" \
        "deb http://deb.debian.org/debian $SUITE main contrib non-free non-free-firmware" \
        "deb http://deb.debian.org/debian $SUITE-updates main contrib non-free non-free-firmware" \
        "deb http://deb.debian.org/debian-security $SUITE-security main contrib non-free non-free-firmware" \
        "deb [signed-by=$RPI_KEYRING] http://archive.raspberrypi.com/debian $SUITE main"
fi

echo "==> $ROOT: up to date, with the Pi's own package versions"
inroot apt-get update -qq
inroot apt-get dist-upgrade -y -qq >/dev/null

echo "==> $ROOT: toolchain and packaging"
inroot apt-get install -y -qq --no-install-recommends \
    build-essential cmake ninja-build ccache git pkg-config file dpkg-dev \
    fakeroot lsb-release sudo >/dev/null

uname -m
inroot uname -m
inroot cat /etc/os-release | head -2
echo "build root ready at $ROOT"
