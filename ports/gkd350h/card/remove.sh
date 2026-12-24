#!/bin/sh
# "Remove readOS" card for the GKD 350H Ultra: the part that runs on the handheld (make_card.py --remove puts
# it on the card as reados/install.sh). Started the same way as the installer.
# If the installer card kept a copy of the settings folder from before readOS (/storage/.reados-undo), that
# copy is put back whole. If not (readOS was installed over SSH, or by an early test card), readOS's own
# files are taken off and the firmware's themes are put back where they were; settings readOS changed stay.
# Games, saves on the games card and the firmware itself are not touched. Written to reados/install.log.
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

echo "removing readOS $(head -n 1 /storage/.config/reados/VERSION 2>/dev/null || echo '(none found)')"
NOTE=""
U=/storage/.reados-undo
T=/storage/.config/emulationstation/themes
# the screen needs readOS's own fonts, which are about to go: keep a copy in memory for the last message
K=/run/reados-keep; mkdir -p "$K/themes"
cp -r /storage/.config/reados/fonts "$K/" 2>/dev/null
cp -rL /storage/.config/reados/themes/Paper "$K/themes/" 2>/dev/null
export DARKWIFI_THEMES="$K/themes" DARKWIFI_SHARE="$K"
cp -r /storage/.config/reados/music "$K/" 2>/dev/null
export READOS_UI="$K/music"

if [ ! -d /storage/.config/reados ] && [ ! -e "$U/config.tar.gz" ]; then
  echo "readOS is not on this handheld"
  finish done "readOS is not on this handheld" "nothing was changed"
fi

if [ -e "$U/config.tar.gz" ] && tar -tzf "$U/config.tar.gz" >/dev/null 2>&1; then
  cat "$U/info.txt" 2>/dev/null
  rm -rf /storage/.config.reados-removing
  mv /storage/.config /storage/.config.reados-removing
  if tar -xzf "$U/config.tar.gz" -C /storage; then
    rm -rf /storage/.config.reados-removing "$U"
    sync
    echo "the settings folder from before readOS is back"
    finish done "readOS is removed" "when the screen goes off, take the card out"
  fi
  rm -rf /storage/.config; mv /storage/.config.reados-removing /storage/.config; sync
  echo "could not put the kept settings back: nothing was changed"
  finish failed "readOS was not removed" "see reados/install.log on the card"
fi

echo "no copy of the settings from before readOS: taking readOS's own files off"
# the stock menu's and RetroArch's settings that readOS keeps its own way, back to what they were
python3 "$R/unset.py" || echo "some settings could not be put back"
for d in /storage/.config/reados/stock-themes/*; do          # the firmware's themes, back where they were
  [ -e "$d" ] && [ ! -e "$T/$(basename "$d")" ] && mv "$d" "$T/"
done
rm -rf "$T"/readOS-* /storage/.config/reados
for unit in reados-power reados-recents reados-dim reados-battery; do
  rm -f "/storage/.config/system.d/$unit.service" "/storage/.config/system.d/multi-user.target.wants/$unit.service"
done
rm -f /storage/.config/system.d/essway.service.d/10-reados.conf; rmdir /storage/.config/system.d/essway.service.d 2>/dev/null
rm -f /storage/.config/autostart/050-reados-tidy /storage/.config/autostart/055-reados-guides /storage/.config/autostart/060-reados-usb
rm -f "/storage/roms/pico-8/How to set up PICO-8.txt" "/storage/games-internal/roms/pico-8/How to set up PICO-8.txt"
rm -f /storage/.config/emulationstation/scripts/*/reados.sh /storage/.config/logind.conf.d/50-reados.conf
sync
echo "readOS's files are off the handheld"
finish done "readOS is removed" "when the screen goes off, take the card out"
