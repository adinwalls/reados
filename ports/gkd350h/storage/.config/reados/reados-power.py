#!/usr/bin/env python3
"""readOS power key for the GKD350H Ultra.

Power tap: sleep.  Power hold 1.2 s: close the running game so it saves, then switch off.
Home tap: in a game, close it so it saves and go back to the menu.  In the menus, go back to the main list.
On the main list itself, open the recents screen.
Menu tap: open the menu (the list menu, or RetroArch's in a game).  Menu held with D-pad up or down: brightness.
The menu and RetroArch no longer listen to the Menu button themselves, or they would also open while
you hold it for brightness; a tap is passed on to them as a key press from a virtual keyboard.

The stock firmware lets systemd sleep the console the moment the power key goes down, which leaves no way
to tell a tap from a hold.  readOS tells systemd to ignore the key (logind.conf.d/50-reados.conf) and this
program decides instead.  It reads the key straight from the kernel, with nothing but standard Python.
"""
import fcntl, os, select, signal, struct, subprocess, threading, time, urllib.request

HOLD_SECONDS = 1.2
KEY_POWER, EV_KEY = 116, 1
KEY_HOME_BTN = 704                             # BTN_TRIGGER_HAPPY1, the Home button on the built-in controller
HOME_TAP_SECONDS = 1.0                         # longer presses are left to the stock "hold Home to force quit"
KEY_BACK = 44                                  # KEY_Z, which the menu's keyboard map reads as Back
KEY_MENU_BTN = 316                             # BTN_MODE, the Menu button
MENU_TAP_SECONDS = 0.6
DPAD_UP, DPAD_DOWN = 544, 545
KEY_ES_Y, KEY_ES_X = 30, 31                    # KEY_A, KEY_S: the menu's keyboard map reads them as its Y and X
PAD_Y = 308                                    # BTN_WEST: the Y button.  Y and X (BTN_NORTH) are not mapped in the
                                               # menu (reados-guard.py), where Y is always search and X a menu of extras
KEY_RA_MENU = 59                               # KEY_F1: RetroArch's own key for its menu
EVENT = struct.Struct("llHHi")                 # struct input_event on a 64-bit kernel: 24 bytes
LOG = "/storage/.config/reados/power.log"

def log(msg):
    try:
        if os.path.exists(LOG) and os.path.getsize(LOG) > 200000:
            os.replace(LOG, LOG + ".old")
        with open(LOG, "a") as f:
            f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + msg + "\n")
    except OSError:
        pass

def devices_with(key):
    """Every input device that can send `key`."""
    found = []
    for name in sorted(os.listdir("/sys/class/input")):
        if not name.startswith("event"):
            continue
        try:
            caps = open("/sys/class/input/%s/device/capabilities/key" % name).read().split()
            bits = int("".join(c.rjust(16, "0") for c in caps), 16)
        except (OSError, ValueError):
            continue
        if bits >> key & 1:
            found.append("/dev/input/" + name)
    return found

def slept():
    """Seconds this console has spent asleep since it started."""
    return time.clock_gettime(time.CLOCK_BOOTTIME) - time.monotonic()

def pids(name):
    """Process ids whose program name is exactly `name` (busybox pgrep -x does not do this).
    "retroarch" also finds retroarch32, the copy the firmware uses for 32-bit cores."""
    names = ("retroarch", "retroarch32") if name == "retroarch" else (name,)
    found = []
    for d in os.listdir("/proc"):
        if d.isdigit():
            try:
                if open("/proc/%s/comm" % d).read().strip() in names:
                    found.append(int(d))
            except OSError:
                pass
    return found

def backlight(on):
    try:
        open("/sys/class/backlight/backlight/bl_power", "w").write("0" if on else "4")
    except OSError:
        pass

def key_is_down(fds, was_down, seconds):
    """Read the power key for up to `seconds`; return whether it is still held."""
    down = was_down
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        ready, _, _ = select.select(fds, [], [], max(0.0, end - time.monotonic()))
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except BlockingIOError:
                continue
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, off)
                if etype == EV_KEY and code == KEY_POWER and value in (0, 1):
                    down = value == 1
        if not down:
            break
    return down

SHOTS = "/storage/.config/reados/shots"

