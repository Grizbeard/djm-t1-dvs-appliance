#!/bin/bash
# Put what docs/day-one.md describes on the Pi, from this repository. Each part has its
# own install.sh, which can be run again at any time.
#
#   pc/deploy-extras.sh                      tempo, radio, lights, panel link
#   pc/deploy-extras.sh driver               the audio driver, through DKMS; then reboot
#   pc/deploy-extras.sh tempo|radio|lights|panel ...
#   WLED=name.local pc/deploy-extras.sh lights    which strip (default: search for it)
#
# The skin and the mixer's mapping are pc/deploy.sh. The panel link's mapping is read when
# Mixxx starts: run pc/deploy.sh --skin-only afterwards, which restarts it.
# PI is the ssh destination, as in deploy.sh.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
PI=${PI:-djm-t1}
cd "$(dirname "$0")/.."
T1=external/djm-t1-linux
[ -f $T1/bpm/djmt1_bpm.c ] || { echo "$T1 is empty: git submodule update --init" >&2; exit 1; }
put() { ssh "$PI" "rm -rf /tmp/extras/$1 && mkdir -p /tmp/extras" && scp -q -r "$2" "$PI:/tmp/extras/$1"; }

[ $# -gt 0 ] || set -- tempo radio lights panel
for part in "$@"; do
    echo "== $part"
    case $part in
    driver)
        put kernel $T1/kernel; put driver pi/driver
        ssh "$PI" 'bash /tmp/extras/driver/install.sh /tmp/extras/kernel' ;;
    tempo)      # the detector holds the driver's monitor stream: put it in place in one move
        put bpm $T1/bpm
        ssh "$PI" 'cd /tmp/extras/bpm && rm -f djmt1-bpm && make -s && install -Dm755 djmt1-bpm ~/.local/bin/djmt1-bpm.new &&
                   mv ~/.local/bin/djmt1-bpm.new ~/.local/bin/djmt1-bpm && { pkill -x djmt1-bpm || true; }' ;;
    radio)  put radio pi/radio; ssh "$PI" 'bash /tmp/extras/radio/install.sh' ;;
    lights) put wled-ddp pi/wled-ddp; ssh "$PI" "bash /tmp/extras/wled-ddp/install.sh ${WLED:-}" ;;
    panel)  put panel-link pi/panel-link; ssh "$PI" 'bash /tmp/extras/panel-link/install.sh' ;;
    *)      sed -n '5,8p' "$0" | sed 's/^# //' >&2; exit 2 ;;
    esac
done
