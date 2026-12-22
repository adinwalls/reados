#!/bin/bash
# readOS recents: started by darkkeys.py (as root, in its own systemd unit) when Function is held on the lists.
# The menu holds the display, so it is stopped while the recents screen shows and started again afterwards.
# If a game was chosen, darkrecents.py has written it to darkresume.cmd and the menu's start-up script
# (darkboot.sh) starts it before the menu, exactly as it does after power-off.
LOG=/tmp/darkrecents.log
echo "$(date '+%F %T') recents: open" > "$LOG"
systemctl stop emulationstation
chmod 666 /dev/tty1
printf "\033c" > /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
/usr/local/bin/darkrecents.py >> "$LOG" 2>&1
echo "$(date '+%F %T') recents: closed ($?)" >> "$LOG"
printf "\033c" > /dev/tty1
systemctl start emulationstation
cp "$LOG" /boot/darkrecents.log 2>/dev/null
exit 0
