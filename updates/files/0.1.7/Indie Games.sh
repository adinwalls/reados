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
# A key in itchio-key.txt on the BOOT drive links the account without the phone page; it is moved off the
# BOOT drive at once (anyone can read that drive) and kept with the handheld's own copy, readable by it only.
if [ -f /boot/itchio-key.txt ]; then
  mkdir -p "$GAMES_STATE"
  ( umask 077; sudo cat /boot/itchio-key.txt > "$GAMES_STATE/pending-key" )
  sudo rm -f /boot/itchio-key.txt
fi
# Some Wi-Fi chips sleep between packets and then miss the phone; keep it awake while this screen is open.
ps="$(iw dev wlan0 get power_save 2>/dev/null | grep -o 'on$')"
[ "$ps" = on ] && sudo iw dev wlan0 set power_save off 2>/dev/null
{ echo "network: $(ip -4 -o addr show 2>/dev/null | awk '{print $2, $4}' | tr '\n' ' ')"
  echo "wi-fi power save was: ${ps:-off or unknown}"
  command -v iptables >/dev/null && sudo iptables -S INPUT 2>/dev/null | head -5; } > /tmp/darkgames.log 2>&1
/usr/local/bin/darkgames.py >> /tmp/darkgames.log 2>&1
[ "$ps" = on ] && sudo iw dev wlan0 set power_save on 2>/dev/null
sudo cp /tmp/darkgames.log /boot/darkgames.log 2>/dev/null
sudo cp "$GAMES_STATE/games.log" /boot/darkgames-detail.log 2>/dev/null     # what the link page saw (no key in it)
printf "\033c" > /dev/tty1
