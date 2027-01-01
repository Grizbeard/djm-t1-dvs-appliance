#!/bin/bash
# Put what docs/day-one.md describes on the Pi, from this repository. Each part has its
# own install.sh, which can be run again at any time.
#
#   pc/deploy-extras.sh                      tempo, radio, lights, panel link
#   pc/deploy-extras.sh driver               the audio driver, through DKMS; then reboot
#   pc/deploy-extras.sh tempo|radio|lights|panel|stems ...
#   pc/deploy-extras.sh bridge [stock]       the MIDI bridge that tells of SHIFT (pi/bridge), or the
#                                            box's own again; the kiosk then restarts Mixxx
#   WLED=name.local pc/deploy-extras.sh lights    which strip (default: search for it)
#   pc/deploy-extras.sh live-loop            the Mixxx with the live loop (docs/live-loop.md),
#                                            beside the box's own, and all that goes with it:
#                                            stems too, which takes sampled loops apart
#   pc/deploy-extras.sh live-net             what the experiment "live stems" has learned
#                                            (docs/live-stems.md); then restart Mixxx. live-loop does it too
#   pc/deploy-extras.sh stock                back to the box's own Mixxx
#
# The skin and the mixer's mapping are pc/deploy.sh. The panel link's mapping is read when
# Mixxx starts: run pc/deploy.sh --skin-only afterwards, which restarts it.
# PI is the ssh destination, as in deploy.sh.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
PI=${PI:-djm-t1}
cd "$(dirname "$0")/.."
if [ "${1:-}" = stock ]; then ssh "$PI" '~/.local/bin/mixxx-kiosk use stock'; exit; fi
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
    bridge)     # compiled in the container of pc/build/mac-mixxx.sh: the Pi lacks the headers
        put bridge pi/bridge
        if [ "${2:-}" = stock ]; then ssh "$PI" 'bash /tmp/extras/bridge/install.sh stock'; exit; fi
        new=$(mktemp -d)
        docker run --rm -v "$PWD/$T1/midi":/src:ro -v "$new":/out mixxx-appliance-build bash -c \
            'cp -r /src /tmp/midi && make -s -C /tmp/midi clean djm_midi && install -m755 /tmp/midi/djm_midi /out/'
        scp -q "$new/djm_midi" "$PI:/tmp/extras/bridge/"
        rm -r "$new"
        ssh "$PI" 'bash /tmp/extras/bridge/install.sh /tmp/extras/bridge/djm_midi' ;;
    stems)  put stems pi/stems; ssh "$PI" 'bash /tmp/extras/stems/install.sh' ;;     # the first time, 345 MB
    live-net)   # not in this repository
        net=${LIVE_NET:-$(cd "$(git rev-parse --path-format=absolute --git-common-dir)/../.." && pwd)/appliance-live-stems/live-parts.net}
        if [ -f "$net" ]; then
            scp -q "$net" "$PI:.mixxx/live-parts.net.new"
            ssh "$PI" 'mv ~/.mixxx/live-parts.net.new ~/.mixxx/live-parts.net'
        else
            echo "   $net is not there, so there are no live stems on the options page."
        fi ;;
    live-loop)  # made by pc/build/mac-mixxx.sh deb
        debs=${DEBS:-$(cd "$(git rev-parse --path-format=absolute --git-common-dir)/../.." && pwd)/appliance-debs}
        deb=$(ls "$debs"/mixxx-appliance-live_*_arm64.deb 2>/dev/null | sort -V | tail -1)
        [ -n "$deb" ] || { echo "no mixxx-appliance-live_*_arm64.deb in $debs" >&2; exit 1; }
        # The mapping of the mixer's buttons is there, and has to be the one for this Mixxx.
        grep -q wax_pad $T1/mixxx/DJM-T1_Custom-scripts.js || { echo "$T1 is too old: git submodule update" >&2; exit 1; }
        echo "   $(basename "$deb")"
        scp -q "$deb" "$PI:/tmp/"
        ssh "$PI" "bash -c 'set -o pipefail; sudo -n apt-get update -qq && sudo -n DEBIAN_FRONTEND=noninteractive apt-get install -y /tmp/$(basename "$deb") | tail -1'" ||
            { echo "The package could not be installed, so nothing else was changed. Does the box have internet?" >&2; exit 1; }
        put kiosk pi/kiosk
        ssh "$PI" 'cd /tmp/extras/kiosk && for f in mixxx-kiosk mixxx-config-mode; do
                       if [ -e ~/.local/bin/$f ]; then install -m755 $f ~/.local/bin/; fi; done'
        PI=$PI bash pc/deploy-extras.sh tempo panel
        ssh "$PI" '~/.local/bin/mixxx-kiosk use live later'
        PI=$PI bash pc/deploy-extras.sh live-net ||
            echo "   Without it all is as before, but there are no live stems." >&2
        PI=$PI bash pc/deploy.sh --no-restart   # the skin and the mapping
        # The bridge last: within seconds the kiosk sees that it is another one, and starts Mixxx
        # again by itself. That is the one restart, and by then all of it is there.
        before=$(ssh "$PI" 'pgrep -x mixxx || true')
        PI=$PI bash pc/deploy-extras.sh bridge ||
            echo "   Without it all is as before, but the screen does not know of SHIFT." >&2
        echo "==> Mixxx starts again"
        ssh "$PI" "for _ in \$(seq 45); do
                       now=\$(pgrep -x mixxx) && [ \"\$now\" != '$before' ] && exit 0
                       sleep 1
                   done
                   ~/.local/bin/mixxx-kiosk restart" ||
            echo "   It has not been restarted, and reads the new files when it starts the next time." >&2
        PI=$PI bash pc/deploy-extras.sh stems ||
            echo "   Loops will not be taken apart until this has worked: PI=$PI pc/deploy-extras.sh stems" >&2
        echo "   The first time, it starts when the Pi does: ssh $PI sudo reboot, or switch the box off and on." ;;
    *)      sed -n '5,16p' "$0" | sed 's/^# //' >&2; exit 2 ;;
    esac
done
