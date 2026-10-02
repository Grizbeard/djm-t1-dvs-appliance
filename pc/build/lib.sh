# Shared by the pc/build scripts. Sourced, not run.
#
# SPDX-License-Identifier: MIT

ROOT=${ROOT:-/srv/pi-arm64}
# Where finished packages land: a Windows folder, so they can be copied to the
# Pi from there. Outside every repository; packages are never committed.
OUT=${OUT:-/mnt/c/Users/jmorken/projects/appliance-debs}
PROJECTS=${PROJECTS:-/mnt/c/Users/jmorken/projects}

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

# Parallel jobs for an emulated C++ build: every core, unless memory runs out
# first. One job per GB available: the first full Mixxx build (2026-10-02, 9
# jobs) never had more than about 1 GB in use.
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
