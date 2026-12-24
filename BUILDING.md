# Building readOS

Everything below is for people changing readOS itself. It needs a Linux PC with `sudo` and a terminal.

readOS is not a fork of dArkOS. It is a set of files and settings (the `overlay` folder) that `apply.sh` lays over a finished dArkOS system for the **A10 mini V4**. There are two ways to use it:

- **Build a release image** from an untouched dArkOS download. This is what users flash.
- **Update a card in place** that already runs dArkOS or readOS. This is the quick way to try a change.

## Build a release image

You need the dArkOS image for the A10 mini V4 (`dArkOS_A10MINIv4_trixie_*.img`) and about 10 GB of free disk space.

```bash
sudo ./build.sh ~/Downloads/dArkOS_A10MINIv4_trixie_11172026.img
```

Without an argument it uses the newest matching image in `~/Downloads`. It only reads the dArkOS image and never touches an SD card. The script:

1. Copies the image to `dist/readOS-<version>-A10MINIv4.img` and mounts the copy.
2. Runs `apply.sh` on it with the release trims on (see below).
3. Checks that the image holds no saved Wi-Fi networks, no game-name cache and no shell history.
4. Releases the freed space, so removed files do not stay in the download.
5. Compresses it to `dist/readOS-<version>-A10MINIv4.img.xz` and writes a `.sha256` file next to it.

Compressing takes several minutes. The result must stay under 2 GB (2,147,483,648 bytes), GitHub's limit for one release file; the script says so if it is over. Version 0.1.0 comes out at about 1.84 GB.

### What a release image leaves out

These two trims run only in `build.sh`. A card updated in place keeps everything it had.

- **Emulator cores.** Only the RetroArch cores named in `overlay/keep-cores.txt` stay. `tools/trim_cores.py` deletes the rest and removes them from the system list, so every system still has a working default.
- **Game folders.** dArkOS creates the EASYROMS drive on first start from a list of folders. `tools/trim_roms.py` cuts that list down to the systems in `overlay/keep-systems.txt`.

Cores cannot be downloaded on the console afterwards, so a system that is not in both lists cannot be played.

## Test before publishing

Flash the file from `dist` to a card with balenaEtcher and start the console with it. This is the only test of dArkOS's first-start setup together with readOS's trimmed folder list. Check that:

1. It reaches the readOS menu. The first start takes a few minutes and may restart by itself.
2. The EASYROMS drive holds folders only for the systems readOS keeps.
3. A game launches after you copy one over.
4. **options**, then **update**, says "up to date".

## Publish a release

Releases are published by the `release` workflow (`.github/workflows/release.yml`) whenever an update reaches `main`:

- **`VERSION` raised (A10 mini):** it builds `readOS-<version>-A10MINIv4.img.xz` and creates release `v<version>`, with the GKD 350H Ultra files attached as well. Notes come from `.github/release-notes/v<version>.md` when it exists, and otherwise from `.github/release-template.md` with one line for each update commit since the last release.
- **Only `ports/gkd350h/VERSION` raised:** the GKD 350H Ultra files on the newest release are replaced.

The workflow builds the A10 mini image from the previous release's image with `tools/rebuild_from_release.sh`, which runs `apply.sh` and the release trims over it, so it needs no dArkOS download. To build from dArkOS by hand instead, use `build.sh` as above and attach the files to the release yourself.

The GKD 350H Ultra files on a release are the update archive from `updates/gkd350h/files` and `readOS-gkd350h-install.sh` (`ports/gkd350h/tools/install.sh`), which puts readOS on a handheld over SSH the same way its **update** option does.

The release also carries `readOS-gkd350h-<version>-card.img.xz`, a small microSD card image that installs readOS without a computer connection. Build it with `python3 ports/gkd350h/tools/make_card.py` (needs `mtools`, `dosfstools` and `xz`; no root). It holds only readOS's own files and a start-up script: the handheld starts its own firmware from internal storage with one extra step that runs the same `update.sh` from the card. How it works is described in `ports/gkd350h/card/`. `--remove` builds the card that takes readOS off again; it is not attached to releases until it has been tested on a handheld.

