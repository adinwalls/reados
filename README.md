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
- **Six colours.** From paper white to midnight blue.

## Six colours

<p align="center">
  <img src="preview/colours.png" alt="The six readOS colours: paper, ink, teal, midnight, plum and sage" width="820">
</p>

## Wi-Fi, without the fuss

<p align="center">
  <img src="preview/wifi-preview.png" alt="The readOS Wi-Fi screen and keyboard" width="820">
</p>

<sub>The pictures on this page are drawn with readOS's real typeface and colours. They are not photos of the console.</sub>

## Get started

> **Not available yet:** the ready-made readOS file in step 1 has not been published. Until it is, the only way to install is the
> builder's route in [BUILDING.md](BUILDING.md).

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

### Updates

1. Connect to Wi-Fi.
2. Tap **Function**, choose **options**, then **update**.

readOS checks for a newer version and installs it. Your games and saves stay where they are.

### Colours

There are six looks: **Paper, Ink, Teal, Midnight, Plum** and **Sage**.
Tap **Function**, choose **UI settings**, then **theme set**, and pick one.

### If something goes wrong

- **Nothing on screen after a few minutes:** flash the card again from step 2. If it still fails, try a different card.
- **A game doesn't appear:** check it is in the right system folder on EASYROMS.
- **A game won't start:** some systems, such as PlayStation, need extra system files that readOS can't include. Put yours in the `bios` folder on EASYROMS.
- **To start over:** flash the card again. Copy your games and saves off EASYROMS first.

---

readOS is built on [dArkOS](https://github.com/christianhaitian/dArkOS), and its typeface is based on Lora (SIL Open Font Licence).
Game titles are recognised using the No-Intro lists from [libretro-database](https://github.com/libretro/libretro-database) (CC-BY-SA 4.0).
It contains no games and no console system files.

readOS is free and must not be sold, on its own or on a card. Full credits and licences are in [CREDITS.md](CREDITS.md).

Want to change readOS itself? See [BUILDING.md](BUILDING.md).
