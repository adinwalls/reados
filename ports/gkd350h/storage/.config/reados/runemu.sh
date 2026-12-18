#!/bin/bash
# readOS game launcher for the GKD350H Ultra.
#
# The stock menu starts a game with "-autosave 0" unless an automatic save already exists, and the stock
# launcher reads that as "do not save on exit either".  So the first automatic save is never made and a
# game never resumes.  This passes "-autosave 1" instead, then hands over to the stock launcher.
# Systems where the stock firmware turns automatic saves off on purpose are left alone.

# A text file in a game folder is a guide (for example "How to set up PICO-8"): show it, do not run it.
case "$1" in
  *.txt) exec /usr/bin/text_viewer -w -f 40 -t "$(basename "$1" .txt)" "$1" ;;
esac

# Note the game for the recents screen (Home on the main list): time, system, file.
system=""
for a in "$@"; do
  case "$a" in -P*) system="${a#-P}" ;; esac
done
case "$1" in
  /storage/roms/*)
    case "$system" in
      ""|tools|music|mplayer|ports) ;;
      *) printf '%s\t%s\t%s\n' "$(date +%s)" "$system" "$1" >> /storage/.config/reados/recent.tsv ;;
    esac ;;
esac

for a in "$@"; do
  case "$a" in
    -Parcade|-Pmame) exec /usr/bin/runemu.sh "$@" ;;
  esac
done
args=()
for a in "$@"; do
  args+=("${a//-autosave 0/-autosave 1}")
done
exec /usr/bin/runemu.sh "${args[@]}"
