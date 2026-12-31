---
title: Getting started
description: What you need, how to install it, and the first start
published: true
editor: markdown
---

## What you need

- **A projector** with HDMI. Turn off any eco or auto-dim setting.
- **A Raspberry Pi** with Raspberry Pi OS **with desktop**. See the table below for which one.
- **A keyboard and mouse** for the setup only.
- **A dim room.** A projector can't project black. The program lights the wall softly and leaves the cat dark, so the darker the room, the blacker the cat.

| Board | Memory | What to run |
| --- | --- | --- |
| Raspberry Pi 4 | 2 GB or more | The live program. Every round is different. |
| Orange Pi 3B | 4 GB | The live program. It has [its own steps](orange-pi.md). |
| Any Pi with 1 GB | 1 GB | The live program at 1280x720 only |
| Pi Zero 2 W | 512 MB | A [looping video](looping-videos.md). The live program stutters. |

The live program needs about 450 MB of free memory at 1280x720, and 900 MB at 1920x1080.

## 1. Place the projector

1. Plug HDMI into the Pi. On a Pi 4, use the port closest to the USB-C power socket.
2. Aim the projector so that the picture covers every shelf, with a cat's height above the top one.
3. Fix it in place. If it moves later, you have to line it up again.
4. Focus it on the wall.

Does only part of the picture land on the wall? That's fine, see [`--partial`](options.md).

## 2. Install

The easiest way is the package from [Downloads](downloads.md). Its command is `cat-shelf`: type that where these pages say `~/cat-shelf/start.sh`. To use a copy from Git instead, which is what the steps below do:

In a terminal on the Pi:

```bash
sudo apt update
sudo apt install git python3-pygame
git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
```

This holds the program only. The first start downloads the pictures of the cats and the goblin, about 330 MB, from the project's [releases](https://github.com/danvollans/cat-shelf/releases). It needs about 700 MB of free space for a moment. To download them right away, run `python3 ~/cat-shelf/get_pictures.py`.

## 3. Start it

```bash
python3 ~/cat-shelf/cat_shelf.py
```

The first time, it downloads the pictures and shows how far it is. After that, a bar shows while the pictures load. The cat then plays for as long as the program runs. **Esc** quits.

The first time, the shelves are in their default places. If you use `--shelves project` you may like them there. To line them up with your own shelves, open setup, which needs the keyboard and mouse:

```bash
python3 ~/cat-shelf/cat_shelf.py --setup
```

Follow [Setup on the wall](setup-on-the-wall.md), then press **Space** to save and play.

## 4. Unplug the keyboard and mouse

From now on you can start and stop everything over SSH:

```bash
~/cat-shelf/start.sh
~/cat-shelf/start.sh stop
```

[The start script](start-script.md) explains this, and how to start at power-on.

## Get the newest version

```bash
git -C ~/cat-shelf pull
```

If the pictures have changed too, the next start downloads the new ones.

Your own setup files (`shelves.json`, `my_shelves.json` and the ones for `--partial`) stay as they are.

## Try it on a laptop first

It also runs in a window on Windows, Mac or Linux, with Python installed:

```bash
pip install pygame-ce
python3 cat_shelf.py --windowed
```

On Windows, type `python` instead of `python3`.
