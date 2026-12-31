---
title: Making a new character
description: Characters as modules, and a window to try them while they are being made
published: true
editor: markdown
---

A character can be a **module**: one folder with its pictures, its moves, its name and its voice commands. The program looks in the folder `characters/` when it starts and offers what it finds there, next to its own cats and goblin. Nothing in the program has to be changed, and a module can be kept somewhere else entirely, such as in a private repository of its own. Git ignores `characters/`.

Only add modules that you trust. They can hold Python code, which runs as a part of this program. If you share one, make sure that you may share the character and the model in it.

To play a finished module, see [Load a character module](modules.md). This page is about making one.

## Start from Zap, in a repository of your own

A module is built apart from cat shelf, in its own repository. [cat-shelf-zap](https://github.com/danvollans/cat-shelf-zap) holds everything for one character, and builds and publishes it on GitHub, so it is a good one to copy.

1. Open [cat-shelf-zap](https://github.com/danvollans/cat-shelf-zap) and choose **Fork**. Give the fork the name of your character.
2. In your fork, open the **Actions** tab and switch the workflows on. GitHub keeps them off in a new fork.
3. Get it on your computer: `git clone https://github.com/YOU/YOUR-FORK.git`
4. In `module/character.json`, give it its own `mode`, `name`, `title` and `commands`. The file is called after its `mode`, such as `robot.character`.
5. Change how it looks in `render/zap_rig.py` and how it moves in `render/zap_clips.py`. It needs a move called `idle` and one for each command. Then take Zap's own things out: his lightning and comic bubble in `render/pack_zap.py`, and his flying and waking up in `module/character.py`.
6. Make small pictures and look at them in the [test window](#try-it-while-it-is-being-made): `./build.sh --draft`. The file is in `build/`.
7. When it is good, commit and push. GitHub draws the full-size pictures and makes your character do every move in cat shelf.
8. To publish it, choose **Actions > Build > Run workflow** and type a version number, such as `1.0.0`. The `.character` file is then under **Releases**, for anyone to load.

Your character does not have to be drawn like Zap. Any way of making pictures works, as long as the result has what is listed under [What is in a module](#what-is-in-a-module).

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

Make the file once more with full-size pictures and [load it](modules.md). Cat shelf does not have to be built again for a new module, or for a new version of one.

A folder that holds a finished module, with its pictures, can also go right into `characters/`. A Git repository can be cloned there.

The installers of cat shelf can bring finished modules along: [release/README.md](https://github.com/danvollans/cat-shelf/blob/main/release/README.md) says how.
