#!/usr/bin/env python3
"""darkkeys - power button and Function-button behaviour for the minimal dArkOS build.

Power button (grabbed exclusively so ogage no longer sees it):
    tap                  -> suspend
    hold HOLD_SECONDS    -> shut down (fires while still held)
Function button (observed only, nothing grabbed):
    tap -> opens the menu of whatever is in front: EmulationStation, RetroArch, PPSSPP, ...
           by sending that program's own menu key from a virtual keyboard
    hold EXIT_SECONDS alone while a game runs -> exit the game back to EmulationStation
    hold RECENTS_SECONDS alone on the lists -> the recents screen (darkrecents.sh): the last five games
    held with R2 in a RetroArch game -> fast forward on with one press, off with the next (no holding;
                                        RetroArch's own shortcuts are all off)
    used with other buttons -> untouched, so volume/brightness hotkeys keep working

Everything it does is logged to /boot/darkkeys.log (the small FAT drive, readable from a PC with the
card in it). The first 300 button events from every input device are logged with their code names,
so the real Function-button code can be read from the log if the default is wrong.
"""
import signal
import fcntl, os, re, socket, struct, select, subprocess, threading, time, traceback
from evdev import InputDevice, UInput, ecodes as e, list_devices

HOLD_SECONDS = 1.2      # power hold to shut down
TAP_SECONDS = 0.35      # Function tap max length
EXIT_SECONDS = 1.5      # Function hold (alone) that exits the running game
RECENTS_SECONDS = 1.0   # Function hold (alone) on the lists that opens the recents screen
FF_BUTTON = None        # evdev code of R2 for Function + R2 = fast forward; None = read RetroArch's controller file
FF_AFTER = 0.10         # R2 counts only this long after Function went down (Function itself also reports L2/R2)
# EmulationStation ignores our virtual keyboard and only listens to the controller, so Function has to move
# something on the real controller to open its menu. The A10 mini has no analog sticks, but its driver still
# lists them, so the menu is tied to "right stick pushed right" (es_input.cfg, written by apply.sh) and Function
# reports that movement. No physical control produces it, which leaves Start and Select free to do nothing.
ES_MENU_AXIS = e.ABS_RX
FN_COMPANIONS = {312, 313}   # BTN_TL2/BTN_TR2: on the A10 mini V4 the Function button fires these too
RESUME_FILE = "/home/ark/.config/darkresume.cmd"
RECENT_FILE = "/home/ark/.config/reados-recent.tsv"   # one line per game started, for the recents screen
SHOTS = "/home/ark/.config/reados-shots"              # SHOTS/<system folder>/<game>.bmp: where each game was left
FN_BUTTON = 708         # BTN_TRIGGER_HAPPY5 = ogage's HOTKEY (the Function button). Check /boot/darkkeys.log
LOG_EVENTS = 300        # how many raw button events to log (0 = none)
CONF = "/home/ark/.config/.darkkeys.conf"   # optional KEY=VALUE overrides
MENU_CONF = "/home/ark/.config/.darkkeys.menu"
LOG_FILES = ["/boot/darkkeys.log", "/tmp/darkkeys.log"]
# Process name -> key that opens that program's menu.
#   retroarch*        input_menu_toggle = "f1" in retroarch.cfg                    (verified in config)
#   PPSSPPSDL         Pause = 1-111, keyboard Escape, in controls.ini               (verified in config)
#   drastic           controls_a[CONTROL_INDEX_MENU] = 109, the "m" key             (verified in config)
#   gzdoom lzdoom ecwolf   Escape is the engine's default menu key                  (NOT in config; unverified)
# Deliberately unmapped: mupen64plus (Esc quits the game) and emulators with no known keyboard menu
# (flycast, duckstation, yabasanshiro, solarus, scummvm, ...). Add lines to MENU_CONF to map them.
MENU_KEYS = {"retroarch": e.KEY_F1, "retroarch32": e.KEY_F1, "PPSSPPSDL": e.KEY_ESC,
             "drastic": e.KEY_M, "gzdoom": e.KEY_ESC, "lzdoom": e.KEY_ESC, "ecwolf": e.KEY_ESC}
