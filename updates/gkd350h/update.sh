#!/bin/sh
# readOS update for the GKD350H Ultra. Run by the handheld's updater as root:  update.sh OLD NEW BASE-URL
# It puts every readOS file for version 0.1.9 in place, whatever older version the handheld has.
# It must end with exit 0 only if everything worked. Built by ports/gkd350h/tools/make_update.sh: do not edit by hand.
set -e
BASE="$3"
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
# The download carries on from where it stopped: after a drop in the connection, and after an update that ran
# out of time, so slow Wi-Fi gets there in the end. What has arrived is kept in K until the whole file is
# there and matches its checksum. The time allowed comes from the updater (13 minutes with an older one).
K="${READOS_UPDATE_KEEP:-/storage/.cache/reados-update}"
PART="$K/readOS-gkd350h-0.1.9.tar.gz.part"
mkdir -p "$K"
for o in "$K"/*.part; do [ "$o" = "$PART" ] || rm -f "$o"; done      # an older version's half download
whole() { [ -f "$PART" ] && [ "$(sha256sum "$PART" | cut -d' ' -f1)" = "1f4edad5b8402d47bfa966b5c3e8606d15de8e3c6da38ebe5a63e6d64e38e6c6" ]; }
END=$(( $(date +%s) + ${READOS_UPDATE_SECONDS:-780} ))
tries=0; refused=0
until whole; do
  left=$(( END - $(date +%s) ))
  tries=$(( tries + 1 ))
  if [ "$left" -lt 10 ] || [ "$tries" -gt 60 ] || [ "$refused" -gt 2 ]; then
    echo "download not finished: $(wc -c 2>/dev/null < "$PART" || echo 0) bytes so far, kept for the next try"
    exit 1
  fi
  rc=0
  curl -fsSL -C - --connect-timeout 20 --speed-limit 200 --speed-time 60 --max-time "$left" \
       "$BASE/files/readOS-gkd350h-0.1.9.tar.gz" -o "$PART" || rc=$?
  case "$rc" in
    0) whole || rm -f "$PART" ;;                 # all there but wrong: start again
    22|33|36) rm -f "$PART"; refused=$(( refused + 1 )); sleep 3 ;;         # the server would not carry on from here: start again
    *) sleep 3 ;;                                # dropped or stalled: carry on from what has arrived
  esac
done
mv "$PART" "$D/files.tar.gz"
mkdir "$D/x"
tar -xzf "$D/files.tar.gz" -C "$D/x"
for f in "$D"/x/config/reados/*.py "$D"/x/config/reados/music/*.py; do python3 -m py_compile "$f"; done      # refuse a broken download
find "$D/x" -name __pycache__ -prune -exec rm -rf {} +
cp -r "$D"/x/config/. /storage/.config/
chmod 755 /storage/.config/reados/*.py /storage/.config/reados/*.sh /storage/.config/reados/options/*.sh /storage/.config/autostart/*
chmod 755 /storage/.config/emulationstation/scripts/*/reados.sh
# The five PICO-8 games the handheld ships with on its built-in storage are taken off: readOS comes with no
# games. Each is removed only if it is exactly the shipped file (by checksum), with its picture; anything the
# owner added, or changed, stays.
P=/storage/games-internal/roms/pico-8
if [ -d "$P" ]; then
  while read -r sum name; do
    f="$P/$name.png"
    if [ -f "$f" ] && [ "$(sha256sum "$f" | cut -d' ' -f1)" = "$sum" ]; then
      rm -f "$f" "$P/images/$name.png"
      if [ "$name" = "194-8" ]; then rm -f "$P/cdata/djn_194_8.p8d.txt"; fi
    fi
  done <<'SHIPPED'
408b58599199cf12c9a7f5ed2f57e4b56d70978e0b62ae1d5fd61a1f50de9dd6 194-8
7602c57ccab25b194a656ce38cef787415fa4b915cb7120d6faf1f8bdabfd339 Breakout
36b6060cea27f9b94156721ac22c52cb7a3eff65531d8abb860dcfee022d3b6b Galaga
492b27ea05071996dd6019b70980b412e07880b0f2f93e46f2d9cb4488d96eab Tetris
15b1f2639c8dd237ddb1176b1d9f311bb960082b780668e14c0f1d0fd8f8d96d Jump Celes
SHIPPED
  rmdir "$P/images" "$P/cdata" 2>/dev/null || true
fi
/bin/sh /storage/.config/autostart/055-reados-guides || true      # the PICO-8 guide, where the game folders are now
mkdir -p /storage/.config/reados/themes /storage/.config/system.d/multi-user.target.wants
for t in Paper Ink Teal Midnight Plum Sage; do
  ln -sfn "/storage/.config/emulationstation/themes/readOS-$t" "/storage/.config/reados/themes/$t"
done
# the handheld's own themes are moved out of the menu's reach (kept, not deleted): readOS has its own six
mkdir -p /storage/.config/reados/stock-themes
for d in /storage/.config/emulationstation/themes/*; do
  n="$(basename "$d")"
  case "$n" in readOS-*) continue ;; esac
  if [ -e "$d" ] || [ -L "$d" ]; then
    if [ -e "/storage/.config/reados/stock-themes/$n" ]; then rm -rf "$d"; else mv "$d" /storage/.config/reados/stock-themes/; fi
  fi
done
for unit in reados-power reados-recents reados-dim reados-battery; do
  ln -sf "../$unit.service" "/storage/.config/system.d/multi-user.target.wants/$unit.service"
done
sync
systemctl daemon-reload
systemctl restart reados-recents.service
systemctl restart reados-dim.service
systemctl restart reados-battery.service
systemctl restart reados-power.service
exit 0
