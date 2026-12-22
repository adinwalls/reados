#!/bin/bash
# Power-off with a splash in the theme's font. $1 = game (a game was saved first) or menu.
img="/usr/local/share/darkos-minimal/off-${1:-menu}.jpg"
systemctl stop 'reados-recents-*.service' 2>/dev/null    # the recents screen, if open: it must not draw over this
systemctl stop emulationstation
printf "\033c" > /dev/tty1
if [ -f "$img" ] && command -v image-viewer >/dev/null; then
  image-viewer "$img" &
  sleep 1.5
fi
systemctl poweroff
