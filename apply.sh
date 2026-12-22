#!/bin/bash
# Apply the minimal-dArkOS overlay to a rootfs.
# Usage: sudo ./apply.sh /path/to/rootfs [/path/to/bootfat]
# Run it against a COPY of the image, never your only card. See README.md.
set -euo pipefail
ROOT="${1:?usage: sudo $0 /path/to/rootfs [/path/to/bootfat]}"
BOOTFAT="${2:-}"
HERE="$(cd "$(dirname "$0")" && pwd)"
O="$HERE/overlay"
[ -f "$ROOT/etc/os-release" ] && [ -d "$ROOT/home/ark" ] || { echo "not a dArkOS rootfs: $ROOT"; exit 1; }
grep -q 'Debian' "$ROOT/etc/os-release" || { echo "unexpected OS"; exit 1; }
UIDGID="$(stat -c '%u:%g' "$ROOT/home/ark")"

echo "== 1/6 install daemons and services"
install -m 755 "$O/usr/local/bin/darkkeys.py"    "$ROOT/usr/local/bin/darkkeys.py"
install -m 755 "$O/usr/local/bin/holdtostart.sh" "$ROOT/usr/local/bin/holdtostart.sh"
install -d -m 755 "$ROOT/usr/local/lib/reados/ogage-bin" "$ROOT/etc/systemd/system/ogage.service.d"     # volume only on the volume buttons
install -m 755 "$O/usr/local/lib/reados/ogage-bin/amixer" "$ROOT/usr/local/lib/reados/ogage-bin/amixer"
install -m 644 "$O/etc/systemd/system/ogage.service.d/10-reados.conf" "$ROOT/etc/systemd/system/ogage.service.d/"
install -m 644 "$O/etc/systemd/system/darkkeys.service"    "$ROOT/etc/systemd/system/"
install -m 644 "$O/etc/systemd/system/holdtostart.service" "$ROOT/etc/systemd/system/"
install -m 755 "$O/usr/local/bin/darkoff.sh"  "$ROOT/usr/local/bin/darkoff.sh"
install -m 755 "$O/usr/local/bin/darkboot.sh" "$ROOT/usr/local/bin/darkboot.sh"
install -m 755 "$O/usr/local/bin/darkwifi.py"  "$ROOT/usr/local/bin/darkwifi.py"
install -m 755 "$O/usr/local/bin/darknames.py" "$ROOT/usr/local/bin/darknames.py"
install -m 755 "$O/usr/local/bin/darkmusic.py" "$ROOT/usr/local/bin/darkmusic.py"
install -m 755 "$O/usr/local/bin/darkmusic.sh" "$ROOT/usr/local/bin/darkmusic.sh"
install -m 755 "$O/usr/local/bin/darkrecents.py" "$ROOT/usr/local/bin/darkrecents.py"
install -m 755 "$O/usr/local/bin/darkrecents.sh" "$ROOT/usr/local/bin/darkrecents.sh"
# "music" entry in the main menu: EmulationStation lists the songs, darkmusic plays the chosen song's folder
SYSCFG="$ROOT/etc/emulationstation/es_systems.cfg"
if [ -f "$SYSCFG" ] && ! grep -q '<name>music</name>' "$SYSCFG"; then
  python3 - "$SYSCFG" <<'PYEOF'
import sys
p = sys.argv[1]; s = open(p).read()
block = """	<system>
		<name>music</name>
		<fullname>Music</fullname>
		<path>/roms/music/</path>
		<extension>.mp3 .MP3 .flac .FLAC .ogg .OGG .opus .OPUS .m4a .M4A .aac .AAC .wav .WAV</extension>
		<command>/usr/local/bin/darkmusic.sh %ROM%</command>
		<platform>music</platform>
		<theme>music</theme>
	</system>
"""
i = s.rfind("</systemList>")
if i >= 0:
    open(p, "w").write(s[:i] + block + s[i:])
