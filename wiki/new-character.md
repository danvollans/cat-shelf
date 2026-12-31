---
title: Making a new character
description: Characters as modules, and a window to try them while they are being made
published: true
editor: markdown
---

A character can be a **module**: one folder with its pictures, its moves, its name and its voice commands. The program looks in the folder `characters/` when it starts and offers what it finds there, next to its own cats and goblin. Nothing in the program has to be changed, and a module can be kept somewhere else entirely, such as in a private repository of its own. Git ignores `characters/`.

Only add modules that you trust. They can hold Python code, which runs as a part of this program. If you share one, make sure that you may share the character and the model in it.

## Use a module

```bash
python3 characters.py add robot.character      # add one, or the moves in the file to the one that is there
python3 characters.py                          # list what is there
python3 cat_shelf.py --mode robot              # play it
python3 cat_shelf.py --mode robot --voice on   # it listens for its own name and commands
python3 characters.py remove robot
```

With the Debian package it is `cat-shelf characters add robot.character`. In the desktop widget, choose **Character > Load a module...** in its menu instead.

A module in a Git repository can be cloned right into place:

```bash
git clone ADDRESS characters/robot
```

The folder for modules is next to the program when it comes from Git. The installed apps have it with their settings:

| Installed with | Folder |
| --- | --- |
| Mac app | `~/Library/Application Support/Cat Shelf/characters` |
| Windows app | `%LOCALAPPDATA%\Cat Shelf Settings\characters` |
| Debian package | `~/.local/share/cat-shelf/characters` |

To call it something else, add its mode to `voice.json`, as for the others: `"robot": "ziggy"`. The yarn, the basket and the inverted look are only for the cats.

## Try it while it is being made

A window on a Mac or another computer shows only the new character, with only its own moves and voice commands. The cats and the goblin are not drawn again, not downloaded and not changed.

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

## Change one move

A `.character` file may hold a single move. It replaces that move in the draft and leaves the others as they are. The draft is kept in `drafts/NAME/`, which Git ignores, and the window starts over whenever a file in there changes.

## What is in a module

A folder with:

- `character.json`: `mode` is what goes after `--mode`, `name` what you call it, `title` how the menu shows it, and `commands` what you can say. Each command plays the move of the same name.

```json
{
  "mode": "robot",
  "name": "robo",
  "title": "Robot",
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
python3 characters.py pack FOLDER                 # everything
python3 characters.py pack FOLDER --only dance    # one move
```

## When it is finished

Make the file once more with full-size pictures, and give it to the program with `characters.py add`. Cat shelf does not have to be built again for a new module, or for a new version of one.

A module is best kept in a repository of its own, which builds and publishes its `.character` file. The installers can bring finished modules along: [release/README.md](https://github.com/danvollans/cat-shelf/blob/main/release/README.md) says how. If you add your own copy of a module that came with the program, yours is the one that plays.