def take_picture():
    """Keep a picture of the screen for the recents screen, named after the game being played.
    Taken from the screen itself, so it is the right way up and looks as the game did."""
    try:
        last = open("/storage/.config/reados/recent.tsv", encoding="utf-8", errors="replace").read().splitlines()[-1]
        _, system, rom = last.split("\t")
        folder = os.path.join(SHOTS, system)
        os.makedirs(folder, exist_ok=True)
        name = os.path.splitext(os.path.basename(rom))[0] + ".jpg"
        subprocess.run(["grim", "-s", "0.5", "-t", "jpeg", "-q", "88", os.path.join(folder, name + ".new")],
                       env=SESSION, timeout=5, check=True)
        os.replace(os.path.join(folder, name + ".new"), os.path.join(folder, name))
    except Exception as err:
        log("no picture: %s" % err)

def close_game(picture=True):
    """Ask RetroArch to quit the normal way, so its save-on-exit runs.  True if a game was running."""
    game = pids("retroarch")
    if game and picture:
        take_picture()
    for pid in game:
        try:
            os.kill(pid, signal.SIGTERM)
        except OSError:
            pass
    if game:
        for _ in range(150):
            if not pids("retroarch"):
                break
            time.sleep(0.1)
        log("game closed" if not pids("retroarch") else "game did not close in 15 s")
        subprocess.run(["sync"])
    return bool(game)

class Keyboard:
    """A virtual keyboard, used to press Back in the menu."""
    def __init__(self):
        self.fd = None
        try:
            fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
            fcntl.ioctl(fd, 0x40045564, EV_KEY)                 # UI_SET_EVBIT
            for key in (KEY_BACK, KEY_RA_MENU, KEY_ES_Y, KEY_ES_X):
                fcntl.ioctl(fd, 0x40045565, key)                # UI_SET_KEYBIT
            setup = struct.pack("HHHH80sI", 0x06, 0x1209, 0x7265, 1, b"readOS keys", 0)
            fcntl.ioctl(fd, 0x405c5503, setup)                  # UI_DEV_SETUP
            fcntl.ioctl(fd, 0x5501)                             # UI_DEV_CREATE
            self.fd = fd
        except OSError as err:
            log("no virtual keyboard: %s" % err)

    def press(self, key, times=1, hold=0.04):
        if self.fd is None:
            return
        for _ in range(times):
            for value in (1, 0):
                os.write(self.fd, EVENT.pack(0, 0, EV_KEY, key, value) + EVENT.pack(0, 0, 0, 0, 0))
                time.sleep(hold if value else 0.04)
            time.sleep(0.08)

# MALI_WAYLAND_AFBC=0 is the firmware's own setting (/etc/profile).  A service does not get it, and without
# it a screen drawn through the graphics chip (the options list, the power-down card) is put up but stays invisible.
SESSION = dict(os.environ, XDG_RUNTIME_DIR="/run/0-runtime-dir", WAYLAND_DISPLAY="wayland-1",
               SDL_VIDEODRIVER="wayland", HOME="/storage", MALI_WAYLAND_AFBC="0")
MARKER = (0xE9, 0xEC, 0xE1)                    # the readOS themes paint this dot in the corner of the main list only
LIST_MARKER = (0xE1, 0xEC, 0xE9)               # and this one in the corner of a game list
RECENTS_PID = "/tmp/reados-recents.pid"      # the recents program, which waits hidden
RECENTS_OPEN = "/tmp/reados-recents.open"    # exists while its screen is showing

def on_main_list(marker=MARKER):
    """True when the menu shows its main list with nothing on top: the corner dot is there, undimmed."""
    try:
        out = subprocess.run(["grim", "-g", "0,0 4x4", "-s", "1", "-t", "ppm", "-"], env=SESSION,
                             capture_output=True, timeout=3).stdout
        parts = out.split(None, 4)             # P6, width, height, maxval, pixels
        if len(parts) < 5 or parts[0] != b"P6":
            return False
        w = int(parts[1]); px = parts[4]
        r, g, b = px[(w + 1) * 3:(w + 1) * 3 + 3]
        return all(abs(c - m) <= 1 for c, m in zip((r, g, b), marker))
    except Exception as err:
        log("screen check failed: %s" % err)
        return False

