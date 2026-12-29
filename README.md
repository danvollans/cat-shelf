# Cat shelf: a black cat projected onto real shelves (cartoon version)

This is the `cartoon` branch: the same cat and moves, drawn as one flat black shape with
plain green eyes and no light or shade. The realistic cat is on `main`. Switch between
them on the Pi, then start the program again:

    git -C ~/cat-shelf pull
    git -C ~/cat-shelf switch cartoon
    git -C ~/cat-shelf switch main

Your own setup works for both.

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

In a terminal on the Pi's desktop (not over SSH):

    sudo apt update
    sudo apt install git python3-pygame
    git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
    python3 ~/cat-shelf/cat_shelf.py

To get the newest version later, run `git -C ~/cat-shelf pull`. Your own setup
(`shelves.json` and `my_shelves.json`) stays as it is.

A bar shows while the pictures load. Then the cat plays for as long as the program
runs. In every round of about a minute it licks a paw, stretches, jumps, sleeps and
plays with the yarn, each time in a new random order.

## 3. Use your shelf measurements (best results)

Copy `shelves_example.json` to `my_shelves.json` and put your numbers in. For each shelf:

- `left`: distance from any one vertical line, such as a wall corner, to the
  shelf's left end. Use the same line for every shelf.
- `height`: distance from the floor to the shelf's top surface.
- `length` and `thickness`: the shelf's own size.

`cat_length` is nose to rump, without the tail. 18 inches is about life size.
For centimetres, set `"units": "cm"` and `"cat_length": 46`. Then run:

    python3 ~/cat-shelf/cat_shelf.py --layout ~/cat-shelf/my_shelves.json

`ball` is the real ball of yarn: which shelf it sits on (counting from the first
in the file), how far its middle is from that shelf's left end, and how wide it
is. Leave the whole line out if you have no yarn.

You need at least two shelves at different heights. The jumps are worked out
again from the file each time the program starts.

To see a layout before trying it on the wall (needs `sudo apt install ffmpeg`):

    python3 cat_shelf.py --layout my_shelves.json --video preview.mp4 --mock-wall

The video holds every action and ends as it began, so it can play on repeat. For a
longer one with more random rounds, add for example `--seconds 300`.

## 4. Line it up with the wall

Setup opens by itself the first time.

- **With measurements:** drag the four circles onto the ends of your lowest and
  highest shelves. The other shelves should land by themselves. If one does not,
  check its numbers.
- **Without measurements:** drag every line onto the top edge of a shelf. The square
  in the middle (or the line itself) moves the whole shelf. The circles at the ends
  change its length and keep it level. To tilt it, hold **Alt** (**Option** on a Mac)
  while you drag a circle. **F** makes the selected shelf level again. **A** adds a shelf, **Delete** removes one, **+** and **-** resize the cat, **[** and
  **]** set the shelf thickness, and **K** straightens a slanted picture.

**Ball of yarn:** setup shows a pink ring. Put the real ball there, close to an end
of a shelf, and fix it so it can't roll (a bit of museum putty works). Without
measurements you can drag the ring's dot along any shelf, change its size with
**,** and **.**, and remove it with **B**. A ball about a fifth of the cat's
length, 3 to 4 inches for a life-size cat, suits the paws best. The cat always
plays from the same spot and never walks through the ball.

**Tab** and the **arrow keys** move a point by one pixel. **L** changes the light
level. **Space** saves and plays, and **Space** again returns to setup. **Esc** quits.

## 5. Start by itself at power-on (optional)

    mkdir -p ~/.config/labwc
    echo 'python3 ~/cat-shelf/cat_shelf.py --layout ~/cat-shelf/my_shelves.json &' >> ~/.config/labwc/autostart
    sudo raspi-config nonint do_blanking 1

Leave out the `--layout` part if you did not measure. The Pi must also log in to
the desktop automatically (`sudo raspi-config`, System Options).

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

Cat model: "3D Black and white Cat rigged" by cherrsie, TurboSquid item 2253779,
Standard License. Changes: all black, new eyes, and all movements made for this
project, rendered to pictures. The model file is not included and may not be passed
on. The pictures are here for this project: under TurboSquid's license they may not be
sold or offered as stock images, or used to train AI.

The walk's timing comes from "Rigged and animated Cat" by JonasDichelle,
https://blendswap.com/blend/18519, CC-BY 4.0
(https://creativecommons.org/licenses/by/4.0/).

## Making new pictures

`render/` holds the scripts that pose and render the cat in Blender 5.3. They need the
model file from TurboSquid:

    blender -b --disable-autoexec --python-exit-code 1 --python render/make_sleek_clips.py -- riggedcat.blend frames --gpu HIP
    python3 render/pack_clips.py frames cat_clips

The cartoon pictures are made from those same frames, before packing:

    blender -b --disable-autoexec --python-exit-code 1 --python render/eyes.py -- riggedcat.blend eyes.json
    python3 render/flat_look.py frames flat eyes.json
    python3 render/pack_clips.py flat cat_clips --no-shadow
