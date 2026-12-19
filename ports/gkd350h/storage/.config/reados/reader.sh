#!/bin/sh
# readOS: opens a book from the "books" list in the reader.
export HOME=/storage XDG_RUNTIME_DIR=/run/0-runtime-dir WAYLAND_DISPLAY=wayland-1 SDL_VIDEODRIVER=wayland
export READER_FONTS=/storage/.config/reados/fonts
export READER_UI_FONTS=/storage/.config/emulationstation/themes/readOS-Paper/assets
export READER_STATE=/storage/.config/reados/reader.json
export READER_COLOURS=$(python3 /storage/.config/reados/reados-theme.py --colours 2>/dev/null || echo ECE9E1,111111,6E6E6E)
# After a game the list menu is a full-screen window, and a new window then stays hidden behind its
# last picture (the same fault the recents screen had). Put the menu back to how it is before a game.
sock=$(ls /run/0-runtime-dir/sway-ipc.*.sock 2>/dev/null | head -1)
[ -n "$sock" ] && swaymsg -s "$sock" '[app_id="emulationstation"] fullscreen disable' >/dev/null 2>&1
python3 /storage/.config/reados/reados-reader.py "$1" > /storage/.config/reados/reader.log 2>&1
