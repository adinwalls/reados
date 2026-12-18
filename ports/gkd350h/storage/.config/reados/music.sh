#!/bin/sh
# readOS: plays the song picked in the "music" list, and the rest of its folder after it.
. /etc/profile
export HOME=/storage XDG_RUNTIME_DIR=/run/0-runtime-dir WAYLAND_DISPLAY=wayland-1 SDL_VIDEODRIVER=wayland
export DARKWIFI_THEMES=/storage/.config/reados/themes        # holds "Paper", a link to the readOS-Paper theme
export DARKWIFI_SHARE=/storage/.config/reados                # its fonts folder has Lora SemiBold
sock=$(ls /run/0-runtime-dir/sway-ipc.*.sock 2>/dev/null | head -1)
[ -n "$sock" ] && swaymsg -s "$sock" '[app_id="emulationstation"] fullscreen disable' >/dev/null 2>&1
python3 /storage/.config/reados/music/darkmusic.py "$1" > /storage/.config/reados/music.log 2>&1
