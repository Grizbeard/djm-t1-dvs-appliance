#!/bin/bash
# Build the appliance's Mixxx on an Apple-silicon Mac, in Docker (pc/build/docker/Dockerfile):
# the Pi's own Debian release and packages on the same kind of processor.
#
#   pc/build/mac-mixxx.sh image           make the build environment (once)
#   pc/build/mac-mixxx.sh build [TARGET]  compile what has changed: mixxx, or mixxx-test
#   pc/build/mac-mixxx.sh test [FILTER]   compile and run Mixxx's tests (a gtest filter)
#   pc/build/mac-mixxx.sh deb             package it as mixxx-appliance-live_*.deb
#   pc/build/mac-mixxx.sh shell [CMD]     look around in there
#
# MIXXX is the source (default: the live-loop worktree, else ../mixxx). The package installs to
# /opt/mixxx-live, beside the box's own Mixxx in /opt/mixxx; `mixxx-kiosk use live` and `use stock`
# switch between the two, and pc/deploy-extras.sh live-loop puts it all on the box. Docker needs
# a few GB of memory; JOBS (default 4) is how many files compile at once, about 700 MB each.
#
# SPDX-License-Identifier: MIT
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
root=$(cd "$here/../.." && pwd)
IMAGE=mixxx-appliance-build
PREFIX=/opt/mixxx-live
OUT=${OUT:-$(cd "$(git -C "$root" rev-parse --path-format=absolute --git-common-dir)/../.." && pwd)/appliance-debs}
MIXXX=${MIXXX:-}
for d in "$root/../mixxx-live-loop" "$root/../mixxx"; do
    if [ -z "$MIXXX" ] && [ -f "$d/CMakeLists.txt" ]; then MIXXX=$(cd "$d" && pwd); fi
done
JOBS=${JOBS:-4}
[ -n "$MIXXX" ] || { echo "no Mixxx checkout found: set MIXXX" >&2; exit 1; }
case ${1:-} in
build|test|deb)
    [ -d "$MIXXX/src/engine/wax" ] || {
        echo "$MIXXX is without the live loop: it has to be on the branch live-loop (docs/live-loop-build.md)" >&2
        exit 1
    } ;;
esac

in_docker() {
    mkdir -p "$OUT"
    docker run --rm -i --shm-size=512m -v "$MIXXX":/host/mixxx:ro -v "$OUT":/out -v "${EXTRA:-$OUT}":/extra \
        -v mixxx-live-work:/work -e CCACHE_DIR=/work/ccache -e JOBS="$JOBS" -e PREFIX="$PREFIX" \
        -e HASH="$(git -C "$MIXXX" rev-parse --short=8 HEAD)$([ -z "$(git -C "$MIXXX" status --porcelain)" ] || echo .changed)" \
        "$IMAGE" bash -c "$1"
}
# What is different is compiled again, whatever its date says: a file that was edited during the last
# build is older than what came out of that.
sync='mkdir -p /work/src /work/build && rsync -rlpD --checksum --delete --exclude /.git --exclude /build /host/mixxx/ /work/src/ && cd /work'
# The feature set of build-mixxx.sh, without debug information: the package is stripped anyway,
# and with it the compiler needs twice the memory.
configure='[ -f build/CMakeCache.txt ] || cmake -S src -B build -G Ninja -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_C_FLAGS_RELWITHDEBINFO="-O2 -DNDEBUG" -DCMAKE_CXX_FLAGS_RELWITHDEBINFO="-O2 -DNDEBUG" \
    -DCMAKE_INSTALL_PREFIX=$PREFIX -DOPTIMIZE=portable -DBUILD_TESTING=ON -DBUILD_BENCH=OFF -DMOLD_SUPPORT=ON \
    -DBATTERY=ON -DBULK=ON -DFFMPEG=ON -DHID=ON -DKEYFINDER=ON -DMODPLUG=ON -DQML=ON -DQTKEYCHAIN=ON -DVINYLCONTROL=ON'

case ${1:-} in
image) docker build -t "$IMAGE" "$here/docker" ;;
build) in_docker "set -e; $sync; $configure; cmake --build build -j \$JOBS --target ${2:-mixxx}" ;;
test)  in_docker "set -e; $sync; $configure; cmake --build build -j \$JOBS --target mixxx-test; cd build
                  QT_QPA_PLATFORM=offscreen ./mixxx-test --gtest_brief=1 --gtest_filter='${2:-*}'" ;;
deb)   in_docker "set -e; $sync; $configure; cmake --build build -j \$JOBS
                  $(cat "$here/docker/package.sh")" ;;
shell) in_docker "${2:-bash}" ;;
*)     sed -n '5,9p' "$0" | sed 's/^# \{0,3\}//' >&2; exit 2 ;;
esac
