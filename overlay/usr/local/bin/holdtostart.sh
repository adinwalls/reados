#!/bin/bash
# EXPERIMENTAL hold-to-start. The PMIC powers on at any press, so this can only power straight
# back off when the power key is no longer held at this point in boot. It is disabled unless a
# file named "holdstart" exists on the boot partition (the small FAT drive visible from a PC).
[ -e /boot/holdstart ] || exit 0
held() {  # evtest --query exits 10 when the key is currently pressed
  for dev in /dev/input/event*; do
    evtest --query "$dev" EV_KEY KEY_POWER >/dev/null 2>&1
    [ $? -eq 10 ] && return 0
  done
  return 1
}
held && exit 0
sleep 0.5
held && exit 0
systemctl poweroff
