readOS for the **A10 mini V4** ({A10}) and the **GKD 350H Ultra** ({GKD}, still in testing).

Already running readOS? You don't need to download anything: tap **Function** (A10 mini) or **Menu** (GKD 350H Ultra), choose **options**, then **update**.

## A10 mini V4: install

1. Download `readOS-{A10}-A10MINIv4.img.xz` below. You don't need to unzip it.
2. Flash it to a microSD card of 16 GB or more. **Everything on the card is erased.**
3. Put the card in the console and switch on. The first start sets up the card and switches the console off twice; press power each time to carry on. When you see the list of systems, it's ready.

Full steps, the list of systems and where to put your games are in the [README](https://github.com/adinwalls/reados#get-started).

## GKD 350H Ultra: install (testing)

readOS for the GKD 350H Ultra sits on top of the handheld's own firmware (tested on firmware 20260613) and keeps itself up to date over Wi-Fi.

**Option 1: flash a microSD card (coming soon).** A card image for the GKD 350H Ultra is on the way. Until it's ready, use option 2.

**Option 2: install over SSH.** This works today, from a computer:

1. Connect the handheld to Wi-Fi and turn on SSH in its network settings.
2. From a computer on the same network, sign in to the handheld over SSH as `root`.
3. Run this one line. It downloads the newest readOS for the GKD 350H Ultra, checks it, installs it and restarts the menu:

```
curl -fsSL https://github.com/adinwalls/reados/releases/latest/download/readOS-gkd350h-install.sh | sh
```

`readOS-gkd350h-{GKD}.tar.gz` below holds the same files, for reference.

## What changed

{CHANGES}

## Good to know

- No games and no console system files are included.
- readOS is free and must not be sold. Credits and licences: [CREDITS.md](https://github.com/adinwalls/reados/blob/main/CREDITS.md).

To check a download, compare it with its `.sha256` file.
