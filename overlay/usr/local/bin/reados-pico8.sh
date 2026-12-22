#!/bin/bash
# readOS: what the PICO-8 list starts. Usage: reados-pico8.sh <emulator> <file>
#   "How to set up PICO-8.txt"  opens in the reader
#   "Splore"                    starts Splore, PICO-8's own game browser; without the owner's copy of
#                               PICO-8 on the card it opens the guide instead of an error
#   anything else               goes to the stock launcher unchanged
emu="$1"; rom="$2"
base="$(basename -- "$rom")"; low="${base,,}"
carts="$(dirname -- "$rom")"; home="$(dirname -- "$carts")"
guide="$carts/How to set up PICO-8.txt"
[ -f "$guide" ] || guide=/usr/local/share/darkos-minimal/pico8-guide.txt
case "$low" in
  *.txt)
    exec /usr/local/bin/darkreader.sh "$rom" ;;
  splore.p8)
    have=""
    { [ -f "$home/pico8_64" ] || [ -f "$home/pico8_dyn" ]; } && [ -f "$home/pico8.dat" ] && have=1
    [ -n "$(find "$home" -maxdepth 1 -iname '*raspi.zip' 2>/dev/null | head -1)" ] && have=1   # the stock launcher unpacks it
    [ -n "$have" ] || exec /usr/local/bin/darkreader.sh "$guide"
    case "$emu" in float-scaled|pixel-perfect|full-screen) ;; *) emu=pixel-perfect ;; esac   # the stand-in player has no Splore
    exec /usr/local/bin/pico8.sh "$emu" "$carts/zzzsplore.p8" ;;    # the name the stock launcher knows Splore by
esac
exec /usr/local/bin/pico8.sh "$@"
