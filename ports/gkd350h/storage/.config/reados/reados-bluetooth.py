#!/usr/bin/env python3
"""readOS Bluetooth screen for the GKD350H Ultra: the "bluetooth" item in the options list.

Turn Bluetooth on or off, look for devices, pair one, connect or disconnect it, forget it.
Drawing and buttons are shared with the Wi-Fi screen (music/darkwifi.py).  The Bluetooth work is done
by the firmware's own helper, rocknix-bluetooth, and its pairing agent: the same pieces the stock
settings menu used, so a device paired here is paired exactly as the firmware expects.

Test hook (PC only): READOS_BT_MOCK=1 fake devices, with darkwifi's DARKWIFI_SCRIPT / DARKWIFI_SHOT.
"""
import os, re, subprocess, sys, time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "music"))
import darkwifi as ui

MOCK = bool(os.environ.get("READOS_BT_MOCK"))
LOG = os.path.join(HERE, "bluetooth.log")
TOOL = "/usr/bin/rocknix-bluetooth"
MAC = r"(?:[0-9A-F]{2}:){5}[0-9A-F]{2}"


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


class Bt:
    _mock_on = True
    _mock_known = [("AA:BB:CC:00:11:22", "8BitDo Pro 2", True)]
    _mock_found = [("AA:BB:CC:00:11:33", "Headphones"), ("AA:BB:CC:00:11:44", "A Speaker With A Very Long Name Indeed")]

    @staticmethod
    def is_on():
        if MOCK: return Bt._mock_on
        return run(["systemctl", "is-active", "--quiet", "bluetooth"])[0] == 0

    @staticmethod
    def wake_helper():
        """The firmware's pairing helper is stopped whenever the handheld sleeps and is not started
        again, after which searching finds nothing.  Start it if it is not running."""
        if MOCK or run(["systemctl", "is-active", "--quiet", "bluetooth-agent"])[0] == 0:
            return
        log("starting the pairing helper")
        run(["systemctl", "start", "bluetooth-agent"], 15)
        for _ in range(20):                    # it writes its process number here once it is listening
            try:
                os.kill(int(open("/run/bt_agent_status").read().strip()), 0)
                time.sleep(1.0)
                return
            except (OSError, ValueError):
                time.sleep(0.5)

    @staticmethod
    def set_on(on):
        if MOCK: Bt._mock_on = on; return
        log("bluetooth " + ("on" if on else "off"))
        run([TOOL, "enable" if on else "disable"], 30)

    @staticmethod
    def known():
        """[(address, name, connected)] for the devices already paired."""
        if MOCK: return list(Bt._mock_known)
        rows = []
        for m in re.finditer(r'<device id="(%s)" name="([^"]*)"[^>]*connected="(\w+)"' % MAC, run([TOOL, "list"], 20)[1]):
            rows.append((m.group(1), m.group(2) or m.group(1), m.group(3) == "yes"))
        return sorted(rows, key=lambda r: (not r[2], r[1].lower()))

    @staticmethod
    def search(seconds, tick):
        """Look for nearby devices for a while.  [(address, name)], unnamed ones left out.  tick() keeps the screen alive."""
        if MOCK:
            tick(); return list(Bt._mock_found)
        found = {}
        Bt.wake_helper()
        try:
            p = subprocess.Popen([TOOL, "live_devices"], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
        except OSError as ex:
            log("search: %r" % ex)
            return []
        os.set_blocking(p.stdout.fileno(), False)
        end, buf = time.monotonic() + seconds, ""
        while time.monotonic() < end:
            tick()
            try:
                buf += p.stdout.read() or ""
            except (OSError, TypeError):
                pass
            time.sleep(0.2)
        p.terminate()
        try:
            p.wait(timeout=3)
        except subprocess.TimeoutExpired:
            p.kill()
        run([TOOL, "stop_live_devices"], 10)
        for line in buf.splitlines():
            m = re.search(r'id="(%s)"' % MAC, line)
            n = re.search(r'name="([^"]*)"', line)
            if not m:
                continue
            if 'status="removed"' in line:
                found.pop(m.group(1), None)
                continue
            name = (n.group(1) if n else "").strip()
            name = re.sub(r"\s*\(%s.*\)\s*$" % MAC, "", name)           # the agent adds "(address, kind)"
            if name and name != "None" and not re.fullmatch(r"(?:[0-9A-Fa-f]{2}[:-]){5}[0-9A-Fa-f]{2}", name):
                found[m.group(1)] = name
        log("search found %d" % len(found))
        return sorted(found.items(), key=lambda kv: kv[1].lower())

    @staticmethod
    def pair(addr, tick):
        """Pair, trust and connect.  True when the device is in the paired list afterwards."""
        if MOCK:
            name = dict(Bt._mock_found).get(addr, addr)
            Bt._mock_known.append((addr, name, True)); Bt._mock_found = [f for f in Bt._mock_found if f[0] != addr]
            return True
        log("pairing %s" % addr)
        # The firmware's helper only pairs a device it hears from while a search is running,
        # so the search is kept going for as long as the pairing takes.
        live = None
        Bt.wake_helper()
        try:
            live = subprocess.Popen([TOOL, "live_devices"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
            time.sleep(1.0)                    # it empties the "wanted device" note as it starts
            p = subprocess.Popen([TOOL, "trust", addr], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except OSError as ex:
            log("pair: %r" % ex)
            if live:
                live.terminate(); run([TOOL, "stop_live_devices"], 10)
            return False
        end = time.monotonic() + 70
        while p.poll() is None and time.monotonic() < end:
            tick(); time.sleep(0.2)
        if p.poll() is None:
            p.terminate()
        live.terminate()
        try:
            live.wait(timeout=3)
        except subprocess.TimeoutExpired:
            live.kill()
        run([TOOL, "stop_live_devices"], 10)
        ok = any(a == addr for a, _, _ in Bt.known())
        log("paired" if ok else "pairing failed")
        return ok

    @staticmethod
    def connect(addr, on):
        if MOCK:
            Bt._mock_known = [(a, n, on if a == addr else c) for a, n, c in Bt._mock_known]; return True
        return run([TOOL, "connect" if on else "disconnect", addr], 40)[0] == 0

    @staticmethod
    def forget(addr):
        if MOCK:
            Bt._mock_known = [k for k in Bt._mock_known if k[0] != addr]; return
        log("forgetting %s" % addr)
        run([TOOL, "remove", addr], 30)


class App(ui.App):
    def __init__(self):
        ui.load_conf()
        theme = ui.theme_name()
        ui.find_fonts(theme)
        self.s = ui.Screen(ui.PALETTES[theme])
        self.inp = ui.Input(self.s)
        self.on, self.known, self.found, self.sel, self.top = False, [], [], 0, 0

    def header(self, sub):
        s = self.s
        s.text("bluetooth", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        s.text(sub, s.w * 0.92, s.h * 0.07, "italic", 0.048, "mute", "r", int(s.w * 0.58))

    def refresh(self):
        self.message("one moment")
        self.on = Bt.is_on()
        self.known = Bt.known() if self.on else []
        have = {k[0] for k in self.known}
        self.found = [f for f in self.found if f[0] not in have] if self.on else []
        self.sel = min(self.sel, len(self.rows()) - 1)

    def rows(self):
        rows = [("toggle", None)]
        if self.on:
            rows.append(("search", None))
            rows += [("known", k) for k in self.known]
            rows += [("found", f) for f in self.found]
        return rows

    def draw_list(self):
        s = self.s
        s.begin()
        linked = [k[1] for k in self.known if k[2]]
        self.header(("connected to " + linked[0]) if linked else ("nothing connected" if self.on else "bluetooth is off"))
        rows = self.rows()
        row_h, y0, visible = s.h * 0.118, s.h * 0.17, 6
        if self.sel < self.top: self.top = self.sel
        if self.sel >= self.top + visible: self.top = self.sel - visible + 1
        for i in range(self.top, min(len(rows), self.top + visible)):
            kind, d = rows[i]
            y = y0 + (i - self.top) * row_h
            col = "fg" if i == self.sel else "mute"
            if kind == "toggle":
                s.text("turn bluetooth off" if self.on else "turn bluetooth on", s.w * 0.08, y, "bold", 0.066, col)
            elif kind == "search":
                s.text("look for devices", s.w * 0.08, y, "bold", 0.066, col)
            else:
                tag = ("connected" if d[2] else "paired") if kind == "known" else "new"
                tw = s.text(tag, s.w * 0.92, y + s.h * 0.022, "italic", 0.04, "mute", "r")
                s.text(d[1], s.w * 0.08, y, "keys", 0.062, col, max_w=int(s.w * 0.80 - tw))
        kind, d = rows[self.sel]
        hints = [("a", {"toggle": "select", "search": "select", "found": "pair"}.get(kind) or
                  ("disconnect" if d[2] else "connect")), ("b", "back")]
        if kind == "known": hints.append(("x", "forget"))
        self.hints(hints)
        s.end()

    def run(self):
        self.refresh()
        while True:
            self.draw_list()
            k = self.inp.poll()
            rows = self.rows()
            if k is None: continue
            if k in ("b", "quit"): return
            if k == "up": self.sel = (self.sel - 1) % len(rows)
            elif k == "down": self.sel = (self.sel + 1) % len(rows)
            elif k == "x" and rows[self.sel][0] == "known":
                d = rows[self.sel][1]
                if self.wait_any("forget this device?", d[1] + "  ·  a yes   b no") == "a":
                    self.message("forgetting"); Bt.forget(d[0]); self.refresh()
            elif k == "a":
                kind, d = rows[self.sel]
                if kind == "toggle":
                    self.message("turning bluetooth " + ("off" if self.on else "on"))
                    Bt.set_on(not self.on); self.sel = 0; self.found = []; self.refresh()
                elif kind == "search":
                    tick = lambda: self.message("looking for devices", "put the device in pairing mode")
                    self.found = Bt.search(12, tick)
                    self.refresh()
                    if not self.found:
                        self.wait_any("no new devices found", "put the device in pairing mode and look again")
                elif kind == "found":
                    ok = Bt.pair(d[0], lambda: self.message("pairing", d[1]))
                    self.wait_any("paired" if ok else "could not pair.", d[1] if ok else "put it in pairing mode and try again")
                    self.refresh()
                else:
                    self.message("disconnecting" if d[2] else "connecting", d[1])
                    ok = Bt.connect(d[0], not d[2])
                    if not ok:
                        self.wait_any("could not disconnect." if d[2] else "could not connect.", "is the device switched on?")
                    self.refresh()


if __name__ == "__main__":
    app = None
    try:
        app = App()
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
