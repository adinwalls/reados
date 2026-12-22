#!/bin/sh
# Puts readOS on a GKD 350H Ultra, or brings it up to date. Run on the handheld as root, over SSH:
#   curl -fsSL https://github.com/adinwalls/reados/releases/latest/download/readOS-gkd350h-install.sh | sh
# It does what the handheld's own "update" option does: it fetches the newest readOS for the GKD 350H Ultra
# from this repository's main branch, checks its checksum, runs it and records the version.
set -e
BASE="https://raw.githubusercontent.com/adinwalls/reados/main/updates/gkd350h"
[ "$(id -u)" = 0 ] || { echo "run this as root on the handheld"; exit 1; }
[ -d /storage/.config ] || { echo "this is not a GKD 350H Ultra with its own firmware (no /storage/.config)"; exit 1; }
D="$(mktemp -d)"
trap 'rm -rf "$D"' EXIT
curl -fsSL --retry 2 "$BASE/latest" -o "$D/latest" || { echo "no connection: check wi-fi and try again"; exit 1; }
NEW="$(sed -n 1p "$D/latest")"; WANT="$(sed -n 2p "$D/latest")"
curl -fsSL --retry 2 "$BASE/firmware" -o "$D/firmware" || true
HAVE="$(sed -n 's/^OS_VERSION="\{0,1\}\([^"]*\)"\{0,1\}$/\1/p' /etc/os-release)"
if [ -s "$D/firmware" ] && ! grep -qx "$HAVE" "$D/firmware"; then
  echo "note: firmware $HAVE is not tested with readOS (tested: $(grep -v '^#' "$D/firmware" | tr '\n' ' '))"
fi
curl -fsSL --retry 2 "$BASE/update.sh" -o "$D/update.sh"
echo "$WANT  $D/update.sh" | sha256sum -c - >/dev/null || { echo "download check failed: nothing was changed"; exit 1; }
OLD="$(head -n 1 /storage/.config/reados/VERSION 2>/dev/null || echo 0)"
echo "installing readOS $NEW (this handheld: $OLD)..."
/bin/sh "$D/update.sh" "$OLD" "$NEW" "$BASE"
mkdir -p /storage/.config/reados
echo "$NEW" > /storage/.config/reados/VERSION.new && mv /storage/.config/reados/VERSION.new /storage/.config/reados/VERSION
sync
echo "readOS $NEW is on. Restarting the menu..."
systemctl restart essway || echo "restart the handheld to finish"
