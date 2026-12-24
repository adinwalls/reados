#!/bin/sh
# readOS installer card for the GKD 350H Ultra: the part that runs on the handheld.
# Started as root by reados-card.service once the handheld's own firmware is up, with this card mounted at
# /run/reados-card. It runs the same update.sh the handheld's "update" option runs, but reads the files from
# the card instead of the internet, then says so on screen, switches the card off as an installer
# (boot.scr is renamed) and powers the handheld down. Everything it does is written to reados/install.log.
C=/run/reados-card
R="$C/reados"
exec >>"$R/install.log" 2>&1
echo "==== readOS card installer: $(date '+%Y-%m-%d %H:%M:%S')"
. /etc/profile 2>/dev/null
export HOME=/storage
export XDG_RUNTIME_DIR="${XDG_RUNTIME_DIR:-/var/run/0-runtime-dir}"
export WAYLAND_DISPLAY="${WAYLAND_DISPLAY:-wayland-1}"
export SDL_VIDEODRIVER="${SDL_VIDEODRIVER:-wayland}"
export MALI_WAYLAND_AFBC=0
export DARKWIFI_THEMES=/storage/.config/reados/themes DARKWIFI_SHARE=/storage/.config/reados      # where readOS's screens find their fonts

say() {            # say LINE1 LINE2 SECONDS: a readOS screen, once readOS's own files are on the handheld
  n=0
  while [ ! -S "$XDG_RUNTIME_DIR/$WAYLAND_DISPLAY" ] && [ $n -lt 40 ]; do sleep 0.5; n=$((n + 1)); done
  if [ -z "$SHOWN" ]; then sleep 3; SHOWN=1; fi    # the display takes a few seconds more to show a picture
  python3 - "$1" "$2" "$3" <<'PYEOF' || echo "no screen for: $1 / $2"
import ctypes, sys, time
sys.path.insert(0, "/storage/.config/reados/music")
import darkwifi as ui
theme = ui.theme_name()
ui.find_fonts(theme)
s = ui.Screen(ui.PALETTES[theme])
end = time.monotonic() + float(sys.argv[3])
ev = (ctypes.c_uint8 * 64)()
while time.monotonic() < end:                      # drawn repeatedly: the first frames can be dropped
    s.begin()
    s.text("readOS", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
    s.text(sys.argv[1], s.w * 0.08, s.h * 0.40, "bold", 0.07, "fg", max_w=int(s.w * 0.84))
    s.text(sys.argv[2], s.w * 0.08, s.h * 0.50, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
    s.end()
    while s.sdl.SDL_PollEvent(ev):
        pass
    time.sleep(0.1)
s.close()
PYEOF
}

finish() {         # finish done|failed
  if [ -e "$R/debug" ]; then                       # test cards only: keep what happened, and stay on
    journalctl -b --no-pager > "$R/journal.txt" 2>&1
    { ip addr; systemctl --no-pager status sshd sway reados-card; systemctl --no-pager --failed; } > "$R/state.txt" 2>&1
  fi
  [ -e "$C/boot.scr" ] && mv "$C/boot.scr" "$C/boot.scr.$1"
  echo "==== $1"
  sync
  if [ -e "$R/debug" ] && grep -q stay "$R/debug"; then exit 0; fi
  cd /; umount "$C"
  systemctl poweroff
  exit 0
}

HAVE="$(sed -n 's/^OS_VERSION="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' /etc/os-release)"
NEW="$(sed -n 1p "$R/latest")"; WANT="$(sed -n 2p "$R/latest")"
OLD="$(head -n 1 /storage/.config/reados/VERSION 2>/dev/null || echo 0)"
echo "firmware $HAVE   readOS on the handheld: $OLD   on the card: $NEW"
NOTE=""
if ! grep -qx "$HAVE" "$R/firmware"; then
  NOTE="firmware $HAVE is not tested with readOS"; echo "note: $NOTE"
fi
if [ ! -d /storage/.config ] || [ -z "$NEW" ]; then echo "not a GKD 350H Ultra with its own firmware, or the card is incomplete"; finish failed; fi
if ! echo "$WANT  $R/update.sh" | sha256sum -c - >/dev/null; then
  echo "update.sh on the card is damaged: nothing was changed"
  say "the card is damaged" "nothing was changed. flash it again" 15
  finish failed
fi

# update.sh restarts readOS's services when it is done; here the handheld is switched off instead
S=/run/reados-shim; mkdir -p "$S"; printf '#!/bin/sh\nexit 0\n' > "$S/systemctl"; chmod 755 "$S/systemctl"
if PATH="$S:$PATH" /bin/sh "$R/update.sh" "$OLD" "$NEW" "file://$R"; then
  echo "$NEW" > /storage/.config/reados/VERSION.new && mv /storage/.config/reados/VERSION.new /storage/.config/reados/VERSION
  sync
  echo "readOS $NEW is on the handheld"
  [ -n "$NOTE" ] && say "check the firmware" "$NOTE" 8
  say "readOS $NEW is installed" "take the card out, then press power" 15
  finish done
fi
echo "update.sh failed"
say "readOS was not installed" "see reados/install.log on the card" 15
finish failed
