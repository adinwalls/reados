#!/bin/sh
# readOS: the "indie games" item in the options list: the owner's own itch.io games for Game Boy,
# Game Boy Color and Game Boy Advance (see music/darkgames.py).
. /etc/profile
export HOME=/storage XDG_RUNTIME_DIR=/run/0-runtime-dir WAYLAND_DISPLAY=wayland-1 SDL_VIDEODRIVER=wayland
export DARKWIFI_THEMES=/storage/.config/reados/themes DARKWIFI_SHARE=/storage/.config/reados
export GAMES_ROMS=/storage/roms GAMES_STATE=/storage/.config/reados/games
# new games show in the lists straight away
export GAMES_DONE='curl -s -m 20 http://localhost:1234/reloadgames >/dev/null 2>&1'
sock=$(ls /run/0-runtime-dir/sway-ipc.*.sock 2>/dev/null | head -1)
[ -n "$sock" ] && swaymsg -s "$sock" '[app_id="emulationstation"] fullscreen disable' >/dev/null 2>&1
exec python3 /storage/.config/reados/music/darkgames.py
