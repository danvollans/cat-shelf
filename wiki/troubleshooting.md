---
title: Troubleshooting
description: What to do when something looks wrong
published: true
editor: markdown
---

Look at the messages first. They often name the problem:

```bash
cat ~/cat.log
```

## The picture

| What you see | What to do |
| --- | --- |
| The cat looks grey | Dim the room. Press **L** in setup to try a lower light level. |
| The cat floats above the shelf, or sinks into it | Press **Space** and line the shelves up again |
| Shelves are right on one side and wrong on the other | The projector is at an angle. Press **K** in setup and [straighten the picture](setup-on-the-wall.md). |
| The cat jumps through a shelf | Shelves right above each other leave no clear path. Stagger them. |
| The paws hang over the ends | The shelf is short for this cat. Press **-** in setup, or lower `cat_length`. |
| The cat never uses the basket, or never scratches | There is too little room. See the table in [Characters](characters.md). |
| The mouse pointer shows | Do [these steps](start-script.md) once, under "Hide the pointer" |
| A window with display settings covers the cat | On an Orange Pi, do [step 7 of its setup](orange-pi.md) |
| The screen goes dark after a while | `sudo raspi-config nonint do_blanking 1` |

## Starting

| What happens | What to do |
| --- | --- |
| The shelves are not where you set them up | There is no saved setup for these options, so the default places are used. A new `--partial` side or `--percent` needs its own: add `--setup` once. |
| "Authorization required" | The desktop is logged in as another user than you. See [Orange Pi setup](orange-pi.md). |
| "No desktop found" | Log in to the desktop on the Pi itself, as the same user as over SSH |
| "Run this without sudo" | Leave out `sudo` |
| It doesn't start at power-on | The Pi must log in to the desktop automatically. See [The start script](start-script.md). |
| `--percent goes with --partial` | Add `--partial left` or `--partial right` |

## Jerky or closing

| What happens | What to do |
| --- | --- |
| It stutters or closes on a Pi Zero 2 W | Use a [looping video](looping-videos.md) |
| It is jerky, or closes while loading, on another Pi | Choose 1280x720 in the Pi's Screen Configuration. A Pi with 1 GB should always use that. |

## Looping videos

| What happens | What to do |
| --- | --- |
| "The video player is missing" | `sudo apt install -y mpv` |
| No picture | Get the newest version with `git -C ~/cat-shelf pull` and start the video again |
| It still doesn't show | Try `CAT_MPV="--vo=gpu --hwdec=no" ~/cat-shelf/start.sh video ~/cat-loop.mp4` |
| The shelves are in the wrong place | The video was made without your setup files, or with other options. See [Looping videos](looping-videos.md). |
| The picture has a purple or grey wall in it | It was made with `--mock-wall`. Make it again without. |
| The old `pkill` command doesn't stop it | Use `~/cat-shelf/start.sh stop` |
