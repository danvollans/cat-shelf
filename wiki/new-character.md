---
title: Making a new character
description: Characters as modules, and a window to try them while they are being made
published: true
editor: markdown
---

A character can be a **module**: one folder with its pictures, its moves, its name and its voice commands. The program looks in the folder `characters/` when it starts and offers what it finds there, next to its own cats and goblin. Nothing in the program has to be changed, and a module can be kept somewhere else entirely, such as in a private repository of its own. Git ignores `characters/`.

Only add modules that you trust. They can hold Python code, which runs as a part of this program. If you share one, make sure that you may share the character and the model in it.

To play a finished module, see [Load a character module](modules.md). This page is about making one.

## Core characters and individual characters

| | Who | Where it lives | How a fix gets there |
| --- | --- | --- | --- |
| **Core** | The black cat, the cartoon cat and the goblin | In cat shelf, and in its [downloads](downloads.md) | They are fixed together, and come with the next release of cat shelf |
| **Individual** | [Zap](https://github.com/danvollans/cat-shelf-zap), [Lollipop](https://github.com/danvollans/cat-shelf-lollipop), and every new one | In a repository of its own, with its own releases | It is rebuilt with the fixes on `main` of cat shelf, and released by itself |

An individual character is not in the downloads of cat shelf. People load its file, and a new version of it needs no new cat shelf.

## Start from Zap, in a repository of your own

A module is built apart from cat shelf, in its own repository. [cat-shelf-zap](https://github.com/danvollans/cat-shelf-zap) holds everything for one character, and builds and publishes it on GitHub, so it is a good one to copy.

1. Open [cat-shelf-zap](https://github.com/danvollans/cat-shelf-zap) and choose **Fork**. Give the fork the name of your character.
2. In your fork, open the **Actions** tab and switch the workflows on. GitHub keeps them off in a new fork.
3. Get it on your computer: `git clone https://github.com/YOU/YOUR-FORK.git`
4. In `module/character.json`, give it its own `mode`, `name`, `title` and `commands`. The file is called after its `mode`, such as `robot.character`. Delete `poster.json`, which is about Zap's commands: your character gets [its page](#its-voice-command-page) without it too.
5. Change how it looks in `render/zap_rig.py` and how it moves in `render/zap_clips.py`. It needs a move called `idle` and one for each command. Then take Zap's own things out: his lightning and comic bubble in `render/pack_zap.py`, and his flying and waking up in `module/character.py`.
6. Make small pictures and look at them in the [test window](#try-it-while-it-is-being-made): `./build.sh --draft`. The file is in `build/`. After a change to one move, `./build.sh --draft --only dance` draws only that one again.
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

## Its voice command page

Every build also makes a page with the character's voice commands to print, in the style of the [poster](poster.md) of cat shelf. It is `build/NAME-poster.pdf`, and a published version has it next to the `.character` file.

The commands come from `module/character.json`, so a new or removed one changes the page by itself. Each gets its first words from there and the middle picture of its move. "Shut down" and "start up", which every character knows, are added. To choose better ones, put a `poster.json` in the repository, next to `build.sh`:

```json
{
  "color": "#3b4cb0",
  "who": "he",
  "tiles": [
    {"action": "fly", "say": "fly around", "picture": "fly_013"},
    {"action": "hug", "say": "give me a hug", "picture": "hug_054"}
  ]
}
```

| Part | What it is |
| --- | --- |
| `color` | The color of the title. The others are made from it |
| `who` | For "pops up when he is listening". Without it, the name |
| `hero` | The picture in the title. Without it, the first one of `idle` |
| `footer` | A small line at the bottom, such as a credit that a license asks for |
| `tiles` | What to change, in the order of the page. The parts of a line are [those of the poster](poster.md#a-line-in-tilesjson). Commands that are not listed come after these |

The build stops if the page would be wrong: when a line has words that the character does not listen for, a command that is gone, or a picture that is not there.

`./build.sh` makes the page too, if the computer has Chrome, Chromium or Edge. If you call the character something else at home, make your own page with that name:

```bash
.venv/bin/python build/cat-shelf/character-kit/poster.py build/module my-poster.pdf --name Sparky
```

## Fixes from cat shelf

The steps that build, try and publish a character, and make its page, are not in its own repository. They are in cat shelf, in [character-kit](https://github.com/danvollans/cat-shelf/tree/main/character-kit) and a shared workflow, and every build takes them from `main`. There is nothing to copy or merge. To bring a character up to date:

1. In its repository, choose **Actions > Build > Run workflow**.
2. Type the next version number, such as `1.0.1`. GitHub builds it with the newest fixes, makes it do every move in the newest cat shelf, and publishes it only if all of them work.
3. Load the new file, as in [Load a character module](modules.md#a-new-version-or-away-with-it).

Leave the version empty to only find out whether the character still works. The pictures are not drawn again if nothing about the drawing has changed, so it takes about 5 minutes. The release says which cat shelf it was built with.

| What was fixed in cat shelf | What an individual character needs |
| --- | --- |
| The program: shelves, voice control, the widget | Nothing. The fix comes with the next cat shelf, for every character that is loaded in it |
| The build: `character-kit` or the workflow | A new version, as above |
| Something that the character does itself, in `module/character.py` or `render/` | The same change in its own repository, then a new version |

A repository that was copied from Zap before this has the steps in its own files. Replace `build.sh` and `.github/workflows/build.yml` with [Zap's](https://github.com/danvollans/cat-shelf-zap) once, and remove `render/pack.py` and `test/`.

## When it is finished

Make the file once more with full-size pictures and [load it](modules.md). Cat shelf does not have to be built again for a new module, or for a new version of one.

A folder that holds a finished module, with its pictures, can also go right into `characters/`. A Git repository can be cloned there.
