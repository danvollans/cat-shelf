---
title: The Claude skill
description: Ask Claude for a looping video in plain words
published: true
editor: markdown
---

`make-cat-video` is a skill for Claude. You say which options you want, and Claude makes the [looping video](looping-videos.md) and hands you the file. You need no Python or `ffmpeg` of your own.

It is most useful when you move the projector: line it up again, send Claude the new setup, and get a new video.

## Save the skill, once

Claude proposes the skill on a review card in the conversation where it was written. Open the card, read it, and save it. If the card isn't there any more, ask Claude to propose the `make-cat-video` skill again.

After that, Claude uses it by itself when you ask for a cat video. To be sure, name it: "Use the make-cat-video skill".

## Ask for a video

Paste options, or just describe what you want:

> Make a cat video with --partial left --percent 60 --mode cartoon --shelves project

> Make me a goblin video for the right 45 percent of the screen, with drawn shelves, 20 minutes long

> Same video as last time, but with the black cat

> The same video, but with the inverted look

> A cat video with yarn for my normal setup, at 1920x1080

You can choose:

| Say | Means | If you leave it out |
| --- | --- | --- |
| Black cat, cartoon cat or goblin | `--mode` | As in your last video, or the black cat |
| Real or drawn shelves | `--shelves` | As in your last video, or real |
| Normal, or inverted for a dark room | `--look` | As in your last video, or normal |
| With or without yarn | `--yarn` | As in your last video, or without |
| Left or right part, and how much | `--partial`, `--percent` | As in your last video, or the whole picture |
| The Pi's screen size | `--size` | As in your last video, or 1280x720 |
| How long | `--seconds` | As in your last video, or ten minutes |

"Your last video" works only where Claude can remember it: in the same conversation, or in a project with memory. Claude tells you which options it filled in.

## Send your setup

The video must know where your shelves are. Claude needs your setup files the first time, and again after the projector or a shelf has moved. On the Pi:

```bash
cat ~/cat-shelf/shelves*.json
```

Paste all of the output into the conversation, or attach the files. In the project where the skill was made, Claude keeps the latest setup, so you don't have to send it every time.

If you ask for drawn shelves and there is no setup yet, Claude puts them in their starting places and says so. For real shelves it asks for your setup first, because the cat would miss them.

## After you moved the projector

1. On the Pi, line up again with your usual options plus `--setup`. This needs a keyboard and mouse:

   ```bash
   python3 ~/cat-shelf/cat_shelf.py --partial left --percent 60 --shelves project --setup
   ```

2. Show the new setup, and copy the output:

   ```bash
   cat ~/cat-shelf/shelves*.json
   ```

3. Tell Claude: "I moved the projector. Here is the new setup. Make the same video again." Paste the output below it.

## Play the video

You get one MP4 file. Download it, then copy it to the Pi. Use your own file name, and your own user and Pi name for `USER@PI`:

```bash
scp ~/Downloads/cartoon-left-60.mp4 USER@PI:
```

And on the Pi:

```bash
~/cat-shelf/start.sh video ~/cartoon-left-60.mp4
~/cat-shelf/start.sh at-boot video ~/cartoon-left-60.mp4
```

The second line plays it at every power-on.

## Good to know

- A ten minute video takes Claude a few minutes to make.
- The skill downloads the newest version of this project each time, so new moves are included.
- The skill doesn't change the program or push anything to GitHub.
- To change the skill itself, tell Claude what should be different and save the new card.
- Without the skill, you can do the same by hand: see [Looping videos](looping-videos.md).
