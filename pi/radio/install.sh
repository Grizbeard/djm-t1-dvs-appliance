#!/bin/bash
# Install the radio for the appliance user. Safe to re-run; starts nothing.
#   ./install.sh        on the Pi, from this directory
# Builds the encoder here with gcc, against the LAME library Mixxx already needs.
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
lame=$(ls /usr/lib/*/libmp3lame.so.0 2>/dev/null | head -1)
[ -n "$lame" ] || { echo "no libmp3lame.so.0: sudo apt install libmp3lame0" >&2; exit 1; }
tmp=$(mktemp -d); trap 'rm -rf "$tmp"' EXIT
gcc -O2 -Wall -Wextra -o "$tmp/djm-mp3" djm_mp3.c "$lame" -lm
install -Dm755 -t "$HOME/.local/bin" "$tmp/djm-mp3" djm-radio.py djm-radio
install -Dm644 -t "$HOME/.local/share/djm-radio" page.html djm-tap.conf
install -Dm644 djm-radio.service "$HOME/.config/systemd/user/djm-radio.service"
systemctl --user daemon-reload
echo "installed; ~/.local/bin/djm-radio on"
