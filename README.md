# readOS

A calm, minimalist system for the **A10 mini V4** handheld. Black on white, lower-case type, nothing on screen you don't need.
It is built on top of [dArkOS](https://github.com/christianhaitian/dArkOS).

![The Wi-Fi screen](preview/wifi-preview.png)

## Quick start (no terminal)

> **Not available yet:** the ready-made readOS file in step 1 has not been published. Until it is, the only way to install is the
> builder's route further down this page.

### What you need

- An A10 mini V4.
- A microSD card, 16 GB or larger. **Everything on it will be erased.**
- A card reader and a computer (Windows, Mac or Linux).

### 1. Download readOS

Open the [Releases page](https://github.com/adinwalls/reados/releases) and download the newest file ending in `.img.xz`.
You don't need to unzip it.

### 2. Put it on the card

1. Download and open [balenaEtcher](https://etcher.balena.io). It's free.
2. Click **Flash from file** and choose the readOS file.
3. Click **Select target** and choose your microSD card.
4. Click **Flash** and wait until it says it's finished.

On Windows, messages may pop up saying a drive needs formatting. Click **Cancel** on every one.

### 3. First start

1. Put the card in the console and press the power button.
2. Wait. The first start takes a few minutes while the system sets itself up, and the console may restart on its own.
3. When you see the list of systems, it's ready.

### 4. Add your games

readOS comes with no games. Use only games you own.

1. Turn the console off (hold the power button) and put the card back in your computer.
2. Open the drive called **EASYROMS**.
3. Drop each game into the folder for its system: `gb` for Game Boy, `gba` for Game Boy Advance, `snes` for Super Nintendo, `psx` for PlayStation, and so on.
4. Eject the card safely, put it back in the console and turn it on.

Game names are tidied automatically. "Super Mario Land (World) (Rev 1)" shows as "super mario land". Your files are not renamed.

### The buttons

| Do this | What happens |
|---|---|
| Tap **power** | Sleep, and wake again |
| Hold **power** | Saves your game and turns off. Next time you turn on, you're back in that game |
| Tap **Function** | Opens the menu |
| Hold **Function** during a game | Saves and goes back to the game list |
| Hold **Function**, press D-pad up or down | Brightness |
| Volume buttons | Volume |

In a game, the menu has three things: **save state**, **load state** and **close content** (leave the game).
You rarely need them, because your game is saved for you whenever you leave it or turn off.

### Wi-Fi

1. From the list of systems, tap **Function**.
2. Choose **options**, then **Wi-Fi**.
3. Pick your network, type the password with the D-pad, and press **Start** to connect.

The same screen lets you forget a network or turn Wi-Fi off.

### Colours

There are six looks: **Paper, Ink, Teal, Midnight, Plum** and **Sage**.
Tap **Function**, choose **UI settings**, then **theme set**, and pick one.

### If something goes wrong

- **Nothing on screen after a few minutes:** flash the card again from step 2. If it still fails, try a different card.
- **A game doesn't appear:** check it is in the right system folder on EASYROMS.
- **A game won't start:** some systems, such as PlayStation, need extra system files that readOS can't include. Put yours in the `bios` folder on EASYROMS.
- **To start over:** flash the card again. Copy your games and saves off EASYROMS first.

---

# For builders

Everything below is for people changing readOS itself. It needs a Linux PC and a terminal.

readOS is an overlay applied to a **copy** of `dArkOS_A10MINIv4_trixie_*.img`. Your original image and SD card stay untouched.

Parts of this section are out of date and many "untested" notes below are now confirmed on the console.

## What it does

| Goal | Change | Status |
|---|---|---|
| Power: tap = sleep, hold 1.2 s = shut down | `darkkeys.py` takes over the power key (ogage no longer sees it) | untested |
| Function tap = menu everywhere | Sends the menu key of whatever is in front: F1 for EmulationStation and RetroArch, Esc for PPSSPP, M for DraStic, Esc for GZDoom/LZDoom/ECWolf (last three unverified). Other emulators: add `process=KEY_NAME` lines to `/home/ark/.config/.darkkeys.menu` | untested |
| Function hold = exit game | Hold Function alone for 1.5 s during a game. RetroArch gets Esc twice (clean quit, so auto-save runs). Other emulators get SIGTERM, then SIGKILL after 4 s. Nothing happens in EmulationStation | untested; non-RetroArch emulators may not save on SIGTERM |
| Hold to start | `holdtostart.sh` powers back off at boot if the power key is not held. **Off by default.** The PMIC powers on at any press, so the hold must last the whole boot (several seconds) | experimental |
| Simpler menu | Hides every system not in `overlay/keep-systems.txt`, moves other tools to `/opt/system/.hidden`, installs the one `es-theme-paper` theme (see below) | works on config copy |
| Auto save / resume | `savestate_auto_save` and `savestate_auto_load` set to true in RetroArch (64-bit and 32-bit) | RetroArch cores only |

Existing system-wide shortcuts (ogage, from its upstream source; the shipped binary may differ): hold Function and press D-pad Up/Down for brightness, D-pad Left/Right or R1/L1 for volume. The volume buttons also work on their own. These work in every emulator.

## The interface themes (Paper, Ink, Teal, Midnight, Plum, Sage)
A single e-ink style theme: black on white, set in lower-case Lora-based type. Preview: `preview/theme-preview.png`
(a drawing made with the real fonts, **not** a screenshot from the console).

- **Game view (default):** the game name sits centred vertically, left-aligned and large, with the system name beneath it in smaller italic.
  If you scrape artwork, the game's screenshot shows behind the text, very faint.
- **List view:** the one theme option. Change it in the Start menu under UI settings, Theme options, "game view".
  The abbreviated system name shows once at the top, not beside every row. A different label per row isn't possible in a theme.
- **Menu:** large text in a rounded frame. The game behind it is only dimmed, not blurred, because the theme can't blur.
- **Lower case everywhere:** the font draws capitals as lower-case letters, so names and the built-in menus are lower case with no code change.
  The font is a renamed, modified copy of Lora (the licence reserves the name). Licence: `overlay/theme-assets/OFL.txt`.
- **Fade transition** between screens. Custom animations would need EmulationStation rebuilt.
- **Artwork scraping:** built into EmulationStation (Start menu, Scraper). ScreenScraper works best with a free account
  from screenscraper.fr, entered in the same menu. It needs Wi-Fi.
- **Other colours:** `python3 tools/build_all.py overlay/themes overlay/theme-assets` rebuilds all six themes (Paper, Ink, Teal, Midnight, Plum, Sage), each its own folder; the old single-palette command regenerates the
  theme in another palette, and then you run the install again. Fonts are rebuilt with `tools/make_fonts.py`.
- **Untested in the real program.** I could only check that the files are well-formed. If something is misplaced on the device,
  the likely suspects are the system list (vertical carousel, left alignment) and the game-view text boxes. Send me a photo and I'll adjust.

## RetroArch in-game menu (prototype)
The install switches RetroArch (64 and 32-bit) from its pixel-font menu to **Ozone**, in the white theme, with Ozone's fonts replaced by our
lower-case Lora-based ones. The quick menu (the one you open mid-game) is cut down to resume, save/load state, restart and close.
The main-menu entries a player doesn't need are hidden, the sidebar is collapsed, and the game behind is faded. Settings live in
`overlay/retroarch-menu.cfg`.
- **Untested on the console.** Check that it opens quickly, the text is readable at 640x480 (`menu_scale_factor` in that file; raise or lower it),
  and nothing is cut off.
- **Go back:** set `menu_driver = "rgui"` in `/home/ark/.config/retroarch/retroarch.cfg` (and `retroarch32`), or copy the `retroarch.cfg.pre-minimal`
  file back over it. Ozone's original fonts are kept next to the new ones as `regular.ttf.orig` and `bold.ttf.orig`.
- It can't be a rounded pop-up over a blurred game; Ozone is a full-screen list. That would need a separate custom menu program.
- Other emulators (PPSSPP, DraStic and so on) have their own menus and are not changed.

## Before you start

You need:
- A Linux PC with `sudo` (the rootfs is btrfs, so the PC kernel must support it).
- About 8 GB free disk space for the image copy.
- A **spare** SD card of at least 8 GB for testing. Keep your working card as it is.
- This folder (`darkos-minimal`) and the original `.img` file.

Optional first: edit `overlay/keep-systems.txt` (systems that stay visible) and `overlay/keep-tools.txt` (tools that stay in the menu). Lines starting with `#` are comments.

## Install: step by step

Run these in a terminal on your PC. Replace the paths if yours differ.

### 1. Make a working copy of the image

```bash
cp ~/Downloads/dArkOS_A10MINIv4_trixie_11172026.img ~/Documents/custom.img
```

Everything below changes `custom.img` only.

### 2. Mount the copy's root filesystem (read-write)

```bash
sudo mkdir -p /mnt/darkos
sudo mount -o loop,offset=121634816 ~/Documents/custom.img /mnt/darkos
```

Check it worked. You should see folders such as `etc`, `home` and `opt`:

```bash
ls /mnt/darkos
```

If you see an error instead, make sure nothing else is mounted on `/mnt/darkos` (`sudo umount /mnt/darkos`) and retry.

### 3. Apply the overlay

```bash
cd ~/Documents/darkos-minimal
sudo ./apply.sh /mnt/darkos
```

It prints six steps (`== 1/6` to `== 6/6`) and ends with `done.` If it stops with an error, nothing outside the mounted copy has changed. Fix the problem and run it again.

### 4. Unmount

```bash
sudo umount /mnt/darkos
```

This step matters: unmounting writes everything to `custom.img`.

### 5. (Optional) Turn on hold-to-start

Skip this the first time. It is experimental, and if it misbehaves you can boot with it off to recover.

```bash
sudo mkdir -p /mnt/darkboot
sudo mount -o loop,offset=16777216 ~/Documents/custom.img /mnt/darkboot
sudo touch /mnt/darkboot/holdstart
sudo umount /mnt/darkboot
```

To turn it off later, delete the `holdstart` file from the small FAT drive on the SD card.

### 6. Write the image to the spare SD card

Find the card's device name. Check the size so you pick the right one:

```bash
lsblk -o NAME,SIZE,MODEL,TRAN
```

Then write the image. **This erases the card.** Replace `/dev/sdX` with the card, for example `/dev/sdb`, and **never** use your PC's own disk:

```bash
sudo dd if=~/Documents/custom.img of=/dev/sdX bs=4M status=progress conv=fsync
sync
```

You can use balenaEtcher instead of `dd` if you prefer.

### 7. Boot and test

1. Put the card in the A10 mini and power on.
2. Wait for EmulationStation. The first boot can take longer than usual because dArkOS sets itself up.
3. Work through the checks below.

## First checks on the device

Do these before trusting the overlay. They need SSH access, and `sudo` works without a password on dArkOS.

1. **Which code is the Function button?** Run `sudo evtest`, pick "GO-Super Gamepad", and press Function. The default is **708** (`BTN_TRIGGER_HAPPY5`, ogage's hotkey). If it reports something else, create `/home/ark/.config/.darkkeys.conf` containing `FN_BUTTON=<code or name>`, then run `sudo systemctl restart darkkeys`.
2. **Tap Function in EmulationStation.** The menu should open. If it doesn't, the keyboard Start key is not F1.
3. **Tap Function in a RetroArch game and a PPSSPP game.** Each should open its menu.
4. **Hold Function for 1.5 s in a game.** You should return to EmulationStation. For RetroArch, relaunch the game and confirm it resumes where you left off.
5. **Power button.** A tap should sleep, and a 1.2 s hold should shut down.

Tuning, all in `/home/ark/.config/.darkkeys.conf` (one `NAME=value` per line): `HOLD_SECONDS` (power hold), `TAP_SECONDS` (Function tap length), `EXIT_SECONDS` (Function hold), `FN_BUTTON`. After a change, run `sudo systemctl restart darkkeys`.

## Function or power button not working: read the log
The daemon writes everything it does to `darkkeys.log` on the small FAT drive (`/boot/darkkeys.log` on the console).
Pull the card, put it in the PC, open the small drive (named BOOT) and open `darkkeys.log`. It shows:
- whether the daemon started and which input devices it found (`device ...` lines),
- whether anything reports the Function code (a `WARNING: no device reports code` line means the default 708 is wrong),
- the first 300 button presses with their code names (`event ... BTN_...`). Press Function a few times, then read which code appears.
  Put that code in `/home/ark/.config/.darkkeys.conf` as `FN_BUTTON=<code>`,
- every tap, hold and key sent (`Function released after ...`, `sent KEY_F1`, `power held: shutting down`).

To update just the daemon on a card that is already written, without re-flashing (on the PC, with the card in; replace `/dev/sdX2`):
```bash
sudo mkdir -p /mnt/card && sudo mount /dev/sdX2 /mnt/card
sudo install -m 755 ~/Documents/darkos-minimal/overlay/usr/local/bin/darkkeys.py /mnt/card/usr/local/bin/darkkeys.py
sudo umount /mnt/card
```

## If something goes wrong

- **Overlay misbehaves:** re-flash your original image or card, or disable just the daemon with `sudo systemctl disable --now darkkeys`.
- **Boots and powers straight off:** hold-to-start is on and the hold was too short. Delete `holdstart` from the small FAT drive.
- **Menu is missing something you want:** add its name to `keep-systems.txt` or `keep-tools.txt`, then repeat the install from step 1 on a fresh copy.
- **Restoring a hidden tool:** hidden items are in `/opt/system/.hidden`. Move one back into `/opt/system`.

## Before a public release

Do not ship ROMs or BIOS files. Check the dArkOS and RetroArch licence terms for redistributing a remix.