def recents_open():
    return os.path.exists(RECENTS_OPEN)

def show_recents():
    try:
        os.kill(int(open(RECENTS_PID).read()), signal.SIGUSR1)
        return True
    except (OSError, ValueError) as err:
        log("recents is not running: %s" % err)
        return False

MUSIC_PID = "/tmp/darkmusic.pid"            # the music player, while its now-playing screen is up

def tell_music(sig):
    """Pass a button on to the music player (see music/darkmusic.py).  False if it is not running."""
    try:
        os.kill(int(open(MUSIC_PID).read()), sig)
        return True
    except (OSError, ValueError):
        return False

OPTIONS = None                              # the readOS options list (reados-options.py), while it is open

def options_open():
    return OPTIONS is not None and OPTIONS.poll() is None

def show_options():
    """The options list, over the main list.  The option scripts set up the screen for themselves."""
    global OPTIONS
    try:
        socks = [f for f in os.listdir("/run/0-runtime-dir") if f.startswith("sway-ipc.")]
        if socks:      # the menu must not be full-screen underneath, or the list is never drawn (see recents)
            subprocess.run(["swaymsg", "-s", "/run/0-runtime-dir/" + socks[0],
                            '[app_id="emulationstation"] fullscreen disable'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        OPTIONS = subprocess.Popen(["python3", "/storage/.config/reados/reados-options.py"], env=SESSION,
                                   stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, start_new_session=True)
    except Exception as ex:
        log("options: %r" % ex)

def close_options():
    """Close the options list and whatever it opened."""
    global OPTIONS
    try:
        os.killpg(OPTIONS.pid, signal.SIGTERM)
        OPTIONS.wait(timeout=3)
    except (OSError, subprocess.SubprocessError) as ex:
        log("options: closing: %r" % ex)
    OPTIONS = None

def home_tap(keyboard):
    if recents_open():
        return                                 # the recents screen reads Home itself, to close
    if options_open():
        log("home: closed options")
        close_options()
        return
    if tell_music(signal.SIGTERM):
        log("home: stopped the music")
        return
    if close_game():
        log("home: left the game")
    elif pids("runemu.sh"):
        log("home: another emulator is running, left alone")
    elif on_main_list():
        log("home: recents")
        show_recents()
    else:
        log("home: back to the main list")
        keyboard.press(KEY_BACK, 6)

def y_press(keyboard):
    """Y: search on the main list, favourite (the menu's own "hold X") in a game list, nothing anywhere else."""
    if recents_open() or options_open() or pids("retroarch") or pids("runemu.sh"):
        return
    if on_main_list():
        keyboard.press(KEY_ES_Y)
    elif on_main_list(LIST_MARKER):
        keyboard.press(KEY_ES_X, hold=0.7)

def menu_tap(keyboard):
    if recents_open():
        return
    if tell_music(signal.SIGUSR2):             # play or pause; two taps next song, three the one before
        return
    if pids("retroarch"):
        keyboard.press(KEY_RA_MENU)
    elif options_open():
        log("menu: closed options")
        close_options()
    elif on_main_list():                       # the stock settings menu is switched off: readOS has its own options
        log("menu: options")
        show_options()

FLOOR = 15      # per cent.  This screen's backlight has a floor: every setting below 16% gives the same light
                # (the firmware's table maps backlight values 1-40 of 255 to one level), so the steps stop here
                # and no press is wasted.  The firmware's own steps of 5 would go on down to 5.

DIM_STEPS = [100, 70, 48, 32]       # per cent of the picture's own brightness, used once the backlight is at its floor
DIM_FILE = "/storage/.config/reados/dim.level"
DIM_PID = "/tmp/reados-dim.pid"

def dim_step():
    try:
        level = int(open(DIM_FILE).read().strip())
    except (OSError, ValueError):
        return 0
    return min(range(len(DIM_STEPS)), key=lambda i: abs(DIM_STEPS[i] - level))

def set_dim(step):
    """Hand the new level to reados-dim.py.  False if it is not running: then the screen cannot be dimmed."""
    try:
        pid = int(open(DIM_PID).read())
        with open(DIM_FILE + ".new", "w") as f:
            f.write("%d\n" % DIM_STEPS[step])
        os.replace(DIM_FILE + ".new", DIM_FILE)
        os.kill(pid, signal.SIGUSR1)
        return True
    except (OSError, ValueError) as err:
        log("dim: %s" % err)
        return False

def backlight_setting():
    try:
        for line in open("/storage/.config/system/configs/system.cfg", errors="replace"):
            if line.startswith("display.brightness="):
                return int(line.split("=", 1)[1])
    except (OSError, ValueError):
        pass
    return 50

def brightness(direction):
    """The firmware's own steps of 5 down to the backlight's floor; below that, steps that darken the picture."""
    step, now = dim_step(), backlight_setting()
    if direction == "down" and now <= FLOOR:
        if step < len(DIM_STEPS) - 1:
            set_dim(step + 1)
        return
    if direction == "up" and step > 0:
        if set_dim(step - 1):
            return
    shell = {"down": 'if [ "$now" -le 20 ]; then brightness set %d; else brightness down; fi' % FLOOR,
             "up":   'if [ "$now" -lt %d ]; then brightness set 20; else brightness up; fi' % FLOOR}[direction]
    subprocess.Popen(["/bin/sh", "-c", ". /etc/profile; now=$(get_setting display.brightness); now=${now:-50}; " + shell],
                     stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

def splash(line1, line2=""):
    """The power-down card, over whatever is showing. False if it could not be started."""
    try:
        env = dict(SESSION)
        socks = [f for f in os.listdir("/run/0-runtime-dir") if f.startswith("sway-ipc.")]
        if socks:      # the menu must not be full-screen underneath, or the card is never drawn (see recents)
            subprocess.run(["swaymsg", "-s", "/run/0-runtime-dir/" + socks[0],
                            '[app_id="emulationstation"] fullscreen disable'],
                           stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=3)
        subprocess.Popen(["python3", "/storage/.config/reados/reados-splash.py", "60", line1, line2],
                         env=env, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        time.sleep(0.8)                        # long enough to be on screen before the game closes
        return True
    except Exception as ex:
        log("splash: %r" % ex)
        return False

RESUME = "/storage/.config/reados/resume"       # the game that was running when the handheld was switched off
RECENT = "/storage/.config/reados/recent.tsv"   # written by runemu.sh: time, system, file

def note_resume():
    """Remember the running game, so the next power-on goes straight back into it."""
    try:
        rom = open(RECENT, encoding="utf-8", errors="replace").read().splitlines()[-1].split("\t")[2]
        with open(RESUME + ".new", "w", encoding="utf-8") as f:
            f.write(rom + "\n"); f.flush(); os.fsync(f.fileno())
        os.replace(RESUME + ".new", RESUME)
        log("resume noted: %s" % os.path.basename(rom))
    except (OSError, IndexError) as err:
        log("resume not noted: %s" % err)

def resume_last():
    """At power-on: if a game was running at switch-off, start it again once the menu is up.
    The note is removed first, so a game that will not start cannot trap the handheld in a loop."""
    try:
        rom = open(RESUME, encoding="utf-8").read().strip()
        os.unlink(RESUME)
    except OSError:
        return
    if not rom:
        return
    for _ in range(90):                        # the menu answers on this port once its lists are loaded
        try:
            urllib.request.urlopen("http://localhost:1234/caps", timeout=2).read()
            break
        except urllib.error.HTTPError:
            break                              # any answer at all means it is listening
        except Exception:
            time.sleep(1)
    else:
        log("resume: the menu never came up")
        return
    time.sleep(2.5)
    for _ in range(30):                        # the SD card is mounted a little after this program starts
        if os.path.exists(rom):
            break
        time.sleep(1)
    else:
        log("resume: game not found: %s" % rom)
        return
    if pids("retroarch") or pids("runemu.sh"):
        log("resume: skipped, something is already running")
        return                                 # something was started by hand meanwhile
    try:
        req = urllib.request.Request("http://localhost:1234/launch", data=rom.encode("utf-8"), method="POST")
        urllib.request.urlopen(req, timeout=5).read()
        log("resume: back into %s" % os.path.basename(rom))
    except Exception as err:
        log("resume failed: %s" % err)

def switch_off(fds):
    log("hold: switching off")
    game = bool(pids("retroarch"))
    if game:
        take_picture()                         # before the card covers the game
        note_resume()
    if not splash("saving and" if game else "powering down", "powering down" if game else ""):
        backlight(False)                       # no card: a dark screen says "you can let go now"
    close_game(picture=False)
    # A console that loses power with the key still down starts straight up again, so wait for the release.
    if key_is_down(fds, True, 20):
        log("key still held after 20 s")
    time.sleep(1.0)                            # the card stays readable for a moment
    log("power off")
    subprocess.run(["systemctl", "poweroff"])
    time.sleep(30)
    backlight(True)                            # still running? give the screen back

def main():
    devs = devices_with(KEY_POWER)
    pads = [d for d in devices_with(KEY_HOME_BTN) if d not in devs]
    log("started, power on " + (", ".join(devs) or "nothing") + "; home on " + (", ".join(pads) or "nothing"))
    if not devs:
        time.sleep(5)
        raise SystemExit(1)                    # systemd starts it again
    threading.Thread(target=resume_last, daemon=True).start()
    fds = [os.open(d, os.O_RDONLY | os.O_NONBLOCK) for d in devs]
    pad_fds = [os.open(d, os.O_RDONLY | os.O_NONBLOCK) for d in pads]
    keyboard = Keyboard()
    home_at = None                             # when Home went down, or None
    home_was_recents = False
    menu_at, menu_used = None, False           # when Menu went down; whether it was used with the D-pad
    down_at = None                             # when the key went down, or None
    ignore_until = 0.0                         # the press that wakes the console is not a tap
    asleep = slept()
    while True:
        timeout = None if down_at is None else max(0.0, down_at + HOLD_SECONDS - time.monotonic())
        ready, _, _ = select.select(fds + pad_fds, [], [], timeout)
        now = time.monotonic()
        if slept() - asleep > 0.5:             # it has been asleep since we last looked
            asleep = slept()
            down_at = None
            ignore_until = now + 1.5
            log("woke up")
        for fd in ready:
            try:
                data = os.read(fd, EVENT.size * 64)
            except BlockingIOError:
                continue
            for off in range(0, len(data) - EVENT.size + 1, EVENT.size):
                _, _, etype, code, value = EVENT.unpack_from(data, off)
                if etype == EV_KEY and fd in pad_fds and code in (KEY_MENU_BTN, DPAD_UP, DPAD_DOWN):
                    if code == KEY_MENU_BTN:
                        if value == 1:
                            menu_at, menu_used = now, False
                        elif value == 0 and menu_at is not None:
                            held, menu_at = now - menu_at, None
                            if not menu_used and held < MENU_TAP_SECONDS and now >= ignore_until:
                                menu_tap(keyboard)
                    elif value == 1 and menu_at is not None:
                        menu_used = True
                        brightness("up" if code == DPAD_UP else "down")
                    continue
                if etype == EV_KEY and fd in pad_fds and code == PAD_Y and value == 1 and now >= ignore_until:
                    y_press(keyboard)
                    continue
                if etype == EV_KEY and code == KEY_HOME_BTN and fd in pad_fds:
                    if value == 1:
                        home_at = now
                        home_was_recents = recents_open()      # that press closes the recents screen; not ours
                    elif value == 0 and home_at is not None:
                        held, home_at = now - home_at, None
                        if held < HOME_TAP_SECONDS and now >= ignore_until and not home_was_recents:
                            home_tap(keyboard)
                    continue
                if etype != EV_KEY or code != KEY_POWER or now < ignore_until or fd not in fds:
                    continue
                if value == 1 and down_at is None:
                    down_at = now
                elif value == 0 and down_at is not None:
                    down_at = None
                    if tell_music(signal.SIGUSR1):
                        log("tap: music lock or unlock")
                        continue
                    log("tap: sleep")
                    subprocess.run(["systemctl", "suspend"])
                    ignore_until = time.monotonic() + 1.5
        if down_at is not None and time.monotonic() - down_at >= HOLD_SECONDS:
            down_at = None
            switch_off(fds)

if __name__ == "__main__":
    signal.signal(signal.SIGTERM, lambda *a: os._exit(0))
    main()
