#!/bin/bash
# Make the provisioned card unplug-proof (docs/lean-build.md):
#
#   1. check provision.sh made the /data partition (it grows the system
#      partition to 8G first, and gives the rest of the card to /data);
#   2. move everything that has to survive a reboot onto /data, bind-mounted
#      back where it lives: Mixxx's settings and library, ~/Music, the journal,
#      saved Wi-Fi networks, the Raspberry Pi Connect sign-in;
#   3. mount the boot partition read-only, and put the system partition under
#      overlayroot: writes land in RAM and vanish at the next boot.
#
#   ./readonly.sh          # on the Pi, as the appliance user; then reboot
#
# Run it once provision.sh has finished and ~/.mixxx and ~/Music hold the
# appliance's data. Each step checks whether it is already done, so the script
# can be re-run. Afterwards, change the system with appliance-update.
set -euo pipefail
USER_NAME=$(id -un)
DISK=/dev/mmcblk0
BOOT=/boot/firmware
STAMP=$(date +%Y%m%d-%H%M%S)

step() { printf '\n==> %s\n' "$*"; }

if findmnt -no FSTYPE / | grep -q overlay; then
    echo "already read-only; nothing to do (appliance-update changes the system)" >&2
    exit 0
fi
[ "$(findmnt -no SOURCE /)" = "${DISK}p2" ] ||
    { echo "expected the root on ${DISK}p2" >&2; exit 1; }
pgrep -x mixxx >/dev/null && { echo "stop Mixxx first (it writes ~/.mixxx)" >&2; exit 1; }

# provision.sh made the partition, before it installed anything.
[ -b "${DISK}p3" ] && [ "$(sudo blkid -s LABEL -o value "${DISK}p3")" = data ] ||
    { echo "no data partition (${DISK}p3, label data): run provision.sh first" >&2; exit 1; }
lsblk -o NAME,SIZE,FSTYPE,LABEL,MOUNTPOINTS "$DISK"

step "/data"
grep -q '^LABEL=data ' /etc/fstab ||
    echo 'LABEL=data  /data  ext4  defaults,noatime  0  2' | sudo tee -a /etc/fstab >/dev/null
sudo mkdir -p /data
mountpoint -q /data || sudo mount /data

# Move DIR's contents to /data/NAME and bind-mount it back, owned by OWNER.
persist() {
    local dir=$1 name=$2 owner=$3
    if ! grep -q "^/data/$name " /etc/fstab; then
        sudo mkdir -p "/data/$name" "$dir"
        if [ -n "$(sudo ls -A "$dir")" ] && [ -z "$(sudo ls -A "/data/$name")" ]; then
            sudo cp -a "$dir/." "/data/$name/"
        fi
        sudo chown "$owner" "/data/$name"
        echo "/data/$name  $dir  none  bind,x-systemd.requires-mounts-for=/data  0  0" |
            sudo tee -a /etc/fstab >/dev/null
    fi
    mountpoint -q "$dir" || sudo mount "$dir"
    printf '    %-48s -> /data/%s\n' "$dir" "$name"
}
persist "$HOME/.mixxx" mixxx "$USER_NAME:$USER_NAME"
persist "$HOME/Music" music "$USER_NAME:$USER_NAME"
persist "$HOME/.config/com.raspberrypi.connect" connect "$USER_NAME:$USER_NAME"
persist /etc/NetworkManager/system-connections nm root:root
persist /var/log/journal journal root:systemd-journal
# The journal persists so a crash's log survives the reboot, within a cap.
printf '[Journal]\nStorage=persistent\nSystemMaxUse=200M\n' |
    sudo install -Dm644 /dev/stdin /etc/systemd/journald.conf.d/appliance.conf

step "Boot partition: read-only"
if ! grep -E "[[:space:]]${BOOT}[[:space:]]" /etc/fstab | grep -q 'defaults,ro'; then
    sudo cp /etc/fstab "/etc/fstab.bak-$STAMP"
    sudo sed -i "s#\(.*$BOOT.*\)defaults\(.*\)#\1defaults,ro\2#" /etc/fstab
fi

step "System partition: overlayroot"
# tmpfs: writes go to RAM. recurse=0: only / is overlaid, so /data and the
# bind mounts above stay real, writable filesystems.
if ! grep -q 'overlayroot=' "$BOOT/cmdline.txt"; then
    sudo cp "$BOOT/cmdline.txt" "$BOOT/cmdline.txt.bak-$STAMP"
    sudo sed -i 's/^/overlayroot=tmpfs:recurse=0 /' "$BOOT/cmdline.txt"
fi
cat "$BOOT/cmdline.txt"
sudo install -m755 "$(dirname "$0")/appliance-update" /usr/local/sbin/appliance-update
sudo update-initramfs -u

echo
echo "Done. Reboot: the system partition comes up read-only."
