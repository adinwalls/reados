#!/bin/sh
# readOS update for the GKD350H Ultra. Run by the handheld's updater as root:  update.sh OLD NEW BASE-URL
# It puts every readOS file for version 0.1.7 in place, whatever older version the handheld has.
# It must end with exit 0 only if everything worked. Built by ports/gkd350h/tools/make_update.sh: do not edit by hand.
set -e
BASE="$3"
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
curl -fsSL --retry 2 --max-time 300 "$BASE/files/readOS-gkd350h-0.1.7.tar.gz" -o "$D/files.tar.gz"
echo "0c8a9ad4dfac4bf8c542fecf43c3bb6c51b83e4bcb088653b81a77f72cc39ced  $D/files.tar.gz" | sha256sum -c - >/dev/null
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
