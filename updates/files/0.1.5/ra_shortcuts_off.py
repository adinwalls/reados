#!/usr/bin/env python3
"""Turn off every RetroArch controller shortcut in a retroarch.cfg, for good.

An empty ("nul") shortcut is not enough: RetroArch then uses the one from the controller's own file
(autoconfig), and dArkOS's files bring shortcuts back, such as Function + Right for fast forward.
So each shortcut is pointed at a controller button and axis that do not exist (99). The "enable hotkey"
line stays empty, so the keyboard keys that darkkeys sends (F1 = menu, Esc = quit) still work, and
Function + R2 fast forward is done by darkkeys through RetroArch's command port.

Usage: ra_shortcuts_off.py retroarch.cfg [more.cfg ...]   (a file that is missing is skipped)"""
import os, re, sys

SHORTCUTS = """toggle_fast_forward hold_fast_forward toggle_slowmotion hold_slowmotion rewind pause_toggle frame_advance
reset exit_emulator close_content menu_toggle save_state load_state state_slot_increase state_slot_decrease screenshot
fps_toggle statistics_toggle audio_mute volume_up volume_down osk_toggle toggle_fullscreen shader_next shader_prev
shader_toggle movie_record_toggle recording_toggle streaming_toggle disk_eject_toggle disk_next disk_prev
cheat_toggle cheat_index_plus cheat_index_minus netplay_game_watch netplay_ping_toggle game_focus_toggle
desktop_menu_toggle overlay_next grab_mouse_toggle ai_service runahead_toggle preempt_toggle
replay_slot_increase replay_slot_decrease""".split()


def fix(path):
    if not os.path.isfile(path):
        return
    text = open(path, encoding="utf-8", errors="replace").read()
    lines = text.splitlines()
    want = {}
    for name in SHORTCUTS:
        want["input_%s_btn" % name] = '"99"'
        want["input_%s_axis" % name] = '"+99"'
    # any other shortcut already in the file (not a player's button, not the enable-hotkey line)
    for line in lines:
        m = re.match(r"^(input_([a-z0-9_]+)_(btn|axis))\s*=", line)
        if m and not m.group(2).startswith("player") and not m.group(2).startswith("enable_hotkey"):
            want.setdefault(m.group(1), '"99"' if m.group(3) == "btn" else '"+99"')
    out, done = [], set()
    for line in lines:
        k = line.split("=", 1)[0].strip()
        if k in want:
            out.append("%s = %s" % (k, want[k])); done.add(k)
        else:
            out.append(line)
    out += ["%s = %s" % (k, v) for k, v in want.items() if k not in done]
    new = "\n".join(out) + "\n"
    if new != text:
        mode = os.stat(path).st_mode & 0o777
        open(path + ".new", "w", encoding="utf-8").write(new)
        os.chmod(path + ".new", mode)
        os.replace(path + ".new", path)


for p in sys.argv[1:]:
    fix(p)
