# Cat shelf: a black cat projected onto real shelves

The Pi plays a sleek black cat that sits, washes a paw, stretches, naps, plays with yarn, walks, turns and jumps
between your real shelves. A projector cannot project black, so the program
lights the wall softly and leaves the cat dark. Dim the room: the darker it is,
the blacker the cat.

You need the Raspberry Pi 4 with Raspberry Pi OS **with desktop**, the
projector, and a keyboard and mouse for setup.

## 1. Place the projector

- Plug HDMI into the Pi port closest to the USB-C power socket.
- Aim it so the picture covers every shelf, with a cat's height above the top
  one. Fix it in place: if it moves, redo step 4.
- Focus it on the wall and turn off any eco or auto-dim setting.

## 2. Copy the files and start

In a terminal on the Pi's desktop:

    sudo apt update
    sudo apt install git python3-pygame
    git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
    python3 ~/cat-shelf/cat_shelf.py

The first time, setup opens, and it needs a keyboard and mouse (see step 4). After that you can start the cat over SSH,
with nothing plugged into the Pi but the projector:

    ~/cat-shelf/start.sh
    ~/cat-shelf/start.sh --mode cartoon --shelves project
    ~/cat-shelf/start.sh stop

It runs in the background, so you can close the SSH window. It takes the same options as
`cat_shelf.py`, hides the mouse pointer, and stops the cat that was already playing, so there
is never more than one. Log in over SSH as the user who is logged in to the Pi's desktop. If the cat does
not appear, look in `~/cat.log`.

To get the newest version later, run `git -C ~/cat-shelf pull`. Your own setup
(`shelves.json`, `my_shelves.json` and the ones for `--partial`) stays as it is.

A bar shows while the pictures load. Then the cat plays for as long as the program
runs. In every round of about two minutes it licks a paw, stretches, scratches the wall,
jumps, sleeps and hides in its basket, each time in a new random order.

The basket is part of the projection. Each time the program starts, it appears on a random
shelf and stays there. When the cat jumps to that shelf, it creeps into the basket,
is gone for 2 seconds, then springs out and attacks thin air. The basket needs a
shelf at least 1.5 cat lengths long (1.8 if it is the only one) and, if you use yarn, without the yarn. The cat only
scratches where there is about 1.4 cat lengths of free lit wall above the shelf.

The cat can also paw at a real ball of yarn that you put on a shelf. That is off unless you
ask for it with `--yarn on` (see step 4 for where to put the ball):

    python3 ~/cat-shelf/cat_shelf.py --yarn on

There are two cats: the normal black one, and a cartoon one with a big round head, large
eyes and black outlines. For the cartoon cat, add `--mode cartoon` to the command:

    python3 ~/cat-shelf/cat_shelf.py --mode cartoon

Your setup works for both, and `--mode` can be combined with every other option. The
cartoon cat's ears are taller, so leave a little more lit wall above the top shelf.

And there is a goblin, with `--mode goblin`:

    python3 ~/cat-shelf/cat_shelf.py --mode goblin

He sits cross-legged and tosses his knife from hand to hand, then stands up, stabs the air,
and does a backflip or a pair of cartwheels. Then he opens a magic portal, walks in, and
walks out of another one on a different shelf. Good to know:

- The portals need about one goblin and a quarter of lit wall above every shelf.
- He only cartwheels on shelves at least 1.4 times as long as he is tall.
  On shorter ones he does the backflip instead.
- He has no use for yarn, with or without `--yarn on`, so take the real ball away. He is as tall as
  the cat is long, so + and - in setup change his size too.

### No shelves on the wall?

Add `--shelves project`, and the program draws the shelves too:

    python3 ~/cat-shelf/cat_shelf.py --shelves project

They appear exactly where your setup or your measurements put them, with the same length and
thickness. With `--yarn on`, the ball is drawn as well, since a real one has nothing to sit on. This
works with every `--mode`. The default, `--shelves real`, is for a wall that has real shelves.

### Only part of the picture on the wall?

