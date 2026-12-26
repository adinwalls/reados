#!/usr/bin/env python3
"""readOS guard for the GKD350H Ultra: puts readOS's own settings back.

The stock settings menu is part of the firmware's menu program and cannot be shortened, so a setting
readOS depends on can be changed there. This runs each time the list menu starts (so at every power-on,
before the menu reads its files) and restores them. Everything else in the menu is left as the user set it.
It only rewrites a file when something in it is wrong, and logs what it put back to guard.log.
"""
import os, re, shutil, sys, time

ES = "/storage/.config/emulationstation"
LOG = "/storage/.config/reados/guard.log"
THEME = "readOS-Paper"
HIDDEN = ["scummvm", "mplayer", "tools", "ports", "psp", "ps2", "saturn"]   # the last three: no RetroArch core here

SYSTEM_CFG = {                       # /storage/.config/system/configs/system.cfg
    "system.autohotkeys": "0",       # or the firmware rewrites RetroArch's shortcuts at every game start
    "global.savestates": "0",        # no save-state manager before a game: it stops the game resuming
    "key.dpad.events": "0",          # no stock Select + D-pad volume and brightness
    "key.function.a": "READOS_NONE", # no stock shortcuts on Select or Menu + volume buttons
    "key.function.b": "READOS_NONE",
    "updates.enabled": "0",          # the stock updater asks ROCKNIX's server, which does not know this handheld
    "system.language": "en_US",      # readOS is in English: a handheld left on Chinese showed "7个游戏" under the list
    "psx.emulator": "retroarch",     # games run in RetroArch, so Home, saving and the readOS menu work the same
    "psx.core": "swanstation",
    "dreamcast.emulator": "retroarch",
    "dreamcast.core": "flycast",
    "nds.emulator": "retroarch",
    "nds.core": "melondsds",
}
MELONDS = {                          # Nintendo DS: one screen at a time, filling the display; R2 swaps top and bottom
    "melonds_number_of_screen_layouts": "2",
    "melonds_screen_layout1": "top",
    "melonds_screen_layout2": "bottom",
    "melonds_show_current_layout": "disabled",
}
COLLECTIONS = ["all", "favorites", "recent"]
CORES = "/storage/.config/retroarch/config"
CORE_OPTIONS = {                     # per emulator core: /storage/.config/retroarch/config/CORE/CORE.opt
    "mGBA": {"mgba_gb_colors": "DMG Green"},      # original Game Boy games in the green of its own screen
}
MELONDS_OPT = "/storage/.config/retroarch/config/melonDS DS/melonDS DS.opt"

