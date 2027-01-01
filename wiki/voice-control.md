---
title: Voice control
description: Say "hey cat, jump into the basket", with a name you choose
published: true
editor: markdown
---

With `--voice on` and a microphone, the cat or the goblin listens to its name and does what you say. It works with the live program and the [desktop widget](desktop-widget.md) only, not with [looping videos](looping-videos.md), and it is off unless you ask for it.

Everything is recognized on the board itself. No sound is saved, and none is sent anywhere.

## Install, once

1. Plug in a USB microphone. On an Orange Pi, use the [USB 3 port](orange-pi.md). One made for meetings hears a whole room; a headset or clip-on one does not.
2. Run this, without `sudo`. It downloads the speech recognizer and two small models for it, 50 MB together:

```bash
sudo apt install -y python3-venv alsa-utils
~/cat-shelf/voice_setup.sh
```

## On a Mac

You can try it on a Mac, with the microphone that is built in. There is no `alsa-utils` to install, and `start.sh` is not for a Mac. In Terminal:

```bash
cd ~/cat-shelf
./voice_setup.sh
.venv/bin/python cat_shelf.py --windowed --voice on --mode cartoon --shelves project
```

The first time, macOS asks whether Terminal may use the microphone: choose **Allow**. If you missed it, switch Terminal on in **System Settings > Privacy & Security > Microphone** and start again. It listens to the microphone chosen in **System Settings > Sound > Input**.

## Start it

```bash
~/cat-shelf/start.sh --voice on
~/cat-shelf/start.sh --voice on --mode cartoon --shelves project
```

## Talk to it

At the start, a gear with three dots at the top of the picture means that voice control is still loading. A green check mark shows for a few seconds when it can hear you.

1. Say **"hey cat"**. A bubble with **?** appears at once. It finishes its move, faster than usual, and waits for you.
2. Say a command within 6 seconds. The bubble shows **!** when it understood.

You can also say both in one go: "hey cat, scratch the wall". If it hears no command it knows, it goes back to its own business.

### All the commands

Every one of them comes after "hey" and the name. The phrases in bold are the ones to learn; the others do the same.

To learn them by heart, [print them as a poster](poster.md).

| The cats | Say | Or |
| --- | --- | --- |
| Jump to another shelf | **"jump"** | "jump up", "jump down" |
| Hide in the basket | **"jump into the basket"** | "go hide" |
| Scratch the wall | **"scratch the wall"** | "scratch" |
| Stretch | **"stretch"** | "do a stretch" |
| Take a short nap | **"take a nap"** | "go to sleep", "go to bed" |
| Wash a paw | **"lick your paw"** | "clean your paw" |
| Sit | **"sit down"** | "sit", "stay" |
| Play with the yarn, with `--yarn on` | **"play with the yarn"** | "get the ball" |
| Sleep until you wake it | **"sleep for a while"** | |
| Wake up from that | **"wake up"** | |

| The goblin | Say | Or |
| --- | --- | --- |
| Juggle his knife | **"juggle your knife"** | "toss your knife", "sit down" |
| Stab the air | **"stab the air"** | "attack", "fight" |
| Backflip | **"do a backflip"** | "do a flip" |
| Cartwheels | **"do a cartwheel"** | |
| Go through a portal | **"open a portal"** | "magic portal", "teleport" |
| Sit and sulk until you stop him | **"chill for a while"** | "chill out" |
| Stop sulking | **"do something"** | "wake up" |

| All of them | Say | Or |
| --- | --- | --- |
| Make the picture black | **"shut down"** | "turn off" |
| Bring the picture back | **"start up"** | "turn on", "wake up" |

### Talk to the projector

"Hey projector" works whoever is on the wall. A gear with a **?** appears at the top of the picture.

| Say "hey projector", then | Or | |
| --- | --- | --- |
| **"switch to the goblin"** | "show me the goblin", or only "goblin" | Shows the goblin |
| **"switch to the cartoon cat"** | | Shows the cartoon cat |
| **"switch to the black cat"** | "real cat" | Shows the realistic cat |
| **"switch to Zap"** | | Shows a [module](modules.md), by its name |
| **"next character"** | "switch character" | Shows the next one in the list, modules included |
| **"dark mode on"** | "turn on dark mode" | A black wall and a white cat |
| **"dark mode off"** | "turn off dark mode", "light mode" | The lit wall and the black cat again |
| **"shut down"**, **"start up"** | | As above |