SHELLS = {"bash", "sh", "dash", "sudo", "timeout", "perfmax", "perfnorm", "stdbuf", "gptokeyb"}


def log(msg):
    line = time.strftime("%H:%M:%S ") + msg
    print(line, flush=True)
    for path in LOG_FILES:
        try:
            if os.path.exists(path) and os.path.getsize(path) > 200000:
                open(path, "w").close()
            with open(path, "a") as f:
                f.write(line + "\n")
                f.flush(); os.fsync(f.fileno())     # survive a hard power cut
            return
        except Exception:
            continue


def load_conf():
    global HOLD_SECONDS, TAP_SECONDS, EXIT_SECONDS, FN_BUTTON, LOG_EVENTS, RECENTS_SECONDS, FF_BUTTON
    try:
        for line in open(CONF):
            k, _, v = line.strip().partition("=")
            if k == "HOLD_SECONDS": HOLD_SECONDS = float(v)
            elif k == "TAP_SECONDS": TAP_SECONDS = float(v)
            elif k == "EXIT_SECONDS": EXIT_SECONDS = float(v)
            elif k == "RECENTS_SECONDS": RECENTS_SECONDS = float(v)
            elif k == "FF_BUTTON": FF_BUTTON = int(v)
            elif k == "LOG_EVENTS": LOG_EVENTS = int(v)
            elif k == "FN_BUTTON": FN_BUTTON = int(v) if v.isdigit() else e.ecodes[v]
    except Exception:
        pass
    try:   # optional per-program menu keys, one "processname=KEY_NAME" per line
        for line in open(MENU_CONF):
            k, _, v = line.strip().partition("=")
            if k and v in e.ecodes: MENU_KEYS[k] = e.ecodes[v]
    except Exception:
        pass


def run(cmd):
    log("run: " + cmd)
    subprocess.Popen(cmd, shell=True)


def running(name):
    return subprocess.run(["pgrep", "-x", name], capture_output=True).returncode == 0


def key_name(code):
    n = e.keys.get(code) or e.BTN.get(code)
    if isinstance(n, list):
        n = n[0]
    return n or str(code)


def es_pid():
    """PID of the EmulationStation binary. Process names are cut to 15 characters, and the
    launcher script shares the same cut name, so pgrep cannot find it: check the exe path."""
    for p in os.listdir("/proc"):
        if not p.isdigit():
            continue
        try:
            if os.path.basename(os.readlink(f"/proc/{p}/exe")) == "emulationstation":
                return p
        except Exception:
            pass
    raise RuntimeError("no emulationstation process")


def menu_key():
    """Key that opens the menu of the program in front, or None if unknown."""
    for name, key in MENU_KEYS.items():
        if running(name):
            log(f"menu: {name} running -> {key_name(key)}")
            return key
    try:   # EmulationStation with no child process = nothing launched
        pid = es_pid()
        kids = subprocess.run(["pgrep", "-P", pid], capture_output=True, text=True).stdout.strip()
        if not kids:
            log("menu: EmulationStation idle -> menu")
            return "ES"
        log("menu: a game is running but its program has no menu key mapped")
    except Exception as ex:
        log(f"menu: emulationstation not found ({ex})")
    return None


def descendants(pid):
    out = []
    kids = subprocess.run(["pgrep", "-P", str(pid)], capture_output=True, text=True).stdout.split()
    for k in kids:
        out.append(int(k)); out += descendants(k)
    return out


def comm_of(pid):
    try:
        return open(f"/proc/{pid}/comm").read().strip()
    except Exception:
        return ""


class LegacyUInput:
    """Virtual keyboard through the old uinput write() API.
    python-evdev uses UI_DEV_SETUP, which kernels before 4.5 (this one is 4.4) reject with EINVAL."""
    def __init__(self, keys, name):
        self.fd = os.open("/dev/uinput", os.O_WRONLY | os.O_NONBLOCK)
        fcntl.ioctl(self.fd, 0x40045564, e.EV_KEY)          # UI_SET_EVBIT
        fcntl.ioctl(self.fd, 0x40045564, e.EV_SYN)
        for k in keys:
            fcntl.ioctl(self.fd, 0x40045565, k)             # UI_SET_KEYBIT
        dev = struct.pack("80sHHHHi", name.encode(), 0x03, 0x1, 0x1, 1, 0) + b"\0" * (4 * 64 * 4)
        os.write(self.fd, dev)
        fcntl.ioctl(self.fd, 0x5501)                        # UI_DEV_CREATE
    def write(self, etype, code, val):
        os.write(self.fd, struct.pack("llHHi", 0, 0, etype, code, val))
    def syn(self):
        self.write(e.EV_SYN, 0, 0)

