#!/bin/sh
# readOS installer card for the GKD 350H Ultra: the part that runs on the handheld.
# Started as root by reados-card.service once the handheld's own firmware is up, with this card mounted at
# /run/reados-card. It runs the same update.sh the handheld's "update" option runs, but reads the files from
# the card instead of the internet, switches the card off as an installer (boot.scr is renamed), says on
# screen how it went and powers the handheld down. Everything it does is written to reados/install.log.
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
import ctypes, os, sys, time
sys.path.insert(0, os.environ.get("READOS_UI", "/storage/.config/reados/music"))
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

finish() {         # finish done|failed LINE1 LINE2
  # Everything the card is needed for happens first, so it does no harm if the card is pulled out while the
  # message is still on screen: the log is closed, boot.scr is renamed (the card is an installer once only)
  # and the card is unmounted. Then the message, then the handheld switches off.
  STAY=""
  if [ -e "$R/debug" ]; then                       # test cards only: keep what happened, and stay on
    journalctl -b --no-pager > "$R/journal.txt" 2>&1
    { ip addr; systemctl --no-pager status sshd sway reados-card; systemctl --no-pager --failed; } > "$R/state.txt" 2>&1
    grep -q stay "$R/debug" && STAY=1
  fi
  [ -e "$C/boot.scr" ] && mv "$C/boot.scr" "$C/boot.scr.$1"
  echo "==== $1"
  exec >/dev/null 2>&1
  sync
  cd /; umount "$C"
  [ -n "$NOTE" ] && say "check the firmware" "$NOTE" 8
  say "$2" "$3" 15
  [ -n "$STAY" ] && exit 0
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
if [ ! -d /storage/.config ] || [ -z "$NEW" ]; then
  echo "not a GKD 350H Ultra with its own firmware, or the card is incomplete"
  finish failed "readOS was not installed" "the card is incomplete. flash it again"
fi
if ! echo "$WANT  $R/update.sh" | sha256sum -c - >/dev/null; then
  echo "update.sh on the card is damaged: nothing was changed"
  finish failed "the card is damaged" "nothing was changed. flash it again"
fi

# Before the first install, keep a copy of the handheld's settings folder as it is now, on its built-in
# storage. The "remove readOS" card puts it back (ports/gkd350h/card/remove.sh). Never replaced by a later
# install, so it stays the copy from before readOS.
U=/storage/.reados-undo
if [ "$OLD" = 0 ] && [ ! -e "$U/config.tar.gz" ]; then
  mkdir -p "$U"
  if tar -czf "$U/config.tar.gz.part" -C /storage .config && mv "$U/config.tar.gz.part" "$U/config.tar.gz"; then
    printf 'settings folder before readOS %s, firmware %s, kept %s\n' "$NEW" "$HAVE" "$(date '+%Y-%m-%d %H:%M:%S')" > "$U/info.txt"
    echo "kept a copy of the settings from before readOS: $(du -h "$U/config.tar.gz" | cut -f1)"
  else
    rm -f "$U/config.tar.gz.part"
    echo "could not keep a copy of the settings from before readOS (free space: $(df -h /storage | tail -1))"
  fi
  sync
fi

# update.sh restarts readOS's services when it is done; here the handheld is switched off instead
S=/run/reados-shim; mkdir -p "$S"; printf '#!/bin/sh\nexit 0\n' > "$S/systemctl"; chmod 755 "$S/systemctl"
if PATH="$S:$PATH" /bin/sh "$R/update.sh" "$OLD" "$NEW" "file://$R"; then
  echo "$NEW" > /storage/.config/reados/VERSION.new && mv /storage/.config/reados/VERSION.new /storage/.config/reados/VERSION
  sync
  echo "readOS $NEW is on the handheld"
  finish done "readOS $NEW is installed" "when the screen goes off, take the card out"
fi
echo "update.sh failed"
finish failed "readOS was not installed" "see reados/install.log on the card"
