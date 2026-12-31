---
title: Downloads
description: Install the cat on Windows, a Mac, a Raspberry Pi or an Orange Pi, without Git or Python
published: true
editor: markdown
---

The [newest release](https://github.com/danvollans/cat-shelf/releases/latest) has a file for each kind of computer. They are 350 to 450 MB each, because every picture of the cats and the goblin is in them.

| Download | For |
| --- | --- |
| [Cat-Shelf-Windows.exe](https://github.com/danvollans/cat-shelf/releases/latest/download/Cat-Shelf-Windows.exe) | The [desktop cat](desktop-widget.md) on Windows 10 or 11, 64-bit |
| [Cat-Shelf-Mac.dmg](https://github.com/danvollans/cat-shelf/releases/latest/download/Cat-Shelf-Mac.dmg) | The desktop cat on a Mac with an Apple chip (M1 or newer) |
| [cat-shelf.deb](https://github.com/danvollans/cat-shelf/releases/latest/download/cat-shelf.deb) | The projector, on Raspberry Pi OS, the Orange Pi's Debian, or another Debian 12 or newer. It needs a desktop. |

## Windows

1. Open the download.
2. Windows may say "Windows protected your PC", because this free app has no paid signature. Choose **More info**, then **Run anyway**.

After that, **Cat Shelf** is in the Start menu. To remove it, use **Installed apps** in the Windows settings.

## Mac

1. Open the download, and drag **Cat Shelf** to **Applications**.
2. Open it there. macOS stops it the first time, because this free app has no paid signature.
3. Go to **System Settings > Privacy & Security**, scroll down, and choose **Open Anyway** next to Cat Shelf.

Did you use a copy from Git before? Switch off **Start when I log in** and quit that cat first. You can then delete its **Cat Shelf** from the **Applications** folder in your home folder.

## Projector

On the board, or over SSH as the user of its desktop:

```bash
cd /tmp
wget https://github.com/danvollans/cat-shelf/releases/latest/download/cat-shelf.deb
sudo apt install -y ./cat-shelf.deb
cat-shelf --mode cartoon --shelves project
```

You then have one command, `cat-shelf`. It takes the same [options](options.md) and does the same as [`start.sh`](start-script.md). Where these pages say `~/cat-shelf/start.sh`, type `cat-shelf` instead:

| Command | What it does |
| --- | --- |
| `cat-shelf [options]` | Start, or start again with other options |
| `cat-shelf --setup` | [Line up the shelves](setup-on-the-wall.md), with a keyboard and mouse |
| `cat-shelf stop` | Stop |
| `cat-shelf video FILE` | Play a [looping video](looping-videos.md), for a board with 512 MB of memory |
| `cat-shelf at-boot [options]` | Start at every power-on |
| `cat-shelf not-at-boot` | No longer start at power-on |
| `cat-shelf voice-setup` | Install [voice control](voice-control.md), once |
| `cat-shelf voice-test` | Try the microphone without the picture |

### If you have a copy from Git

The first time, `cat-shelf` copies your shelves and names from `~/cat-shelf`, and leaves that folder alone. Two things need doing once:

```bash
cat-shelf voice-setup                      # only if you use voice control
cat-shelf at-boot --mode cartoon           # your own options; takes the place of the old start at power-on
```

When all is well, you can delete `~/cat-shelf`.

## Get a newer version

Install the new download over the old one, in the same way. Your settings stay. They are here:

| System | Folder |
| --- | --- |
| Windows | `%LOCALAPPDATA%\Cat Shelf Settings` |
| Mac | `~/Library/Application Support/Cat Shelf` |
| Projector | `~/.local/share/cat-shelf` |
