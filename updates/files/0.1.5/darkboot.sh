#!/bin/bash
# Runs as user ark just before EmulationStation starts (see emulationstation.service.d/darkboot.conf).
# If the console was powered off inside a RetroArch game, go straight back into it. Then tidy game names.
CONF=/home/ark/.config
export TERM=linux

f="$CONF/darkresume.cmd"
if [ -f "$f" ]; then
  mapfile -t a < "$f"
  rm -f "$f"          # one shot: a game that fails to start cannot loop
  for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15 16 17 18 19 20; do    # the games' card may not be ready yet: up to 10 seconds
    [ -e "${a[2]}" ] && break
    sleep 0.5
  done
  if [ -x "/usr/local/bin/${a[0]}" ] && [ -e "${a[1]}" ] && [ -e "${a[2]}" ]; then
    "/usr/local/bin/${a[0]}" -L "${a[1]}" "${a[2]}"
    printf "\033c" > /dev/tty1
  fi
fi
# Back from the recents screen (darkrecents.sh leaves this note): the games have not changed, so no tidying.
if [ -n "$(find /tmp/reados-quick-start -mmin -1 2>/dev/null)" ]; then
  rm -f /tmp/reados-quick-start
  exit 0
fi
mkdir -p /roms/music 2>/dev/null      # where songs go; the "music" entry appears once it holds some
# Tidy the game names shown in the lists (EmulationStation is not running yet, so this is safe).
# Usually this takes a moment. When new games make it slow, say so instead of leaving the screen blank.
NAMES="${DARKBOOT_NAMES:-/usr/local/bin/darknames.py}"
IMG="${DARKBOOT_IMG:-/usr/local/share/darkos-minimal/tidying.jpg}"
t0=$(date +%s%N)
timeout 60 "$NAMES" > /tmp/darknames.log 2>&1 &
np=$!; vp=""
for _ in 1 2 3 4 5 6 7 8 9 10 11 12 13 14 15; do     # give it 1.5 seconds to finish quietly
  kill -0 "$np" 2>/dev/null || break
  sleep 0.1
done
if kill -0 "$np" 2>/dev/null && [ -f "$IMG" ] && command -v image-viewer >/dev/null; then
  image-viewer "$IMG" > /dev/null 2>&1 &
  vp=$!
fi
wait "$np"
if [ -n "$vp" ]; then
  kill -0 "$vp" 2>/dev/null && alive=yes || alive="no (it stopped by itself)"
  kill "$vp" 2>/dev/null; wait "$vp" 2>/dev/null
  { printf "\033c" > /dev/tty1; } 2>/dev/null
fi
# One line per start, kept on the BOOT partition, so a missing "tidying" screen can be explained afterwards.
shown="no"; [ -n "$vp" ] && shown="yes, viewer still up at the end: $alive"
echo "$(date '+%F %T') tidying took $(( ($(date +%s%N) - t0) / 1000000 )) ms; screen shown: $shown" > /tmp/darkboot.log
sudo -n cp /tmp/darkboot.log /boot/darkboot.log 2>/dev/null
exit 0
