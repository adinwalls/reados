#!/bin/bash
# Started by EmulationStation when a book is chosen in the "books" list.
sudo chmod 666 /dev/tty1
printf "\033c" > /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
theme="$(grep -oP 'name="ThemeSet" value="\K[^"]*' /home/ark/.emulationstation/es_settings.cfg 2>/dev/null)"
case "$theme" in          # paper, letters, quiet letters: the same values as tools/build_theme.py
  Ink)      colours=0B0B0C,F5F5F2,8C8C88 ;;
  Teal)     colours=0A3A3D,F6F1DC,7FB7B1 ;;
  Midnight) colours=0E1630,EEF1FA,8D97B8 ;;
  Plum)     colours=2A1230,FFE9DC,B792B0 ;;
  Sage)     colours=E4EADF,1F2A22,6B7A6E ;;
  *)        theme=Paper; colours=ECE9E1,111111,6E6E6E ;;
esac
export READER_COLOURS="$colours"
export READER_FONTS=/usr/local/share/darkos-minimal/fonts
export READER_UI_FONTS="/etc/emulationstation/themes/$theme/assets"
export READER_STATE=/home/ark/.config/.reados-reader.json
/usr/local/bin/darkreader.py "$1" > /tmp/darkreader.log 2>&1
sudo cp /tmp/darkreader.log /boot/darkreader.log 2>/dev/null
printf "\033c" > /dev/tty1
