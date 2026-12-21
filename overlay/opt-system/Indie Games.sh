#!/bin/bash
# readOS indie games: the owner's own itch.io games for Game Boy, Game Boy Color and Game Boy Advance
# (see /usr/local/bin/darkgames.py).
sudo chmod 666 /dev/tty1
printf "\033c" > /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
# the games' card: the folder that holds gb/, as the list of systems has it (/roms, or /roms2 with a second card)
p="$(grep -A8 '<name>gb</name>' /etc/emulationstation/es_systems.cfg 2>/dev/null | grep -oP '<path>\K[^<]+' | head -n1)"
p="$(dirname "${p%/}" 2>/dev/null)"
case "$p" in /roms*) ;; *) p=/roms ;; esac
export GAMES_ROMS="$p" GAMES_STATE=/home/ark/.config/reados-games
# new games are found when the menu starts again
export GAMES_DONE='sudo systemd-run --no-block systemctl restart emulationstation'
/usr/local/bin/darkgames.py > /tmp/darkgames.log 2>&1
sudo cp /tmp/darkgames.log /boot/darkgames.log 2>/dev/null
printf "\033c" > /dev/tty1
