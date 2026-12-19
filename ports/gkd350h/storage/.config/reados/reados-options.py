#!/usr/bin/env python3
"""readOS options for the GKD350H Ultra: the list the Menu button opens from the main list.

It shows the same items as the "options" entry of the list menu (the scripts in options/), so there is one
set of options with two ways in.  A opens one; when that screen closes the list is shown again.  B closes.
reados-power.py starts this program, and stops it (with whatever it opened) on a second Menu tap or on Home.

Test on a PC: READOS_OPTIONS_MOCK=1, with the DARKWIFI_* variables described in music/darkwifi.py."""
import os, subprocess, sys, time
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "music"))
os.environ.setdefault("DARKWIFI_THEMES", "/storage/.config/reados/themes")
os.environ.setdefault("DARKWIFI_SHARE", "/storage/.config/reados")
import darkwifi as ui

MOCK = os.environ.get("READOS_OPTIONS_MOCK") == "1"
ITEMS = os.path.join(HERE, "options")
THEME_CHOICE = os.path.join(HERE, "theme")
LOG = os.path.join(HERE, "options.log")


def log(msg):
    try:
        with open(LOG, "a") as f:
            f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))
    except OSError:
        pass


def items():
    try:
        return sorted(f[:-3] for f in os.listdir(ITEMS) if f.endswith(".sh"))
    except OSError:
        return []


def stamp(path):
    try:
        return os.stat(path).st_mtime_ns
    except OSError:
        return 0


class App(ui.App):
    def __init__(self, sel):
        ui.load_conf()
        ui.find_fonts(ui.theme_name())
        self.s = ui.Screen(ui.PALETTES[ui.theme_name()])
        self.inp = ui.Input(self.s)
        self.names = items()
        self.sel = min(sel, max(0, len(self.names) - 1))

    def draw_list(self):
        s = self.s
        s.begin()
        s.text("options", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
        row_h, y0 = s.h * 0.118, s.h * 0.17
        for i, name in enumerate(self.names):
            s.text(name, s.w * 0.08, y0 + i * row_h, "bold", 0.066, "fg" if i == self.sel else "mute")
        self.hints([("a", "open"), ("b", "back")])
        s.end()

    def run(self):
        """The name of the item to open, or None to close."""
        while True:
            self.draw_list()
            k = self.inp.poll()
            if k is None: continue
            if k in ("b", "quit") or not self.names: return None
            if k == "up": self.sel = (self.sel - 1) % len(self.names)
            elif k == "down": self.sel = (self.sel + 1) % len(self.names)
            elif k == "a": return self.names[self.sel]


def main():
    sel = int(sys.argv[1]) if sys.argv[1:] and sys.argv[1].isdigit() else 0
    app = App(sel)
    try:
        name = app.run()
        sel = app.sel
    finally:
        try: app.s.close()
        except Exception: pass
    if name is None:
        return 0
    log("open: %s" % name)
    if MOCK:
        return 0
    theme_was = stamp(THEME_CHOICE)
    subprocess.run(["/bin/sh", os.path.join(ITEMS, name + ".sh")])
    if stamp(THEME_CHOICE) != theme_was:
        return 0            # a new theme: the list menu has been started again and is in front now
    os.execv(sys.executable, [sys.executable, os.path.abspath(__file__), str(sel)])     # the list again, afresh


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        import traceback
        log(traceback.format_exc())
        code = 3
    sys.exit(code)
