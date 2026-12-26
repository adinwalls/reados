#!/usr/bin/env python3
"""readOS update for the GKD350H Ultra: the "update" item in the options list.

Reads two small files from readOS's public repository:
  latest      line 1 = newest version, line 2 = SHA-256 of update.sh
  update.sh   the script that brings this handheld to that version; run as  update.sh OLD NEW BASE-URL
The script is run only if its checksum matches. If it ends with exit 0, NEW is recorded as this
handheld's version and the list menu restarts; anything else leaves the version alone, so the update
is offered again next time.

A file named "channel" beside this one names another branch to follow (for testing an update first).
--no-screen runs without drawing anything (used over SSH); the outcome is the exit code and update.log.
"""
import hashlib, os, re, subprocess, sys, tempfile, time

HERE = "/storage/.config/reados"
LOG = HERE + "/update.log"
SCREEN = "--no-screen" not in sys.argv


def log(msg):
    with open(LOG, "a") as f:
        f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), msg))


def channel():
    try:
        c = open(HERE + "/channel").readline().strip()
        if re.fullmatch(r"[A-Za-z0-9._-]+", c):
            return c
    except OSError:
        pass
    return "main"


def fetch(url, path):
    r = subprocess.run(["curl", "-fsSL", "--retry", "1", "--max-time", "40", url, "-o", path], capture_output=True, text=True)
    if r.returncode != 0:
        log("download failed (%d): %s %s" % (r.returncode, url, r.stderr.strip()[:200]))
    return r.returncode == 0


def firmware_note(base, tmp):
    """readOS is only known to work on the firmware versions listed in the repository's "firmware" file.
    Returns a line to show when this handheld runs another one, else ""."""
    try:
        have = re.search(r'^OS_VERSION="?([^"\n]+)', open("/etc/os-release").read(), re.M).group(1)
    except (OSError, AttributeError):
        return ""
    if not fetch(base + "/firmware", tmp + "/firmware"):
        return ""
    approved = [l.split()[0] for l in open(tmp + "/firmware").read().splitlines() if l.strip() and not l.startswith("#")]
    log("firmware %s, approved: %s" % (have, " ".join(approved)))
    return "" if have in approved or not approved else "firmware %s is not tested with readOS" % have


def newer(a, b):
    num = lambda v: [int(x) for x in re.findall(r"\d+", v)]
    return num(a) > num(b)


class Show:
    """One or two lines in the middle of the screen, in the theme's typeface."""
    def __init__(self):
        self.s = None
        if not SCREEN:
            return
        try:
            sys.path.insert(0, HERE + "/music")
            import darkwifi as ui                      # shared screen code (see music/darkwifi.py)
            theme = ui.theme_name()
            ui.find_fonts(theme)
            self.s = ui.Screen(ui.PALETTES[theme])
        except Exception as ex:
            log("no screen: %r" % ex)

    def say(self, line1, line2="", hold=0.0):
        log("shown: %s %s" % (line1, line2))
        end = time.monotonic() + max(hold, 0.6)
        while True:                                    # drawn repeatedly: the first frames can be dropped
            if self.s:
                s = self.s
                s.begin()
                s.text("update", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
                s.text(line1, s.w * 0.08, s.h * 0.40, "bold", 0.07, "fg", max_w=int(s.w * 0.84))
                s.text(line2, s.w * 0.08, s.h * 0.50, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
                s.end()
                ev = (__import__("ctypes").c_uint8 * 64)()
                while s.sdl.SDL_PollEvent(ev):
                    pass
            if time.monotonic() >= end:
                break
            time.sleep(0.1)

    def close(self):
        if self.s:
            self.s.close()


def main():
    show = Show()
    try:
        try:
            cur = open(HERE + "/VERSION").readline().strip() or "0"
        except OSError:
            cur = "0"
        base = os.environ.get("READOS_UPDATE_BASE") or "https://raw.githubusercontent.com/adinwalls/reados/%s/updates/gkd350h" % channel()
        log("this handheld: %s   source: %s" % (cur, base))
        show.say("checking for updates...")
        tmp = tempfile.mkdtemp(prefix="reados-update-")
        if not fetch(base + "/latest", tmp + "/latest"):
            show.say("no connection", "check wi-fi and try again", 4)
            return 1
        lines = open(tmp + "/latest").read().split()
        if len(lines) < 2 or not re.fullmatch(r"[0-9.]+", lines[0]) or not re.fullmatch(r"[0-9a-f]{64}", lines[1]):
            log("latest is not in the expected form")
            show.say("update failed", "nothing was changed", 4)
            return 1
        new, want = lines[0], lines[1]
        note = firmware_note(base, tmp)
        if not newer(new, cur):
            show.say("up to date", "readOS " + cur, 3)
            if note:
                show.say("check the firmware", note, 5)
            return 0
        show.say("updating to %s..." % new, "keep the handheld on")
        if not fetch(base + "/update.sh", tmp + "/update.sh"):
            show.say("no connection", "check wi-fi and try again", 4)
            return 1
        got = hashlib.sha256(open(tmp + "/update.sh", "rb").read()).hexdigest()
        if got != want:
            log("checksum mismatch: wanted %s, got %s" % (want, got))
            show.say("update failed", "nothing was changed", 4)
            return 1
        # 40 minutes for the download (it carries on from where it stopped, also on the next try), then the rest
        env = dict(os.environ, READOS_UPDATE_SECONDS="2400")
        try:
            with open(LOG, "a") as f:
                rc = subprocess.run(["/bin/sh", tmp + "/update.sh", cur, new, base], stdout=f, stderr=subprocess.STDOUT,
                                    timeout=2700, env=env).returncode
        except subprocess.TimeoutExpired:
            rc = -1
        if rc != 0:
            log("update.sh ended with %d" % rc)
            show.say("update failed", "try again later", 4)
            return 1
        with open(HERE + "/VERSION.new", "w") as f:
            f.write(new + "\n"); f.flush(); os.fsync(f.fileno())
        os.replace(HERE + "/VERSION.new", HERE + "/VERSION")
        log("now at %s" % new)
        show.say("updated to " + new, "restarting the menu...", 2.5)
        if "--no-restart" not in sys.argv:             # after we have gone, so the menu is not restarted under us
            subprocess.run(["systemd-run", "--on-active=1", "--collect", "systemctl", "restart", "essway"],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        return 0
    finally:
        show.close()


if __name__ == "__main__":
    try:
        code = main()
    except Exception as ex:
        log("updater error: %r" % ex)
        code = 3
    sys.exit(code)
