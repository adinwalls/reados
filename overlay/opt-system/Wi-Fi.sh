#!/bin/bash
# readOS Wi-Fi screen. If it cannot start, fall back to the dArkOS tool so Wi-Fi is never out of reach.
sudo chmod 666 /dev/tty1
printf "\033c" > /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
/usr/local/bin/darkwifi.py > /tmp/darkwifi.log 2>&1
rc=$?
sudo cp /tmp/darkwifi.log /boot/darkwifi.log 2>/dev/null
if [ "$rc" -ne 0 ] && [ -x "/opt/system/.hidden/Wifi.sh" ]; then
  /opt/system/.hidden/Wifi.sh
fi
printf "\033c" > /dev/tty1
