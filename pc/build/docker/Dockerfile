# Where the appliance's Mixxx is built on an Apple-silicon Mac (pc/build/mac-mixxx.sh): the
# same Debian release and Raspberry Pi packages as the Pi, on the same kind of processor,
# so nothing is emulated and nothing is cross-compiled.
#
# SPDX-License-Identifier: MIT
FROM debian:trixie
ENV DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8
RUN apt-get update -qq && apt-get install -y -qq --no-install-recommends ca-certificates curl gpg git sudo lsb-release >/dev/null
# The Raspberry Pi archive, its key checked by fingerprint (as in setup-buildenv.sh).
RUN set -e; d=$(mktemp -d); \
    curl -fsSL http://archive.raspberrypi.com/debian/pool/main/r/raspberrypi-archive-keyring/raspberrypi-archive-keyring_2025.1+rpt1_all.deb -o $d/k.deb; \
    dpkg-deb -x $d/k.deb $d/x; key=$(find $d/x/usr/share/keyrings -name 'raspberrypi-archive-keyring.*' | head -1); \
    [ "$(gpg --show-keys --with-colons "$key" | awk -F: '/^fpr/{print $10; exit}')" = CF8A1AF502A2AA2D763BAE7E82B129927FA3303E ]; \
    install -m644 "$key" /usr/share/keyrings/raspberrypi-archive-keyring.gpg; rm -rf $d; \
    echo "deb [signed-by=/usr/share/keyrings/raspberrypi-archive-keyring.gpg] http://archive.raspberrypi.com/debian trixie main" >/etc/apt/sources.list.d/raspi.list
RUN apt-get update -qq && apt-get dist-upgrade -y -qq >/dev/null && apt-get install -y -qq --no-install-recommends \
    build-essential cmake ninja-build ccache mold pkg-config file dpkg-dev fakeroot rsync >/dev/null
# Mixxx's own list of what it needs.
COPY debian_buildenv.sh /tmp/debian_buildenv.sh
RUN bash /tmp/debian_buildenv.sh setup >/tmp/buildenv.log 2>&1 || { tail -40 /tmp/buildenv.log; exit 1; }
# To run it here too, without a screen, a graphics card or a sound card.
RUN apt-get install -y -qq --no-install-recommends xvfb openbox xdotool imagemagick libgl1-mesa-dri mesa-utils \
    alsa-utils libasound2-plugins fonts-dejavu-core qt6-svg-plugins libqt6sql6-sqlite python3-numpy >/dev/null