The names you chose work too: "switch to Ziggy". If two of them have the same name, use the words in this table.

- A switch reads other pictures first, so the picture is black with a loading bar for a while: a few seconds on a fast computer, longer on a small board. Then say "hey" and the new name: the old one no longer counts.
- "Dark mode" changes only the colors. A cat that sleeps stays asleep.
- After a restart, the projector goes back to the options you start it with. The [desktop widget](desktop-widget.md) keeps what you said.

### Good to know

**Sleep and chill** have no time limit. The cat sleeps under comic Zs, and the goblin tosses his knife under an angry scribble. While they rest they answer to their name, but do nothing you ask, except wake up and shut down. Then they go back to their usual routine.

After **"shut down"** the program keeps running and listening, but shows nothing. It does not switch off the board or the projector. Most projectors still show black as a faint grey. "Start up" shows a resting cat still asleep; "wake up" brings back the picture and wakes the cat too.

A command that your wall has no room for is ignored. [Characters](characters.md) says how much room each move needs.

## Choose the names

`voice_setup.sh` makes a file `~/cat-shelf/voice.json`. Change the names in it, and start the program again:

```json
{
  "normal": "cat",
  "cartoon": "ziggy",
  "goblin": "goblin",
  "projector": "projector"
}
```

Use letters from a to z. You always say "hey" first, so leave it out here. Names of two or more syllables that sound like nothing else in the house work best.

These lines are optional:

| Line | What it does |
| --- | --- |
| `"sensitivity": "high"` | How easily it takes something for a name: `low`, `medium` or `high`. Without it, `medium`. With `high` it hears you best, but it also reacts to a lot of ordinary talk. |
| `"seconds": 8` | How long they wait for a command, from 2 to 30. Without it, 6. |
| `"sounds_like": {"ziggy": ["ziggee", "siggy"]}` | More ways to say a name that it often misses. Write them the way they sound. |
| `"microphone": "plughw:CARD=Device"` | Use this microphone. `arecord -L` lists the names. Without it, the first USB one. On a Mac, use a name from **Sound > Input**. |

## Try the microphone

This shows how loud your voice arrives and what it hears, without the picture. Stop the cat first.

```bash
~/cat-shelf/start.sh stop
~/cat-shelf/.venv/bin/python ~/cat-shelf/voice.py --mode cartoon
```

- **"no microphone found"**: `arecord -l` should list it. Try another USB port. If it is listed, your user may not use sound: `sudo usermod -aG audio "$USER"`, then restart.
- **"No such device"** or **"Device or resource busy"**: it dropped off its USB port. Try another one, best a USB 3 port.
- **"only silence so far"**: the microphone is muted, or on a Mac, Terminal may not use it.
- **Nothing appears when you talk**: come closer, or turn the microphone up with `alsamixer` (F6 picks the microphone, F4 shows its volume).
- **It reacts when nobody called**: set `sensitivity` to `low`.
- **You have to raise your voice**: set `sensitivity` to `high`. It makes quiet voices louder by itself, so look at the volume bar. If the bar hardly moves when you talk, the microphone is far away, turned down, or not the one you think: its name is in the "listening on" line. An echoing room makes it harder too.
- **It misses the name**: set `sensitivity` to `high`, add spellings with `sounds_like`, or choose a longer name.

While the cat plays, the same messages are in `~/cat.log`. There, "listening takes 40% of the time" means that the board keeps up easily. Near 100% it reacts late, and then it listens with one recognizer instead of two, which misses a little more.

## How well it works

It works on a real Orange Pi 3B. How well it understands different people across a room has not been measured: the careful tests used computer-made voices. Quiet voices are made louder first. Two recognizers then listen side by side, because each catches what the other misses. Children are harder to understand than adults, so both also listen to a slowed-down copy of the sound, which makes a high voice deeper. It would rather react once too often than miss you, so a **?** shows up now and then when nobody called. Talk clearly, and expect it to miss some.
