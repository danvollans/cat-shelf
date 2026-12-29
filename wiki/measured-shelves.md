---
title: Measured shelves
description: Use a tape measure once, and every shelf lands in the right place
published: true
editor: markdown
---

Measuring gives the best result, because the program then knows the true size and distance of everything.

## Make your file

```bash
cp ~/cat-shelf/shelves_example.json ~/cat-shelf/my_shelves.json
nano ~/cat-shelf/my_shelves.json
```

It looks like this:

```json
{
  "units": "inches",
  "cat_length": 18,
  "shelves": [
    {"left": 0,  "height": 30, "length": 30, "thickness": 1},
    {"left": 38, "height": 46, "length": 28, "thickness": 1},
    {"left": 72, "height": 62, "length": 28, "thickness": 1}
  ],
  "ball": {"shelf": 2, "from_left": 26, "size": 3.5}
}
```

| Name | What to measure |
| --- | --- |
| `units` | `"inches"` or `"cm"`. Use the same one everywhere. |
| `cat_length` | Nose to rump, without the tail. Life size is about 18 inches or 46 cm. |
| `left` | From one vertical line, such as a wall corner, to the shelf's left end. Use the same line for every shelf. |
| `height` | From the floor to the shelf's **top** surface |
| `length`, `thickness` | The shelf's own size |
| `ball` | Only for `--yarn on`. `shelf` counts from the first in the file, `from_left` is from that shelf's left end to the middle of the ball, and `size` is its width. Leave the line out if you have no yarn. |

With two or more shelves, at least two must be at different heights.

## Look at it before you use the projector

This needs `ffmpeg` (`sudo apt install ffmpeg`). It saves a video with a pretend wall:

```bash
cd ~/cat-shelf
python3 cat_shelf.py --layout my_shelves.json --video preview.mp4 --mock-wall
```

## Use it

```bash
python3 ~/cat-shelf/cat_shelf.py --layout ~/cat-shelf/my_shelves.json --setup
```

Then drag the four circles into place, as in [Setup on the wall](setup-on-the-wall.md). From then on, leave out `--setup`, but always use the same `--layout`.

## More examples

One shelf, in centimetres:

```json
{
  "units": "cm",
  "cat_length": 46,
  "shelves": [
    {"left": 0, "height": 120, "length": 90, "thickness": 2.5}
  ]
}
```

Two shelves and a smaller cat:

```json
{
  "units": "inches",
  "cat_length": 14,
  "shelves": [
    {"left": 0,  "height": 40, "length": 24, "thickness": 0.75},
    {"left": 30, "height": 55, "length": 24, "thickness": 0.75}
  ]
}
```

## What makes a good wall

- **Staggered shelves** look best. Shelves right above each other leave no clear path to jump.
- **Longer is better.** Below about one cat length, the paws hang over the ends, and the program says so when it starts.
- **Leave light above the top shelf:** a cat's height, and a little more for the cartoon cat's ears.
- The basket, the scratching and the cartwheels need extra room. [Characters](characters.md) has the numbers.

With `--partial`, the program uses the first shelf in the file, or the first two.
