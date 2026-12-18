#!/bin/bash
# Builds the GKD350H update that handhelds download: run after changing anything under ports/gkd350h
# and raising ports/gkd350h/VERSION. Writes, under updates/gkd350h/:
#   files/readOS-gkd350h-VERSION.tar.gz   every readOS file for the handheld
#   update.sh                             the script a handheld runs (from update.sh.in, with the checksum filled in)
#   latest                                the version and the checksum of update.sh
# Handhelds are offered the update as soon as these reach the main branch.
set -e
cd "$(dirname "$0")/.."
V="$(tr -d '\r\n ' < VERSION)"
OUT=../../updates/gkd350h
T="$(mktemp -d)"; trap 'rm -rf "$T"' EXIT
mkdir -p "$T/config/emulationstation/themes" "$T/roms/pico-8" "$OUT/files"
cp -r storage/.config/. "$T/config/"
cp -r themes/readOS-Paper "$T/config/emulationstation/themes/"
cp "roms/pico-8/How to set up PICO-8.txt" "$T/roms/pico-8/"
find "$T" -name __pycache__ -prune -exec rm -rf {} +
rm -f "$OUT"/files/readOS-gkd350h-*.tar.gz
tar --sort=name --owner=0 --group=0 --numeric-owner --mtime='2026-01-01' -C "$T" -czf "$OUT/files/readOS-gkd350h-$V.tar.gz" config roms
SUM="$(sha256sum "$OUT/files/readOS-gkd350h-$V.tar.gz" | cut -d' ' -f1)"
sed -e "s/@VERSION@/$V/" -e "s/@SUM@/$SUM/" tools/update.sh.in > "$OUT/update.sh"
printf '%s\n%s\n' "$V" "$(sha256sum "$OUT/update.sh" | cut -d' ' -f1)" > "$OUT/latest"
cat "$OUT/latest"; ls -la "$OUT/files"
