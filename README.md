<h1 align="center">readOS</h1>

<p align="center"><em>a quiet home for your games.</em></p>

<p align="center">
  <img src="preview/hero.png" alt="The readOS system list and game list" width="820">
</p>

readOS turns a retro handheld into something closer to an e-reader than a computer.
One typeface. No clutter. Turn it on and you are back in your game.

It runs on the **A10 mini V4** and, new and still in testing, on the **GKD 350H Ultra**. Both are on the [releases page](https://github.com/adinwalls/reados/releases/latest).

## Reasons you'll love readOS

- **Pick up where you left off.** Hold the power button and your game is saved. Turn it on again and you are back in the same spot.
- **Nothing to configure.** Screen shape and saving are already set for every system.
- **One button for the menu.** Tap it anywhere. Hold it with the D-pad to set the brightness.
- **No hidden shortcuts.** Start and Select are only the game's own buttons, so nothing quits or saves by accident.
- **Clean names.** "Super Mario Land (World) (Rev 1)" simply reads "super mario land". Even a badly named file is recognised and shown by its real title.
- **A Wi-Fi screen that makes sense.** Pick a network, type the password, done.
- **Updates from the menu.** One item checks for a newer readOS over Wi-Fi and installs it. Your games stay put.
- **A shelf of books.** Read EPUB and plain-text books, one calm page at a time. Each book opens where you left it.
- **Favourites.** Press Y on a game to keep it close at hand.
- **Your last five games.** Each with a picture of exactly where you stopped. Hold Function on the A10 mini, or press Home on the GKD 350H Ultra.
- **Plays your music too.** Drop songs in the music folder and a music entry appears.
- **Six colours.** From paper to midnight blue, and every readOS screen follows the one you pick.
- **One quiet typeface.** The same lowercase letters on every screen, from the boot logo to the in-game menu.

On the A10 mini there is also:

- **Your itch.io indie games.** Link your itch.io account by scanning a code with your phone, and download the Game Boy, Game Boy Color and Game Boy Advance games you own straight to the handheld.
- **Fast forward when you want it.** Function + R2 turns it on, and the same again turns it off.

On the GKD 350H Ultra there is also:

- **Bluetooth, the easy way.** Find, pair and connect a device from a screen just like the Wi-Fi one.
- **Plug in and copy.** Connect a USB cable and the card shows up on your computer. No card reader needed.
- **Dim enough for bed.** Brightness goes lower than the backlight alone allows.
- **More to play.** PlayStation, Dreamcast and Nintendo DS, all with the same menu and automatic saving. On DS, one screen fills the display and R2 swaps them.

## Six colours

<p align="center">
  <img src="preview/colours.png" alt="The six readOS colours: paper, ink, teal, midnight, plum and sage" width="820">
</p>

## Wi-Fi, without the fuss

<p align="center">
  <img src="preview/wifi-preview.png" alt="The readOS Wi-Fi screen and keyboard" width="820">
</p>

<sub>The pictures on this page are drawn with readOS's real typeface and colours. They are not photos of the console.</sub>

## What it plays

| | Systems |
|---|---|
| **Nintendo** | NES, Super Nintendo, Game Boy, Game Boy Color, Game Boy Advance, Nintendo 64, Virtual Boy, Pokémon Mini, Game & Watch |
| **Sega** | Master System, Game Gear, Mega Drive, Sega CD, 32X, Dreamcast |
| **Sony** | PlayStation, PSP |
| **Arcade** | Arcade (FinalBurn Neo and MAME 2003-Plus), Neo Geo |
| **More** | PC Engine and TurboGrafx-16, Neo Geo Pocket, WonderSwan, Atari Lynx, Atari 2600 and 7800, ColecoVision, PICO-8, TIC-80, Doom, DOS |

These are the only systems readOS plays. To keep the download small it leaves out the rest, and they can't be added later.

## Get started on the A10 mini

### What you need

- An A10 mini V4. This card does not work on other handhelds or on earlier A10 mini models. For the GKD 350H Ultra, see [readOS on the GKD 350H Ultra](#reados-on-the-gkd-350h-ultra).
- A microSD card, 16 GB or larger. **Everything on it will be erased.**
- A card reader and a computer (Windows, Mac or Linux).

### 1. Download readOS

Open the [newest release](https://github.com/adinwalls/reados/releases/latest) and download the file ending in `-A10MINIv4.img.xz`.
It is about 1.8 GB. You don't need to unzip it.

### 2. Put it on the card

1. Download and open [balenaEtcher](https://etcher.balena.io). It's free.
2. Click **Flash from file** and choose the readOS file.
3. Click **Select target** and choose your microSD card.
4. Click **Flash** and wait until it says it's finished.

On Windows, messages may pop up saying a drive needs formatting. Click **Cancel** on every one.

If balenaEtcher gives an error, [Raspberry Pi Imager](https://www.raspberrypi.com/software/) also works: choose **Use custom** and pick the readOS file.

### 3. First start

1. Put the card in the console and press the power button.
2. The console sets up the card and switches itself off. Press power to turn it on again.
3. It finishes the setup and switches off once more. Turn it on again.
4. When you see the list of systems, it's ready. This takes a few minutes in all, and only happens the first time.

### 4. Add your games

readOS comes with no games. Use only games you own.

1. Turn the console off (hold the power button) and put the card back in your computer.
2. Open the drive called **EASYROMS**.
3. Drop each game into the folder for its system. The table below lists them.
4. Eject the card safely, put it back in the console and turn it on.

Game names are tidied automatically. "Super Mario Land (World) (Rev 1)" shows as "super mario land". Your files are not renamed.
After you add a lot of games, the next start can take a little longer and shows "tidying your roms…" while it works.

A system appears in the list once its folder holds a game.

| System | Folder | | System | Folder |
|---|---|---|---|---|
| NES | `nes` | | Mega Drive | `megadrive` |
| Super Nintendo | `snes` | | Master System | `mastersystem` |
| Game Boy | `gb` | | Game Gear | `gamegear` |
| Game Boy Color | `gbc` | | Sega CD | `segacd` |
| Game Boy Advance | `gba` | | Sega 32X | `sega32x` |
| Nintendo 64 | `n64` | | Dreamcast | `dreamcast` |
| Virtual Boy | `virtualboy` | | PlayStation | `psx` |
| Pokémon Mini | `pokemonmini` | | PSP | `psp` |
| Game & Watch | `gameandwatch` | | Arcade | `arcade` |
| PC Engine | `pcengine` | | Neo Geo | `neogeo` |
| TurboGrafx-16 | `turbografx` | | Neo Geo Pocket | `ngp` |
| WonderSwan | `wonderswan` | | Neo Geo Pocket Color | `ngpc` |
| WonderSwan Color | `wonderswancolor` | | Atari Lynx | `atarilynx` |
| Atari 2600 | `atari2600` | | Atari 7800 | `atari7800` |
| ColecoVision | `coleco` | | PICO-8 | `pico-8/carts` |
| TIC-80 | `tic80` | | Doom | `doom` |
| DOS | `dos` | | Music | `music` |
| Books | `books` | | | |

**Don't forget to add your BIOS files to the `bios` folder in EASYROMS.**

### The buttons

| Do this | What happens |
|---|---|
| Tap **power** | Sleep, and wake again |
| Hold **power** | Saves your game and turns off. Next time you turn on, you're back in that game |
| Tap **Function** | Opens the menu |
| Hold **Function** during a game | Saves and goes back to the game list |
| Hold **Function**, press D-pad up or down | Brightness |
| Hold **Function** on the lists | Your last five games. Left and right browse, **A** continues, **B** goes back |
| **Function** + **R2** during a game | Fast forward on, and the same again for off |
| **Y** on a game | Adds it to your favourites |
| Volume buttons | Volume |

**Start** and **Select** do nothing in the lists. In a game they are only the game's own Start and Select, with no hidden shortcuts. The line at the bottom of each list shows the buttons you can use.

In a game, the menu has three things: **save state**, **load state** and **close content** (leave the game).
You rarely need them, because your game is saved for you whenever you leave it or turn off.

### Wi-Fi

1. From the list of systems, tap **Function**.
2. Choose **options**, then **Wi-Fi**.
3. Pick your network, type the password with the D-pad, and press **Start** to connect.

The same screen lets you forget a network or turn Wi-Fi off.

### Updates

1. Connect to Wi-Fi.
2. Tap **Function**, choose **options**, then **update**.

readOS checks for a newer version and installs it. Your games and saves stay where they are.

### Books

Put EPUB or plain-text (`.txt`) books in a `books` folder on EASYROMS. A **books** entry then appears in the list of systems. Open a book and it continues where you left it.

| Do this | What happens |
|---|---|
| D-pad right, or **A** | Next page |
| D-pad left | Previous page |
| D-pad down / up | Next chapter / start of the chapter |
| **B** | Close the book |

Books with copy protection (DRM) can't be opened, and pictures inside a book aren't shown.

### Indie games from itch.io

Your own itch.io games for Game Boy, Game Boy Color and Game Boy Advance, downloaded straight to the console.

1. Connect to Wi-Fi, tap **Function**, choose **options**, then **indie games**.
2. Scan the code on the screen with your phone, on the same Wi-Fi.
3. On your phone, open itch.io, make an API key, and paste it into the page. The console then lists your games.
4. Pick a game and press **A**. It goes into the folder for its system.

Games you've bought or claimed are listed. To see a free game, add it to a collection on itch.io first.

If your phone can't open the page, your router may keep Wi-Fi devices apart. Type the address shown under the code into a computer's browser instead, or put your key in a file named `itchio-key.txt` on the BOOT drive and open **indie games** again.

### Music

Put your songs in the `music` folder on EASYROMS, in folders by album if you like. A **music** entry then appears in the list of systems.

### Colours

There are six looks: **Paper, Ink, Teal, Midnight, Plum** and **Sage**.
Tap **Function**, choose **UI settings**, then **theme set**, and pick one.

### If something goes wrong

- **Nothing on screen after a few minutes:** flash the card again from step 2. If it still fails, try a different card.
- **A game doesn't appear:** check it is in the right system folder on EASYROMS.
- **A system is missing from the list:** it appears once its folder holds a game. Systems that are not in the table above can't be played on readOS.
- **Update says "no connection":** connect to Wi-Fi first, then try again.
- **Black screen that doesn't go away:** hold power until the console switches off, then turn it on again.
- **A game won't start:** some systems, such as PlayStation, need extra system files that readOS can't include. Put yours in the `bios` folder on EASYROMS.
- **To start over:** flash the card again. Copy your games and saves off EASYROMS first.

### Getting help

If the list above doesn't solve it, [open an issue](https://github.com/adinwalls/reados/issues/new/choose) and pick **Something isn't working** or **Question or request**. You need a free GitHub account.

It helps to say which readOS version you have and what you were doing. For button, Wi-Fi or update problems, attach the log files from the small **BOOT** drive on the card; the form says which ones.

## readOS on the GKD 350H Ultra

readOS for the GKD 350H Ultra is new and still being tested. It sits on top of the handheld's own firmware and keeps itself up to date over Wi-Fi. It has been tested on firmware version 20260613.

### Install

You install readOS from a microSD card. The card is only used once, for about a minute. It adds readOS to the handheld; it does not replace the handheld's own firmware, and your games card is not touched.

#### What you need

- A GKD 350H Ultra that still has the firmware it came with.
- A spare microSD card. Any size works, even an old small one. **Everything on it will be erased**, so don't use your games card.
- A card reader and a computer (Windows, Mac or Linux).

#### 1. Download readOS

1. Open the [Releases page](https://github.com/adinwalls/reados/releases/latest).
2. Under **Assets**, download the file whose name starts with `readOS-gkd350h` and ends with `-card.img.xz`.

It is about 10 MB. You don't need to unzip it.

#### 2. Put it on the spare card

1. Download and open [balenaEtcher](https://etcher.balena.io). It's free.
2. Put the spare card in your card reader.
3. Click **Flash from file** and choose the file you downloaded.
4. Click **Select target** and choose the spare card. Check the size shown to be sure it is the right one.
5. Click **Flash** and wait until it says it's finished.

On Windows, messages may pop up saying a drive needs formatting. Click **Cancel** on every one.

If balenaEtcher gives an error, [Raspberry Pi Imager](https://www.raspberrypi.com/software/) also works: choose **Use custom** and pick the same file.

#### 3. Install it on the handheld

1. Turn the handheld off completely.
2. Take out your games card and put the spare card in.
3. Press the power button.
4. Wait. You see the usual start-up logo, then a dark screen for a few seconds, then **readOS is installed**.
5. Leave it alone until the screen goes off. The handheld switches itself off.

This takes about a minute. You don't need Wi-Fi.

#### 4. Start readOS

1. Take the spare card out.
2. Put your games card back in.
3. Press the power button. The handheld starts in readOS.

The spare card has done its job. You can erase it and use it for anything else.

From now on, updates come over Wi-Fi: tap **Menu**, choose **options**, then **update**.

#### If the install doesn't work

- **It starts as it always did, with no "readOS is installed" screen:** the handheld didn't read the spare card. Flash the card again from step 2. If it still doesn't work, try a different card.
- **The screen stays dark for more than two minutes:** hold the power button until the handheld switches off, then start again from step 3.
- **It says "readOS was not installed" or "the card is damaged":** flash the card again from step 2.
- **Still stuck:** put the spare card in your computer, open the `reados` folder on it, and attach the file `install.log` when you [open an issue](https://github.com/adinwalls/reados/issues/new/choose).

<details>
<summary>Install over SSH instead (for advanced users)</summary>

1. Connect the handheld to Wi-Fi and turn on SSH in its network settings.
2. From a computer on the same network, sign in to the handheld over SSH as `root`.
3. Run this one line. It downloads the newest readOS for the GKD 350H Ultra, checks it, installs it and restarts the menu:

```
curl -fsSL https://github.com/adinwalls/reados/releases/latest/download/readOS-gkd350h-install.sh | sh
```

</details>

### Remove readOS

readOS never changes the handheld's own firmware or your games. When you install from the card, it also keeps a copy of the handheld's settings from before readOS, on the handheld itself.

A card that takes readOS off again and puts those settings back is being tested, and will be added to the [Releases page](https://github.com/adinwalls/reados/releases/latest) when it's ready.

> **Don't use the firmware's factory reset to remove readOS.** A factory reset also deletes the screen filters, extra emulator cores and settings the handheld came with, and those can't be downloaded again.

### The buttons

| Do this | What happens |
|---|---|
| Tap **power** | Sleep, and wake again |
| Hold **power** | Saves your game and turns off. Next time you turn on, you're back in that game |
| Tap **Function** | Opens the menu |
| Hold **Function** during a game | Saves and goes back to the game list |
| Hold **Function**, press D-pad up or down | Brightness |
| Hold **Function** on the lists | Your last five games. Left and right browse, **A** continues, **B** goes back |
| **Function** + **R2** during a game | Fast forward on, and the same again for off |
| **Y** on a game | Adds it to your favourites |
| Volume buttons | Volume |

**Start** and **Select** do nothing in the lists. In a game they are only the game's own Start and Select, with no hidden shortcuts. The line at the bottom of each list shows the buttons you can use.

In a game, the menu has three things: **save state**, **load state** and **close content** (leave the game).
You rarely need them, because your game is saved for you whenever you leave it or turn off.

### Wi-Fi

1. From the list of systems, tap **Function**.
2. Choose **options**, then **Wi-Fi**.
3. Pick your network, type the password with the D-pad, and press **Start** to connect.

The same screen lets you forget a network or turn Wi-Fi off.

### Updates

1. Connect to Wi-Fi.
2. Tap **Function**, choose **options**, then **update**.

readOS checks for a newer version and installs it. Your games and saves stay where they are.

### Books

Put EPUB or plain-text (`.txt`) books in a `books` folder on EASYROMS. A **books** entry then appears in the list of systems. Open a book and it continues where you left it.

| Do this | What happens |
|---|---|
| D-pad right, or **A** | Next page |
| D-pad left | Previous page |
| D-pad down / up | Next chapter / start of the chapter |
| **B** | Close the book |

Books with copy protection (DRM) can't be opened, and pictures inside a book aren't shown.

### Indie games from itch.io

Your own itch.io games for Game Boy, Game Boy Color and Game Boy Advance, downloaded straight to the console.

1. Connect to Wi-Fi, tap **Function**, choose **options**, then **indie games**.
2. Scan the code on the screen with your phone, on the same Wi-Fi.
3. On your phone, open itch.io, make an API key, and paste it into the page. The console then lists your games.
4. Pick a game and press **A**. It goes into the folder for its system.

Games you've bought or claimed are listed. To see a free game, add it to a collection on itch.io first.

If your phone can't open the page, your router may keep Wi-Fi devices apart. Type the address shown under the code into a computer's browser instead, or put your key in a file named `itchio-key.txt` on the BOOT drive and open **indie games** again.

### Music

Put your songs in the `music` folder on EASYROMS, in folders by album if you like. A **music** entry then appears in the list of systems.

### Colours

There are six looks: **Paper, Ink, Teal, Midnight, Plum** and **Sage**.
Tap **Function**, choose **UI settings**, then **theme set**, and pick one.

### If something goes wrong

- **Nothing on screen after a few minutes:** flash the card again from step 2. If it still fails, try a different card.
- **A game doesn't appear:** check it is in the right system folder on EASYROMS.
- **A system is missing from the list:** it appears once its folder holds a game. Systems that are not in the table above can't be played on readOS.
- **Update says "no connection":** connect to Wi-Fi first, then try again.
- **Black screen that doesn't go away:** hold power until the console switches off, then turn it on again.
- **A game won't start:** some systems, such as PlayStation, need extra system files that readOS can't include. Put yours in the `bios` folder on EASYROMS.
- **To start over:** flash the card again. Copy your games and saves off EASYROMS first.

### Getting help

If the list above doesn't solve it, [open an issue](https://github.com/adinwalls/reados/issues/new/choose) and pick **Something isn't working** or **Question or request**. You need a free GitHub account.

It helps to say which readOS version you have and what you were doing. For button, Wi-Fi or update problems, attach the log files from the small **BOOT** drive on the card; the form says which ones.

## readOS on the GKD 350H Ultra

readOS for the GKD 350H Ultra is new and still being tested. It sits on top of the handheld's own firmware and keeps itself up to date over Wi-Fi. It has been tested on firmware version 20260613.

### Install

You install readOS from a microSD card. The card is only used once, for about a minute. It adds readOS to the handheld; it does not replace the handheld's own firmware, and your games card is not touched.

#### What you need

- A GKD 350H Ultra that still has the firmware it came with.
- A spare microSD card. Any size works, even an old small one. **Everything on it will be erased**, so don't use your games card.
- A card reader and a computer (Windows, Mac or Linux).

#### 1. Download readOS

1. Open the [Releases page](https://github.com/adinwalls/reados/releases/latest).
2. Under **Assets**, download the file whose name starts with `readOS-gkd350h` and ends with `-card.img.xz`.

It is about 10 MB. You don't need to unzip it.

#### 2. Put it on the spare card

1. Download and open [balenaEtcher](https://etcher.balena.io). It's free.
2. Put the spare card in your card reader.
3. Click **Flash from file** and choose the file you downloaded.
4. Click **Select target** and choose the spare card. Check the size shown to be sure it is the right one.
5. Click **Flash** and wait until it says it's finished.

On Windows, messages may pop up saying a drive needs formatting. Click **Cancel** on every one.

If balenaEtcher gives an error, [Raspberry Pi Imager](https://www.raspberrypi.com/software/) also works: choose **Use custom** and pick the same file.

#### 3. Install it on the handheld

1. Turn the handheld off completely.
2. Take out your games card and put the spare card in.
3. Press the power button.
4. Wait. You see the usual start-up logo, then a dark screen for a few seconds, then **readOS is installed**.
5. Leave it alone until the screen goes off. The handheld switches itself off.

This takes about a minute. You don't need Wi-Fi.

#### 4. Start readOS

1. Take the spare card out.
2. Put your games card back in.
3. Press the power button. The handheld starts in readOS.

The spare card has done its job. You can erase it and use it for anything else.

From now on, updates come over Wi-Fi: tap **Menu**, choose **options**, then **update**.

#### If the install doesn't work

- **It starts as it always did, with no "readOS is installed" screen:** the handheld didn't read the spare card. Flash the card again from step 2. If it still doesn't work, try a different card.
- **The screen stays dark for more than two minutes:** hold the power button until the handheld switches off, then start again from step 3.
- **It says "readOS was not installed" or "the card is damaged":** flash the card again from step 2.
- **Still stuck:** put the spare card in your computer, open the `reados` folder on it, and attach the file `install.log` when you [open an issue](https://github.com/adinwalls/reados/issues/new/choose).

<details>
<summary>Install over SSH instead (for advanced users)</summary>

1. Connect the handheld to Wi-Fi and turn on SSH in its network settings.
2. From a computer on the same network, sign in to the handheld over SSH as `root`.
3. Run this one line. It downloads the newest readOS for the GKD 350H Ultra, checks it, installs it and restarts the menu:

```
curl -fsSL https://github.com/adinwalls/reados/releases/latest/download/readOS-gkd350h-install.sh | sh
```

</details>

### Remove readOS

You can take readOS off again at any time. Your games and the handheld's own firmware are never changed by readOS, and the installer keeps a copy of the handheld's settings from before readOS, on the handheld itself.

1. Open the [Releases page](https://github.com/adinwalls/reados/releases/latest) and download `readOS-gkd350h-remove-card.img.xz`.
2. Put it on a spare microSD card with balenaEtcher, exactly as in step 2 of the install. **Everything on that card will be erased.**
3. Turn the handheld off, take out your games card and put the spare card in.
4. Press the power button and wait. The screen says **readOS is removed**, and the handheld switches itself off.
5. Take the spare card out, put your games card back in and press the power button. The handheld starts as it did before readOS.

If readOS was installed over SSH, there is no copy of the earlier settings to put back. The card still removes readOS and brings back the handheld's own menu themes, but settings readOS changed (such as the in-game menu) stay as they are.

> **Don't use the firmware's factory reset to remove readOS.** A factory reset also deletes the screen filters, extra emulator cores and settings the handheld came with, and those can't be downloaded again. Use the remove card instead.

### The buttons

| Do this | What happens |
|---|---|
| Tap **power** | Sleep, and wake again |
| Hold **power** | Saves your game and turns off. Next time you turn on, you're back in that game |
| Tap **Menu** | Opens readOS's options on the main list, or the menu in a game |
| Hold **Menu**, press D-pad up or down | Brightness |
| Tap **Home** in a game | Saves and goes back to the game list |
| Tap **Home** on the main list | Your last five games |
| **Y** | Search on the main list, favourite in a list of games |

### Options

Tap **Menu** on the main list. You'll find **theme**, **wi-fi**, **bluetooth** and **update**.

### Books and music

Put books (`.epub` or `.txt`) in the `books` folder and songs in the `music` folder. A **books** or **music** entry then appears in the list of systems.
In a book, left and right turn the page, down skips to the next chapter and B closes the book.

### Copying games over USB

Plug the handheld into a computer with a USB cable. Its card appears like a phone does, and you can drop games into their folders.

## Coming next

Ideas, not started yet: a pop-up settings menu in games, a frosted-glass look for menus, and browsing itch.io for new games from the handheld.

---

readOS for the A10 mini is built on [dArkOS](https://github.com/christianhaitian/dArkOS). On the GKD 350H Ultra it adds to the handheld's own ROCKNIX-based firmware. Its typeface is based on Lora (SIL Open Font Licence).
Game titles are recognised using the No-Intro lists from [libretro-database](https://github.com/libretro/libretro-database) (CC-BY-SA 4.0).
It contains no games and no console system files.

readOS is free and must not be sold, on its own or on a card. Full credits and licences are in [CREDITS.md](CREDITS.md).

Want to change readOS itself? See [BUILDING.md](BUILDING.md).