RETROARCH = {                        # /storage/.config/retroarch/retroarch.cfg
    "input_enable_hotkey_btn": "nul", "input_menu_toggle_btn": "nul", "input_menu_toggle": "f1",
    "input_exit_emulator_btn": "nul", "input_save_state_btn": "nul", "input_load_state_btn": "nul",
    "input_toggle_fast_forward_btn": "nul", "input_hold_fast_forward_btn": "nul", "input_rewind_btn": "nul",
    "input_fps_toggle_btn": "nul", "input_pause_toggle_btn": "nul", "input_reset_btn": "nul",
    "input_screenshot_btn": "nul", "input_state_slot_increase_btn": "nul", "input_state_slot_decrease_btn": "nul",
    "input_toggle_slowmotion_btn": "nul",
    "quit_on_close_content": "1",            # Close Content leaves the game
    "savestate_thumbnail_enable": "false",   # no preview over the in-game menu
    "network_cmd_enable": "true",
    "menu_show_rewind": "false", "menu_show_latency": "false",
    # the in-game menu, cut down to what readOS uses: resume, save, load, close, and nothing around them
    "content_show_add_entry": "0", "content_show_contentless_cores": "0", "content_show_explore": "false",
    "content_show_favorites": "false", "content_show_history": "false", "content_show_netplay": "false",
    "content_show_playlists": "false", "content_show_settings": "false", "menu_battery_level_enable": "false",
    "menu_core_enable": "false", "menu_enable_widgets": "false", "menu_framebuffer_opacity": "0.920000",
    "menu_scale_factor": "0.600000", "menu_show_configurations": "false", "menu_show_dump_disc": "false",
    "menu_show_eject_disc": "false", "menu_show_help": "false", "menu_show_information": "false",
    "menu_show_load_content": "false", "menu_show_load_core": "false", "menu_show_load_disc": "false",
    "menu_show_overlays": "false", "menu_show_quit_retroarch": "false", "menu_show_restart_retroarch": "false",
    "menu_show_sublabels": "false", "menu_show_video_layout": "false", "menu_thumbnails": "0",
    "menu_timedate_enable": "false", "ozone_collapse_sidebar": "true", "ozone_menu_color_theme": "11",
    "quick_menu_show_add_to_favorites": "false", "quick_menu_show_cheats": "false",
    "quick_menu_show_controls": "false", "quick_menu_show_download_thumbnails": "false",
    "quick_menu_show_information": "false", "quick_menu_show_options": "false",
    "quick_menu_show_recording": "false", "quick_menu_show_reset_core_association": "false",
    "quick_menu_show_restart_content": "false", "quick_menu_show_save_content_dir_overrides": "false",
    "quick_menu_show_save_core_overrides": "false", "quick_menu_show_save_game_overrides": "false",
    "quick_menu_show_savestate_submenu": "false", "quick_menu_show_set_core_association": "false",
    "quick_menu_show_shaders": "false", "quick_menu_show_streaming": "false",
    "quick_menu_show_take_screenshot": "false",
}
JOYPAD = {"input_enable_hotkey_btn": "nul", "input_menu_toggle_btn": "nul"}

fixed = []


DRY = "--dry" in sys.argv            # say what would be put back, change nothing


def write(path, text):
    if DRY:
        return
    mode = os.stat(path).st_mode & 0o777
    if not os.path.exists(path + ".before-reados"):      # kept once, so removing readOS can put the file back
        shutil.copyfile(path, path + ".before-reados")
    with open(path + ".reados-new", "w", encoding="utf-8") as f:
        f.write(text); f.flush(); os.fsync(f.fileno())
    os.chmod(path + ".reados-new", mode)
    os.replace(path + ".reados-new", path)


def key_values(path, wanted, sep, quote):
    """Make every KEY<sep>VALUE line in wanted true in the file at path."""
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text
    for key, value in wanted.items():
        line = "%s%s%s" % (key, sep, '"%s"' % value if quote else value)
        pat = re.compile(r"^%s\s*=\s*(.*)$" % re.escape(key), re.M)
        m = pat.search(new)
        if not m:
            new = new.rstrip("\n") + "\n" + line + "\n"
            fixed.append("%s: added %s" % (os.path.basename(path), key))
        elif m.group(1).strip().strip('"') != value:
            new = pat.sub(lambda _: line, new)
            fixed.append("%s: %s was %s" % (os.path.basename(path), key, m.group(1).strip()))
    if new != text:
        write(path, new)


def core_options():
    """Settings readOS makes inside an emulator core (see CORE_OPTIONS)."""
    if not os.path.isdir("/storage/.config/retroarch"):
        return
    for core, wanted in CORE_OPTIONS.items():
        path = os.path.join(CORES, core, core + ".opt")
        if not os.path.exists(path) and not DRY:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            open(path, "w").close()
        key_values(path, wanted, " = ", True)


