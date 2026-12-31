---
title: Desktop widget
description: The cat on your Windows or Mac desktop, on top of your windows, with nothing behind it
published: true
editor: markdown
---

The cat can also live on your computer. It sits on one or two shelves on top of your windows, with nothing behind it, and does all it does on the wall. Clicks go through it to whatever is underneath, so it is never in the way of your work.

![The black cat on two shelves, on top of a desktop](images/desktop-widget.jpg)

## Start it

You need [Git](https://git-scm.com/downloads) and [Python 3](https://www.python.org/downloads/). The first start installs the rest by itself, which takes a minute or two.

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

After that you can also double-click `widget.command` or `widget.bat`.

## Settings

They are all in one menu: click the cat's head in the menu bar at the top of a Mac, or right-click it next to the clock on Windows. There it may be hidden behind the **^** arrow; drag it out to keep it in sight.

| In the menu | What it does |
| --- | --- |
| Character | Black cat, cartoon cat or goblin |
| Shelves | One or two |
| Size | Small, medium or large |
| Screen | Which screen it is on, if you have more than one |
| Move the shelves... | Drag the shelves to another place, and their ends to change the length. The mouse wheel changes the size. **Done** or **Esc** when it looks right. |
| Inverted (white cat) | A white cat instead of a black one, to see it better on a dark desktop. Nothing else changes. The goblin keeps his colors. |
| Yarn | The cat also plays with a ball of yarn |
| Voice control | It listens to its name and does what you say |
| In front of other windows | On: always in sight. Off: behind your windows, on the desktop itself. |
| Quit | Stop it |

It remembers them in `widget.json`. You can also give them when you start it, for example:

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

Quit it before you start it with other options. The basket needs a shelf of about one and a half cat lengths, or almost two if there is only one shelf. Shorter ones go without.

## Voice control

It is off until you switch it on in the menu. The first time, it asks to download the speech recognizer. After that, everything is recognized on your computer and nothing you say is sent anywhere.

It uses the microphone chosen in the sound settings of your computer. A Mac asks whether Terminal may use the microphone: choose **Allow**. On Windows, desktop apps must be allowed in **Settings > Privacy & security > Microphone**.

The commands and the names in `voice.json` are those of [Voice control](voice-control.md). After "shut down" the cat and its shelves fade away, until you say "start up".

## If something is off

- **"Already running"**: there can be only one. Look for the cat's head in the menu bar or next to the clock.
- **Nothing appears**: the reason is in `widget.log`, in the cat-shelf folder.
- **It uses a lot of memory**: all pictures are kept in memory, so that it moves smoothly. That is about 300 MB, or 1 GB on a screen with very fine pixels, such as a MacBook's. **Size > Small** needs much less.
