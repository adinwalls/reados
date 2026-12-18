#!/bin/bash
# The readOS update that the console's "Update" menu item downloads and runs.
#
# Runs as root on the console, with:  $1 = the version on the card   $2 = the version in updates/latest
# It must take a card from ANY older version to $2, so keep older steps and guard each one by version.
# End with exit 0 only when everything worked: the console then records $2 as its version and restarts.
# Any other exit code leaves the card's version alone, so the update is offered again next time.
# After editing this file, refresh the checksum on line 2 of updates/latest (see BUILDING.md).

# 0.1.0 is the first release: nothing to do for it.

# ---- 0.1.1: volume only on the volume buttons (Function + D-pad no longer changes it) ----
# Safe to run again: each part is written whole, and darkkeys.py is edited only if not yet edited.
set -e
install -d -m 755 /usr/local/lib/reados/ogage-bin /etc/systemd/system/ogage.service.d
cat > /usr/local/lib/reados/ogage-bin/amixer <<'READOS_EOF'
#!/bin/sh
# readOS: volume belongs to the volume buttons only.
# ogage (dArkOS's shortcut listener) changes volume through "amixer", also for its Function + D-pad
# shortcut. ogage finds this file first (see ogage.service.d/10-reados.conf). While Function is held,
# darkkeys keeps /run/reados-fn-held in place and the change is dropped; otherwise it goes through.
[ -e /run/reados-fn-held ] && exit 0
exec /usr/bin/amixer "$@"
READOS_EOF
chmod 755 /usr/local/lib/reados/ogage-bin/amixer
cat > /etc/systemd/system/ogage.service.d/10-reados.conf <<'READOS_EOF'
# readOS: ogage's volume changes go through a small filter, so Function + D-pad no longer changes volume.
[Service]
Environment=PATH=/usr/local/lib/reados/ogage-bin:/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
READOS_EOF
cat > /tmp/reados-dk-patch.py <<'READOS_EOF'
# exact-text edits to darkkeys.py: keep /run/reados-fn-held in place while Function is held
import sys
p = sys.argv[1]
s = open(p, encoding="utf-8").read()
if "FN_HELD_FLAG" in s:
    sys.exit(0)
edits = [
('''def main():
    load_conf()
''', '''FN_HELD_FLAG = "/run/reados-fn-held"    # while it exists, ogage's volume changes are dropped (ogage-bin/amixer)

def fn_held(down):
    try:
        if down:
            open(FN_HELD_FLAG, "w").close()
        elif os.path.exists(FN_HELD_FLAG):
            os.unlink(FN_HELD_FLAG)
    except OSError as ex:
        log(f"could not update {FN_HELD_FLAG}: {ex}")

def main():
    load_conf()
    fn_held(False)
'''),
('''                    if ev.value == 1:
                        fn_down, fn_dirty, fn_fired = time.monotonic(), False, False
                    elif ev.value == 0 and fn_down is not None:
''', '''                    if ev.value == 1:
                        fn_down, fn_dirty, fn_fired = time.monotonic(), False, False
                        fn_held(True)
                    elif ev.value == 0:
                        fn_held(False)
                    if ev.value == 0 and fn_down is not None:
'''),
]
for a, b in edits:
    assert s.count(a) == 1, a
    s = s.replace(a, b)
open(p + ".new", "w", encoding="utf-8").write(s)
import os; os.chmod(p + ".new", 0o755); os.replace(p + ".new", p)
READOS_EOF
cp -p /usr/local/bin/darkkeys.py /tmp/reados-darkkeys-check.py
python3 /tmp/reados-dk-patch.py /tmp/reados-darkkeys-check.py      # try on a copy first
python3 -m py_compile /tmp/reados-darkkeys-check.py
install -m 755 /tmp/reados-darkkeys-check.py /usr/local/bin/darkkeys.py.new
mv /usr/local/bin/darkkeys.py.new /usr/local/bin/darkkeys.py
rm -f /tmp/reados-dk-patch.py /tmp/reados-darkkeys-check.py
sync
systemctl daemon-reload
systemctl restart darkkeys.service
systemctl restart ogage.service

exit 0
