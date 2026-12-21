#!/bin/bash
# Install the panel link for the appliance user: the djm-panel service and the
# T1 panel link mapping, switched on for ALSA's MIDI Through port. Safe to re-run.
#
#   ./install.sh        on the Pi, from this directory
#
# Switching the mapping on means editing Mixxx's settings, which it rewrites when
# it exits. So the first run closes and restarts Mixxx. It refuses while a deck is
# playing. mixxx.cfg is copied to mixxx.cfg.bak-<time> first.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)} WAYLAND_DISPLAY=${WAYLAND_DISPLAY:-wayland-0}
CFG=$HOME/.mixxx/mixxx.cfg
KEYS=("[Controller]" midi_through_enabled 1
      "[Controller]" Midi_Through_Port-0 1
      "[ControllerPreset]" Midi_Through_Port-0 "$HOME/.mixxx/controllers/T1-Panel.midi.xml")

echo "==> djm-panel service, T1 panel link mapping"
install -Dm755 djm-panel.py "$HOME/.local/bin/djm-panel.py"
install -Dm644 djm-panel.service "$HOME/.config/systemd/user/djm-panel.service"
install -Dm644 -t "$HOME/.mixxx/controllers" T1-Panel.midi.xml T1-Panel-scripts.js
systemctl --user daemon-reload
systemctl --user enable --quiet djm-panel.service
systemctl --user restart djm-panel.service

if python3 mixxx_cfg.py --check "$CFG" "${KEYS[@]}"; then
    echo "==> Mixxx already has the mapping switched on; restart it to load a new version"
    exit 0
fi

echo "==> switching the mapping on in Mixxx's settings"
sup=$(pgrep -f "^/bin/bash $HOME/.local/bin/mixxx-kiosk\$") || { echo "the kiosk is not running" >&2; exit 1; }
mpid=$(pgrep -x mixxx) || { echo "Mixxx is not running" >&2; exit 1; }
flag=$XDG_RUNTIME_DIR/mixxx-kiosk.restart
gone() { case $(ps -o stat= -p "$mpid" 2>/dev/null) in ''|Z*) return 0 ;; esac; return 1; }

trap 'kill -CONT "$sup"' EXIT
kill -STOP "$sup"           # no new Mixxx until the settings are written
touch "$flag"               # and then a new one, not a power-off
wlrctl toplevel close app_id:org.mixxx.Mixxx
for _ in $(seq 1 20); do gone && break; sleep 1; done
if ! gone; then
    rm -f "$flag"
    echo "Mixxx is asking whether to exit: a deck is playing. Answer No, stop the decks, and run this again." >&2
    exit 1
fi
python3 mixxx_cfg.py --set "$CFG" "${KEYS[@]}"
echo "    done; Mixxx is starting again"