Test on a console before an update reaches `main`: a release goes out as soon as it does.

## Publish an update to consoles

The console's **update** menu item reads two files from this repository's `main` branch:

- `updates/latest`: line 1 is the newest version, line 2 the checksum of the update script.
- `updates/update.sh`: the script a console runs, as root, when its own version is older.

To ship an update: write the steps into `updates/update.sh` (it must work from any older version), raise `VERSION`, then run:

```bash
tools/update_latest.sh
```

Commit and push. Consoles are offered the update as soon as it is on `main`, so test first on another branch: a card whose BOOT partition holds a file named `reados-channel` containing a branch name follows that branch instead.

After a successful update the console records the new version and restarts the menu. It does not reboot: a full reboot from the updater left the A10 mini on a black screen. An update that needs more than a menu restart has to restart what it changed itself.

The updater on the console is `/opt/system/Update.sh`. An update script can replace it like any other file. dArkOS's own updater is kept in `/opt/system/.hidden/Update.sh` and is not used, because its updates know nothing about readOS.

## Update a card in place

With the card in the PC, find its device name. Check the sizes so you pick the card and not a PC disk:

```bash
lsblk -o NAME,SIZE,FSTYPE,LABEL
```

The card has three partitions: `BOOT`, `ROOTFS` and `EASYROMS`. Replace `sdX` below with its name.

```bash
sudo mkdir -p /mnt/card /mnt/cardboot
```

```bash
sudo mount /dev/sdX2 /mnt/card
```

```bash
sudo mount /dev/sdX1 /mnt/cardboot
```

```bash
sudo ./apply.sh /mnt/card /mnt/cardboot
```

```bash
sudo umount /mnt/card /mnt/cardboot
```

`apply.sh` prints six steps and ends with `done.` It can be run again at any time. Without the second argument everything is installed except the boot logo. If a mount command prints an error, stop: running `apply.sh` after a failed mount writes into an empty folder on the PC, not the card.

## What readOS changes

