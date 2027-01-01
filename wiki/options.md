---
title: All options
description: Every option of cat_shelf.py, and which ones go together
published: true
editor: markdown
---

All of these work with `python3 ~/cat-shelf/cat_shelf.py`. Those for playing also work with `~/cat-shelf/start.sh`, and with `start.sh at-boot`.

## Playing

| Option | Values | Without it | What it does |
| --- | --- | --- | --- |
| `--mode` | `normal`, `cartoon`, `goblin`, or a [module](modules.md) | `normal` | Who appears. See [Characters](characters.md). |
| `--shelves` | `real`, `project` | `real` | `project` draws wooden shelves where your setup has them, for a wall without any. See [below](#drawn-shelves). |
| `--dark-mode` | `on`, `off` | `off` | For a dark room. See [below](#for-a-dark-room). Its old name, `--look inverted`, still works. |
| `--yarn` | `on`, `off` | `off` | The cat also plays with a ball of yarn. With `--shelves project` the ball is drawn too. |
| `--voice` | `on`, `off` | `off` | Listen for a name and commands. Needs a microphone. See [Voice control](voice-control.md). |
| `--partial` | `left`, `right` | the whole picture | Use only that part of the picture and leave the rest black |
| `--percent` | `20` to `80` | `50` | How much of the width `--partial` uses. Needs `--partial`. |
| `--layout` | a file | your saved lines | Use [measured shelves](measured-shelves.md) |
| `--setup` | | | Open setup first. Needs a keyboard and mouse. |
| `--windowed` | | full screen | Run in a 1280x720 window, to try it on a laptop |
| `--help` | | | List the options |

## Saving a video

| Option | Values | Without it | What it does |
| --- | --- | --- | --- |
| `--video` | a file name | plays instead | Save a video. Needs `ffmpeg`. |
| `--seconds` | a number | `60` | The shortest length. The video always finishes its round, so it is longer: at least one or two minutes. |
| `--size` | such as `1920x1080` | `1280x720` | The size of the video. Use the projector's picture size. |
| `--fps` | `24`, `48` | `48` | Pictures per second. `24` suits a small Pi. |
| `--mock-wall` | | what the projector shows | Paint a pretend wall, for a preview. Leave it out for a video you will project. |

## Drawn shelves

`--shelves project` draws brown wooden boards on black curved brackets. A shelf gets two brackets, or three from 1.6 cat lengths on. How thick a board looks goes with the size of the cat, unless you set a thickness with **[** and **]** in setup or in your measurements.

## Only part of the picture

`--partial` is for a projector that can't sit right in front of the wall. Everything shrinks to fit and keeps its proportions.

![The left 60 percent, with projected shelves](images/partial-left-60.jpg)

| `--percent` | Shelves |
| --- | --- |
| 20 to 40 | One |
| 41 to 80 | Two |

Each side and percent has a setup of its own, [saved separately](setup-on-the-wall.md). Until you do it with `--setup`, the shelves are in their default places.

## For a dark room

Normally the projector lights the wall, and the cat is the dark part. In a dark room you can see where that light ends. `--dark-mode on` turns it around: the wall stays black, so only the things on it show.

![The white cat on a black wall](images/inverted.jpg)

- Both cats become white, with green eyes and a pink nose.
- With `--shelves project`, the brackets under the shelves are grey instead of black, or you would not see them.
- The shelves, the basket, the yarn and the goblin keep their own colors.

Setup still shows its bright wall, so that you can see the lines. The light level you choose there has no effect on this look. Most projectors show black as a very faint grey, so you may still see the edge of the picture when the room is completely dark.

## What goes together

Every `--mode` works with every other option. Four things to know:

- The goblin ignores `--yarn`.
- `--percent` without `--partial` gives an error.
- `--voice` does nothing in a video.
- The options for playing also decide what a video shows. `--setup` and `--windowed` make no sense with `--video`.
