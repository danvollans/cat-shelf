---
title: Voice command poster
description: Print every voice command, with a picture for each one
published: true
editor: markdown
---

This makes a poster of all the [voice commands](voice-control.md) to print and hang on a wall. It is a PDF with a US Letter page each for the cat, the goblin and ["hey projector"](voice-control.md).

## Make it

You need Python and Chrome, Chromium or Edge on the computer. A normal laptop is easier than the Pi.

```bash
git -C ~/cat-shelf pull
python3 ~/cat-shelf/poster/make_poster.py
```

The PDF is `~/cat-shelf/poster/voice-command-poster.pdf`. Print it in color at "Actual size". Git ignores it, because it carries your names.

| Option | What it does |
| --- | --- |
| `--look inverted` | The white cat, as in the inverted look |
| `--mode normal` | Only a page for the realistic cat. Give `--mode` again for more pages. Without it: `cartoon`, `goblin` and `projector` |
| `--cat-name Ziggy`, `--goblin-name Bob` | Other names. Without them, the ones in `voice.json` on this computer, or else "Cat" and "Goblin" |
| `--out FILE` | Save the PDF somewhere else |
| `--check` | Make nothing, only check that no command is missing |

## After a change

| You changed | Do this |
| --- | --- |
| The pictures of a move | Run it again, and look at the poster: the same picture number may show another pose now |
| The words of a command | Change `"say"` in `poster/tiles.json` if the check asks for it, then run it again |
| A new command | Add a line for it to `poster/tiles.json`, then run it again |

You can't forget one by accident. If a command in `voice.py` is not on the poster, or the poster tells people to say something that no longer works, no poster is made and you see what to fix:

```
The poster does not fit the voice commands. Change poster/tiles.json:
- cat: the command "roll over" is not on the poster. Add a line with "action": "roll".
```

GitHub runs the same check on every change to the commands, the pictures or the poster.

## A line in tiles.json

The lines are in the order of the poster.

```json
{"action": "rest", "say": "sleep for a while", "note": "until you say wake up", "picture": "sleep_047", "with": "zzz", "color": "dark"}
```

| Part | What it is |
| --- | --- |
| `action` | The name of the command in `voice.py` |
| `say` | The words to print. They must contain one of the phrases that `voice.py` listens for |
| `note` | A small line below it, if it needs one |
| `picture` | A picture from the folders in `pictures/`, without `.webp`. Every cat has the same numbers |
| `with` | Something drawn with it: `shelves`, `basket`, `zzz`, `yarn`, `screen`, `portal`, `scribble`, `everyone` (all three characters), or `lit` and `unlit` (the wall with dark mode off and on) |
| `who` | Whose picture it is, on the projector page: `normal`, `cartoon` or `goblin` |
| `color` | `dark` for what makes them rest or go away, `sunny` for what brings them back |

On the projector page, "switch to the cartoon cat" becomes "switch to Ziggy" if you gave that character a name of its own.

## Other characters

This poster only has the characters that come with cat shelf. An [individual character](new-character.md#core-characters-and-individual-characters), such as Zap or Lollipop, has a page of its own in the same style. Its own repository makes it in every build, and publishes it next to the `.character` file as `zap-poster.pdf`. [Its voice command page](new-character.md#its-voice-command-page) tells how.

## Let Claude do it

`make-voice-poster` is a skill for Claude. Say "make a new poster" after a change. Claude picks a picture for each new command, checks how the pages look and hands you the PDF. Save it from the card that Claude shows you, the same way as [the video skill](claude-skill.md).
