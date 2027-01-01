#!/bin/bash
# The MIDI bridge of external/djm-t1-linux (djm_midi) beside the one that the box came with
# (the package djm-midi), which stays where it is. From pc/deploy-extras.sh bridge:
#
#   install.sh FILE      this one from now on
#   install.sh stock     the box's own again
#
# It starts the bridge again, and then Mixxx does not hear the mixer's buttons until it is started
# again too: pc/deploy.sh --skin-only, or mixxx-kiosk restart. If the new one does not find the
# mixer, the old one is back at once.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
unit=djm-midi-kernel.service
mine=~/.local/bin/djm_midi
dropin=~/.config/systemd/user/$unit.d/bridge.conf

# It looks for the mixer for two seconds, and ends if there is none. Its port is there before that,
# so what counts is whether it is still the same one after a while.
comes_up() {
    local pid
    pid=$(systemctl --user show -p MainPID --value $unit)
    sleep "${WAIT:-4}"
    [ "$pid" != 0 ] && [ "$(systemctl --user show -p MainPID --value $unit)" = "$pid" ]
}
start() {
    systemctl --user daemon-reload
    systemctl --user stop $unit
    systemctl --user start $unit
}

case ${1:-} in
stock)
    rm -f "$dropin"
    start
    comes_up || { echo "   The box's own bridge does not find the mixer: is it on?" >&2; exit 1; }
    rm -f "$mine"
    echo "   The bridge is the box's own again." ;;
"") sed -n '5,6p' "$0" | sed 's/^# *//' >&2; exit 2 ;;
*)
    install -Dm755 "$1" "$mine.new"
    mv "$mine.new" "$mine"                  # in one move: it may be running
    mkdir -p "$(dirname "$dropin")"
    printf '# pi/bridge/install.sh. Without this file it is the one of the package djm-midi.\n[Service]\nExecStart=\nExecStart=%%h/.local/bin/djm_midi --no-audio\n' >"$dropin"
    start
    if comes_up; then echo "   The bridge that tells of SHIFT runs."; exit; fi
    echo "   The new bridge does not find the mixer: back to the box's own." >&2
    rm -f "$dropin"
    start
    comes_up || echo "   Nor does that one: is the mixer on?" >&2
    exit 1 ;;
esac
