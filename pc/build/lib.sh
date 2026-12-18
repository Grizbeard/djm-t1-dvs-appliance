# Shared by the pc/build scripts. Sourced, not run.
#
# SPDX-License-Identifier: MIT

ROOT=${ROOT:-/srv/pi-arm64}
# PROJECTS is the folder this repository was cloned into, next to the Mixxx
# and djm-t1-linux checkouts when there are any (see the HANDOVER). Run from a
# Windows checkout through WSL it is a /mnt/c/... path, which is what makes the
# packages reachable from Windows for copying to the Pi.
APPLIANCE=$(cd "$(dirname "${BASH_SOURCE[0]}")/../.." && pwd)
PROJECTS=${PROJECTS:-$(dirname "$APPLIANCE")}
# Where finished packages land. Outside every repository; packages are never
# committed.
OUT=${OUT:-$PROJECTS/appliance-debs}

# A local checkout when there is one, which builds unpushed work; else the
# fork on GitHub.
source_repo() {
    local local_checkout=$1 url=$2
    if [ -d "$local_checkout/.git" ] || [ -f "$local_checkout/.git" ]; then
        echo "$local_checkout"
    else
        echo "$url"
    fi
}

# Run a command inside the arm64 root, with the kernel filesystems it needs.
inroot() {
    local fs
    for fs in proc sys dev dev/pts; do
        mountpoint -q "$ROOT/$fs" || mount --bind "/$fs" "$ROOT/$fs"
    done
    cp -L /etc/resolv.conf "$ROOT/etc/resolv.conf"
    chroot "$ROOT" /usr/bin/env -i HOME=/root PATH=/usr/sbin:/usr/bin:/sbin:/bin \
        DEBIAN_FRONTEND=noninteractive LANG=C.UTF-8 CCACHE_DIR=/ccache "$@"
}

# Check out BRANCH of the Windows-side repository REPO into $ROOT/src/NAME, as a
# real Linux clone: the Windows checkouts carry CRLF line endings, and building
# through /mnt/c is slow.
sync_source() {
    local repo=$1 branch=$2 name=$3 dst="$ROOT/src/$3"
    local git=(git -c core.autocrlf=false)
    # The Windows checkouts belong to a different uid as WSL sees them. A -c
    # override does not reach the process git spawns to read the source repo,
    # so trust is set in root's own config (this WSL is a build box).
    git config --global --get-all safe.directory | grep -qx '\*' ||
        git config --global --add safe.directory '*'
    if [ ! -d "$dst/.git" ]; then
        "${git[@]}" clone --quiet --branch "$branch" "$repo" "$dst"
    else
        "${git[@]}" -C "$dst" fetch --quiet origin "$branch"
        "${git[@]}" -C "$dst" checkout --quiet --force FETCH_HEAD
        "${git[@]}" -C "$dst" clean -fdxq
    fi
    "${git[@]}" -C "$dst" log --oneline -1
}

# The PC's side of a cross build: its aarch64 compiler, and native builds of
# the programs that run during a build (Qt's moc, qmlcachegen and qsb, protoc).
# Those must be the very versions the root's libraries are, so check.
HOST_TOOLS=(g++-aarch64-linux-gnu cmake ninja-build ccache mold pkgconf git file
    qt6-base-dev qt6-base-dev-tools qt6-declarative-dev qt6-declarative-dev-tools
    qt6-shadertools-dev qt6-tools-dev qt6-tools-dev-tools qt6-svg-dev
    qt6-5compat-dev protobuf-compiler)
host_tools() {
    # dpkg -s fails when any of them is missing.
    if ! dpkg -s "${HOST_TOOLS[@]}" >/dev/null 2>&1; then
        apt-get update -qq
        DEBIAN_FRONTEND=noninteractive apt-get install -y -qq --no-install-recommends \
            "${HOST_TOOLS[@]}" >/dev/null
    fi
    local pkg host root
    for pkg in qt6-base-dev qt6-declarative-dev qt6-shadertools-dev protobuf-compiler; do
        host=$(dpkg-query -W -f='${Version}' "$pkg")
        root=$(chroot "$ROOT" dpkg-query -W -f='${Version}' "${pkg/protobuf-compiler/libprotobuf-dev}")
        [ "${host%%-*}" = "${root%%-*}" ] ||
            { echo "$pkg is $host on the PC but $root in the root" >&2; return 1; }
    done
}

# Parallel jobs for a C++ build: every core, unless memory runs out first.
# One job per GB available: the first full Mixxx build (2026-10-02, 9 jobs,
# emulated) never had more than about 1 GB in use.
build_jobs() {
    local mem_gb
    mem_gb=$(awk '/MemAvailable/{print int($2/1024/1024)}' /proc/meminfo)
    local by_mem=$mem_gb
    local n
    n=$(nproc)
    [ "$by_mem" -lt "$n" ] && n=$by_mem
    [ "$n" -lt 1 ] && n=1
    echo "$n"
}
