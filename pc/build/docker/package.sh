# The part of pc/build/mac-mixxx.sh deb that runs in the build container: /work/build, installed
# under $PREFIX, as a package of its own. The same as in build-mixxx.sh, but for three things: it
# goes beside the box's own mixxx-appliance, so it has another name; it leaves out the udev rule,
# which that one has installed already; and it brings two settings of the kernel.
#
# SPDX-License-Identifier: MIT
name=mixxx-appliance-live
stage=/tmp/stage
rm -rf $stage
DESTDIR=$stage cmake --install /work/build --strip >/tmp/install.log 2>&1 || { tail -30 /tmp/install.log; exit 1; }
find $stage -name '*mixxx-usb-uaccess.rules' -delete
rm -rf "${stage:?}/usr" "${stage:?}/lib" "${stage:?}/etc"
# Installing the package puts this into effect at once (systemd watches the folder).
install -Dm644 /dev/stdin $stage/usr/lib/sysctl.d/60-$name.conf <<'SYSCTL'
# The kernel moves memory about to have the free part of it in one piece, and whoever needs a page
# meanwhile waits for it: up to 8 ms on a Raspberry Pi 5, of which Mixxx has 4 before the sound is
# interrupted. So it does not do that ahead of need, and it leaves locked memory where it is. Mixxx
# locks its own (src/util/memorylock.h).
vm.compaction_proactiveness = 0
vm.compact_unevictable_allowed = 0
SYSCTL
base=$(awk -F= '/^CMAKE_PROJECT_VERSION:STATIC=/{print $2}' /work/build/CMakeCache.txt)
version="${base}~live$(date -u +%Y%m%d%H%M)+g$HASH"
# The libraries it links, and what Qt loads without linking: Wayland, SQLite, SVG.
mkdir -p /tmp/d/debian && printf 'Source: x\n\nPackage: x\nArchitecture: any\n' >/tmp/d/debian/control
files=$(find $stage -type f -exec sh -c 'file -b "$1" | grep -q ^ELF && echo "$1"' _ {} \;)
depends=$(cd /tmp/d && dpkg-shlibdeps -O --ignore-missing-info $files 2>/dev/null | sed -n 's/^shlibs:Depends=//p')
[ -n "$depends" ] || { echo "dpkg-shlibdeps found no libraries" >&2; exit 1; }
mkdir -p $stage/DEBIAN
cat >$stage/DEBIAN/control <<CONTROL
Package: $name
Version: $version
Architecture: arm64
Maintainer: The DJM-T1 appliance <noreply@localhost>
Section: sound
Priority: optional
Depends: $depends, qt6-wayland, libqt6sql6-sqlite, qt6-svg-plugins
Description: Mixxx for the DJM-T1 appliance, with the live loop
 Built at $HASH, installed under $PREFIX beside the box's own in /opt/mixxx:
 mixxx-kiosk use live, mixxx-kiosk use stock.
CONTROL
deb=/out/${name}_${version}_arm64.deb
dpkg-deb --root-owner-group -Zxz --build $stage "$deb" >/dev/null
ls -lh "$deb"
echo "$(du -sh $stage/$PREFIX | cut -f1) installed; needs $(echo "$depends" | tr ',' '\n' | wc -l) libraries"
