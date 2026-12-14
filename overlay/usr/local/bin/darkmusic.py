#!/usr/bin/env python3
"""readOS music player: the now-playing screen. mpv does the playing; this draws the screen and takes the buttons.

EmulationStation is the browser: picking a song in the "music" list runs  darkmusic.py <file>,
which plays that song's folder from that song onward.

Buttons
  unlocked   a = play/pause   left/right = previous/next   b = stop and go back
  locked     every button is ignored and the screen is off, so it can sit in a pocket
  Function   tap = play/pause, double tap = next, triple tap = previous      (works locked or not)
  power      tap = lock / unlock         hold Function = unlock
The screen locks by itself after LOCK_AFTER seconds without a button while music plays.

Function and power belong to the darkkeys daemon; while this runs it passes them on as signals:
  SIGUSR2 = Function tap, SIGUSR1 = power tap, SIGHUP = Function held.

Test hooks (PC): DARKMUSIC_MOCK=1 (no mpv) and the DARKWIFI_* hooks; scripted presses may include fn, power, unlock, wait.
"""
import glob, json, os, signal, socket, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import darkwifi as ui                      # shared screen, fonts, colours and button reading

MOCK = bool(os.environ.get("DARKMUSIC_MOCK"))
PIDFILE = os.environ.get("DARKMUSIC_PID", "/tmp/darkmusic.pid")
SOCK = "/tmp/darkmusic.sock"
AUDIO = {".mp3", ".flac", ".ogg", ".opus", ".m4a", ".aac", ".wav", ".wma", ".ape", ".mpc"}
LOCK_AFTER = 15.0
TAP_GAP = 0.45                             # taps closer together than this count as one double or triple tap

events = []                                # filled by signal handlers, read by the main loop
signal.signal(signal.SIGUSR2, lambda *a: events.append("fn"))
signal.signal(signal.SIGUSR1, lambda *a: events.append("power"))
signal.signal(signal.SIGHUP, lambda *a: events.append("unlock"))
signal.signal(signal.SIGTERM, lambda *a: events.append("quit"))


def folder_playlist(path):
    """Every song in the chosen song's folder, in name order, and where the chosen one sits."""
    path = os.path.abspath(path)
    if os.path.isdir(path):
        folder, first = path, None
    else:
        folder, first = os.path.dirname(path), path
    songs = sorted((os.path.join(folder, n) for n in os.listdir(folder)
                    if os.path.splitext(n)[1].lower() in AUDIO and not n.startswith(".")), key=str.lower)
    if first and first not in songs:
        songs, first = [first], first
    return songs, (songs.index(first) if first else 0)