If just the left or right part of the projection lands on the wall, use only that part:

    python3 ~/cat-shelf/cat_shelf.py --partial left
    python3 ~/cat-shelf/cat_shelf.py --partial right --percent 35

`--percent` is how much of the picture's width to use, from 20 to 80. Without it, the program
uses 50, which is half. Everything shrinks to fit and keeps its proportions, and the rest of
the picture stays black.

- **20 to 40:** one shelf. The cat does everything except jump, and the goblin's portals
  open on that same shelf.
- **41 to 80:** two shelves.

Setup opens the first time you use a new side or percent. Each one is saved in its own file, such as
`shelves-left.json` for the left half or `shelves-right-35.json`, so none of them changes
another one or your normal setup. To set one up again, add `--setup`, or press Space while it plays.

This works with every `--mode` and with `--shelves project`. With `--layout`, it uses the first
shelf or the first two in your file.

## 3. Use your shelf measurements (best results)

Copy `shelves_example.json` to `my_shelves.json` and put your numbers in. For each shelf:

- `left`: distance from any one vertical line, such as a wall corner, to the
  shelf's left end. Use the same line for every shelf.
- `height`: distance from the floor to the shelf's top surface.
- `length` and `thickness`: the shelf's own size.

`cat_length` is nose to rump, without the tail. 18 inches is about life size.
For centimetres, set `"units": "cm"` and `"cat_length": 46`. Then run:

    python3 ~/cat-shelf/cat_shelf.py --layout ~/cat-shelf/my_shelves.json

`ball` is the real ball of yarn, for `--yarn on`: which shelf it sits on (counting from the first
in the file), how far its middle is from that shelf's left end, and how wide it
is. Leave the whole line out if you have no yarn.

With two or more shelves, at least two must be at different heights. The jumps are worked out
again from the file each time the program starts.

To see a layout before trying it on the wall (needs `sudo apt install ffmpeg`):

    python3 cat_shelf.py --layout my_shelves.json --video preview.mp4 --mock-wall

The video holds every action and ends as it began, so it can play on repeat. For a
longer one with more random rounds, add for example `--seconds 300`.

## 4. Line it up with the wall

Setup opens by itself the first time.

- **With measurements:** drag the four circles onto the ends of your lowest and
  highest shelves. The other shelves should land by themselves. If one does not,
  check its numbers. A single shelf has just two circles.
- **Without measurements:** drag every line onto the top edge of a shelf. The square
  in the middle (or the line itself) moves the whole shelf. The circles at the ends
  change its length and keep it level. To tilt it, hold **Alt** (**Option** on a Mac)
  while you drag a circle. **F** makes the selected shelf level again. **A** adds a shelf, **Delete** removes one, **+** and **-** resize the cat, **[** and
  **]** set the shelf thickness, and **K** straightens a slanted picture.

**Ball of yarn:** with `--yarn on`, setup shows a pink ring. Put the real ball there, close to an end
of a shelf, and fix it so it can't roll (a bit of museum putty works). Without
measurements you can drag the ring's dot along any shelf, change its size with
**,** and **.**, and remove it with **B**. A ball about a fifth of the cat's
length, 3 to 4 inches for a life-size cat, suits the paws best. The cat always
plays from the same spot and never walks through the ball.

**Tab** and the **arrow keys** move a point by one pixel. **L** changes the light
level. **Space** saves and plays, and **Space** again returns to setup. **Esc** quits.

## 5. Start by itself at power-on (optional)

Put the options you want after `at-boot`:

    ~/cat-shelf/start.sh at-boot --mode cartoon --shelves project

Run it again to change the options, or run `~/cat-shelf/start.sh not-at-boot` to undo it.
The Pi must log in to the desktop automatically. On a Raspberry Pi, set that with
`sudo raspi-config` (System Options), and keep the screen from going dark with:

    sudo raspi-config nonint do_blanking 1

### Hide the pointer

