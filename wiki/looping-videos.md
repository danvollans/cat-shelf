---
title: Looping videos
description: For a small Pi that can only play a video of the cat
published: true
editor: markdown
---

A Pi with 512 MB of memory, such as the Zero 2 W, stutters when it runs the program itself. It plays a video of it smoothly. The video ends exactly as it began, so it repeats without a jump.

Make the video on another computer, or [let Claude make it](claude-skill.md).

| | Live program | Looping video |
| --- | --- | --- |
| Memory | 450 MB or more free | Little |
| Routine | New and random, for ever | The same every time around |
| Change an option or move a shelf | Right away | Make a new video |

## Once, on the Pi

Do the [setup on the wall](setup-on-the-wall.md) on the Pi, with the options you want to use. The Zero may be slow, but setup only has to be done once. Then install the player:

```bash
sudo apt install -y mpv
```

## Once, on the other computer

You need Python, `ffmpeg` and a copy of this project:

```bash
pip install pygame-ce
git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
```

## Make and play a video

Put your own user name and your Pi's name for `USER@PI`.

1. Copy your setup from the Pi, so that the shelves in the video are where yours are:

   ```bash
   scp 'USER@PI:cat-shelf/shelves*.json' ~/cat-shelf/
   ```

2. Make the video, with **the same options** as your setup. `--size` must be the Pi's screen size:

   ```bash
   cd ~/cat-shelf
   python3 cat_shelf.py --partial left --percent 60 --mode cartoon --shelves project --seconds 600 --size 1280x720 --fps 24 --video cat-loop.mp4
   ```

3. Copy it to the Pi:

   ```bash
   scp cat-loop.mp4 USER@PI:
   ```

4. Play it, on the Pi:

   ```bash
   ~/cat-shelf/start.sh video ~/cat-loop.mp4
   ```

5. If you like, play it at every power-on:

   ```bash
   ~/cat-shelf/start.sh at-boot video ~/cat-loop.mp4
   ```

## Good to know

- Without your setup files, the shelves are in their default places. The program says so with a note.
- `--seconds 600` is ten minutes. The video finishes its last round, so it runs a little longer.
- Ten minutes at 1280x720 is roughly 20 MB.
- Never add `--mock-wall`. It paints a pretend wall over your real one.
- `start.sh video` takes only the file. Options such as `--mode` belong in the command that makes the video.
