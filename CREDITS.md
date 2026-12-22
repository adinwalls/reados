# Credits and licences

readOS is a small layer on top of other people's work. This page says whose work it is, what readOS changes, and the terms it is shared under.

## Free, and not for sale

A readOS image is a modified copy of [dArkOS](https://github.com/christianhaitian/dArkOS) and is shared under the [dArkOS licence terms](https://github.com/christianhaitian/dArkOS/blob/master/LICENSES.md):

- **Attribution.** readOS is built on dArkOS, and the changes are listed below. dArkOS does not endorse readOS.
- **ShareAlike.** If you change readOS and pass it on, share your version under the same terms.
- **Non-commercial.** dArkOS includes parts that are licensed for non-commercial use only. A readOS image, or a card with readOS on it, must not be sold.

readOS contains no games and no console system files (BIOS).

## What readOS changes in dArkOS

readOS does not change the dArkOS programs themselves. It adds files and settings on top:

- A new theme for the menus (six colours, lowercase typeface), boot logo and loading screens.
- A shorter system list and tools list. The other dArkOS tools are moved out of view, not removed.
- RetroArch settings: a shorter in-game menu, automatic save and resume, and screen shape per system.
- New button handling for the Function and power buttons.
- New screens for Wi-Fi and for playing music.
- Automatic tidying of game names, and hiding of duplicate games.
- Its own update tool, which fetches readOS updates from this repository. dArkOS's update tool is moved out of view.
- A release image leaves out the emulator cores and game folders for systems readOS does not show. This is the one place readOS removes dArkOS files.

The exact changes are in [apply.sh](apply.sh) and the [overlay](overlay) folder.

## Whose work is in a readOS image

| Part | From | Licence |
|---|---|---|
| The operating system, tools and scripts | [dArkOS](https://github.com/christianhaitian/dArkOS) | [dArkOS terms](https://github.com/christianhaitian/dArkOS/blob/master/LICENSES.md); dArkOS's own scripts are MIT |
| Game launcher and emulator cores | [RetroArch and libretro](https://github.com/libretro/RetroArch) | RetroArch is GPL v3; each core has its own licence, and some are non-commercial |
| Menu program | [EmulationStation](https://github.com/Aloshi/EmulationStation), in the version dArkOS ships | MIT |
| Everything else in the base system | Debian and the many projects it packages | Each under its own licence |

## Whose work is in this repository

| Part | From | Licence |
|---|---|---|
| Scripts, theme and documentation | readOS contributors | [MIT](LICENSE) |
| Folio Lowercase typeface (`overlay/theme-assets`) | Made for readOS from [Lora](https://github.com/cyrealtype/Lora-Cyrillic), © 2011 The Lora Project Authors | [SIL Open Font License 1.1](overlay/theme-assets/OFL.txt) |
| Lora Regular, Italic and SemiBold (`overlay/usr/local/share/darkos-minimal/fonts`) | [Lora](https://github.com/cyrealtype/Lora-Cyrillic), unchanged | [SIL Open Font License 1.1](overlay/usr/local/share/darkos-minimal/fonts/OFL.txt) |
| Game title lists (`overlay/usr/local/share/darkos-minimal/names`) | No-Intro lists from [libretro-database](https://github.com/libretro/libretro-database), reduced to checksum and title | [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/) |

Thank you to everyone behind these projects.
