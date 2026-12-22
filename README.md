<h1 align="center">readOS</h1>

<p align="center"><em>a quiet home for your games.</em></p>

<p align="center">
  <img src="preview/hero.png" alt="The readOS system list and game list" width="820">
</p>

readOS turns the **A10 mini V4** handheld into something closer to an e-reader than a computer.
One typeface. No clutter. Turn it on and you are back in your game.

## Why you'll like it

- **Pick up where you left off.** Hold the power button and your game is saved. Turn it on again and you are back in the same spot.
- **Nothing to configure.** Screen shape and saving are already set for every system.
- **One button for the menu.** Tap Function anywhere. Hold it to leave a game.
- **Clean names.** "Super Mario Land (World) (Rev 1)" simply reads "super mario land". Even a badly named file is recognised and shown by its real title.
- **A Wi-Fi screen that makes sense.** Pick a network, type the password, done.
- **Updates from the menu.** One item checks for a newer readOS over Wi-Fi and installs it. Your games stay put.
- **Reads books.** Drop EPUB or text files in the books folder and a books entry appears.
- **Your itch.io indie games.** Link your itch.io account by scanning a code with your phone, and download the Game Boy, Game Boy Color and Game Boy Advance games you own straight to the handheld.
- **Plays your music too.** Drop songs in the music folder and a music entry appears.
- **Six colours.** From paper to midnight blue.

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

## Get started

### What you need

- An A10 mini V4. readOS does not work on other handhelds, or on earlier A10 mini models.
- A microSD card, 16 GB or larger. **Everything on it will be erased.**
- A card reader and a computer (Windows, Mac or Linux).

### 1. Download readOS

Open the [Releases page](https://github.com/adinwalls/reados/releases) and download the newest file ending in `.img.xz`.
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

**Don't forget to add your BIOS files to the `bios` folder in EASYROMS.**

### The buttons

| Do this | What happens |
|---|---|
| Tap **power** | Sleep, and wake again |
| Hold **power** | Saves your game and turns off. Next time you turn on, you're back in that game |
| Tap **Function** | Opens the menu |
| Hold **Function** during a game | Saves and goes back to the game list |
| Hold **Function**, press D-pad up or down | Brightness |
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

---

readOS is built on [dArkOS](https://github.com/christianhaitian/dArkOS), and its typeface is based on Lora (SIL Open Font Licence).
Game titles are recognised using the No-Intro lists from [libretro-database](https://github.com/libretro/libretro-database) (CC-BY-SA 4.0).
It contains no games and no console system files.

readOS is free and must not be sold, on its own or on a card. Full credits and licences are in [CREDITS.md](CREDITS.md).

Want to change readOS itself? See [BUILDING.md](BUILDING.md).
