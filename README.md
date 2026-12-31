# Cat shelf: a black cat projected onto your shelves

A projector and a Raspberry Pi make a black cat live on your shelves. It sits, washes a paw, stretches, naps,
scratches the wall, hides in a basket and jumps from shelf to shelf. There is a cartoon cat and a goblin too.

![The black cat stretching on a shelf](wiki/images/black-cat.jpg)

The black cat hides in its basket, then springs out:

![The black cat climbs into a basket, disappears, and springs out](wiki/images/cat-basket.gif)

The goblin leaves through a portal and comes out on another shelf:

![The goblin walks into a portal and out of another one](wiki/images/goblin-portal.gif)

These are previews on a pretend wall, made by the program itself.

**Everything else is in [the wiki folder](wiki/home.md)**, with a page of
[usage examples](wiki/usage-examples.md) to copy.

## Install

You need a Raspberry Pi with Raspberry Pi OS **with desktop**, a projector, and a keyboard and mouse for the
setup. In a terminal on the Pi:

    wget https://github.com/danvollans/cat-shelf/releases/latest/download/cat-shelf.deb
    sudo apt install ./cat-shelf.deb

Then type `cat-shelf` wherever this page says `~/cat-shelf/start.sh`, and `cat-shelf --setup` for the setup. More in
[Downloads](wiki/downloads.md). To work on the program itself, use a copy from Git instead:

    sudo apt update
    sudo apt install git python3-pygame
    git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf

The first start then downloads the pictures of the cats and the goblin, about 330 MB.

A Pi with 512 MB of memory, such as the Zero 2 W, should play a [looping video](wiki/looping-videos.md) instead.

## Set up, once

It plays right away, with the shelves in their default places. To line them up with yours, add `--setup`:

    python3 ~/cat-shelf/cat_shelf.py --setup

Drag each line onto the top edge of a shelf, press **+** or **-** to size the cat, then press **Space** to save and
play. **Esc** quits. More in [Setup on the wall](wiki/setup-on-the-wall.md).

## Use

These work over SSH, with only the projector plugged in:

    ~/cat-shelf/start.sh                                      # start
    ~/cat-shelf/start.sh --mode cartoon --shelves project     # start with options
    ~/cat-shelf/start.sh stop                                 # stop
    ~/cat-shelf/start.sh at-boot                              # start at every power-on
    git -C ~/cat-shelf pull                                   # get the newest version

| Option | What it does |
| --- | --- |
| `--mode cartoon`, `--mode goblin` | Show the cartoon cat or the goblin |
| `--shelves project` | Draw the shelves too, for a wall without any |
| `--look inverted` | For a dark room: a black wall and a white cat |
| `--yarn on` | The cat plays with a ball of yarn |
| `--voice on` | Say "hey cat, jump into the basket". See [Voice control](wiki/voice-control.md) |
| `--partial left`, `--partial right` | Use only that part of the picture |
| `--percent 20` to `80` | How much of the width `--partial` uses (50 if you leave it out) |
| `--layout FILE` | Use [measured shelves](wiki/measured-shelves.md) |

See [all options](wiki/options.md), and [Troubleshooting](wiki/troubleshooting.md) if something is off.

## On your desktop

The cat can also live on top of the windows of a Windows computer or a Mac: [download the app](https://github.com/danvollans/cat-shelf/releases/latest).
See [Desktop widget](wiki/desktop-widget.md).

## Credit

The cat is a bought 3D model that is licensed separately. The model is not included and may not be passed on;
only the finished pictures are, for this project. The goblin is based on
["Goblin Backstabber-male"](https://sketchfab.com/3d-models/goblin-backstabber-male-19bb180a0dd3486da3a10446faca52de)
by milakpro on Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), with changes.
[Credits](wiki/credits.md) lists them.
