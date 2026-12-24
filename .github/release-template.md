readOS for the **A10 mini V4** ({A10}) and the **GKD 350H Ultra** ({GKD}, still in testing).

Already running readOS? You don't need to download anything: tap **Function** (A10 mini) or **Menu** (GKD 350H Ultra), choose **options**, then **update**.

## A10 mini V4: install

1. Download `readOS-{A10}-A10MINIv4.img.xz` below. You don't need to unzip it.
2. Flash it to a microSD card of 16 GB or more. **Everything on the card is erased.**
3. Put the card in the console and switch on. The first start sets up the card and switches the console off twice; press power each time to carry on. When you see the list of systems, it's ready.

Full steps, the list of systems and where to put your games are in the [README](https://github.com/adinwalls/reados#get-started).

## GKD 350H Ultra: install (testing)

readOS for the GKD 350H Ultra sits on top of the handheld's own firmware (tested on firmware 20260613) and keeps itself up to date over Wi-Fi. It does not replace the firmware, and your games card is not touched.

**Option 1: a microSD card.** No computer skills needed:

1. Download `readOS-gkd350h-{GKD}-card.img.xz` below. It is about 10 MB and you don't need to unzip it.
2. Flash it to a spare microSD card of any size with [balenaEtcher](https://etcher.balena.io). **Everything on that card is erased**, so don't use your games card.
3. Turn the handheld off, take out your games card, put the spare card in and press power.
4. Wait about a minute for **readOS is installed**, and leave it until the handheld switches itself off.
5. Take the spare card out, put your games card back and press power.

The step-by-step guide, with what to do if something doesn't work, is in the [README](https://github.com/adinwalls/reados#reados-on-the-gkd-350h-ultra).

**Option 2: over SSH**, for advanced users. Sign in to the handheld as `root` and run:

```
curl -fsSL https://github.com/adinwalls/reados/releases/latest/download/readOS-gkd350h-install.sh | sh
```

`readOS-gkd350h-{GKD}.tar.gz` below holds the same files, for reference.

**Removing readOS.** The card install keeps a copy of the handheld's settings from before readOS, on the handheld. A card that takes readOS off and puts them back is being tested and will be added here. Don't use the firmware's factory reset to remove readOS: it also deletes the screen filters and emulator cores the handheld came with.

## What changed

{CHANGES}

## Good to know

- No games and no console system files are included.
- readOS is free and must not be sold. Credits and licences: [CREDITS.md](https://github.com/adinwalls/reados/blob/main/CREDITS.md).

To check a download, compare it with its `.sha256` file.
