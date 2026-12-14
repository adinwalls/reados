#!/bin/bash
# Started by EmulationStation when a song is chosen in the "music" list.
sudo chmod 666 /dev/tty1
printf "\033c" > /dev/tty1
export SDL_VIDEO_EGL_DRIVER=libEGL.so
/usr/local/bin/darkmusic.py "$1" > /tmp/darkmusic.log 2>&1
sudo cp /tmp/darkmusic.log /boot/darkmusic.log 2>/dev/null
printf "\033c" > /dev/tty1
