---
title: Making a new character
description: Try a new character in a window while it is being made, one move at a time
published: true
editor: markdown
---

A new character is tried in a window on a Mac or another computer, long before it goes on the wall. The window shows only that character, with only its own moves and voice commands. The cats and the goblin are not drawn again, not downloaded and not changed.

## Try it

On a Mac, double-click `tryout.command` in the program's folder, or run it in Terminal:

```bash
./tryout.command
```

The first time it installs what it needs. Then drag a `.character` file onto the window. The buttons under the picture, or their keys, do the rest:

| Key | What it does |
| --- | --- |
| 1, 2, 3... | Do that move. Grey ones have no pictures yet |
| S | Slow motion, at a quarter of the speed |
| L | Repeat the last move over and over |
| W | Draw wooden shelves, or not |
| V | Voice control on or off, if [voice control](voice-control.md) is installed |
| Esc | Close the window |

Only drag files onto it that you trust: a `.character` file can hold a piece of the program.

## Change one move

A `.character` file may hold a single move. It replaces that move in the draft and leaves the others as they are. The draft is kept in `drafts/NAME/`, which Git ignores, and the window starts over whenever a file in there changes.

## What is in a character

A folder with:

- `character.json`: its name, and what you can say. Each command plays the move of the same name.

```json
{
  "mode": "robot",
  "name": "robo",
  "commands": {
    "wave": ["wave", "say hello"],
    "dance": ["dance", "do a dance"]
  }
}
```

- `clips.json` and the pictures: made by a render script, as under [Making new pictures](making-new-pictures.md). A move called `idle` is what it does while it waits.
- `character.py`, only if a move needs more than its pictures, such as walking to another place:

```python
from cat_shelf import Newcomer

class Character(Newcomer):
    def do_dance(self):
        yield from self.play("dance")
        self.right = not self.right
```

To make the file:

```bash
python3 tryout.py --pack FOLDER                 # everything
python3 tryout.py --pack FOLDER --only dance    # one move
```

## When it is finished

Then it gets its full-size pictures and a place in the program itself, next to the cats and the goblin: `MODES` in `cat_shelf.py`, `COMMANDS` and `DEFAULTS` in `voice.py`, `CHARACTERS` in `widget.py`, `FOLDERS` in `release/pack_pictures.py`, and the poster.
