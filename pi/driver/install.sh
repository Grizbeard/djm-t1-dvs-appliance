#!/bin/bash
# Install the DJM-T1's audio driver through DKMS, which keeps its source on the Pi and
# builds it again for every kernel that gets installed. Safe to re-run.
#
#   ./install.sh SOURCE       on the Pi; SOURCE is djm-t1-linux's kernel/ folder
#
# Replaces the driver built on a PC for one kernel (the djmt1-audio-<kernel> package).
# The new source is first compiled on the side: if that fails, nothing is changed.
# The loaded driver stays as it is: reboot to run the new one.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
src=${1:?usage: install.sh SOURCE (djm-t1-linux/kernel)}
name=djmt1_audio
version=$(sed -n 's/^PACKAGE_VERSION="\(.*\)"$/\1/p' "$src/dkms.conf")
[ -n "$version" ] && [ -f "$src/$name.c" ] || { echo "$src is not the driver's source" >&2; exit 1; }
if awk '$1 == "overlayroot" && $2 == "/" {f = 1} END {exit !f}' /proc/mounts; then
    echo "the system is read-only: run this inside appliance-update shell" >&2
    exit 1
fi

echo "==> dkms"
command -v dkms >/dev/null || sudo DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends dkms

echo "==> does it build for $(uname -r)?"
try=$(mktemp -d)
trap 'rm -rf "$try"' EXIT
cp "$src/$name.c" "$src/Makefile" "$try/"
make -s -C "/lib/modules/$(uname -r)/build" M="$try" modules >"$try/log" 2>&1 || {
    tail -20 "$try/log" >&2
    echo "it does not: nothing has been changed" >&2
    exit 1
}

echo "==> $name $version to /usr/src"
# (not "dkms status | grep -q": with pipefail, grep leaving early looks like a no)
if [ -n "$(sudo dkms status "$name/$version")" ]; then
    sudo dkms remove "$name/$version" --all >/dev/null
fi
sudo rm -rf "/usr/src/$name-$version"
sudo install -Dm644 -t "/usr/src/$name-$version" "$src/$name.c" "$src/Makefile" "$src/dkms.conf"
sudo dkms add "$name/$version" >/dev/null

# Every installed kernel that has its headers; the running one first, and it must work.
kernels=("$(uname -r)")
for k in /lib/modules/*/build; do
    k=$(basename "$(dirname "$k")")
    [ "$k" = "$(uname -r)" ] || kernels+=("$k")
done
for k in "${kernels[@]}"; do
    echo "==> building for $k"
    sudo dkms build "$name/$version" -k "$k" >/dev/null || {
        echo "it does not build for $k: see /var/lib/dkms/$name/$version/build/make.log" >&2
        [ "$k" != "$(uname -r)" ] || exit 1
    }
done

old=$(dpkg-query -W -f '${Package}\n' 'djmt1-audio-*' 2>/dev/null || true)
if [ -n "$old" ]; then
    echo "==> removing the one-kernel package: $old"
    # shellcheck disable=SC2086
    sudo DEBIAN_FRONTEND=noninteractive apt-get remove -y -qq $old >/dev/null
fi
sudo rm -f /lib/modules/*/updates/$name.ko
for k in "${kernels[@]}"; do
    sudo dkms install "$name/$version" -k "$k" --force >/dev/null || [ "$k" != "$(uname -r)" ]
done

echo "==> options"
sudo install -Dm644 "$here/djmt1_audio.conf" /etc/modprobe.d/djmt1_audio.conf
sudo install -Dm755 "$here/driver-check" /usr/local/bin/driver-check
sudo install -Dm755 "$here/update-kernel" /usr/local/bin/update-kernel
sudo depmod -a
driver-check
