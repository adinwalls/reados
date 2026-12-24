#!/usr/bin/env python3
"""Run by the "remove readOS" card when the handheld has no copy of its settings from before readOS.

readOS keeps a few settings of the stock menu and of RetroArch the way it needs them (reados-guard.py).
With readOS gone they would leave the stock menu half working: no Start button, games started through a
launcher that is no longer there.  This puts each one back:
  - to what it was in the copy readOS kept beside the file (NAME.before-reados), when there is one;
  - otherwise to the firmware's own default for that file or setting.
It must run while /storage/.config/reados is still there: the list of settings is read from the guard itself.
"""
import importlib.util, os, re, shutil, sys

ES = "/storage/.config/emulationstation"
DEFAULTS = "/usr/config"                       # the firmware's own copy of everything under /storage/.config
GUARD = "/storage/.config/reados/reados-guard.py"


def log(msg):
    print("  " + msg)


def guard():
    try:
        spec = importlib.util.spec_from_file_location("guard", GUARD)
        g = importlib.util.module_from_spec(spec); spec.loader.exec_module(g)
        return g
    except Exception as ex:
        log("could not read the list of settings (%r): whole files are put back instead" % ex)
        return None


def kept(path):
    """Put back the copy from before readOS, if readOS kept one."""
    if os.path.isfile(path + ".before-reados"):
        os.replace(path + ".before-reados", path)
        log("%s: back as it was before readOS" % os.path.basename(path))
        return True
    return False


def whole(path):
    """Put back the firmware's own copy of a file."""
    default = DEFAULTS + path[len("/storage/.config"):]
    if os.path.isfile(default):
        shutil.copyfile(default, path + ".reados-new")
        os.replace(path + ".reados-new", path)
        log("%s: the firmware's own copy" % os.path.basename(path))


def values(path, keys, sep, default):
    """Give each of keys in the file at path the firmware's value, or take the line out if it has none."""
    try:
        text = open(path, encoding="utf-8").read()
        base = open(default, encoding="utf-8").read() if default and os.path.isfile(default) else ""
    except OSError:
        return
    new = text
    for key in keys:
        pat = re.compile(r"^%s\s*=.*\n?" % re.escape(key), re.M)
        m = pat.search(base)
        line = m.group(0) if m else ""
        if line and not line.endswith("\n"):
            line += "\n"
        new = pat.sub(lambda _: line, new, count=1) if pat.search(new) else new
    if new != text:
        with open(path + ".reados-new", "w", encoding="utf-8") as f:
            f.write(new); f.flush(); os.fsync(f.fileno())
        os.replace(path + ".reados-new", path)
        log("%s: %d settings back to the firmware's" % (os.path.basename(path), len(keys)))


def menu_settings(g, themes):
    path = ES + "/es_settings.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text
    stock = sorted(t for t in themes if not t.startswith("readOS-"))
    m = re.search(r'<string name="ThemeSet" value="(readOS-[^"]*)" />', new)
    stock = [t for t in stock if os.path.isdir(os.path.join(ES, "themes", t))]
    if m:                                       # the menu falls back to any theme it has when none is named
        line = '<string name="ThemeSet" value="%s" />' % stock[0] if stock else ""
        new = new.replace(m.group(0), line)
    hidden = list(getattr(g, "HIDDEN", [])) if g else []
    m = re.search(r'<string name="HiddenSystems" value="([^"]*)" />', new)
    if m and hidden:                            # the lists readOS hid are shown again; scummvm ships hidden
        keep = [h for h in m.group(1).split(";") if h and (h not in hidden or h == "scummvm")]
        new = new.replace(m.group(0), '<string name="HiddenSystems" value="%s" />' % ";".join(keep))
    new = re.sub(r'\n[ \t]*<string name="TransitionStyle" value="instant" />', "", new)
    if new != text:
        with open(path + ".reados-new", "w", encoding="utf-8") as f:
            f.write(new); f.flush(); os.fsync(f.fileno())
        os.replace(path + ".reados-new", path)
        log("es_settings.cfg: theme, hidden lists and transitions back")


def before(path, firmware):
    """Where a file's values from before readOS are: the copy readOS kept beside it, else the firmware's."""
    return path + ".before-reados" if os.path.isfile(path + ".before-reados") else firmware


def done(path):
    try:
        os.remove(path + ".before-reados")
    except OSError:
        pass


def main():
    g = guard()
    themes = os.listdir(ES + "/themes") if os.path.isdir(ES + "/themes") else []
    old = ""
    try:                                        # the theme in use before readOS, if that is known and still here
        m = re.search(r'name="ThemeSet" value="([^"]*)"', open(ES + "/es_settings.cfg.before-reados").read())
        old = m.group(1) if m and m.group(1) in themes else ""
    except OSError:
        pass
    menu_settings(g, [old] if old else themes)
    done(ES + "/es_settings.cfg")
    for name in ("es_input.cfg", "es_systems.cfg"):          # buttons; the launcher and readOS's own lists
        if not kept(ES + "/" + name):
            whole(ES + "/" + name)
    if not g:
        return
    # settings files the owner may have changed since: only readOS's own settings in them are put back
    ra = "/storage/.config/retroarch/retroarch.cfg"
    values(ra, g.RETROARCH, " = ", before(ra, DEFAULTS + "/retroarch/retroarch.cfg")); done(ra)
    sysc = "/storage/.config/system/configs/system.cfg"
    values(sysc, g.SYSTEM_CFG, "=", before(sysc, DEFAULTS + "/system/configs/system.cfg")); done(sysc)
    pad = "/storage/joypads/gkd_atom_joypad.cfg"
    values(pad, g.JOYPAD, " = ", before(pad, "/usr/share/libretro/autoconfig/gkd_atom_joypad.cfg")); done(pad)
    done("/tmp/joypads/gkd_atom_joypad.cfg")
    options = dict(getattr(g, "CORE_OPTIONS", {}))
    opts = [("/storage/.config/retroarch/config/%s/%s.opt" % (c, c), w) for c, w in options.items()]
    for opt, wanted in opts + [(g.MELONDS_OPT, g.MELONDS)]:
        values(opt, wanted, " = ", before(opt, None)); done(opt)


if __name__ == "__main__":
    main()
