---
title: Cat shelf
description: A cat, or a goblin, projected onto shelves on your wall
published: true
editor: markdown
---

A small projector and a Raspberry Pi make a black cat live on your shelves. It sits, washes a paw, stretches, naps, scratches the wall, hides in a basket and jumps from shelf to shelf. The shelves can be real, or the program can draw them too.

![The black cat stretching on a shelf](images/black-cat.jpg)

## See it in action

The black cat hides in its basket, then springs out:

![The black cat climbs into a basket, disappears, and springs out](images/cat-basket.gif)

`--mode goblin` shows a goblin instead:

![The goblin opening a portal](images/goblin.jpg)

He leaves through a magic portal and comes out on another shelf:

![The goblin walks into a portal and out of another one](images/goblin-portal.gif)

These are previews on a pretend wall, made by the program itself.

## Start here

| If you want to | Read |
| --- | --- |
| Install it, without Git or Python | [Downloads](downloads.md) |
| Set it up for the first time | [Getting started](getting-started.md) |
| Set it up on an Orange Pi | [Orange Pi setup](orange-pi.md) |
| Line the picture up with your shelves | [Setup on the wall](setup-on-the-wall.md) |
| Use a tape measure for the best fit | [Measured shelves](measured-shelves.md) |
| Copy a command that does what you want | [Usage examples](usage-examples.md) |
| Look up an option | [All options](options.md) |
| See what the cats and the goblin do | [Characters](characters.md) |
| Talk to the cat or the goblin | [Voice control](voice-control.md) |
| Have the cat on your Windows or Mac desktop | [Desktop widget](desktop-widget.md) |
| Add another character, such as Zap | [Load a character module](modules.md) |
| Print the voice commands as a poster | [Voice command poster](poster.md) |
| Run it over SSH or at power-on | [The start script](start-script.md) |
| Run it on a small Pi, such as the Zero 2 W | [Looping videos](looping-videos.md) |
| Let Claude make the video for you | [The Claude skill](claude-skill.md) |
| Fix a problem | [Troubleshooting](troubleshooting.md) |

For the curious: [making new pictures](making-new-pictures.md), [making a new character](new-character.md), [how this wiki is published](publishing-this-wiki.md) and [credits](credits.md).

## The commands you need most

```bash
~/cat-shelf/start.sh                                   # start the black cat
~/cat-shelf/start.sh --mode cartoon --shelves project  # cartoon cat, and draw the shelves
~/cat-shelf/start.sh video ~/cat-loop.mp4              # play a finished video, for a small Pi
~/cat-shelf/start.sh stop                              # stop whatever is playing
git -C ~/cat-shelf pull                                # get the newest version
```

## What has been tried on real hardware

| What | Tried on |
| --- | --- |
| Looping video with `start.sh video` | A real Pi Zero 2 W: the video settings it uses play correctly |
| Hiding the mouse pointer | A real Pi Zero 2 W |
| The live program | A real Pi Zero 2 W: it freezes and stutters, so use a looping video there |
| The live program on a Raspberry Pi 4 | Not yet. It should have enough memory. |
| The live program and voice control on an Orange Pi 3B | A real Orange Pi 3B V2.1 with 4 GB: [they work](orange-pi.md) |
| Starting at power-on | Simulated only |
| The desktop widget | Windows and Mac test computers at GitHub: it shows on top of other windows, and clicks go through it |
