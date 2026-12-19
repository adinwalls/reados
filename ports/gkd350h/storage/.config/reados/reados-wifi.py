#!/usr/bin/env python3
"""readOS Wi-Fi screen for the GKD350H Ultra: the "wi-fi" item in the options list.

The screen itself is the A10 mini's (music/darkwifi.py): pick a network, type the password, forget it,
turn Wi-Fi on or off.  Only the network side differs.  This firmware keeps ONE network: its name and
password live in the firmware's settings (wifi.ssid, wifi.key), and its own tool "wifictl" turns them
into a ConnMan profile, also at every power-on.  This file drives that same tool, so what is set here
is exactly what the firmware expects to find.

Test hooks are darkwifi's (DARKWIFI_MOCK=1 and so on).
"""
import os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "music"))
import darkwifi as ui

LOG = os.path.join(HERE, "wifi.log")


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def run(args, timeout=45):
    try:
        p = subprocess.run(args, capture_output=True, text=True, timeout=timeout)
        return p.returncode, (p.stdout or "") + (p.stderr or "")
    except Exception as ex:
        return 1, str(ex)


def setting(key, value=None):
    """Read or write one of the firmware's settings, through its own shell functions."""
    if value is None:
        return run(["/bin/bash", "-c", '. /etc/profile; get_setting "$1"', "x", key])[1].strip()
    run(["/bin/bash", "-c", '. /etc/profile; set_setting "$1" "$2"', "x", key, value])


def services():
    """[(name, service id, connected)] as ConnMan lists them: strongest first, hidden networks left out."""
    out = []
    for line in run(["connmanctl", "services"])[1].splitlines():
        m = re.match(r"^(.{3}) (.*?)\s+(wifi_[0-9a-f]+_([0-9a-f]*)_managed_\w+)\s*$", line)
        if not m or not m.group(4):
            continue
        try:
            name = bytes.fromhex(m.group(4)).decode("utf-8", "replace")     # the id spells the name exactly
        except ValueError:
            name = m.group(2).strip()
        out.append((name, m.group(3), "O" in m.group(1) or "R" in m.group(1)))
    return out


def strength(service):
    m = re.search(r"Strength = (\d+)", run(["connmanctl", "services", service], 10)[1])
    return int(m.group(1)) if m else 0


def wait_connected(ssid, seconds):
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        if any(name == ssid and on for name, _, on in services()):
            return True
        time.sleep(1.5)
    return False


class Net:
    """The same five calls darkwifi's own Net has, done the GKD firmware's way."""

    @staticmethod
    def is_on():
        tech = run(["connmanctl", "technologies"])[1]
        m = re.search(r"/technology/wifi\b.*?Powered = (\w+)", tech, re.S)
        return bool(m and m.group(1) == "True")

    @staticmethod
    def set_on(on):
        log("wi-fi " + ("on" if on else "off"))
        if on:
            run(["rfkill", "unblock", "wifi"])
            run(["wifictl", "enable"], 60)
            time.sleep(4)
        else:
            ssid, key = setting("wifi.ssid"), setting("wifi.key")
            run(["wifictl", "disable"], 30)
            # wifictl forgets nothing in the settings, and the network must still be there when Wi-Fi comes back
            if ssid:
                setting("wifi.ssid", ssid); setting("wifi.key", key)

    @staticmethod
    def saved():
        ssid = setting("wifi.ssid")
        return [ssid] if ssid else []

    @staticmethod
    def scan():
        """[(ssid, signal 0-100, secured, in_use)] the connected one first, then strongest first."""
        run(["connmanctl", "scan", "wifi"], 25)
        best = {}
        for name, service, on in services()[:24]:
            row = (name, strength(service), not service.endswith("_none"), on)
            if name not in best or on or (row[1] > best[name][1] and not best[name][3]):
                best[name] = row
        return sorted(best.values(), key=lambda r: (not r[3], -r[1]))

    @staticmethod
    def connect(ssid, password=None, saved=False):
        """Returns (ok, message).  A network that will not connect leaves the old one in place."""
        old_ssid, old_key = setting("wifi.ssid"), setting("wifi.key")
        if saved and password is None:
            password = old_key if ssid == old_ssid else None
        log("connecting to %r" % ssid)
        setting("wifi.ssid", ssid); setting("wifi.key", password or "")
        run(["wifictl", "enable", ssid] + ([password] if password else []), 60)
        if wait_connected(ssid, 30):
            log("connected")
            return True, "connected"
        log("could not connect")
        in_range = any(name == ssid for name, _, _ in services())
        setting("wifi.ssid", old_ssid); setting("wifi.key", old_key)
        if old_ssid and old_ssid != ssid:
            run(["wifictl", "enable"], 60)               # back to the network that worked
        if not in_range:
            return False, "that network is out of range."
        return False, "could not connect. check the password." if password else "could not connect."

    @staticmethod
    def forget(ssid):
        if ssid != setting("wifi.ssid"):
            return
        log("forgetting %r" % ssid)
        setting("wifi.ssid", ""); setting("wifi.key", "")
        run(["/bin/sh", "-c", "rm -f /storage/.cache/connman/wifi.config; rm -rf /storage/.cache/connman/wifi_*"])
        run(["systemctl", "restart", "connman"], 30)
        time.sleep(3)


if __name__ == "__main__":
    if not ui.MOCK:
        ui.Net = Net
    app = None
    try:
        app = ui.App()
        app.run()
        code = 0
    except Exception:
        import traceback
        log(traceback.format_exc())
        code = 3
    finally:
        if app:
            try: app.s.close()
            except Exception: pass
    sys.exit(code)
