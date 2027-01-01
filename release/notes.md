A cat for your shelves, projected onto your wall, and a small one for your computer's desktop. Nothing here needs Git or Python.

| Download | For |
| --- | --- |
| **Cat-Shelf-Windows.exe** | The desktop cat on Windows 10 or 11, 64-bit |
| **Cat-Shelf-Mac.dmg** | The desktop cat on a Mac with an Apple chip (M1 or newer) |
| **cat-shelf.deb** | The projector on Raspberry Pi OS, the Orange Pi's Debian, or another Debian 12 or newer, with a desktop |

## New in 1.2.1

- **Voice control is ready much sooner** on a small board such as the Orange Pi, and keeps up better. A gear with three dots shows while it starts, and a green check mark when it can hear you.
- **The picture takes much less work to draw** on a board without a graphics driver, and characters load faster.
- **Changing the character by voice** no longer starts the listening all over again.

New in 1.2.0: say **"hey projector"** and then "switch to the goblin", "next character", "dark mode on" or "dark mode off", and quiet voices are heard better. See [Voice control](https://github.com/danvollans/cat-shelf/blob/main/wiki/voice-control.md).

## Windows

Open the download. Windows may say "Windows protected your PC", because this free app has no paid signature: choose **More info**, then **Run anyway**. After that, Cat Shelf is in the Start menu, and its settings are in the cat's head next to the clock.

## Mac

1. Open the download, and drag **Cat Shelf** to **Applications**.
2. Open it there. macOS stops it the first time, because this free app has no paid signature.
3. Go to **System Settings > Privacy & Security**, scroll down, and choose **Open Anyway** next to Cat Shelf.

Its settings are in the cat's head in the menu bar.

## Projector

In a terminal on the board, or over SSH as the user of its desktop:

```bash
cd /tmp
wget https://github.com/danvollans/cat-shelf/releases/latest/download/cat-shelf.deb
sudo apt install -y ./cat-shelf.deb
cat-shelf --mode cartoon --shelves project
```

`cat-shelf stop` stops it, `cat-shelf at-boot` with your options starts it at every power-on, `cat-shelf voice-setup` adds voice control, and `cat-shelf --help` shows the rest. If you had a copy from Git in `~/cat-shelf`, it takes over your shelves and names from there.

## Coming from 1.1.0 with Zap?

Zap is now a separate download, like every individual character. Get [zap.character](https://github.com/danvollans/cat-shelf-zap/releases/latest/download/zap.character) and [load it](https://github.com/danvollans/cat-shelf/blob/main/wiki/modules.md) once. On a projector that starts him at power-on, do that before the update.

The pictures of the black cat were rendered from a licensed 3D model and are not offered for separate reuse. The goblin is based on work by milakpro (CC BY 4.0). See [Credits](https://github.com/danvollans/cat-shelf/blob/main/wiki/credits.md).
