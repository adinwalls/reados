#!/usr/bin/env python3
"""readOS music player: the now-playing screen. ffplay does the playing; this draws the screen and takes the buttons.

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

Test hooks (PC): DARKMUSIC_MOCK=1 (no ffplay) and the DARKWIFI_* hooks; scripted presses may include fn, power, unlock, wait.
"""
import glob, json, os, signal, subprocess, sys, time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import darkwifi as ui                      # shared screen, fonts, colours and button reading

MOCK = bool(os.environ.get("DARKMUSIC_MOCK"))
PIDFILE = os.environ.get("DARKMUSIC_PID", "/tmp/darkmusic.pid")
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


def tags_of(path):
    """Title, artist, album and length from the file itself (ffprobe). Falls back to the file name."""
    out = {"title": "", "artist": "", "album": "", "dur": 0.0}
    if MOCK:
        out.update(artist="Test Artist", album="Test Album", dur=214.0)
    else:
        try:
            r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:format_tags:stream_tags", "-of", "json", path],
                               capture_output=True, text=True, timeout=5)
            j = json.loads(r.stdout or "{}")
            tags = {}
            for st in j.get("streams", []):                           # ogg/opus keep their tags on the stream
                tags.update({k.lower(): v for k, v in (st.get("tags") or {}).items()})
            fmt = j.get("format", {})
            tags.update({k.lower(): v for k, v in (fmt.get("tags") or {}).items()})
            out.update(title=tags.get("title", ""), artist=tags.get("artist", "") or tags.get("album_artist", ""),
                       album=tags.get("album", ""), dur=float(fmt.get("duration") or 0))
        except Exception:
            pass
    if not out["title"]:
        out["title"] = tidy(os.path.splitext(os.path.basename(path))[0])
    return out


class Player:
    """Plays the list one song at a time with ffplay (ships with dArkOS). Pause freezes the ffplay process."""
    def __init__(self, songs, start):
        self.songs, self.i, self.paused, self.done = songs, start, False, False
        self.proc, self.tags = None, {}
        self.played, self.since = 0.0, time.monotonic()               # seconds played before the last pause / resume time
        self.start_song()

    def start_song(self):
        self.kill()
        self.tags = tags_of(self.songs[self.i])
        self.paused, self.played, self.since = False, 0.0, time.monotonic()
        if not MOCK:
            self.proc = subprocess.Popen(["ffplay", "-nodisp", "-autoexit", "-vn", "-loglevel", "quiet", self.songs[self.i]],
                                         stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def kill(self):
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.send_signal(signal.SIGCONT); self.proc.terminate(); self.proc.wait(timeout=2)
            except Exception:
                try: self.proc.kill()
                except Exception: pass
        self.proc = None

    def tick(self):
        """Move to the next song when one ends. False once the whole list has played."""
        ended = (self.position() >= self.tags["dur"] > 0) if MOCK else (self.proc is not None and self.proc.poll() is not None)
        if ended and not self.paused:
            if self.i + 1 >= len(self.songs):
                self.done = True
            else:
                self.i += 1; self.start_song()
        return not self.done

    def position(self):
        return self.played + (0 if self.paused else time.monotonic() - self.since)

    def toggle(self):
        if self.paused:
            self.since = time.monotonic()
        else:
            self.played = self.position()
        self.paused = not self.paused
        if self.proc and self.proc.poll() is None:
            self.proc.send_signal(signal.SIGSTOP if self.paused else signal.SIGCONT)

    def next(self):
        if self.i + 1 < len(self.songs):
            self.i += 1; self.start_song()

    def prev(self):
        if self.position() > 4 or self.i == 0:                        # like a CD player: first press restarts the song
            self.start_song()
        else:
            self.i -= 1; self.start_song()

    def stop(self):
        self.kill()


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
    mpv = None                             # the player
    try:
        mpv = Player(songs, start)
        open(PIDFILE, "w").write(str(os.getpid()))
        locked, last_input = False, time.monotonic()
        taps, last_tap = 0, 0.0
        while mpv.tick():
            now = time.monotonic()
            info = dict(mpv.tags, pos=min(mpv.position(), mpv.tags["dur"] or 1e9), paused=mpv.paused, n=mpv.i + 1)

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
            elif k == "a": mpv.toggle()
            elif k == "right": mpv.next()
            elif k == "left": mpv.prev()
            if k and k != "fn":
                last_input = now
            if taps and now - last_tap > TAP_GAP:                     # the taps have stopped: act on how many there were
                if taps == 1: mpv.toggle()
                elif taps == 2: mpv.next()
                else: mpv.prev()
                taps = 0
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
