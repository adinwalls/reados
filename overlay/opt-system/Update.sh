#!/bin/bash
# readOS updater. Asks the readOS repository which version is the latest; if this card is older, downloads
# that version's update script, checks it arrived whole, and runs it. The update itself lives in the
# repository (updates/update.sh), so this file never needs to change. dArkOS's own updater is kept in
# /opt/system/.hidden/Update.sh but is not used: its updates know nothing about readOS.
SHARE="${READOS_SHARE:-/usr/local/share/darkos-minimal}"
SUDO="${READOS_SUDO-sudo}"
LOG=/tmp/reados-update.log
TMP="$(mktemp -d /dev/shm/reados-update.XXXXXX)" || exit 1

# Which branch to follow. Normally main; a file named reados-channel on the BOOT partition picks another (for testing).
channel="main"
if [ -f /boot/reados-channel ]; then
  c="$(head -n1 /boot/reados-channel | tr -d '\r\n ')"
  [[ "$c" =~ ^[A-Za-z0-9._-]+$ ]] && channel="$c"
fi
BASE="${READOS_UPDATE_BASE:-https://raw.githubusercontent.com/adinwalls/reados/$channel/updates}"

vp=""
tty() { { printf "$@" > /dev/tty1; } 2>/dev/null; }
show() {      # show NAME "plain text": a full-screen card in the readOS look, or plain text if the viewer is missing
  echo "[$(date +%T)] $2" >> "$LOG"
  [ -n "$vp" ] && { kill "$vp" 2>/dev/null; wait "$vp" 2>/dev/null; }
  vp=""
  if [ -f "$SHARE/update-$1.jpg" ] && command -v image-viewer >/dev/null; then
    image-viewer "$SHARE/update-$1.jpg" > /dev/null 2>&1 &
    vp=$!
  else
    tty "\033c\n\n   %s\n" "$2"
  fi
}
finish() {      # finish SECONDS: leave the last card up for a moment, then hand the screen back
  sleep "$1"
  [ -n "$vp" ] && { kill "$vp" 2>/dev/null; wait "$vp" 2>/dev/null; }
  tty "\033c"
  rm -rf "$TMP"
  $SUDO cp "$LOG" /boot/reados-update.log 2>/dev/null
}
fetch() {      # fetch NAME: download $BASE/NAME to $TMP/NAME
  if command -v wget >/dev/null; then wget -q -t 2 -T 20 "$BASE/$1" -O "$TMP/$1" 2>> "$LOG"
  else curl -fsSL --retry 1 --max-time 40 "$BASE/$1" -o "$TMP/$1" 2>> "$LOG"; fi
}

: > "$LOG"
$SUDO chmod 666 /dev/tty1 2>/dev/null
tty "\033c"
show checking "checking for updates..."
cur="$(head -n1 "$SHARE/VERSION" 2>/dev/null | tr -d '\r\n ')"; cur="${cur:-0}"
echo "this card: $cur   source: $BASE" >> "$LOG"

# The console has no clock battery: a wrong date makes every secure download fail, so set the time first.
$SUDO timedatectl set-ntp 1 2>/dev/null
for _ in 1 2 3 4 5 6 7 8; do
  [ "$(timedatectl show -p NTPSynchronized --value 2>/dev/null)" = yes ] && break
  sleep 1
done

if ! fetch latest; then
  show offline "no connection. check wi-fi and try again."; finish 4; exit 1
fi
new="$(sed -n 1p "$TMP/latest" | tr -d '\r\n ')"
sum="$(sed -n 2p "$TMP/latest" | tr -d '\r\n ')"
echo "latest: $new" >> "$LOG"
if ! [[ "$new" =~ ^[0-9]+(\.[0-9]+){1,3}$ && "$sum" =~ ^[0-9a-f]{64}$ ]]; then
  show offline "no connection. check wi-fi and try again."; finish 4; exit 1
fi
if [ "$cur" = "$new" ] || [ "$(printf '%s\n%s\n' "$cur" "$new" | sort -V | tail -n1)" = "$cur" ]; then
  show current "up to date"; finish 3; exit 0
fi

show updating "updating. please keep it switched on."
if ! fetch update.sh || [ "$(sha256sum "$TMP/update.sh" | cut -d' ' -f1)" != "$sum" ]; then
  echo "update.sh missing or did not match its checksum" >> "$LOG"
  show failed "update did not finish. try again later."; finish 4; exit 1
fi
if $SUDO bash "$TMP/update.sh" "$cur" "$new" >> "$LOG" 2>&1; then
  echo "$new" | $SUDO tee "$SHARE/VERSION" > /dev/null
  show done "updated. restarting..."; finish 3
  # Restart the menu, not the whole console: a full reboot from here left the A10 mini on a black screen.
  # An update that needs more than this restarts what it changed itself.
  [ -n "$READOS_NO_REBOOT" ] || $SUDO systemd-run --no-block systemctl restart emulationstation
  exit 0
fi
echo "update.sh ended with an error" >> "$LOG"
show failed "update did not finish. try again later."; finish 4; exit 1
