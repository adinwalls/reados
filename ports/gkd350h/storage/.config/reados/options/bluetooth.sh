#!/bin/sh
# readOS: the "bluetooth" item in the options list.
. /etc/profile
export HOME=/storage XDG_RUNTIME_DIR=/run/0-runtime-dir WAYLAND_DISPLAY=wayland-1 SDL_VIDEODRIVER=wayland
export DARKWIFI_THEMES=/storage/.config/reados/themes DARKWIFI_SHARE=/storage/.config/reados
sock=$(ls /run/0-runtime-dir/sway-ipc.*.sock 2>/dev/null | head -1)
[ -n "$sock" ] && swaymsg -s "$sock" '[app_id="emulationstation"] fullscreen disable' >/dev/null 2>&1
exec python3 /storage/.config/reados/reados-bluetooth.py
