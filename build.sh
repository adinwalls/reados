#!/bin/bash
# Build a ready-to-flash readOS image from a clean dArkOS image.
# Usage: sudo ./build.sh [/path/to/dArkOS_A10MINIv4_trixie_*.img]
# The dArkOS image is only read. The result goes to dist/readOS-<version>-A10MINIv4.img.xz
# Nothing from an SD card is used, so no games, music or Wi-Fi passwords can end up in it.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
VERSION="$(cat "$HERE/VERSION")"
[ "$(id -u)" = 0 ] || { echo "run with sudo: sudo $0 $*"; exit 1; }
OWNER="${SUDO_USER:-root}"
OWNER_HOME="$(getent passwd "$OWNER" | cut -d: -f6)"

BASE="${1:-}"
if [ -z "$BASE" ]; then      # newest matching download
  BASE="$(ls -t "$OWNER_HOME"/Downloads/dArkOS_A10MINIv4_trixie_*.img 2>/dev/null | head -1 || true)"
fi
[ -f "$BASE" ] || { echo "dArkOS image not found. Usage: sudo $0 /path/to/dArkOS_A10MINIv4_trixie_*.img"; exit 1; }
for c in losetup lsblk xz sha256sum python3; do command -v "$c" >/dev/null || { echo "missing program: $c"; exit 1; }; done

DIST="$HERE/dist"
NAME="readOS-$VERSION-A10MINIv4"
IMG="$DIST/$NAME.img"
MNT="$(mktemp -d)"
LOOP=""
cleanup() {
  mountpoint -q "$MNT/root" && umount "$MNT/root" || true
  mountpoint -q "$MNT/boot" && umount "$MNT/boot" || true
  [ -n "$LOOP" ] && losetup -d "$LOOP" 2>/dev/null || true
  rmdir "$MNT/root" "$MNT/boot" "$MNT" 2>/dev/null || true
}
trap cleanup EXIT

echo "== 1/5 copy $(basename "$BASE")"
mkdir -p "$DIST" "$MNT/root" "$MNT/boot"
rm -f "$IMG" "$IMG.xz" "$IMG.xz.sha256"
cp --sparse=always "$BASE" "$IMG"

echo "== 2/5 open the copy"
LOOP="$(losetup --find --partscan --show "$IMG")"
udevadm settle 2>/dev/null || sleep 2
[ -b "${LOOP}p1" ] && [ -b "${LOOP}p2" ] || { echo "partitions not found in the image"; exit 1; }
# layout of the A10 mini V4 image: p1 = BOOT (FAT), p2 = root file system, p3 = EASYROMS
mount "${LOOP}p2" "$MNT/root"
mount "${LOOP}p1" "$MNT/boot"
[ -f "$MNT/root/etc/os-release" ] && [ -d "$MNT/root/home/ark" ] || { echo "partition 2 is not a dArkOS root file system"; exit 1; }
if [ -e "$MNT/root/usr/local/bin/darkkeys.py" ]; then
  echo "this image already has readOS on it. Build from the untouched dArkOS download."; exit 1
fi

echo "== 3/5 apply readOS $VERSION"
TRIM_CORES=1 "$HERE/apply.sh" "$MNT/root" "$MNT/boot"

echo "== 4/5 check nothing personal is inside"
BAD=0
if ls "$MNT/root/etc/NetworkManager/system-connections/"* >/dev/null 2>&1; then
  echo "   !! saved Wi-Fi networks found in the image"; BAD=1
fi
for f in "$MNT/root/home/ark/.config/darknames.cache.json" "$MNT/root/home/ark/.config/darknames.hidden.json" "$MNT/root/home/ark/.bash_history"; do
  [ -s "$f" ] && { echo "   !! $f exists"; BAD=1; }
done
[ "$BAD" = 0 ] || { echo "stopping: the base image is not clean"; exit 1; }
[ -f "$MNT/root/usr/local/share/darkos-minimal/CREDITS.md" ] || { echo "credits were not installed"; exit 1; }
echo "   clean"
sync
# Deleted cores and folders still sit in the image as old data, which would be compressed into the download.
# Releasing the free space turns it into blank areas, so the download shrinks.
if fstrim -v "$MNT/root"; then
  sync
else
  echo "   !! could not release free space: the download will be larger than it needs to be"
fi
umount "$MNT/root"; umount "$MNT/boot"
losetup -d "$LOOP"; LOOP=""

echo "   image holds $(du -h "$IMG" | cut -f1) of data before compression"
echo "== 5/5 compress (several minutes)"
xz -9 -T0 "$IMG"                       # replaces the .img with .img.xz; balenaEtcher flashes .img.xz directly
( cd "$DIST" && sha256sum "$NAME.img.xz" > "$NAME.img.xz.sha256" )
chown -R "$OWNER": "$DIST"

SIZE="$(stat -c %s "$IMG.xz")"
echo
echo "done: $IMG.xz ($((SIZE / 1024 / 1024)) MB)"
if [ "$SIZE" -ge 2147483648 ]; then
  echo "note: this is over GitHub's 2 GB limit for one release file."
fi