def make_keyboard():
    keys = list(range(1, 249))
    try:
        return UInput({e.EV_KEY: keys}, name="darkkeys-virtual-keyboard")
    except Exception as ex:
        log(f"UInput failed ({ex}); using the legacy uinput interface")
        return LegacyUInput(keys, "darkkeys-virtual-keyboard")

def tap_key(ui, key):
    ui.write(e.EV_KEY, key, 1); ui.syn()
    time.sleep(0.08)
    ui.write(e.EV_KEY, key, 0); ui.syn()


def music_pid():
    """The readOS music player, if it is running. It gets Function and power presses instead of the usual actions."""
    try:
        pid = int(open("/tmp/darkmusic.pid").read().strip())
        if b"darkmusic" in open(f"/proc/{pid}/cmdline", "rb").read():
            return pid
    except Exception:
        pass
    return None


def tell_music(sig, what):
    pid = music_pid()
    if not pid:
        return False
    try:
        os.kill(pid, sig); log(f"music: {what}"); return True
    except Exception as ex:
        log(f"music: could not signal ({ex})"); return False


def pids_of(name):
    return [int(p) for p in subprocess.run(["pgrep", "-x", name], capture_output=True, text=True).stdout.split()]


def game_running():
    if running("retroarch") or running("retroarch32"):
        return True
    try:
        return bool(descendants(es_pid()))
    except Exception:
        return False


def save_resume():
    """Remember the running RetroArch game so the next boot goes straight back into it."""
    for name in ("retroarch", "retroarch32"):
        for pid in pids_of(name):
            try:
                args = open(f"/proc/{pid}/cmdline", "rb").read().decode(errors="replace").split("\0")
                args = [a for a in args if a]
                core, rom = args[args.index("-L") + 1], args[-1]
                with open(RESUME_FILE, "w") as f:
                    f.write(f"{name}\n{core}\n{rom}\n")
                    f.flush(); os.fsync(f.fileno())
                os.chmod(RESUME_FILE, 0o666)
                log(f"resume saved: {name} {os.path.basename(core)} {os.path.basename(rom)}")
                return True
            except Exception as ex:
                log(f"resume: could not read game of {pid}: {ex}")
    return False


def current_game():
    """(emulator, core, game file) of the RetroArch game running now, or None."""
    for name in ("retroarch", "retroarch32"):
        for pid in pids_of(name):
            try:
                args = open(f"/proc/{pid}/cmdline", "rb").read().decode(errors="replace").split("\0")
                args = [a for a in args if a]
                return name, args[args.index("-L") + 1], args[-1], pid
            except Exception:
                continue
    return None


def note_games(seen):
    """Add each newly started RetroArch game to RECENT_FILE (keeps the last 100 lines)."""
    game = current_game()
    if not game or game[3] in seen:
        return
    seen.add(game[3])
    name, core, rom, _ = game
    if not rom.startswith("/roms"):
        return
    try:
        try:
            lines = open(RECENT_FILE, encoding="utf-8", errors="replace").read().splitlines()[-99:]
        except FileNotFoundError:
            lines = []
        lines.append(f"{int(time.time())}\t{name}\t{core}\t{rom}")
        with open(RECENT_FILE + ".new", "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")
        os.chmod(RECENT_FILE + ".new", 0o666)
        os.replace(RECENT_FILE + ".new", RECENT_FILE)
        log(f"recent: {os.path.basename(rom)}")
    except Exception as ex:
        log(f"recent: could not note the game: {ex}")


def ra_setting(name, key):
    try:
        for line in open(f"/home/ark/.config/{name}/retroarch.cfg", encoding="utf-8", errors="replace"):
            k, _, v = line.partition("=")
            if k.strip() == key:
                return v.strip().strip('"')
    except OSError:
        pass
    return ""


