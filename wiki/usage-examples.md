---
title: Usage examples
description: Commands to copy for every situation
published: true
editor: markdown
---

Copy a line, and change what you need. On the Pi, `start.sh` runs in the background and works over SSH. Use `python3 ~/cat-shelf/cat_shelf.py` with the same options when you sit at the Pi with a keyboard and mouse, such as for setup.

## Everyday

```bash
~/cat-shelf/start.sh                 # the black cat on real shelves
~/cat-shelf/start.sh --mode cartoon  # the cartoon cat
~/cat-shelf/start.sh --mode goblin   # the goblin
~/cat-shelf/start.sh stop            # stop
```

You don't have to stop first. Starting again with other options replaces what is playing.

## No shelves on the wall

```bash
~/cat-shelf/start.sh --shelves project
~/cat-shelf/start.sh --shelves project --mode cartoon
~/cat-shelf/start.sh --shelves project --mode goblin
```

## In a dark room

```bash
~/cat-shelf/start.sh --look inverted --shelves project                  # a white cat on wooden shelves, nothing else
~/cat-shelf/start.sh --look inverted --shelves project --mode cartoon
```

## With yarn

```bash
~/cat-shelf/start.sh --yarn on                    # a real ball on a real shelf
~/cat-shelf/start.sh --yarn on --shelves project  # everything is drawn, the ball too
~/cat-shelf/start.sh --yarn on --mode cartoon --shelves project
```

## With your voice

```bash
~/cat-shelf/voice_setup.sh                                          # once
~/cat-shelf/start.sh --voice on                                     # then say "hey cat, scratch the wall"
~/cat-shelf/start.sh --voice on --mode goblin --look inverted       # "hey goblin, do a backflip"
~/cat-shelf/start.sh at-boot --voice on --mode cartoon              # listen from power-on
```

[Voice control](voice-control.md) has all the commands, and how to choose the names.

## Only part of the picture is on the wall

```bash
~/cat-shelf/start.sh --partial left                # the left half, two shelves
~/cat-shelf/start.sh --partial right               # the right half, two shelves
~/cat-shelf/start.sh --partial left --percent 30   # a narrow strip, one shelf
~/cat-shelf/start.sh --partial right --percent 75  # a wide part, two shelves
~/cat-shelf/start.sh --partial left --percent 60 --mode cartoon --shelves project
~/cat-shelf/start.sh --partial right --percent 35 --mode goblin --shelves project
```

Each side and percent has a setup of its own. Until you do it, the shelves are in their default places. It needs a keyboard and mouse:

```bash
python3 ~/cat-shelf/cat_shelf.py --partial left --percent 60 --shelves project --setup
```

## Line it up again

After the projector or a shelf has moved, use the same options as always and add `--setup`:

```bash
python3 ~/cat-shelf/cat_shelf.py --setup
python3 ~/cat-shelf/cat_shelf.py --setup --partial left --percent 60
python3 ~/cat-shelf/cat_shelf.py --setup --yarn on
python3 ~/cat-shelf/cat_shelf.py --setup --layout ~/cat-shelf/my_shelves.json
```

## With measured shelves

```bash
~/cat-shelf/start.sh --layout ~/cat-shelf/my_shelves.json
~/cat-shelf/start.sh --layout ~/cat-shelf/my_shelves.json --yarn on
~/cat-shelf/start.sh --layout ~/cat-shelf/my_shelves.json --mode goblin
~/cat-shelf/start.sh --layout ~/cat-shelf/my_shelves.json --shelves project
~/cat-shelf/start.sh --layout ~/cat-shelf/my_shelves.json --partial left --percent 70
```

## At power-on

```bash
~/cat-shelf/start.sh at-boot                                   # the black cat
~/cat-shelf/start.sh at-boot --mode cartoon --shelves project  # with options
~/cat-shelf/start.sh at-boot video ~/cat-loop.mp4              # a looping video
~/cat-shelf/start.sh not-at-boot                               # no longer
```

## Previews to look at on a computer

These paint a pretend wall. Don't project them.

```bash
cd ~/cat-shelf
python3 cat_shelf.py --video preview.mp4 --mock-wall
python3 cat_shelf.py --mode cartoon --shelves project --video cartoon.mp4 --mock-wall
python3 cat_shelf.py --mode goblin --video goblin.mp4 --mock-wall
python3 cat_shelf.py --layout my_shelves.json --video measured.mp4 --mock-wall
python3 cat_shelf.py --layout shelves_example.json --yarn on --video yarn.mp4 --mock-wall
```

## Looping videos to project

These have no pretend wall. [Looping videos](looping-videos.md) has all the steps.

```bash
cd ~/cat-shelf
# ten minutes for a Pi Zero 2 W
python3 cat_shelf.py --seconds 600 --size 1280x720 --fps 24 --video cat-loop.mp4
# the cartoon cat on the left 60 percent, with drawn shelves
python3 cat_shelf.py --partial left --percent 60 --mode cartoon --shelves project --seconds 600 --size 1280x720 --fps 24 --video cartoon-left-60.mp4
# a white cartoon cat for a dark room
python3 cat_shelf.py --look inverted --mode cartoon --shelves project --seconds 600 --size 1280x720 --fps 24 --video cat-dark.mp4
# the goblin, half an hour
python3 cat_shelf.py --mode goblin --shelves project --seconds 1800 --size 1280x720 --fps 24 --video goblin-long.mp4
# full HD and extra smooth, for a stronger player
python3 cat_shelf.py --seconds 600 --size 1920x1080 --fps 48 --video cat-hd.mp4
```

Then, on the Pi:

```bash
~/cat-shelf/start.sh video ~/cat-loop.mp4
```

## On a laptop

```bash
python3 cat_shelf.py --windowed
python3 cat_shelf.py --windowed --mode goblin --shelves project
python3 cat_shelf.py --windowed --partial right --percent 40 --shelves project
```

## Over SSH from another computer

Put your own user name and your Pi's name for `USER@PI`:

```bash
ssh USER@PI '~/cat-shelf/start.sh --mode goblin'
ssh USER@PI '~/cat-shelf/start.sh stop'
ssh USER@PI 'cat ~/cat.log'              # messages from the last start
scp 'USER@PI:cat-shelf/shelves*.json' .  # keep a copy of your setup
```
