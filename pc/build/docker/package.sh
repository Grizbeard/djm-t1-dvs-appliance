# The part of pc/build/mac-mixxx.sh deb that runs in the build container: /work/build, installed
# under $PREFIX, as a package of its own. The same as in build-mixxx.sh, but for two things: it
# goes beside the box's own mixxx-appliance, so it has another name, and it leaves out the udev
# rule, which that one has installed already.
#
# SPDX-License-Identifier: MIT
name=mixxx-appliance-live
stage=/tmp/stage
rm -rf $stage
DESTDIR=$stage cmake --install /work/build --strip >/tmp/install.log 2>&1 || { tail -30 /tmp/install.log; exit 1; }
find $stage -name '*mixxx-usb-uaccess.rules' -delete
rm -rf "${stage:?}/usr" "${stage:?}/lib" "${stage:?}/etc"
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