def picture_folders(name, rom):
    """Where RetroArch may put a screenshot: its screenshot folder (and the folders in it), or the game's folder."""
    folders = []
    d = ra_setting(name, "screenshot_directory").replace("~", "/home/ark", 1)
    if d and d != "default":
        folders.append(d)
    folders.append(os.path.dirname(rom))
    out = []
    for folder in folders:
        out.append(folder)
        try:
            out += [os.path.join(folder, x) for x in os.listdir(folder) if os.path.isdir(os.path.join(folder, x))]
        except OSError:
            pass
    return out


def png_files(folders):
    found = set()
    for root in folders:
        try:
            found.update(os.path.join(root, f) for f in os.listdir(root) if f.lower().endswith(".png"))
        except OSError:
            pass
    return found


def take_picture():
    """Ask RetroArch for a screenshot of the running game and keep it (as a small BMP) for the recents screen.
    The screenshot is the .png that was not there before the request, whatever RetroArch named it (its
    names follow the game's file name only loosely). RetroArch writes it a frame or two later, so the
    rest is done in the background."""
    game = current_game()
    if not game:
        return False
    name, _, rom, _ = game
    folders = picture_folders(name, rom)
    before = png_files(folders)
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        sock.sendto(b"SCREENSHOT", ("127.0.0.1", 55355))
        sock.close()
    except Exception as ex:
        log(f"picture: could not ask RetroArch: {ex}")
        return False
    log(f"picture: asked RetroArch ({name}) for {os.path.basename(rom)}")

    def keep():
        found = None
        for _ in range(50):                           # up to 5 seconds
            time.sleep(0.1)
            new = [p for p in png_files(picture_folders(name, rom)) - before if not p.lower().endswith(".p8.png")]
            if new:
                found = max(new, key=lambda p: os.path.getmtime(p) if os.path.exists(p) else 0)
                break
        if not found:
            log("picture: RetroArch made no screenshot (looked in " + ", ".join(folders[:3]) + ")")
            return
        size = -1
        for _ in range(20):                           # wait until RetroArch has finished writing it
            time.sleep(0.15)
            now = os.path.getsize(found) if os.path.exists(found) else -1
            if now == size and now > 0:
                break
            size = now
        out_dir = os.path.join(SHOTS, os.path.basename(os.path.dirname(rom)))
        out = os.path.join(out_dir, os.path.splitext(os.path.basename(rom))[0] + ".bmp")
        try:
            os.makedirs(out_dir, exist_ok=True)
            r = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", found, "-vf", "scale=-2:240",
                                "-pix_fmt", "bgr24", out + ".new.bmp"], capture_output=True, timeout=20)
            if r.returncode == 0:
                os.replace(out + ".new.bmp", out)
                log(f"picture: kept {out}")
            else:
                log(f"picture: ffmpeg failed: {r.stderr.decode(errors='replace')[-200:]}")
        except Exception as ex:
            log(f"picture: {ex}")
        finally:
            try: os.remove(found)                     # never leave screenshots in the games' folders
            except OSError: pass
    threading.Thread(target=keep, daemon=True).start()
    return True


def r2_code(pad):
    """The evdev code of R2 on the built-in controller, read from RetroArch's own file for it (input_r2_btn).
    RetroArch's udev driver numbers a controller's buttons in code order, joystick buttons first; this repeats
    that numbering. Falls back to BTN_TR2."""
    if FF_BUTTON is not None:
        return FF_BUTTON
    try:
        folder = ra_setting("retroarch", "joypad_autoconfig_dir").replace("~", "/home/ark", 1) or "/home/ark/.config/retroarch/autoconfig"
        if ra_setting("retroarch", "input_joypad_driver") not in ("", "udev"):
            raise RuntimeError("joypad driver is not udev")
        index = None
        for root, _, files in os.walk(folder):
            for f in files:
                if not f.endswith(".cfg"):
                    continue
                text = open(os.path.join(root, f), encoding="utf-8", errors="replace").read()
                m = re.search(r'^input_device\s*=\s*"([^"]*)"', text, re.M)
                b = re.search(r'^input_r2_btn\s*=\s*"?(\d+)"?', text, re.M)
                if m and b and m.group(1) == pad.name:
                    index = int(b.group(1))
        if index is None:
            raise RuntimeError(f"no RetroArch controller file for '{pad.name}' with an R2 button")
        keys = set(pad.capabilities().get(e.EV_KEY, []))
        order = [c for c in range(0x120, 0x300) if c in keys] + [c for c in range(0x100, 0x120) if c in keys]
        code = order[index]
        log(f"fast forward: R2 is RetroArch button {index}, code {key_name(code)} ({code})")
        return code
    except Exception as ex:
        log(f"fast forward: {ex}; using BTN_TR2")
        return e.BTN_TR2


