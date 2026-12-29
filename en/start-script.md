---
title: The start script
description: Start, stop and start at power-on, without a keyboard or mouse
published: true
editor: markdown
---

`start.sh` runs the cat in the background on the Pi's own screen. You can close the SSH window, and nothing but the projector has to be plugged in.

| Command | What it does |
| --- | --- |
| `start.sh [options]` | Start, or start again with other options |
| `start.sh video FILE` | Play a finished video in a loop |
| `start.sh stop` | Stop the program or the video, whichever is playing |
| `start.sh at-boot [options]` | Start at every power-on |
| `start.sh at-boot video FILE` | Play a video at every power-on |
| `start.sh not-at-boot` | No longer start at power-on |
| `start.sh --help` | Show the commands and options |

It takes the [options](options.md) of `cat_shelf.py`. It also stops what was already playing, so there is never more than one cat, and hides the mouse pointer.

Three rules:

- Log in over SSH as the user who is logged in to the Pi's desktop.
- Don't use `sudo`.
- Do the [setup on the wall](setup-on-the-wall.md) first, with a keyboard and mouse, if you have real shelves. Without a saved setup, the cat plays on the default places.

## Start at power-on

```bash
~/cat-shelf/start.sh at-boot --mode cartoon --shelves project
```

Run it again to change the options. The Pi must log in to the desktop automatically. On a Raspberry Pi, set that with `sudo raspi-config` under System Options, and keep the screen from going dark with:

```bash
sudo raspi-config nonint do_blanking 1
```

Then test it with `sudo reboot`.

## Hide the pointer

The Raspberry Pi's desktop may keep showing the mouse pointer when no mouse is plugged in. Do this once, and `start.sh` hides it from then on:

```bash
sudo apt install -y wtype
mkdir -p ~/.config/labwc
F=~/.config/labwc/rc.xml
[ -f $F ] || echo '<openbox_config></openbox_config>' > $F
grep -q HideCursor $F || sed -i.bak -E 's#</(openbox|labwc)_config>#<keyboard><keybind key="A-W-h"><action name="HideCursor"/><action name="WarpCursor" x="-1" y="-1"/></keybind></keyboard></\1_config>#' $F
pkill -HUP -x labwc
```

Other desktops, such as the Orange Pi's, should not need this.

## See what happened

```bash
cat ~/cat.log
```

`start.sh` waits until the picture is really there before it says "The cat is on". For a video on a small Pi, that can take up to a minute.

## Special settings for the video player

`start.sh video` uses `mpv`, and picks settings that work on a Pi Zero 2 W. To try others, put them in `CAT_MPV`. They win over the built-in ones:

```bash
CAT_MPV="--vo=gpu --hwdec=no" ~/cat-shelf/start.sh video ~/cat-loop.mp4
```
