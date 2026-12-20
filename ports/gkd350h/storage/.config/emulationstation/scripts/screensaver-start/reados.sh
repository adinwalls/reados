#!/bin/sh
# readOS: the menu's screen saver turns the whole screen black.  Tell the battery indicator, which is a
# window of its own on top of the menu, so that it goes away with it and comes back after.
touch /tmp/reados-saver
kill -USR1 "$(cat /tmp/reados-battery.pid 2>/dev/null)" 2>/dev/null
exit 0