FF_ON = threading.Event()        # set while fast forward is on (Function + R2 switches it)


def fast_forward_loop():
    """Keeps fast forward on while FF_ON is set: RetroArch's command port only has fast forward as a
    toggle that some builds treat as a hold, and as a hold that lasts one frame per message. So readOS keeps
    it on itself, by sending the hold message about a hundred times a second, and simply stops to turn it
    off. It switches off by itself when the game closes."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    while True:
        FF_ON.wait()
        checked = 0.0
        while FF_ON.is_set():
            now = time.monotonic()
            if now - checked > 1.0:
                checked = now
                if not (running("retroarch") or running("retroarch32")):
                    FF_ON.clear()
                    log("fast forward: off (the game closed)")
                    break
            try:
                sock.sendto(b"FAST_FORWARD_HOLD", ("127.0.0.1", 55355))
            except Exception as ex:
                log(f"fast forward: {ex}")
                FF_ON.clear()
                break
            time.sleep(0.008)


def fast_forward():
    """Function + R2 in a RetroArch game: fast forward on with one press, off with the next."""
    if not (running("retroarch") or running("retroarch32")):
        return False
    if FF_ON.is_set():
        FF_ON.clear()
        log("Function + R2: fast forward off")
    else:
        FF_ON.set()
        log("Function + R2: fast forward on")
    return True


def open_recents():
    """Function held on the lists: show the recents screen. Not while a game, the music player or a tool runs."""
    if game_running() or music_pid():
        return False
    try:
        es_pid()
    except Exception:
        log("recents: the menu is not running")
        return False
    log("Function held: recents")
    run("systemd-run --no-block --unit=reados-recents-$(date +%s) /usr/local/bin/darkrecents.sh")
    return True


def exit_game(ui):
    """Close the running game and let EmulationStation take over again. Returns False if no game."""
    ra = pids_of("retroarch") + pids_of("retroarch32")
    if ra:
        log("exit: RetroArch, sending Esc twice")
        for _ in range(2):          # quit_press_twice = true in retroarch.cfg; this is a clean quit
            tap_key(ui, e.KEY_ESC); time.sleep(0.25)
        victims = ra
    else:
        try:
            tree = descendants(es_pid())
        except Exception:
            log("exit: emulationstation not found")
            return False
        if not tree:
            log("exit: no game running")
            return False
        # kill the emulator itself, not the launcher script that cleans up after it
        victims = [p for p in tree if comm_of(p) and comm_of(p) not in SHELLS]
        log("exit: SIGTERM to " + ", ".join(f"{p}:{comm_of(p)}" for p in victims))
        for pid in victims:
            try: os.kill(pid, 15)
            except Exception: pass
    def reaper():                    # anything still alive 4 s later is killed hard
        time.sleep(4)
        for pid in victims:
            if os.path.exists(f"/proc/{pid}"):
                log(f"exit: SIGKILL {pid}")
                try: os.kill(pid, 9)
                except Exception: pass
    threading.Thread(target=reaper, daemon=True).start()
    return True


def quit_when_contentless():
    """"close content" in the in-game menu leaves RetroArch sitting in its own main menu.
    Ask RetroArch over its local command port whether a game is still loaded; if not, quit it."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.settimeout(0.3)
    addr = ("127.0.0.1", 55355)
    seen = set()
    while True:
        time.sleep(0.5)
        try:
            note_games(seen)
            if not (running("retroarch") or running("retroarch32")):
                time.sleep(1.0)
                continue
            sock.sendto(b"GET_STATUS", addr)
            reply = sock.recv(512).decode(errors="replace")
            if "CONTENTLESS" in reply:
                log("RetroArch has no game loaded: quitting it")
                for _ in range(2):
                    sock.sendto(b"QUIT", addr); time.sleep(0.2)
                time.sleep(1.5)
        except socket.timeout:
            pass
        except Exception as ex:
            log(f"contentless check: {ex}")
            time.sleep(5)