PYEOF
fi
# before the menu starts: systems kept in order by readOS, so B on the main list opens no "go to" list
install -m 755 "$O/usr/local/bin/reados-prestart.py" "$ROOT/usr/local/bin/reados-prestart.py"
install -d -m 755 "$ROOT/etc/systemd/system/emulationstation.service.d"
install -m 644 "$O/etc/systemd/system/emulationstation.service.d/10-reados.conf" "$ROOT/etc/systemd/system/emulationstation.service.d/"
# PICO-8: a "Splore" entry and a set-up guide in its list (reados-prestart.py puts them there)
install -m 755 "$O/usr/local/bin/reados-pico8.sh" "$ROOT/usr/local/bin/reados-pico8.sh"
install -d -m 755 "$ROOT/usr/local/share/darkos-minimal"
install -m 644 "$O/usr/local/share/darkos-minimal/pico8-guide.txt" "$ROOT/usr/local/share/darkos-minimal/pico8-guide.txt"
# "books" entry: EmulationStation lists the books, darkreader shows the chosen one
install -m 755 "$O/usr/local/bin/darkreader.py" "$ROOT/usr/local/bin/darkreader.py"
install -m 755 "$O/usr/local/bin/darkreader.sh" "$ROOT/usr/local/bin/darkreader.sh"
if [ -f "$SYSCFG" ]; then
  python3 - "$SYSCFG" <<'PYEOF'
# adds the "books" entry to EmulationStation's list of systems, once
import sys
p = sys.argv[1]; s = open(p).read()
if "<name>books</name>" in s:
    sys.exit(0)
block = """	<system>
		<name>books</name>
		<fullname>Books</fullname>
		<path>/roms/books/</path>
		<extension>.epub .EPUB .txt .TXT</extension>
		<command>/usr/local/bin/darkreader.sh %ROM%</command>
		<platform>books</platform>
		<theme>books</theme>
	</system>
"""
i = s.rfind("</systemList>")
assert i >= 0, "no </systemList>"
open(p + ".new", "w").write(s[:i] + block + s[i:])
import os; os.replace(p + ".new", p)
PYEOF
fi
mkdir -p "$ROOT/usr/local/share/darkos-minimal/fonts"
install -m 644 "$O"/usr/local/share/darkos-minimal/fonts/* "$ROOT/usr/local/share/darkos-minimal/fonts/"
if ls "$O"/usr/local/share/darkos-minimal/names/*.tsv >/dev/null 2>&1; then      # No-Intro name lists for the fingerprint lookup
  mkdir -p "$ROOT/usr/local/share/darkos-minimal/names"
  install -m 644 "$O"/usr/local/share/darkos-minimal/names/* "$ROOT/usr/local/share/darkos-minimal/names/"
fi
mkdir -p "$ROOT/usr/local/share/darkos-minimal" "$ROOT/etc/systemd/system/emulationstation.service.d"
install -m 644 "$O"/usr/local/share/darkos-minimal/*.jpg "$ROOT/usr/local/share/darkos-minimal/"
install -m 644 "$HERE/LICENSE" "$HERE/CREDITS.md" "$HERE/VERSION" "$ROOT/usr/local/share/darkos-minimal/" 2>/dev/null || true      # credits and licences travel with the image
install -m 644 "$O/etc/systemd/system/emulationstation.service.d/darkboot.conf" "$ROOT/etc/systemd/system/emulationstation.service.d/"
ln -sf /etc/systemd/system/darkkeys.service    "$ROOT/etc/systemd/system/multi-user.target.wants/darkkeys.service"
ln -sf /etc/systemd/system/holdtostart.service "$ROOT/etc/systemd/system/sysinit.target.wants/holdtostart.service"

if [ "${TRIM_CORES:-0}" = 1 ]; then      # release images only (set by build.sh): an existing card keeps all its cores
  echo "== trim: keep only the cores in keep-cores.txt"
  python3 "$HERE/tools/trim_cores.py" "$ROOT" "$O/keep-cores.txt" "$O/keep-systems.txt"
  echo "== trim: game folders only for systems in keep-systems.txt"
  python3 "$HERE/tools/trim_roms.py" "$ROOT" "$O/keep-systems.txt"
fi

echo "== 2/6 menu: hide systems not in keep-systems.txt"
ES="$ROOT/home/ark/.emulationstation/es_settings.cfg"
KEEP=" $(grep -vE '^\s*(#|$)' "$O/keep-systems.txt" | tr '\n' ' ') "
HIDDEN="$(grep -oP '(?<=<name>)[^<]+' "$ROOT/etc/emulationstation/es_systems.cfg" | awk -v keep="$KEEP" '!seen[$0]++ && index(keep," "$0" ")==0' | tr '\n' ';' | sed 's/;$//')"
sed -i '/name="HiddenSystems"/d' "$ES"
echo "<string name=\"HiddenSystems\" value=\"$HIDDEN\" />" >> "$ES"

echo "== 3/6 themes: Paper, Ink, Teal, Midnight, Plum, Sage (Paper is the default)"
THEMES="$ROOT/etc/emulationstation/themes"; mkdir -p "$ROOT/tempthemes"
for t in "$THEMES"/* "$ROOT/home/ark/.emulationstation/themes"/*; do   # park any other theme so the picker shows only ours
  [ -d "$t" ] && [ ! -d "$O/themes/$(basename "$t")" ] && mv "$t" "$ROOT/tempthemes/" 2>/dev/null || true
done
[ -L "$THEMES" ] && rm -f "$THEMES"   # stock image: dangling symlink to /roms/themes on the other partition
mkdir -p "$THEMES"
rm -rf "$THEMES/es-theme-paper" "$ROOT/tempthemes/es-theme-paper"      # old single theme with a colour picker
for t in "$O"/themes/*/; do n="$(basename "$t")"; rm -rf "$THEMES/$n"; cp -a "$t" "$THEMES/$n"; done
sed -i '/name="ThemeSet"/d; /name="TransitionStyle"/d; /name="subset.gameview"/d; /name="subset.colorset"/d; /name="CollectionSystemsAuto"/d; /name="UIMode"/d; /name="SplashScreen"/d; /name="ShowHiddenFiles"/d' "$ES"
{ echo '<string name="ThemeSet" value="Paper" />'
  echo '<string name="CollectionSystemsAuto" value="favorites,recent" />'   # "last played" list in the main menu
  echo '<bool name="SplashScreen" value="false" />'    # no dArkOS loading splash
  echo '<bool name="ShowHiddenFiles" value="false" />' # duplicate copies of a game stay out of the lists
  echo '<string name="TransitionStyle" value="fade" />'; } >> "$ES"