| Goal | How |
|---|---|
| Power: tap to sleep, hold 1.2 s to save and turn off | `darkkeys.py` takes over the power key. `darkoff.sh` shows the power-off screen |
| Back in your game at the next start | The running game is noted at power-off and `darkboot.sh` starts it again before the menu. RetroArch saves and loads its state automatically |
| Function tap opens the menu everywhere | `darkkeys.py` acts on whatever is in front: in EmulationStation it reports the unused right stick (see below), and it sends F1 to RetroArch and Esc to PPSSPP. Other emulators: add `process=KEY_NAME` lines to `/home/ark/.config/.darkkeys.menu` |
| Function hold leaves a game | Hold Function alone for 1.5 s. RetroArch gets a clean quit, so its auto-save runs. Other emulators are asked to stop and may not save |
| Short system list | Systems not in `overlay/keep-systems.txt` are hidden. A system shows only once its folder holds a game |
| Short tools list | Tools not in `overlay/keep-tools.txt` move to `/opt/system/.hidden`. Nothing is deleted |
| Clean game names | `darknames.py` runs at each start, before the menu. It shortens names, recognises badly named files by fingerprint against the No-Intro lists, and hides duplicate copies. Files are not renamed. If it takes longer than 1.5 s, a "tidying your roms…" screen shows |
| Wi-Fi screen | `darkwifi.py`, started by `/opt/system/Wi-Fi.sh`. If it cannot start, dArkOS's own Wi-Fi tool runs instead |
| Fast forward | Function + R2 in a RetroArch game: `darkkeys.py` switches fast forward on with one press and off with the next: while it is on, it sends `FAST_FORWARD_HOLD` to RetroArch's command port about a hundred times a second, and it switches off by itself when the game closes. R2's code is read from RetroArch's own controller file (`input_r2_btn`); set `FF_BUTTON` in `.darkkeys.conf` to override. All of RetroArch's controller shortcuts are pointed at a button that does not exist (`tools/ra_shortcuts_off.py`), because an empty one lets the controller file's shortcut back in |
| Recents | Hold Function on the lists for 1 s: `darkkeys.py` runs `darkrecents.sh`, which stops EmulationStation and shows `darkrecents.py`: the last five games, each with a picture. `darkkeys.py` notes every game RetroArch starts in `/home/ark/.config/reados-recent.tsv`, and asks RetroArch for a screenshot (command port 55355) when a game is left by Function hold, Function tap or power hold; the new picture, whatever its name, is kept as a BMP in `/home/ark/.config/reados-shots` and the screenshot itself is deleted. A writes the game to `darkresume.cmd` and EmulationStation is started again, so `darkboot.sh` starts the game first, as after power-off |
| Music | A `music` entry in the menu, played by `darkmusic.py` (ffplay). It appears once `/roms/music` holds songs |
| Updates | `/opt/system/Update.sh`, described above |
| One look | Six themes in one lowercase typeface, a matching RetroArch menu, boot logo and splash screens, and no dArkOS loading pictures |
| No dArkOS shortcuts in games | RetroArch's controller shortcuts (Select+Start to quit, Select with a shoulder button to save or load, and the rest) are cleared. dArkOS's quit daemon for stand-alone emulators (`killer_daemon`, Select+Start) is replaced by a do-nothing program. PPSSPP's save-state and load-state buttons are removed |
| Start and Select do nothing in the menus | EmulationStation only listens to the controller, so its menu action is moved in `/etc/emulationstation/es_input.cfg` from the Start button to "right stick pushed right". The A10 mini has no sticks, but its driver lists them, and `darkkeys.py` reports that movement when Function is tapped. Select's line is removed, so the list options menu it opened is not reachable |
| No screen filters | 0.1.0 ships with none. Game Boy keeps a green palette. To bring a filter back, set `sh` per system folder in `apply.sh` |

One dArkOS shortcut is kept on purpose, because readOS documents it: hold Function and press D-pad up or down for brightness. It comes from dArkOS's `ogage` program, which also handles the volume buttons.

## The lists you can edit

Lines starting with `#` are comments.

- `overlay/keep-systems.txt`: systems that stay in the menu, and in a release image the game folders that get created.
- `overlay/keep-cores.txt`: RetroArch cores that stay in a release image.
- `overlay/keep-tools.txt`: items that stay in the options menu.

## Themes

Six themes: Paper, Ink, Teal, Midnight, Plum and Sage, each in its own folder under `overlay/themes`. Paper is the default.

- **Typeface.** "Folio Lowercase" is a modified copy of Lora that draws capitals as lowercase letters, so names and built-in menus are lowercase with no code change. Lora's licence reserves its name, which is why the font is renamed. Licence: `overlay/theme-assets/OFL.txt`. Fonts are rebuilt with `tools/make_fonts.py`.
- **Colours.** Paper's background is the off-white `ECE9E1`, also used by the boot logo and every splash screen. `python3 tools/build_all.py overlay/themes overlay/theme-assets` rebuilds all six themes from the palettes in `tools/build_theme.py`. The Wi-Fi screen has the same palettes in `darkwifi.py`.
- **First start.** A restart hangs on a black screen on this console (cause not found), so `tools/firststart_poweroff.py` changes dArkOS's first-start setup on the BOOT partition to switch off twice instead of restarting twice. `apply.sh` runs it when given the BOOT partition. The updater avoids a restart for the same reason.
- **Button hints.** EmulationStation's own hint bar cannot be edited, and would still say that Start opens the menu and Select opens options. The themes make that bar invisible and write their own line of hints in each list (`help_line` in `tools/build_theme.py`). Menus therefore show no hints.
- **Battery and Wi-Fi indicators** take the theme's text colour, set in the `screen` view at the end of each theme.
- **Splash screens.** The 640x480 pictures in `overlay/usr/local/share/darkos-minimal` (power-off, tidying, update) are drawn with ffmpeg's `drawtext` in Folio Lowercase Bold. The boot logo is `overlay/boot/logo.bmp`, stored upside down because the screen is mounted rotated; `tools/paper_logo.py` colours it.
- **Boot logo brightness.** The bootloader appears to draw the logo at full backlight, before the system applies its own brightness, so it looks brighter than the menus in the same colour.
- **Pictures in the README** are drawn with `tools/make_screens.py`, which needs the Python imaging library (PIL). They are not photos of the console.

