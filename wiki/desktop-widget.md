---
title: Desktop widget
description: The cat on your Windows or Mac desktop, on top of your windows, with nothing behind it
published: true
editor: markdown
---

The cat can also live on your computer. It sits on one or two shelves on top of your windows, with nothing behind it, and does all it does on the wall. Clicks go through it to whatever is underneath, so it is never in the way of your work.

![The black cat on two shelves, on top of a desktop](images/desktop-widget.jpg)

## Start it

The easiest way is the app from [Downloads](downloads.md): install it, and open **Cat Shelf**. Everything is in it, voice control too. The names it listens to are under **Change their names...** in its menu.

### Or from Git

You need [Git](https://git-scm.com/downloads) and [Python 3](https://www.python.org/downloads/). The first start installs the rest by itself and downloads the pictures (about 330 MB), which takes a few minutes.

**On a Mac**, in Terminal:

```bash
git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
~/cat-shelf/widget.command
```

**On Windows**, in PowerShell:

```powershell
git clone https://github.com/danvollans/cat-shelf.git $HOME\cat-shelf
& $HOME\cat-shelf\widget.bat
```

That first start also makes an app, so you need no terminal after that.

## Start it as an app

- **On a Mac**: open **Cat Shelf** with Spotlight (Command and the space bar), or from the **Applications** folder in your home folder. The first time, macOS may ask whether Cat Shelf may use your Documents folder, if the cat-shelf folder is in there: choose **Allow**.
- **On Windows**: open **Cat Shelf** from the Start menu.

To have the cat there every time, switch on **Start when I log in** in its menu.

The app only starts what is in the cat-shelf folder, so keep that folder. If you move it, run `widget.command` or `widget.bat` once in the new place. Updating is still `git pull` in that folder; then quit the cat and open it again.

## Settings

They are all in one menu: click the cat's head in the menu bar at the top of a Mac, or right-click it next to the clock on Windows. There it may be hidden behind the **^** arrow; drag it out to keep it in sight. You can also open the **Cat Shelf** app again while the cat is there: that shows the same menu.

| In the menu | What it does |
| --- | --- |
| Character | Black cat, cartoon cat, goblin or a module. **Load a module...** adds one, see below. |
| Shelves | One or two |
| Size | Small, medium or large |
| Screen | Which screen it is on, if you have more than one |
| Move the shelves... | Drag the shelves to another place, and their ends to change the length. The mouse wheel changes the size. **Done** or **Esc** when it looks right. |
| Inverted (white cat) | A white cat instead of a black one, to see it better on a dark desktop. Nothing else changes. The goblin keeps his colors. |
| Yarn | The cat also plays with a ball of yarn |
| Voice control | It listens to its name and does what you say |
| In front of other windows | On: always in sight. Off: behind your windows, on the desktop itself. |
| Start when I log in | The cat is there every time you use the computer |
| Quit | Stop it |

It remembers them in `widget.json`. You can also give them in a terminal, for example:

```bash
~/cat-shelf/widget.command --shelves 1 --mode cartoon --look inverted --voice on
```

| Option | Values |
| --- | --- |
| `--shelves` | `1`, `2` |
| `--mode` | `normal`, `cartoon`, `goblin` |
| `--look` | `normal`, `inverted` |
| `--voice` | `on`, `off` |
| `--yarn` | `on`, `off` |

A cat that is already there changes at once. The basket needs a shelf of about one and a half cat lengths, or almost two if there is only one shelf. Shorter ones go without.

## Load a module

A module is another character in one file, such as `zap.character`. Choose **Character > Load a module...** in the menu and pick the file. The character comes at once, and is in the **Character** list from then on. Only load modules from people you trust, because they can hold program code.

The widget keeps its own copy, so you can delete the file you loaded. It remembers who was there when the computer starts again. If the copy is gone by then, the black cat comes instead. To get a new version, load its file in the same way.

The copies are in a folder `characters`, one folder for each. Delete that folder to get rid of a module, then quit the cat and open it again:

- App on a Mac: `~/Library/Application Support/Cat Shelf/characters`
- App on Windows: `%LOCALAPPDATA%\Cat Shelf Settings\characters`
- From Git: `characters` in the cat-shelf folder

## Voice control

It is off until you switch it on in the menu. The first time, it asks to download the speech recognizer. After that, everything is recognized on your computer and nothing you say is sent anywhere.

It uses the microphone chosen in the sound settings of your computer. A Mac asks whether Cat Shelf may use the microphone: choose **Allow**. If you missed it, switch it on in **System Settings > Privacy & Security > Microphone**. On Windows, desktop apps must be allowed in **Settings > Privacy & security > Microphone**.

The commands and the names in `voice.json` are those of [Voice control](voice-control.md). After "shut down" the cat and its shelves fade away, until you say "start up".

## If something is off

- **You can't find the cat's head**: open the Cat Shelf app again, and the menu appears on the screen. On a MacBook the head can end up behind the camera notch when the menu bar is full.
- **You want the app gone**: switch off **Start when I log in**, quit the cat, and delete **Cat Shelf** from Applications or the Start menu.
- **Nothing appears**: the reason is in `widget.log`, in the cat-shelf folder.
- **It uses a lot of memory**: all pictures are kept in memory, so that it moves smoothly. That is about 300 MB, or 1 GB on a screen with very fine pixels, such as a MacBook's. **Size > Small** needs much less.
