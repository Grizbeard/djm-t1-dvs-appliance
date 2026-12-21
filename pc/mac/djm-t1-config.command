#!/bin/bash
# Double-click on the Mac: open the DJM-T1's Mixxx in TigerVNC for setup.
#
# Starts mixxx-config-mode on the Pi through an SSH tunnel (the panel shows
# "in setup over the network"), opens TigerVNC on it, and when the viewer is
# closed hands Mixxx back to the panel. Needs TigerVNC Viewer
# (brew install --cask tigervnc-viewer) and SSH key login to the Pi.
#   PI=griz@192.168.0.190 ./djm-t1-config.command    another address
set -u
PI=${PI:-griz@djm-t1.local}
PORT=${PORT:-5900}
VIEWER=/Applications/TigerVNC.app/Contents/MacOS/vncviewer
[ -x "$VIEWER" ] || { echo "TigerVNC Viewer is not installed: brew install --cask tigervnc-viewer"; exit 1; }

done_remote() { ssh -o BatchMode=yes -o ConnectTimeout=8 "$PI" '~/.local/bin/mixxx-config-mode done' >/dev/null 2>&1; }

echo "==> starting setup mode on $PI"
ssh -o BatchMode=yes -o ExitOnForwardFailure=yes -o ServerAliveInterval=15 \
    -L "$PORT:localhost:5900" "$PI" '~/.local/bin/mixxx-config-mode' >/dev/null 2>&1 &
tunnel=$!
trap 'echo "==> handing Mixxx back to the panel"; done_remote; sleep 2; kill $tunnel 2>/dev/null' EXIT

# Wait for wayvnc to answer through the tunnel (an RFB greeting starts "RFB").
for _ in $(seq 1 40); do
    kill -0 $tunnel 2>/dev/null || { echo "the SSH session ended: is the Pi on the network?"; exit 1; }
    [ "$(nc -w 2 localhost "$PORT" </dev/null 2>/dev/null | head -c 3)" = RFB ] && break
    sleep 1
done
echo "==> opening TigerVNC; close its window when you are done"
"$VIEWER" -RemoteResize=0 "localhost::$PORT"