echo "== 4/6 tools: keep only keep-tools.txt, add the readOS Wi-Fi screen and updater"
SYS="$ROOT/opt/system"; mkdir -p "$SYS/.hidden"
install -m 755 "$O/opt-system/Wi-Fi.sh" "$SYS/Wi-Fi.sh"      # dArkOS's own Wifi.sh moves to .hidden and stays as the fallback
if [ -f "$SYS/Update.sh" ] && ! grep -q "readOS updater" "$SYS/Update.sh"; then      # dArkOS's updater: kept out of the menu, its updates know nothing about readOS
  mv "$SYS/Update.sh" "$SYS/.hidden/Update.sh"
fi
install -m 755 "$O/opt-system/Update.sh" "$SYS/Update.sh"      # readOS's own updater (see updates/ in the repository)
# "indie games": the owner's own itch.io games for Game Boy, Game Boy Color and Game Boy Advance
install -m 755 "$O/opt-system/Indie Games.sh" "$SYS/Indie Games.sh"
install -m 755 "$O/usr/local/bin/darkgames.py" "$ROOT/usr/local/bin/darkgames.py"
KEEPT="$(grep -vE '^\s*(#|$)' "$O/keep-tools.txt")"
while IFS= read -r -d '' f; do
  rel="${f#$SYS/}"
  case "$rel" in .hidden/*) continue;; esac
  if ! grep -Fxq "$rel" <<<"$KEEPT"; then mkdir -p "$SYS/.hidden/$(dirname "$rel")"; mv "$f" "$SYS/.hidden/$rel"; fi
done < <(find "$SYS" -type f -name '*.sh' -print0)

echo "== 5/6 RetroArch: auto save/resume, minimal Ozone menu in our font"
setcfg() {  # setcfg FILE KEY VALUE: replace the line if present, otherwise append it
  if grep -qE "^$2 = " "$1"; then sed -i -E "s|^$2 = .*|$2 = \"$3\"|" "$1"; else echo "$2 = \"$3\"" >> "$1"; fi
}
for RA in retroarch retroarch32; do
  cfg="$ROOT/home/ark/.config/$RA/retroarch.cfg"
  [ -f "$cfg" ] || continue
  cp --update=none "$cfg" "$cfg.pre-minimal"
  setcfg "$cfg" savestate_auto_save true
  setcfg "$cfg" savestate_auto_load true
  setcfg "$cfg" video_scale_integer false
  setcfg "$cfg" video_shader_enable true
  co="$ROOT/home/ark/.config/$RA/retroarch-core-options.cfg"      # original Game Boy games in classic green
  if [ -f "$co" ]; then
    setcfg "$co" gambatte_gb_colorization internal
    setcfg "$co" gambatte_gb_internal_palette "GB - DMG"
  fi
  setcfg "$cfg" auto_shaders_enable true
  while IFS= read -r line; do
    case "$line" in ''|\#*) continue;; esac
    k="${line%% = *}"; v="${line#* = }"; v="${v%\"}"; v="${v#\"}"
    setcfg "$cfg" "$k" "$v"
  done < "$O/retroarch-menu.cfg"
  # No dArkOS button shortcuts in games (Select+Start twice to quit, Select with a shoulder button to save or load,
  # and the rest). Function and power are the only controls. Only controller buttons are cleared: the keyboard
  # keys that darkkeys sends (F1 = menu, Esc twice = quit) stay as they are.
  for c in "$cfg" "$cfg.vert"; do
    [ -f "$c" ] || continue
    sed -i -E '/^input_player[0-9]/! s/^(input_[a-z0-9_]+_(btn|axis|mbtn)) = .*/\1 = "nul"/' "$c"
    python3 "$HERE/tools/ra_shortcuts_off.py" "$c"     # and keep them off: see that file
    setcfg "$c" input_menu_toggle_gamepad_combo 0
    setcfg "$c" input_quit_gamepad_combo 0
  done
  OZ="$ROOT/home/ark/.config/$RA/assets/ozone"   # swap Ozone's fonts for our lower-case Lora-based ones
  if [ -d "$OZ" ]; then
    for f in regular bold; do
      [ -f "$OZ/$f.ttf.orig" ] || cp "$OZ/$f.ttf" "$OZ/$f.ttf.orig"
    done
    cp "$O/theme-assets/FolioLowercase-Regular.ttf" "$OZ/regular.ttf"
    cp "$O/theme-assets/FolioLowercase-Bold.ttf"    "$OZ/bold.ttf"
    [ -f "$OZ/png/retroarch.png.orig" ] || cp "$OZ/png/retroarch.png" "$OZ/png/retroarch.png.orig"
    cp "$O/retroarch-blank-logo.png" "$OZ/png/retroarch.png"      # no RetroArch logo in the menu header
  fi

  # 1:1 PAR scaling per system (4:3 for NES and SNES), no integer scaling, as content-directory overrides (config/<core>/<rom folder>.cfg)
  while IFS='|' read -r emu core dir; do
    [ "$emu" = "$RA" ] || continue
    ov="$ROOT/home/ark/.config/$RA/config/$core/$dir.cfg"
    mkdir -p "$(dirname "$ov")"; touch "$ov"
    case "$dir" in nes|snes|sufami) ar=0;; *) ar=21;; esac   # 0 = 4:3, 21 = 1:1 PAR
    setcfg "$ov" aspect_ratio_index "$ar"
    setcfg "$ov" video_scale_integer false
    sed -i '/^quick_menu_show_/d' "$ov"      # an override must not bring hidden menu rows back
    sh=""      # 0.1.0 ships with no screen filters (the Game Boy green is a core option, set above); to bring one back, set sh per folder here, e.g. gb|gbc) sh=lcd-grid-v2;; gba) sh=zfast-lcd;;
    [ -n "$sh" ] || rm -f "${ov%.cfg}.glslp"
    if [ -n "$sh" ] && [ -f "$ROOT/home/ark/.config/$RA/shaders/shaders_glsl/handheld/$sh.glslp" ]; then
      echo "#reference \"/home/ark/.config/$RA/shaders/shaders_glsl/handheld/$sh.glslp\"" > "${ov%.cfg}.glslp"
    fi
  done < "$O/retroarch-overrides.txt"
