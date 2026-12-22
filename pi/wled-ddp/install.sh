#!/bin/bash
# Install the DJM-T1's WLED light for the appliance user. Safe to re-run.
#
#   ./install.sh [WLED-ADDRESS]      on the Pi, from this directory
#
# Puts djm-wled.py and the djm-wled switch in ~/.local/bin and the unit in
# ~/.config/systemd/user. It starts nothing: `djm-wled on` does. Given an
# address, it writes ~/.config/djm-wled.env afresh with it; without one, an
# existing file is kept.
#
# On a read-only card (pi/lean/readonly.sh has run) this lands in RAM and is
# gone at the next boot: see README.md.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
CONF=$HOME/.config/djm-wled.env

if ! command -v aseqdump >/dev/null || ! command -v aconnect >/dev/null; then
    echo "warning: aseqdump and aconnect are missing: sudo apt install alsa-utils" >&2
fi

echo "==> ~/.local/bin/djm-wled.py, ~/.local/bin/djm-wled, djm-wled.service"
install -Dm755 djm-wled.py "$HOME/.local/bin/djm-wled.py"
install -Dm755 djm-wled "$HOME/.local/bin/djm-wled"
if command -v gcc >/dev/null; then          # for the WLED's own audio effects
    tmp=$(mktemp -d)
    gcc -O2 -o "$tmp/djm-bands" djm_bands.c -lm && install -Dm755 "$tmp/djm-bands" "$HOME/.local/bin/djm-bands"
    rm -rf "$tmp"
fi
install -Dm644 djm-wled.service "$HOME/.config/systemd/user/djm-wled.service"

if [ -n "${1:-}" ] || [ ! -e "$CONF" ]; then
    echo "==> $CONF"
    cat >"$CONF" <<EOF
# Where djm-wled sends (pi/wled-ddp). After a change: djm-wled off; djm-wled on
# The WLED's name (wled-xxxx.local) or address. Empty: the one WLED on the network.
DJM_WLED_HOST=${1:-}
# How many LEDs. Empty: ask the WLED (GET /json/info).
DJM_WLED_LEDS=
# beat (drawn on the Pi), or the WLED's own audio effects: flow, plasma, meter, spectrum
DJM_WLED_EFFECT=plasma
# Any other djm-wled.py options, e.g. --colour-a d8d84a --colour-b ea3c96
DJM_WLED_ARGS=
EOF
fi

systemctl --user daemon-reload
echo "    $(grep '^DJM_WLED_HOST=' "$CONF")"
echo "    turn it on: ~/.local/bin/djm-wled on"
