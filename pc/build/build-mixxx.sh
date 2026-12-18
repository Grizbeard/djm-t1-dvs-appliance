#!/bin/bash
# Build the appliance's Mixxx on the PC and package it as mixxx-appliance_*.deb,
# installed under /opt/mixxx so it never collides with Debian's own mixxx
# packages. Mixxx finds its resources relative to its binary
# (../share/mixxx), so the prefix needs no other configuration.
#
#   wsl -d Debian -u root -- bash build-mixxx.sh
#
# REPO and BRANCH pick the source (default: the appliance branch of a Mixxx
# checkout next to this repository, else of the fork on GitHub; mixxx/README.md
# says which commit the box runs). Uses the root that setup-buildenv.sh made, as the
# sysroot: the PC's aarch64 compiler builds against its libraries
# (pi-arm64.cmake), many times faster than compiling inside it under qemu.
# ccache keeps rebuilds after small changes short.
set -euo pipefail
. "$(dirname "$0")/lib.sh"
REPO=${REPO:-$(source_repo "$PROJECTS/mixxx" https://github.com/Grizbeard/mixxx.git)}
BRANCH=${BRANCH:-appliance/integration-skin}
XBUILD=${XBUILD:-/srv/xbuild}
SRC=$ROOT/src/mixxx
BUILD=$XBUILD/mixxx
STAGE=/stage/mixxx-appliance
PREFIX=/opt/mixxx
LOG=$XBUILD/mixxx-build.log

[ -x "$ROOT/usr/bin/apt-get" ] || { echo "run setup-buildenv.sh first" >&2; exit 1; }
mkdir -p "$ROOT/src" "$ROOT/build" "$XBUILD/ccache" "$OUT"

echo "==> source: $BRANCH"
sync_source "$REPO" "$BRANCH" mixxx

echo "==> build dependencies (Mixxx's own list, tools/debian_buildenv.sh)"
inroot bash -c "cd /src/mixxx && tools/debian_buildenv.sh setup" >"$LOG" 2>&1 ||
    { tail -30 "$LOG"; exit 1; }

echo "==> the PC's cross compiler and build tools"
host_tools

echo "==> configure"
# Mixxx's CMakeLists stops when `uname -r` names a WSL kernel: that guards
# against building a Windows Mixxx from WSL. This build is for the Pi, so
# configure sees the Pi's kernel name instead.
install -Dm755 /dev/stdin "$XBUILD/shims/uname" <<'EOF'
#!/bin/sh
[ "$1" = "-r" ] && { echo "6.18.50+rpt-rpi-2712"; exit 0; }
exec /usr/bin/uname "$@"
EOF
export CCACHE_DIR=$XBUILD/ccache
# The same feature set as the bench Pi's own build.
PATH=$XBUILD/shims:$PATH PI_ROOT=$ROOT cmake -S "$SRC" -B "$BUILD" -G Ninja \
    -DCMAKE_TOOLCHAIN_FILE="$(cd "$(dirname "$0")" && pwd)/pi-arm64.cmake" \
    -DCMAKE_BUILD_TYPE=RelWithDebInfo \
    -DCMAKE_INSTALL_PREFIX="$PREFIX" \
    -DOPTIMIZE=portable \
    -DBUILD_TESTING=OFF -DBUILD_BENCH=OFF -DMOLD_SUPPORT=ON \
    -DBATTERY=ON -DBULK=ON -DFFMPEG=ON -DHID=ON -DKEYFINDER=ON -DMODPLUG=ON \
    -DQML=ON -DQTKEYCHAIN=ON -DVINYLCONTROL=ON >>"$LOG" 2>&1 ||
    { tail -30 "$LOG"; exit 1; }

jobs=$(build_jobs)
echo "==> build, $jobs jobs (log: $LOG)"
start=$(date +%s)
cmake --build "$BUILD" -j "$jobs" >>"$LOG" 2>&1 || { tail -40 "$LOG"; exit 1; }
echo "    built in $(( ($(date +%s) - start) / 60 )) min"

echo "==> install into $STAGE"
rm -rf "${ROOT:?}$STAGE"
DESTDIR="$ROOT$STAGE" cmake --install "$BUILD" --strip >>"$LOG" 2>&1 ||
    { tail -30 "$LOG"; exit 1; }
# Mixxx puts its controller udev rule under share/ when the prefix is not /usr.
udev=$(find "$ROOT$STAGE$PREFIX" -name '*mixxx-usb-uaccess.rules' | head -1)
if [ -n "$udev" ]; then
    install -Dm644 "$udev" "$ROOT$STAGE/usr/lib/udev/rules.d/69-mixxx-usb-uaccess.rules"
fi

echo "==> package"
hash=$(git -c safe.directory='*' -C "$SRC" rev-parse --short=8 HEAD)
base=$(awk -F= '/^CMAKE_PROJECT_VERSION:STATIC=/{print $2}' "$BUILD/CMakeCache.txt")
version="${base}~appliance$(date -u +%Y%m%d%H%M)+g$hash"
# Depends from the libraries the binaries actually link, plus the plugins Qt
# loads at runtime without linking: the Wayland platform, the SQLite driver
# behind Mixxx's library, and SVG for skin images.
shl=$(inroot bash -c "
    set -e; d=\$(mktemp -d); mkdir \$d/debian
    printf 'Source: x\n\nPackage: x\nArchitecture: any\n' >\$d/debian/control
    cd \$d
    files=\$(find $STAGE -type f -exec sh -c 'file -b \"\$1\" | grep -q ^ELF && echo \"\$1\"' _ {} \;)
    dpkg-shlibdeps -O --ignore-missing-info \$files 2>/dev/null | sed -n 's/^shlibs:Depends=//p'
    rm -rf \$d")
extra="qt6-wayland, libqt6sql6-sqlite"
inroot apt-cache show qt6-svg-plugins >/dev/null 2>&1 && extra="$extra, qt6-svg-plugins"
mkdir -p "$ROOT$STAGE/DEBIAN"
cat >"$ROOT$STAGE/DEBIAN/control" <<EOF
Package: mixxx-appliance
Version: $version
Architecture: arm64
Maintainer: Grizbeard <justin.morken@gmail.com>
Section: sound
Priority: optional
Depends: $shl, $extra
Description: Mixxx for the DJM-T1 appliance
 Built from $BRANCH at $hash, installed under $PREFIX.
EOF
deb="$OUT/mixxx-appliance_${version}_arm64.deb"
inroot dpkg-deb --root-owner-group -Zxz --build "$STAGE" "/build/out.deb" >/dev/null
mv "$ROOT/build/out.deb" "$deb"
ls -lh "$deb"
echo "    $(dpkg-deb -f "$deb" Depends | tr ',' '\n' | wc -l) dependencies"