done

echo "== shortcuts: no Start or Select in the menus, no dArkOS quit combo or save/load buttons outside RetroArch"
# dArkOS starts killer_daemon beside PPSSPP, Doom and other stand-alone emulators: Select+Start kills the game.
# Its launch scripts still start and stop the service, so it stays, but runs a program that does nothing.
# Holding Function is how a game is left (darkkeys).
mkdir -p "$ROOT/etc/systemd/system/killer_daemon.service.d"
printf '[Service]\nExecStart=\nExecStart=/bin/sleep infinity\n' > "$ROOT/etc/systemd/system/killer_daemon.service.d/reados.conf"
# Menus: Start and Select do nothing. EmulationStation only listens to the controller, so its menu action is moved
# from the Start button to "right stick pushed right". The A10 mini has no sticks; darkkeys reports that movement
# when Function is tapped. The original list is put back first, so this can be run again.
for inp in "$ROOT/etc/emulationstation/es_input.cfg" "$ROOT/home/ark/.emulationstation/es_input.cfg"; do
  [ -f "$inp" ] || continue
  if [ -f "$inp.pre-minimal" ]; then cp -p "$inp.pre-minimal" "$inp"; else cp -p "$inp" "$inp.pre-minimal"; fi
  grep -q '<input name="start" type="button"' "$inp" || { echo "no Start line in $inp: left as it was"; continue; }
  sed -i -E -e '/<input name="(select|rightanalog[a-z]+)" /d' \
            -e 's|<input name="start" type="button" id="[0-9]+" value="1" />|<input name="start" type="axis" id="2" value="1" />|' "$inp"