## RetroArch in-game menu

RetroArch (64-bit and 32-bit) uses the Ozone menu in a light theme, with its fonts replaced by Folio Lowercase. The quick menu is cut down to resume, save state, load state and close content. Settings are in `overlay/retroarch-menu.cfg`.

To go back, set `menu_driver = "rgui"` in `/home/ark/.config/retroarch/retroarch.cfg` (and `retroarch32`), or copy the `retroarch.cfg.pre-minimal` file back over it. Other emulators, such as PPSSPP, keep their own menus.

## Logs

readOS writes its logs to the BOOT partition, so they can be read on any computer: take the card out, open the small drive named BOOT.

| File | What it records |
|---|---|
| `darkkeys.log` | Buttons: the devices found, the first 300 presses with their code names, every tap, hold and key sent |
| `darkboot.log` | The last start: how long tidying game names took and whether its screen was shown |
| `darkwifi.log` | The last run of the Wi-Fi screen |
| `reados-update.log` | The last update check: versions found and what happened |

## Button tuning

The Function button is code **708** (`BTN_TRIGGER_HAPPY5`) on the A10 mini V4. If `darkkeys.log` shows a `WARNING: no device reports code` line, read which code appears when Function is pressed and set it.

Settings go in `/home/ark/.config/.darkkeys.conf`, one `NAME=value` per line: `FN_BUTTON`, `HOLD_SECONDS` (power hold), `TAP_SECONDS` (Function tap length), `EXIT_SECONDS` (Function hold).

**Hold to start** is experimental and off by default: with a file named `holdstart` on the BOOT partition, the console powers back off at start unless the power key is still held. Delete the file to turn it off.

## What has been checked on a console

Checked on an A10 mini V4:

- Starting up, the menus and the six themes, power-off and return to the game.
- The music player.
- The updater: an "up to date" check and a test update that downloaded, ran and restarted the menu.
- A freshly flashed 0.1.0 release image: first start and the menu.

Not checked yet:

- The systems added for 0.1.0 (N64, Dreamcast, PSP and the smaller ones) launching from a release image. They use dArkOS's default screen shape, with no readOS setting of their own.
- The "tidying your roms…" screen. It has not yet had a start slow enough to show.

## If something goes wrong

- **readOS misbehaves:** flash the original dArkOS image again, or turn off just the button daemon with `sudo systemctl disable --now darkkeys`.
- **It starts and powers straight off:** hold-to-start is on. Delete `holdstart` from the BOOT partition.
- **The menu is missing something you want:** add its name to `keep-systems.txt` or `keep-tools.txt` and run the install again. In a release image the system's core must also be in `keep-cores.txt`.
- **Restoring a hidden tool:** hidden items are in `/opt/system/.hidden`. Move one back into `/opt/system`.

## Rules for a release

- No games and no console system files (BIOS) in the image.
- No personal accounts, keys or saved Wi-Fi networks in the image. `build.sh` checks for the networks.
- readOS is shared under dArkOS's terms: credit dArkOS, say what changed, share alike, and never sell it. See [CREDITS.md](CREDITS.md).
