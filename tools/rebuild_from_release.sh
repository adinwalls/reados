#!/bin/bash
# Builds a readOS release image for the A10 mini V4 from the previous readOS release image,
# for when the dArkOS download is not at hand (the release workflow uses it).
# Usage: sudo tools/rebuild_from_release.sh /path/to/readOS-<old>-A10MINIv4.img[.xz]
# The old image is changed in place and renamed: the result is dist/readOS-<version>-A10MINIv4.img.xz
# apply.sh is safe to run again over readOS (BUILDING.md, "Update a card in place"), and the release
# trims run again too, so the result matches a build from dArkOS with build.sh.
# SKIP_BOOT=1 skips the BOOT partition (FAT) where it cannot be mounted; only do that when
# overlay/boot and tools/firststart_poweroff.py have not changed since the old image.
set -euo pipefail
HERE="$(cd "$(dirname "$0")/.." && pwd)"
VERSION="$(cat "$HERE/VERSION")"
[ "$(id -u)" = 0 ] || { echo "run with sudo"; exit 1; }
SRC="${1:?usage: sudo $0 /path/to/readOS-old-A10MINIv4.img[.xz]}"
DIST="$HERE/dist"; NAME="readOS-$VERSION-A10MINIv4"; IMG="$DIST/$NAME.img"
mkdir -p "$DIST"; rm -f "$IMG" "$IMG.xz" "$IMG.xz.sha256"
case "$SRC" in
  *.xz) echo "== unpack $(basename "$SRC")"; xz -dc -T0 "$SRC" > "$IMG" ;;
  *)    echo "== copy $(basename "$SRC")"; cp --sparse=always "$SRC" "$IMG" ;;
esac
MNT="$(mktemp -d)"; L1=""; L2=""
cleanup() {
  mountpoint -q "$MNT/root" && umount "$MNT/root" || true
  mountpoint -q "$MNT/boot" && umount "$MNT/boot" || true
  [ -n "$L1" ] && losetup -d "$L1" 2>/dev/null || true
  [ -n "$L2" ] && losetup -d "$L2" 2>/dev/null || true
  rmdir "$MNT/root" "$MNT/boot" "$MNT" 2>/dev/null || true
}
trap cleanup EXIT
mkdir -p "$MNT/root" "$MNT/boot"
# partitions from the MBR (no udev needed): p1 = BOOT (FAT), p2 = root file system
read -r S1 N1 S2 N2 < <(python3 -I - "$IMG" <<'PYEOF'
import struct, sys
m = open(sys.argv[1], "rb").read(512)
assert m[510:512] == b"\x55\xaa", "no MBR"
p = [struct.unpack("<II", m[446 + 16 * i + 8:446 + 16 * i + 16]) for i in range(2)]
print(p[0][0], p[0][1], p[1][0], p[1][1])
PYEOF
)
L1="$(losetup --find --show -o $((S1 * 512)) --sizelimit $((N1 * 512)) "$IMG")"
L2="$(losetup --find --show -o $((S2 * 512)) --sizelimit $((N2 * 512)) "$IMG")"
mount "$L2" "$MNT/root"
[ -f "$MNT/root/etc/os-release" ] && [ -d "$MNT/root/home/ark" ] || { echo "partition 2 is not a dArkOS root file system"; exit 1; }
[ -e "$MNT/root/usr/local/bin/darkkeys.py" ] || { echo "this is not a readOS image: use build.sh with the dArkOS download"; exit 1; }
echo "   old image: readOS $(cat "$MNT/root/usr/local/share/darkos-minimal/VERSION" 2>/dev/null || echo '?')"
BOOTARG="$MNT/boot"
if [ "${SKIP_BOOT:-0}" = 1 ]; then BOOTARG=""; else mount "$L1" "$MNT/boot"; fi
echo "== apply readOS $VERSION"
TRIM_CORES=1 "$HERE/apply.sh" "$MNT/root" $BOOTARG
echo "== check nothing personal is inside"
BAD=0
ls "$MNT/root/etc/NetworkManager/system-connections/"* >/dev/null 2>&1 && { echo "   !! saved Wi-Fi networks found"; BAD=1; }
for f in "$MNT/root/home/ark/.config/darknames.cache.json" "$MNT/root/home/ark/.config/darknames.hidden.json" "$MNT/root/home/ark/.bash_history"; do
  [ -s "$f" ] && { echo "   !! $f exists"; BAD=1; }
done
[ "$BAD" = 0 ] || { echo "stopping: the old image is not clean"; exit 1; }
[ "$(cat "$MNT/root/usr/local/share/darkos-minimal/VERSION")" = "$VERSION" ] || { echo "version was not installed"; exit 1; }
echo "   clean"
sync
fstrim -v "$MNT/root" || echo "   !! could not release free space: the download will be larger"
sync
mountpoint -q "$MNT/boot" && umount "$MNT/boot"
umount "$MNT/root"; losetup -d "$L1" "$L2"; L1=""; L2=""
echo "== compress (several minutes)"
xz -9 -T0 "$IMG"
( cd "$DIST" && sha256sum "$NAME.img.xz" > "$NAME.img.xz.sha256" )
[ -n "${SUDO_USER:-}" ] && chown -R "$SUDO_USER": "$DIST" || true
SIZE="$(stat -c %s "$IMG.xz")"
echo "done: $IMG.xz ($((SIZE / 1024 / 1024)) MB)"
[ "$SIZE" -lt 2147483648 ] || { echo "over GitHub's 2 GB limit for one release file"; exit 1; }
