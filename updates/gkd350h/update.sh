#!/bin/sh
# readOS update for the GKD350H Ultra. Run by the handheld's updater as root:  update.sh OLD NEW BASE-URL
# It puts every readOS file for version 0.1.1 in place, whatever older version the handheld has.
# It must end with exit 0 only if everything worked. Built by ports/gkd350h/tools/make_update.sh: do not edit by hand.
set -e
BASE="$3"
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
curl -fsSL --retry 2 --max-time 300 "$BASE/files/readOS-gkd350h-0.1.1.tar.gz" -o "$D/files.tar.gz"
echo "b945e2123f71d9cef9be325d82dff6c15318b86238085fac0eee7877847fa0b5  $D/files.tar.gz" | sha256sum -c - >/dev/null
mkdir "$D/x"
tar -xzf "$D/files.tar.gz" -C "$D/x"
for f in "$D"/x/config/reados/*.py "$D"/x/config/reados/music/*.py; do python3 -m py_compile "$f"; done      # refuse a broken download
find "$D/x" -name __pycache__ -prune -exec rm -rf {} +
cp -r "$D"/x/config/. /storage/.config/
chmod 755 /storage/.config/reados/*.py /storage/.config/reados/*.sh /storage/.config/reados/options/*.sh /storage/.config/autostart/*
if [ -d /storage/roms/pico-8 ]; then cp "$D"/x/roms/pico-8/* /storage/roms/pico-8/; fi
mkdir -p /storage/.config/reados/themes /storage/.config/system.d/multi-user.target.wants
ln -sfn /storage/.config/emulationstation/themes/readOS-Paper /storage/.config/reados/themes/Paper
for unit in reados-power reados-recents; do
  ln -sf "../$unit.service" "/storage/.config/system.d/multi-user.target.wants/$unit.service"
done
sync
systemctl daemon-reload
systemctl restart reados-recents.service
systemctl restart reados-power.service
exit 0