def es_settings():
    path = ES + "/es_settings.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text

    def setting(kind, name, value, check=None, add=True):
        nonlocal new
        line = '<%s name="%s" value="%s" />' % (kind, name, value)
        m = re.search(r'<%s name="%s" value="([^"]*)" />' % (kind, re.escape(name)), new)
        if not m and not add:
            return
        if not m:
            new = new.replace("</config>", "\t" + line + "\n</config>") if "</config>" in new else new.rstrip("\n") + "\n\t" + line + "\n"
            fixed.append("menu: added %s" % name)
        elif not (check(m.group(1)) if check else m.group(1) == value):
            new = new.replace(m.group(0), line)
            fixed.append("menu: %s was %s" % (name, m.group(1)))

    themes = ES + "/themes"
    def reados_theme(name):                          # any readOS theme is fine, a stock one is not
        return name.startswith("readOS-") and os.path.isdir(os.path.join(themes, name))
    try:                                             # the theme picked in options, then theme (reados-theme.py)
        picked = "readOS-" + open("/storage/.config/reados/theme").read().strip()
    except OSError:
        picked = ""
    if reados_theme(picked):
        setting("string", "ThemeSet", picked)
    else:
        setting("string", "ThemeSet", THEME, reados_theme)
    setting("string", "TransitionStyle", "instant")
    setting("string", "UIMode", "Full", add=False)   # absent means Full
    # The menu plays whatever is in the music folder as background music unless told not to.  That folder is
    # readOS's music list, so the owner's songs would start playing by themselves in the menus.
    setting("bool", "audio.bgmusic", "false")
    # Y is search on the main list and favourite in a game list.  The menu only does either when its "all
    # games" and "favourites" lists exist, which this setting makes; the handheld ships with it, a reset drops it.
    m = re.search(r'<string name="CollectionSystemsAuto" value="([^"]*)" />', new)
    lists = [c for c in (m.group(1).split(",") if m else []) if c]
    setting("string", "CollectionSystemsAuto", ",".join(lists + [c for c in COLLECTIONS if c not in lists]),
            lambda v: all(c in v.split(",") for c in COLLECTIONS))
    m = re.search(r'<string name="HiddenSystems" value="([^"]*)" />', new)
    have = [h for h in (m.group(1).split(";") if m else []) if h]
    want = have + [h for h in HIDDEN if h not in have]
    setting("string", "HiddenSystems", ";".join(want), lambda v: all(h in v.split(";") for h in HIDDEN))
    if new != text:
        write(path, new)


def es_input():
    """The Menu button, Select and the stick button must not be mapped in the list menu: readOS handles Menu."""
    path = ES + "/es_input.cfg"
    try:
        text = open(path, encoding="utf-8").read()
        i = text.index('deviceName="gkd_atom_joypad"'); j = text.index("</inputConfig>", i)
    except (OSError, ValueError):
        return
    block = text[i:j]
    new = re.sub(r'\n[ \t]*<input name="select"[^\n]*', "", block)
    new = re.sub(r'\n[ \t]*<input name="[a-z0-9]+" type="button" id="10"[^\n]*', "", new)
    if '<input name="start" type="button" id="9"' in new:          # stock map: Start opens the menu
        new = re.sub(r'\n[ \t]*<input name="start" type="button" id="9"[^\n]*', "", new)
    # Y and X: the menu has Y as search everywhere and X as a menu of extras.  readOS reads Y itself
    # (reados-power.py: search on the main list, favourite in a game list) and X does nothing.
    new = re.sub(r'\n[ \t]*<input name="[xy]" type="button"[^\n]*', "", new)
    if new != block:
        write(path, text[:i] + new + text[j:])
        fixed.append("menu buttons: put back")


def launcher():
    """Games must start through readOS's launcher (recents, and saving so a game resumes)."""
    path = ES + "/es_systems.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = re.sub(r"<command>(?:/usr/bin/)?runemu\.sh ", "<command>/storage/.config/reados/runemu.sh ", text)
    new = re.sub(r"\n[ \t]*<(manufacturer|hardware|release)>[^\n]*", "", new)
    if new != text and new.rstrip().endswith("</systemList>"):
        write(path, new)
        fixed.append("systems: launcher or pop-up lists put back")


OWN_SYSTEMS = {       # readOS's own entries in the main list: name -> (full name, folder, file endings, command)
    "books": ("Books", "/storage/roms/books", ".epub .EPUB .txt .TXT", "/storage/.config/reados/reader.sh %ROM%"),
    "music": ("Music", "/storage/roms/music", ".mp3 .MP3 .flac .FLAC .ogg .OGG .opus .m4a .M4A .aac .wav .WAV .wma",
              "/storage/.config/reados/music.sh %ROM%"),
    "options": ("Options", "/storage/.config/reados/options", ".sh", "/bin/sh %ROM%"),
}


