#!/bin/bash
# Install the program that takes sampled loops apart, for the appliance user. Safe to re-run.
#
#   ./install.sh                on the Pi, from this directory
#   ./install.sh --uninstall    takes all of it away again
#
# The first time it downloads the model (304 MB) and two Python packages (40 MB). A copy of the
# model that is already in ~/.local/share/djm-stems will do: its SHA-256 says whether it is right.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
cd "$(dirname "$0")"
export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$(id -u)}
SHARE=$HOME/.local/share/djm-stems
UNITS=$HOME/.config/systemd/user
MODEL=$SHARE/htdemucs.onnx
URL=https://huggingface.co/smank/htdemucs-onnx/resolve/fb1fd25aa6260c253d86bbb4aa26b73aebc79f10/htdemucs.onnx
SHA256=d2b401f322558cd57d67a752ed7be3fa55178a0626011eda8ac7bb74e17280c0

stop() {
    systemctl --user stop djm-stems.path djm-stems.service 2>/dev/null || true
    systemctl --user reset-failed djm-stems.path djm-stems.service 2>/dev/null || true
    rm -f "$XDG_RUNTIME_DIR/djm-stems.now"      # what it was at was not its fault
}

case ${1:-} in
"") ;;
--uninstall)
    stop
    systemctl --user disable --quiet djm-stems.path 2>/dev/null || true
    rm -f "$UNITS/djm-stems.path" "$UNITS/djm-stems.service" "$HOME/.local/bin/djm-stems.py"
    rm -rf "$SHARE"
    systemctl --user daemon-reload
    echo "removed. Parts that were ready are still there, in the folder \".parts\" of the loops"
    exit ;;
*)  sed -n '4,5p' "$0" | sed 's/^# *//' >&2; exit 2 ;;
esac

no() { echo "$*" >&2; exit 1; }
if awk '$1 == "overlayroot" && $2 == "/" {f = 1} END {exit !f}' /proc/mounts; then
    no "the system is read-only: this would land in memory, and be gone when it starts again"
fi
command -v curl >/dev/null || no "no curl: sudo apt install curl"
python3 -c 'import ensurepip, venv' 2>/dev/null || no "no venv for Python: sudo apt install python3-venv"
room=$(df --output=avail -m "$HOME" | tail -1)
[ -e "$MODEL" ] || [ "$room" -ge 700 ] || no "this takes 460 MB, and only $((room)) are free here"

echo "==> numpy and onnxruntime, in $SHARE/venv"
python=$SHARE/venv/bin/python
"$python" -c 'import numpy, onnxruntime' 2>/dev/null || python3 -m venv --clear "$SHARE/venv"
"$python" -m pip install --quiet --disable-pip-version-check --no-cache-dir --only-binary :all: --no-deps \
    numpy==2.6.0 onnxruntime==1.32.0

echo "==> the model, $MODEL"
is_right() { echo "$SHA256  $1" | sha256sum --check --status 2>/dev/null; }
if ! is_right "$MODEL"; then
    is_right "$MODEL.part" ||
        curl --fail --location --continue-at - --progress-bar --output "$MODEL.part" "$URL" ||
        no "broken off. Run this again, and it goes on from there"
    is_right "$MODEL.part" || { rm -f "$MODEL.part"; no "what came is not the model: it has another SHA-256"; }
    mv "$MODEL.part" "$MODEL"
fi

echo "==> djm-stems.py, and the units that start it"
parts=$("$python" djm-stems.py --where)
case $parts in *[%\$\"\\*?[{]*) no "systemd would misread this folder's name: $parts" ;; esac
stop
install -Dm755 -t "$HOME/.local/bin" djm-stems.py
mkdir -p "$UNITS"
for unit in djm-stems.path djm-stems.service; do
    text=$(<"$unit")
    printf '%s\n' "${text//@PARTS@/"$parts"}" >"$UNITS/$unit"
done
systemctl --user daemon-reload
systemctl --user enable --quiet --now djm-stems.path
echo "installed. It starts when there is a .want in $parts"
