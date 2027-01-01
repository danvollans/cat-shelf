---
title: Load a character module
description: Add another character, such as Zap, to the desktop widget or the projector
published: true
editor: markdown
---

A **module** is another character in one file, such as `zap.character`. It brings its own pictures, moves, name and voice commands. You load it into the cat shelf you already have, and nothing has to be installed again.

[Zap](https://github.com/danvollans/cat-shelf-zap), a yellow storm critter, is the first one: get [zap.character](https://github.com/danvollans/cat-shelf-zap/releases/latest/download/zap.character). Finished files are under **Releases** in the repository of each module. The [downloads](downloads.md) of cat shelf only hold the two cats and the goblin. Version 1.1.0 also held Zap: see [Zap is gone after an update](#zap-is-gone-after-an-update).

Only load modules from people you trust. They can hold Python code, which runs as a part of cat shelf.

## In the desktop widget, on Windows or Mac

1. Click the cat's head: in the menu bar at the top of a Mac, or with the right mouse button next to the clock on Windows.
2. Choose **Character > Load a module...** and pick the `.character` file.

The character comes at once, and is in the **Character** list from then on. The widget keeps its own copy, so you can delete the file you loaded. It remembers who was there when the computer starts again. If the copy is gone by then, the black cat comes instead.

## On the projector

Copy the file to the board first, for example with `scp zap.character USER@BOARD:`. Then, if you installed the Debian package:

```bash
cat-shelf characters add ~/zap.character
cat-shelf --mode zap                # play it
cat-shelf at-boot --mode zap        # at every power-on
```

Or, if cat shelf comes from Git:

```bash
cd ~/cat-shelf
python3 characters.py add ~/zap.character
./start.sh --mode zap
./start.sh at-boot --mode zap
```

Before you remove a module that starts at power-on, run `at-boot` again with another character. Without its module, `--mode zap` stops with a message instead of playing.

## On a computer, from Git

```bash
python3 characters.py add zap.character      # add one, or load a new version
python3 characters.py                        # list what is there
python3 cat_shelf.py --mode zap              # play it
python3 characters.py remove zap
```

The widget from the same folder shows it too.

## Voice control

With [voice control](voice-control.md) on, a module listens to its own name, such as "hey zap", and its own commands. Versions published in 2027 or later also have a page with the commands to print, such as `zap-poster.pdf`, next to the `.character` file. To give it another name, add its mode to `voice.json`, as for the others: `"zap": "sparky"`.

The yarn, the basket and the white coat of dark mode are only for the cats.

## A new version, or away with it

Load the file of the new version in the same way. It takes the place of the old one.

To remove a module without a terminal, delete its folder, quit the widget and open it again. The folders are here:

| Installed with | Folder |
| --- | --- |
| Mac app | `~/Library/Application Support/Cat Shelf/characters` |
| Windows app | `%LOCALAPPDATA%\Cat Shelf Settings\characters` |
| Debian package | `~/.local/share/cat-shelf/characters` |
| Git | `characters` in the cat-shelf folder |

### Zap is gone after an update

Version 1.1.0 came with Zap inside, and later versions do not. Load [zap.character](https://github.com/danvollans/cat-shelf-zap/releases/latest/download/zap.character) once, before or after the update, and he stays. If you loaded his file before, there is nothing to do.

On a projector that starts him at every power-on, load the file before the update, or nothing is shown after the next start.

## If something is off

- **"... is not a .character file"**: the download is not complete, or a browser unpacked it. Download it again.
- **"it was made for another version of cat shelf"**: update cat shelf, or get another version of the module.
- **The black cat comes instead**: the copy is gone or damaged. Load the file again.

To make a character yourself, see [Making a new character](new-character.md).