The Raspberry Pi's desktop may keep showing the mouse pointer when no mouse is plugged in. Do this
once, and `start.sh` hides it from then on:

    sudo apt install -y wtype
    mkdir -p ~/.config/labwc
    F=~/.config/labwc/rc.xml
    [ -f $F ] || echo '<openbox_config></openbox_config>' > $F
    grep -q HideCursor $F || sed -i.bak -E 's#</(openbox|labwc)_config>#<keyboard><keybind key="A-W-h"><action name="HideCursor"/><action name="WarpCursor" x="-1" y="-1"/></keybind></keyboard></\1_config>#' $F
    pkill -HUP -x labwc

Other desktops, such as the Orange Pi's, should not need this.

## A looping video for a small Pi

A Pi with 512 MB of memory, such as the Zero 2 W, stutters when it runs the program itself. It can
play a video of it instead. Make the video on another computer, then copy it to the Pi. The
computer needs Python, `pip install pygame-ce`, `ffmpeg` and a copy of this project.

1. Copy your setup files from the Pi (put your own user name and Pi's name for `USER@PI`) into the project folder on that computer, so that the shelves
   in the video are where yours are:

       scp 'USER@PI:cat-shelf/shelves*.json' ~/cat-shelf/

2. Make the video there, with all the options you want. `--seconds 600` is ten minutes, and
   `--size` must be the Pi's screen size:

       python3 cat_shelf.py --mode cartoon --shelves project --seconds 600 --size 1280x720 --fps 24 --video cat-loop.mp4

3. Copy it back with `scp cat-loop.mp4 USER@PI:`, and play it on the Pi:

       sudo apt install -y mpv
       ~/cat-shelf/start.sh video ~/cat-loop.mp4

The video ends exactly as it began, so it repeats without a jump. `start.sh at-boot video ~/cat-loop.mp4`
plays it at every power-on. If you move the shelves, make a new video.

## If something is off

- **Cat looks grey:** dim the room. Press L in setup to try a lower light level.
- **Cat floats or sinks:** press Space and line the shelves up again.
- **Jerky motion, or the program closes while loading:** choose 1280x720 in the Pi's
  Screen Configuration. It needs about 450 MB of free memory at that size and 900 MB at
  1920x1080, so a Pi with 1 GB should always use 1280x720.
- **Cat jumps through a shelf:** shelves stacked directly above each other leave
  no clear path. Staggered shelves look best.

To try it on a laptop: `pip install pygame-ce` (works with newer Python than `pygame`), then `python3 cat_shelf.py --windowed`.

## Credit

The cat is a bought 3D model that is licensed separately. The model is not included and
may not be passed on; only the finished pictures are here, for this project. Its black
coat, green eyes and all movements were made for this project, and so were the cartoon
cat's head, face and colours.

The goblin is based on ["Goblin Backstabber-male"](https://sketchfab.com/3d-models/goblin-backstabber-male-19bb180a0dd3486da3a10446faca52de)
by milakpro on Sketchfab, licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/).
Changes: the knife was taken off his belt and replaced with a loose one, his colours were
brightened, and all poses and movements were made for this project. So were the portals.

## Making new pictures

`render/` holds the scripts that pose and render the cat in Blender 5.3. They need the
model file, which is licensed separately and not included:

    blender -b --disable-autoexec --python-exit-code 1 --python render/make_clips.py -- Cat1.blend frames --gpu HIP
    python3 render/pack_clips.py frames cat_clips

Leave out `--gpu HIP` to render without a graphics card, or use `OPTIX` for NVIDIA.
`--draft` makes smaller pictures for a quick look.

The cartoon cat uses the same model and moves. Its flat colours need no graphics card:

    blender -b --disable-autoexec --python-exit-code 1 --python render/make_toon_clips.py -- Cat1.blend frames-cartoon
    python3 render/pack_clips.py frames-cartoon cat_clips_cartoon --no-shadow

`render/toon_rig.py` turns the model into the cartoon cat, and
`render/draw_face.py render/face` paints the eyes and mouths.

The goblin's scripts need Blender's Python module, `pip install bpy opencv-python-headless`, and
the model from the link under Credit, unpacked:

    python render/make_goblin_clips.py goblin.fbx textures frames-goblin
    python render/draw_portal.py frames-portal
    python render/pack_goblin.py frames-goblin frames-portal goblin_clips