done
# PPSSPP: no single-button save state and load state. Its own menu (tap Function) has both.
for ini in "$ROOT"/opt/ppsspp*/backupforromsfolder/ppsspp/PSP/SYSTEM/controls.ini; do
  [ -f "$ini" ] || continue
  [ -f "$ini.pre-minimal" ] || cp "$ini" "$ini.pre-minimal"
  sed -i -E '/^(Save State|Load State) = /d' "$ini"
done

echo "== branding: readOS boot logo and splash, no dArkOS welcome text"
rm -f "$ROOT"/home/ark/.config/.GameLoadingIMode*     # no dArkOS "please wait" picture when a game starts
RES="$ROOT/usr/bin/emulationstation/resources"
[ -f "$RES/splash.svg.orig" ] || cp "$RES/splash.svg" "$RES/splash.svg.orig"
install -m 644 "$O/es-resources/splash.svg" "$RES/splash.svg"
rm -f "$ROOT/etc/systemd/system/sysinit.target.wants/welcome-message.service"
if [ -n "$BOOTFAT" ] && [ -f "$BOOTFAT/logo.bmp" ]; then
  [ -f "$BOOTFAT/logo-darkos.bmp" ] || cp "$BOOTFAT/logo.bmp" "$BOOTFAT/logo-darkos.bmp"
  cp "$O/boot/logo.bmp" "$BOOTFAT/logo.bmp"
  # a restart hangs on a black screen on this console, so the first-start setup switches off instead
  if [ -f "$BOOTFAT/expandtoexfat.sh" ]; then python3 "$HERE/tools/firststart_poweroff.py" "$BOOTFAT/expandtoexfat.sh"; fi
else
  echo "   (boot logo not changed: pass the BOOT partition as a second argument)"
fi

echo "== 6/6 ownership"
chown -R "$UIDGID" "$ROOT/home/ark/.emulationstation" "$ROOT/home/ark/.config/retroarch" "$ROOT/home/ark/.config/retroarch32" 2>/dev/null || true
if [ -n "$BOOTFAT" ]; then echo "(boot partition at $BOOTFAT left as is; create an empty file named holdstart there to enable hold-to-start)"; fi
echo "done."
