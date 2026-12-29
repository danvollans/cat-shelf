---
title: Setup on the wall
description: Line the picture up with your shelves, and every key that setup knows
published: true
editor: markdown
---

Until you do this, the shelves are in their default places. Open setup with `--setup`, or press **Space** while the cat plays. Add the other options you use, such as `--partial`:

```bash
python3 ~/cat-shelf/cat_shelf.py --setup
```

## Without measurements

![Setup with three shelf lines](images/setup-shelves.png)

1. Drag every line onto the **top edge** of a shelf. The square in the middle, or the line itself, moves the whole shelf.
2. Drag the circles at the ends to change the length. The shelf stays level.
3. Press **A** to add a shelf, or **Delete** to remove the selected one.
4. Press **+** or **-** until the box marked "cat" has the size you want. It is as big as a sitting cat.
5. Press **Space** to save and play.

## With measurements

If you start with `--layout`, setup shows four circles instead. Drag them onto the ends of your lowest and highest shelves. The other shelves should land by themselves. If one doesn't, check its numbers. A single shelf has just two circles. See [Measured shelves](measured-shelves.md).

![Setup with measured shelves](images/setup-measured.png)

## All the keys

| Key | What it does | Works |
| --- | --- | --- |
| **Space** | Save and play, or go back to setup | Always |
| **Esc** | Save and quit | Always |
| **H** | Hide or show the help text | In setup |
| **Tab**, **Shift+Tab** | Select the next or previous point | In setup |
| **Arrow keys** | Move the point by one pixel, or by ten with **Shift** | In setup |
| **L** | Change the light level | In setup |
| **A** | Add a shelf | Without measurements |
| **Delete** | Remove the selected shelf | Without measurements |
| **F** | Make the selected shelf level | Without measurements |
| **Alt** + drag a circle | Tilt a shelf (**Option** on a Mac) | Without measurements |
| **+**, **-** | Make the cat or the goblin bigger or smaller | Without measurements |
| **[**, **]** | Make the shelves thinner or thicker | Without measurements |
| **K** | Straighten a slanted picture, and go back | Without measurements |
| **R** | Start over | With measurements, or while straightening |
| **B** | Remove the ball of yarn, or put it back | With `--yarn on`, without measurements |
| **,**, **.** | Make the ball smaller or bigger | With `--yarn on`, without measurements |

## Straighten a slanted picture

If the projector hits the wall at an angle, press **K** first. Drag the four corners until the grid looks square on the wall and the circle looks round. Press **K** again to go back to the shelves.

## Place the ball of yarn

With `--yarn on`, setup shows a pink ring. Put a real ball there, close to an end of a shelf, and fix it so that it can't roll. A bit of museum putty works. Without measurements, you can drag the ring's dot along any shelf.

A ball about a fifth of the cat's length suits the paws best. That is 3 to 4 inches for a life-size cat.

## Where the setup is saved

Each part of the picture has a file of its own in the `cat-shelf` folder, so one never changes another.

| Options | File |
| --- | --- |
| none | `shelves.json` |
| `--partial left` | `shelves-left.json` |
| `--partial right` | `shelves-right.json` |
| `--partial left --percent 60` | `shelves-left-60.json` |
| `--partial right --percent 35` | `shelves-right-35.json` |

All characters share these files, so you line up once and can then switch `--mode` freely. To go back to the default places, delete the file.