def open_devices():
    devs = []
    for path in list_devices():
        try:
            d = InputDevice(path)
            if d.name.startswith("darkkeys"):
                continue
            if e.EV_KEY in d.capabilities():
                devs.append(d)
        except Exception as ex:
            log(f"skip {path}: {ex}")
    return devs


FN_HELD_FLAG = "/run/reados-fn-held"    # while it exists, ogage's volume changes are dropped (ogage-bin/amixer)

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
    log(f"darkkeys start: FN_BUTTON={FN_BUTTON} ({key_name(FN_BUTTON)}) HOLD={HOLD_SECONDS} TAP={TAP_SECONDS} EXIT={EXIT_SECONDS}")
    devs = []
    for _ in range(30):                 # input devices can appear a little late
        devs = open_devices()
        if any(e.KEY_POWER in d.capabilities().get(e.EV_KEY, []) for d in devs):
            break
        time.sleep(1)
    power = None
    for d in devs:
        has_power = e.KEY_POWER in d.capabilities().get(e.EV_KEY, [])
        has_fn = FN_BUTTON in d.capabilities().get(e.EV_KEY, [])
        log(f"device {d.path}: '{d.name}' power={has_power} function_button={has_fn}")
        if has_power and power is None:
            power = d
    if power is None:
        log("WARNING: no device with KEY_POWER found; power handling disabled")
    else:
        try:
            power.grab()
            log(f"grabbed power key on {power.path}")
        except Exception as ex:
            log(f"WARNING: could not grab {power.path}: {ex}; ogage will also handle the power key")
    if not any(FN_BUTTON in d.capabilities().get(e.EV_KEY, []) for d in devs):
        log(f"WARNING: no device reports code {FN_BUTTON}; press buttons and read the event lines below to find the real Function code")

    try:
        ui = make_keyboard()
        log("virtual keyboard created")
    except Exception as ex:
        log(f"ERROR: cannot create virtual keyboard: {ex}")
        raise

    pad = next((d for d in devs if FN_BUTTON in d.capabilities().get(e.EV_KEY, [])), None)
    ff_code = r2_code(pad) if pad else e.BTN_TR2
    threading.Thread(target=quit_when_contentless, daemon=True).start()
    threading.Thread(target=fast_forward_loop, daemon=True).start()
    fds = {d.fd: d for d in devs}
    power_down = None; power_fired = False
    fn_down = None; fn_dirty = False; fn_fired = False; fn_in_game = True
    logged = 0

    while True:
        waits = []
        if power_down is not None and not power_fired:
            waits.append(power_down + HOLD_SECONDS - time.monotonic())
        if fn_down is not None and not fn_dirty and not fn_fired:
            waits.append(fn_down + (EXIT_SECONDS if fn_in_game else RECENTS_SECONDS) - time.monotonic())
        timeout = max(0.0, min(waits)) if waits else None
        r, _, _ = select.select(list(fds), [], [], timeout)

        if power_down is not None and not power_fired and time.monotonic() - power_down >= HOLD_SECONDS:
            power_fired = True
            in_game = game_running()
            log(f"power held: shutting down ({'in game' if in_game else 'menu'})")
            try:
                if not save_resume():
                    try: os.remove(RESUME_FILE)
                    except FileNotFoundError: pass
                if take_picture():
                    time.sleep(0.4)          # a moment for RetroArch to take it before the game closes
                if exit_game(ui):            # close the game first so RetroArch writes its auto-save
                    for _ in range(40):
                        if not game_running():
                            break
                        time.sleep(0.1)
                    log("power held: game closed")
            except Exception as ex:
                log(f"power held: could not close game ({ex})")
            # own systemd unit: the shutdown must survive this service being restarted
            mode = "game" if in_game else "menu"
            run(f"systemd-run --no-block /usr/local/bin/darkoff.sh {mode} || /usr/local/bin/darkoff.sh {mode}")
        if fn_down is not None and not fn_dirty and not fn_fired and \
                time.monotonic() - fn_down >= (EXIT_SECONDS if fn_in_game else RECENTS_SECONDS):
            fn_fired = True
            if not tell_music(signal.SIGHUP, "Function held: unlock"):
                if game_running():
                    log("Function held: exit game")
                    if take_picture():
                        time.sleep(0.4)
                    exit_game(ui)
                else:
                    open_recents()

        for fd in r:
            dev = fds[fd]
            try:
                events = list(dev.read())
            except Exception as ex:
                log(f"read error on {dev.path}: {ex}")
                fds.pop(fd, None)
                continue
            for ev in events:
                if ev.type != e.EV_KEY:
                    continue
                if LOG_EVENTS and logged < LOG_EVENTS and ev.value in (0, 1):
                    logged += 1
                    log(f"event {dev.name}: {key_name(ev.code)} ({ev.code}) {'down' if ev.value else 'up'}")
                if dev is power and ev.code == e.KEY_POWER:
                    if ev.value == 1:
                        power_down, power_fired = time.monotonic(), False
                    elif ev.value == 0:
                        if power_down is not None and not power_fired:
                            if not tell_music(signal.SIGUSR1, "power tap: lock or unlock"):
                                log("power tap: suspend")
                                run("sudo systemctl suspend")
                        power_down = None
                elif ev.code == FN_BUTTON:
                    if ev.value == 1:
                        fn_down, fn_dirty, fn_fired = time.monotonic(), False, False
                        fn_in_game = game_running() or bool(music_pid())
                        fn_held(True)
                    elif ev.value == 0:
                        fn_held(False)
                    if ev.value == 0 and fn_down is not None:
                        held = time.monotonic() - fn_down
                        log(f"Function released after {held:.2f}s (dirty={fn_dirty} fired={fn_fired})")
                        if not fn_dirty and not fn_fired and held <= TAP_SECONDS and tell_music(signal.SIGUSR2, "Function tap"):
                            pass
                        elif not fn_dirty and not fn_fired and held <= TAP_SECONDS:
                            key = menu_key()
                            if key == "ES":      # ES ignores our keyboard: report the unused right stick pushed right
                                try:
                                    info = dict(dev.capabilities(absinfo=True).get(e.EV_ABS, [])).get(ES_MENU_AXIS)
                                    if info is None:
                                        raise RuntimeError("the controller lists no right-stick axis")
                                    for v in (info.max, (info.max + info.min) // 2):
                                        dev.write(e.EV_ABS, ES_MENU_AXIS, v); dev.write(e.EV_SYN, 0, 0)
                                        time.sleep(0.08)
                                    log(f"menu: moved the right stick on {dev.name} (range {info.min}..{info.max})")
                                except Exception as ex:
                                    log(f"could not open the menu: {ex}")
                            elif key:
                                if key == e.KEY_F1 and take_picture():
                                    time.sleep(0.2)     # the picture is of the game, not of its menu
                                tap_key(ui, key)
                                log(f"sent {key_name(key)}")
                        fn_down = None
                elif ev.value == 1 and fn_down is not None and ev.code == ff_code and \
                        time.monotonic() - fn_down >= FF_AFTER and fast_forward():
                    fn_dirty = True     # Function + R2: fast forward; Function's release is then no tap
                elif ev.value == 1 and fn_down is not None and ev.code not in FN_COMPANIONS:
                    fn_dirty = True     # another button pressed while Function held
                    log(f"with Function held: {key_name(ev.code)} ({ev.code})")


if __name__ == "__main__":
    try:   # dArkOS runs "killall python3" after every game; a different process name keeps us alive
        import ctypes
        ctypes.CDLL(None).prctl(15, b"darkkeys", 0, 0, 0)
    except Exception as ex:
        log(f"could not rename process: {ex}")
    while True:
        try:
            main()
        except Exception:
            log("CRASH:\n" + traceback.format_exc())
            time.sleep(2)
