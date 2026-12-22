#!/bin/bash
# readOS recents: started by darkkeys.py (as root, in its own systemd unit) when Function is held on the lists.
# The menu holds the display, so it is stopped while the recents screen shows and started again afterwards.
# If a game was chosen, darkrecents.py has written it to darkresume.cmd and the menu's start-up script
# (darkboot.sh) starts it before the menu, exactly as it does after power-off.
# Power-off stops this unit first (darkoff.sh), so the two screens never draw over each other.
LOG=/tmp/darkrecents.log
echo "$(date '+%F %T.%3N') recents: open" > "$LOG"
chmod 666 /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
# Start Python now and let it read the list while the menu is closing: it opens its window once the menu is gone.
/usr/local/bin/darkrecents.py --after-menu >> "$LOG" 2>&1 &
pid=$!
systemctl stop emulationstation
echo "$(date '+%F %T.%3N') recents: menu stopped" >> "$LOG"
wait "$pid"
echo "$(date '+%F %T.%3N') recents: closed ($?)" >> "$LOG"
printf "\033c" > /dev/tty1
touch /tmp/reados-quick-start && chown ark:ark /tmp/reados-quick-start    # darkboot.sh: no name tidying this time
systemctl start emulationstation
cp "$LOG" /boot/darkrecents.log 2>/dev/null
exit 0
