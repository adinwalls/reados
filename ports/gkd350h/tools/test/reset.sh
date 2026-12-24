#!/bin/sh
# TEST TOOL, never released: make_card.py --reset puts this on a card in place of install.sh.
# It runs the firmware's own factory reset (what its menu's "factory reset" does), which deletes everything on
# the built-in storage except the games folders and restarts, so the installer card can then be tried on a
# handheld as it came. Take a backup of the built-in storage first.
C=/run/reados-card
exec >>"$C/reados/reset.log" 2>&1
echo "==== reset card: $(date '+%Y-%m-%d %H:%M:%S')"
echo "readOS before: $(head -n 1 /storage/.config/reados/VERSION 2>/dev/null || echo none)"
ls -la /storage/roms/pico-8 2>&1 | head -40
[ -e "$C/boot.scr" ] && mv "$C/boot.scr" "$C/boot.scr.done"
echo "==== running factoryreset ALL"
exec >/dev/null 2>&1
sync
cd /; umount "$C"
exec /usr/bin/factoryreset ALL
