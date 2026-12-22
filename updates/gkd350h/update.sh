#!/bin/sh
# readOS update for the GKD350H Ultra. Run by the handheld's updater as root:  update.sh OLD NEW BASE-URL
# It puts every readOS file for version 0.1.6 in place, whatever older version the handheld has.
# It must end with exit 0 only if everything worked. Built by ports/gkd350h/tools/make_update.sh: do not edit by hand.
set -e
BASE="$3"
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
curl -fsSL --retry 2 --max-time 300 "$BASE/files/readOS-gkd350h-0.1.6.tar.gz" -o "$D/files.tar.gz"
echo "83dba6c7863dcec233e219d90de8339ed7127d8b109b1d2611fa09804aa4800f  $D/files.tar.gz" | sha256sum -c - >/dev/null
mkdir "$D/x"
tar -xzf "$D/files.tar.gz" -C "$D/x"
for f in "$D"/x/config/reados/*.py "$D"/x/config/reados/music/*.py; do python3 -m py_compile "$f"; done      # refuse a broken download
find "$D/x" -name __pycache__ -prune -exec rm -rf {} +
cp -r "$D"/x/config/. /storage/.config/
chmod 755 /storage/.config/reados/*.py /storage/.config/reados/*.sh /storage/.config/reados/options/*.sh /storage/.config/autostart/*
chmod 755 /storage/.config/emulationstation/scripts/*/reados.sh
if [ -d /storage/roms/pico-8 ]; then cp "$D"/x/roms/pico-8/* /storage/roms/pico-8/; fi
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
