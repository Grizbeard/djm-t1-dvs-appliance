#!/bin/bash
# Put the skin and the mapping from this repository onto the Pi, optionally a
# Mixxx package too, and restart Mixxx so it loads them.
#
#   pc/deploy.sh                       skin + mapping
#   pc/deploy.sh --deb path/to.deb     ... and install that package first
#   pc/deploy.sh --skin-only | --mapping-only
#   pc/deploy.sh --no-restart          copy only, for the next time that Mixxx starts
#
# PI is the ssh destination (default djm-t1: a Host entry in ~/.ssh/config, or
# use griz@djm-t1.local). SSH and SCP pick the programs; on Windows, Git Bash's
# own ssh cannot use keys held by the Windows ssh-agent, so there use
#   SSH=/c/Windows/System32/OpenSSH/ssh.exe SCP=/c/Windows/System32/OpenSSH/scp.exe
#
# What is replaced on the Pi is first copied to ~/.cache/deploy-<time>/, so a
# bad deploy can be undone by copying it back.
#
# Mixxx reads a skin only at start, and a mapping's bindings only when it opens
# the controller, so a running Mixxx must restart: mixxx-kiosk restart quits it
# the clean way (it saves its settings) and starts it again. A plain kill or
# Mixxx's own quit would not do: the kiosk powers the Pi off when Mixxx exits
# by itself.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
# Git Bash would otherwise rewrite remote paths such as djm-t1:/tmp/ as
# Windows paths. Harmless everywhere else.
export MSYS_NO_PATHCONV=1

PI=${PI:-djm-t1}
SSH=${SSH:-ssh}
SCP=${SCP:-scp}
HERE=$(cd "$(dirname "$0")/.." && pwd)
SKIN=$HERE/skin/Terminal-wide
MAPPING=$HERE/external/djm-t1-linux/mixxx
DEB=
SKIN_ON=1
MAPPING_ON=1
RESTART=1

while [ $# -gt 0 ]; do
    case $1 in
    --deb) DEB=$2; shift ;;
    --skin-only) MAPPING_ON= ;;
    --mapping-only) SKIN_ON= ;;
    --no-restart) RESTART= ;;
    -h | --help) sed -n '2,24p' "$0"; exit 0 ;;
    *) echo "unknown option: $1" >&2; exit 2 ;;
    esac
    shift
done

[ -z "$SKIN_ON" ] || [ -f "$SKIN/skin.xml" ] || { echo "no skin at $SKIN" >&2; exit 1; }
[ -z "$MAPPING_ON" ] || [ -f "$MAPPING/DJM-T1_Custom.midi.xml" ] ||
    { echo "no mapping at $MAPPING: run git submodule update --init" >&2; exit 1; }

stamp=$(date +%Y%m%d-%H%M%S)
remote() { "$SSH" -n "$PI" "$@"; }
# A Windows scp.exe wants Windows paths for local files; Git Bash's /c/...
# means nothing to it.
local_path() {
    case $SCP in
    *.exe) cygpath -w "$1" ;;
    *) echo "$1" ;;
    esac
}

echo "==> backing up to ~/.cache/deploy-$stamp on $PI"
remote "mkdir -p ~/.cache/deploy-$stamp &&
    cp -a ~/.mixxx/skins/Terminal-wide ~/.cache/deploy-$stamp/ 2>/dev/null;
    cp -a ~/.mixxx/controllers/DJM-T1_Custom* ~/.cache/deploy-$stamp/ 2>/dev/null; true"

if [ -n "$DEB" ]; then
    echo "==> installing $(basename "$DEB")"
    "$SCP" -q "$(local_path "$DEB")" "$PI:/tmp/"
    # apt rather than dpkg, so that a newer library the build was linked
    # against is fetched as well; update first, for the same reason.
    remote "sudo -n apt-get update -qq && sudo -n apt-get install -y --allow-downgrades /tmp/$(basename "$DEB") | tail -1"
fi

if [ -n "$SKIN_ON" ]; then
    echo "==> skin: Terminal-wide"
    # Through tar, so files removed here are removed there too.
    tar -C "$(dirname "$SKIN")" -cf - Terminal-wide |
        "$SSH" "$PI" "rm -rf ~/.mixxx/skins/Terminal-wide.new && mkdir -p ~/.mixxx/skins/Terminal-wide.new &&
            tar -C ~/.mixxx/skins/Terminal-wide.new --strip-components=1 -xf - &&
            rm -rf ~/.mixxx/skins/Terminal-wide && mv ~/.mixxx/skins/Terminal-wide.new ~/.mixxx/skins/Terminal-wide"
fi

if [ -n "$MAPPING_ON" ]; then
    echo "==> mapping: DJM-T1_Custom"
    "$SCP" -q "$(local_path "$MAPPING/DJM-T1_Custom.midi.xml")" \
        "$(local_path "$MAPPING/DJM-T1_Custom-scripts.js")" "$PI:.mixxx/controllers/"
fi

if [ -n "$RESTART" ]; then
    echo "==> restarting Mixxx"
    remote "XDG_RUNTIME_DIR=/run/user/\$(id -u) WAYLAND_DISPLAY=wayland-0 ~/.local/bin/mixxx-kiosk restart" ||
        echo "It has not been restarted, and reads the new files when it starts the next time."
fi
echo "done; the previous files are in ~/.cache/deploy-$stamp on $PI"