def own_systems():
    """Books, music and options must be in the list of systems, with readOS's own programs behind them."""
    path = ES + "/es_systems.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text
    for name, (full, folder, endings, command) in OWN_SYSTEMS.items():
        block = ("\t<system>\n\t\t<name>%s</name>\n\t\t<fullname>%s</fullname>\n\t\t<path>%s</path>\n"
                 "\t\t<extension>%s</extension>\n\t\t<command>%s</command>\n\t\t<platform>%s</platform>\n"
                 "\t\t<theme>%s</theme>\n\t</system>\n" % (name, full, folder, endings, command, name, name))
        m = re.search(r"\t<system>\n\t\t<name>%s</name>.*?\n\t</system>\n" % name, new, re.S)
        if m and m.group(0) != block:
            new = new.replace(m.group(0), block)
            fixed.append("systems: %s put back" % name)
        elif not m and new.count("</systemList>") == 1:
            new = new.replace("</systemList>", block + "</systemList>")
            fixed.append("systems: %s added" % name)
    if new != text and new.rstrip().endswith("</systemList>"):
        write(path, new)
    for folder in ("/storage/roms/books", "/storage/roms/music"):
        if not DRY and os.path.isdir("/storage/roms") and not os.path.isdir(folder):
            try:
                os.makedirs(folder)
            except OSError:
                pass


GUIDES = ["pico-8"]      # systems whose folder holds a readOS guide (guides/, autostart/055-reados-guides)


def guides():
    """A guide is a text file, so its system must list .txt among its file endings or the guide is not shown."""
    path = ES + "/es_systems.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text
    for name in GUIDES:
        m = re.search(r"(<system>\s*<name>%s</name>.*?<extension>)([^<]*)(</extension>)" % re.escape(name), new, re.S)
        if m and "</system>" not in m.group(0) and ".txt" not in m.group(2).split():
            new = new[:m.end(2)] + " .txt" + new[m.end(2):]
            fixed.append("systems: %s shows its guide" % name)
    if new != text and new.rstrip().endswith("</systemList>"):
        write(path, new)


SHORT_NAMES = {"nes": "NES", "snes": "SNES"}      # the full names shrink to small print in the main list


def short_names():
    """Systems whose full name is too long for one line of the main list go by their short name."""
    path = ES + "/es_systems.cfg"
    try:
        text = open(path, encoding="utf-8").read()
    except OSError:
        return
    new = text
    for name, full in SHORT_NAMES.items():
        m = re.search(r"(<system>\s*<name>%s</name>\s*<fullname>)([^<]*)(</fullname>)" % name, new)
        if m and m.group(2) != full:
            new = new[:m.start(2)] + full + new[m.end(2):]
            fixed.append("systems: %s was called %s" % (name, m.group(2)))
    if new != text and new.rstrip().endswith("</systemList>"):
        write(path, new)


def main():
    for step in (es_settings, es_input, launcher, own_systems, guides, short_names, core_options,
                 lambda: key_values("/storage/.config/system/configs/system.cfg", SYSTEM_CFG, "=", False),
                 lambda: key_values("/storage/.config/retroarch/retroarch.cfg", RETROARCH, " = ", True),
                 lambda: key_values(MELONDS_OPT, MELONDS, " = ", True),
                 # /tmp/joypads is the merged view of the firmware's files and ours; never write beneath it
                 lambda: key_values("/tmp/joypads/gkd_atom_joypad.cfg", JOYPAD, " = ", True)):
        try:
            step()
        except Exception as ex:                          # one file going wrong must not stop the others
            fixed.append("guard error: %r" % ex)
    if fixed and not DRY:
        try:
            with open(LOG, "a") as f:
                f.write("%s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), "; ".join(fixed) or "all in place"))
        except OSError:
            pass
    print("; ".join(fixed) or "all in place")


if __name__ == "__main__":
    main()