class Mpv:
    def __init__(self, songs, start):
        self.songs, self.i, self.paused, self.t0 = songs, start, False, time.monotonic()
        self.proc = self.sock = None
        self.buf = b""
        if MOCK:
            return
        try: os.unlink(SOCK)
        except OSError: pass
        listfile = "/tmp/darkmusic.m3u"
        with open(listfile, "w") as f:
            f.write("\n".join(songs) + "\n")
        self.proc = subprocess.Popen(["mpv", "--no-video", "--no-terminal", "--audio-display=no", "--no-config",
                                      "--input-ipc-server=" + SOCK, "--playlist-start=%d" % start, "--playlist=" + listfile],
                                     stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        for _ in range(50):
            try:
                s = socket.socket(socket.AF_UNIX); s.connect(SOCK); s.settimeout(0.3); self.sock = s; break
            except OSError:
                time.sleep(0.1)
        if not self.sock:
            raise RuntimeError("mpv did not start")

    def alive(self):
        return True if MOCK else self.proc.poll() is None

    def cmd(self, *args):
        """Send one command; returns its 'data' (None on any trouble)."""
        if MOCK:
            if args[0] == "cycle": self.paused = not self.paused
            elif args[0] == "playlist-next": self.i = min(self.i + 1, len(self.songs) - 1); self.t0 = time.monotonic()
            elif args[0] == "playlist-prev": self.i = max(self.i - 1, 0); self.t0 = time.monotonic()
            elif args[0] == "get_property":
                return {"pause": self.paused, "playlist-pos": self.i, "time-pos": 83.0, "duration": 214.0,
                        "media-title": os.path.splitext(os.path.basename(self.songs[self.i]))[0],
                        "metadata": {"artist": "Test Artist", "album": "Test Album"}}.get(args[1])
            return None
        try:
            self.sock.sendall((json.dumps({"command": list(args), "request_id": 1}) + "\n").encode())
            end = time.monotonic() + 0.4
            while time.monotonic() < end:
                while b"\n" in self.buf:
                    line, self.buf = self.buf.split(b"\n", 1)
                    try: msg = json.loads(line)
                    except ValueError: continue
                    if msg.get("request_id") == 1:
                        return msg.get("data")
                self.buf += self.sock.recv(65536)
        except Exception:
            pass
        return None

    def get(self, name):
        return self.cmd("get_property", name)

    def stop(self):
        if MOCK: return
        self.cmd("quit")
        try: self.proc.wait(timeout=2)
        except Exception:
            try: self.proc.kill()
            except Exception: pass


class Backlight:
    """Screen off while locked. Best effort: if it cannot be changed the screen just stays on."""
    def __init__(self):
        self.path = next(iter(glob.glob("/sys/class/backlight/*/bl_power")), None)

    def set(self, on):
        if not self.path or MOCK: return
        val = "0" if on else "4"
        try:
            open(self.path, "w").write(val)
        except Exception:
            subprocess.run(["sudo", "-n", "sh", "-c", f"echo {val} > {self.path}"], capture_output=True)


def clock(sec):
    sec = int(sec or 0)
    return "%d:%02d" % (sec // 60, sec % 60)


def tidy(title):
    """'03 - Song Name' / '03. Song_Name' -> 'Song Name' when the file has no proper title tag."""
    import re
    t = re.sub(r"^\s*\d{1,3}\s*[-._)]\s*", "", title.replace("_", " ")).strip()
    return t or title


def main():
    if len(sys.argv) < 2:
        print("usage: darkmusic.py <song or folder>"); return 2
    songs, start = folder_playlist(sys.argv[1])
    if not songs:
        print("no songs found"); return 2
    ui.load_conf()
    theme = ui.theme_name()
    ui.find_fonts(theme)
    s = ui.Screen(ui.PALETTES[theme])
    inp = ui.Input(s)
    light = Backlight()
    mpv = None
    try:
        mpv = Mpv(songs, start)
        open(PIDFILE, "w").write(str(os.getpid()))
        locked, last_input = False, time.monotonic()
        taps, last_tap = 0, 0.0
        info, info_at = {}, 0.0
        while mpv.alive():
            now = time.monotonic()
            if now - info_at > 0.5:                                   # ask mpv twice a second, not every frame
                info_at = now
                meta = mpv.get("metadata") or {}
                meta = {k.lower(): v for k, v in meta.items()}
                pos = mpv.get("playlist-pos")
                info = {"title": meta.get("title") or tidy(mpv.get("media-title") or ""), "artist": meta.get("artist", ""),
                        "album": meta.get("album", ""), "pos": mpv.get("time-pos"), "dur": mpv.get("duration"),
                        "paused": bool(mpv.get("pause")), "n": (pos if isinstance(pos, int) else 0) + 1}

            if not locked:
                s.begin()
                s.text("music", s.w * 0.08, s.h * 0.07, "italic", 0.048, "mute")
                s.text("%d of %d" % (info.get("n", 1), len(songs)), s.w * 0.92, s.h * 0.07, "italic", 0.048, "mute", "r")
                s.text(info.get("title", ""), s.w * 0.08, s.h * 0.30, "bold", 0.085, "fg", max_w=int(s.w * 0.84))
                s.text(info.get("artist", ""), s.w * 0.08, s.h * 0.43, "regular", 0.058, "mute", max_w=int(s.w * 0.84))
                s.text(info.get("album", ""), s.w * 0.08, s.h * 0.515, "italic", 0.048, "mute", max_w=int(s.w * 0.84))
                dur, pos = info.get("dur") or 0, info.get("pos") or 0
                s.rect(s.w * 0.08, s.h * 0.70, s.w * 0.84, max(2, s.h * 0.004), "line")
                if dur:
                    s.rect(s.w * 0.08, s.h * 0.70 - s.h * 0.002, s.w * 0.84 * min(1, pos / dur), max(4, s.h * 0.008), "fg")
                s.text(clock(pos), s.w * 0.08, s.h * 0.725, "italic", 0.04, "mute")
                s.text("paused" if info.get("paused") else "", s.w * 0.5, s.h * 0.725, "italic", 0.04, "mute", "c")
                s.text(clock(dur), s.w * 0.92, s.h * 0.725, "italic", 0.04, "mute", "r")
                x = s.w * 0.08
                for key, label in (("a", "play / pause"), ("left right", "skip"), ("b", "stop"), ("power", "lock")):
                    x += s.text(key, x, s.h * 0.925, "bold", 0.034, "fg") + s.w * 0.012
                    x += s.text(label, x, s.h * 0.925, "italic", 0.034, "mute") + s.w * 0.035
                s.end()

            k = inp.poll()
            if events:
                k = events.pop(0)                                     # Function / power from the daemon come first
            elif locked and k not in (None, "quit", "fn", "power", "unlock", "wait"):
                k = None                                              # locked: ordinary buttons do nothing
            now = time.monotonic()

            if k == "wait":
                time.sleep(TAP_GAP + 0.1); k = None
            if k == "fn":
                taps, last_tap = taps + 1, now
            elif k == "quit" or (k == "b" and not locked):
                break
            elif k == "power":
                locked = not locked; light.set(not locked); last_input = now
            elif k == "unlock":
                locked = False; light.set(True); last_input = now
            elif k == "a": mpv.cmd("cycle", "pause"); info_at = 0
            elif k == "right": mpv.cmd("playlist-next", "weak"); info_at = 0
            elif k == "left": mpv.cmd("playlist-prev", "weak"); info_at = 0
            if k and k != "fn":
                last_input = now
            if taps and now - last_tap > TAP_GAP:                     # the taps have stopped: act on how many there were
                if taps == 1: mpv.cmd("cycle", "pause")
                elif taps == 2: mpv.cmd("playlist-next", "weak")
                else: mpv.cmd("playlist-prev", "weak")
                taps, info_at = 0, 0
            if not locked and not info.get("paused") and now - last_input > LOCK_AFTER and not inp.scripted:
                locked = True; light.set(False)
            if locked:
                time.sleep(0.05)
        return 0
    finally:
        light.set(True)
        try: os.unlink(PIDFILE)
        except OSError: pass
        if mpv: mpv.stop()
        s.close()


if __name__ == "__main__":
    try:
        code = main()
    except Exception:
        import traceback
        traceback.print_exc()
        code = 3
    sys.exit(code)
