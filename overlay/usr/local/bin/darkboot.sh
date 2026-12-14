#!/bin/bash
# Runs as user ark just before EmulationStation starts (see emulationstation.service.d/darkboot.conf).
# If the console was powered off inside a RetroArch game, go straight back into it. Then tidy game names.
CONF=/home/ark/.config
export TERM=linux

f="$CONF/darkresume.cmd"
if [ -f "$f" ]; then
  mapfile -t a < "$f"
  rm -f "$f"          # one shot: a game that fails to start cannot loop
  if [ -x "/usr/local/bin/${a[0]}" ] && [ -e "${a[1]}" ] && [ -e "${a[2]}" ]; then
    "/usr/local/bin/${a[0]}" -L "${a[1]}" "${a[2]}"
    printf "\033c" > /dev/tty1
  fi
fi
mkdir -p /roms/music 2>/dev/null      # where songs go; the "music" entry appears once it holds some
# Tidy the game names shown in the lists (EmulationStation is not running yet, so this is safe).
timeout 60 /usr/local/bin/darknames.py > /tmp/darknames.log 2>&1
exit 0
