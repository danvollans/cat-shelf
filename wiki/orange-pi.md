---
title: Orange Pi setup
description: Run the live program and voice control on an Orange Pi 3B, and fix what can go wrong
published: true
editor: markdown
---

An Orange Pi 3B with 4 GB has the memory for the live program and for [voice control](voice-control.md). These steps come from setting up a real one, version V2.1. Its board version is printed on the board.

## What you need

- A 5 volt, 3 amp USB-C power adapter
- A microSD card, and a computer to write it
- A keyboard and mouse, only if you want to [line up real shelves](setup-on-the-wall.md)
- For voice control, a USB microphone. Use the blue **USB 3** port for it, see below.

## 1. Write the system to the card

1. From [Orange Pi's website](http://www.orangepi.org), get the **Debian Bookworm** image with the **XFCE desktop** for the 3B. A name such as `Orangepi3b_1.0.8_debian_bookworm_desktop_xfce_linux5.10` is the right kind. On a V2.1 board, check that the image is made for that version.
2. Unpack it, and write it to the card with [balenaEtcher](https://etcher.balena.io).
3. Put the card in, connect the projector and the network, and plug in the power.

## 2. Use one user for everything

`start.sh` needs you to log in over SSH as **the same user** that the desktop logs in as. The image comes with a user of its own and logs that one in to the desktop. You can simply use it. Skip to step 3 then, but do change its password.

If you made a new user, log in as that user over SSH, and run this once. The first line lets the user use the microphone and the screen. The second makes the desktop log in as that user:

```bash
sudo usermod -aG audio,video "$USER"
sudo grep -rl '^autologin-user=' /etc/lightdm | sudo xargs -r sed -i "s/^autologin-user=.*/autologin-user=$USER/"
sudo reboot
```

After the restart, log in again and check that the screen can be used:

```bash
xset -display :0 s off -dpms && echo "screen OK"
```

If it doesn't say "screen OK", see the table at the end.

## 3. Install the program

These steps use a copy from Git. You can also use the package from [Downloads](downloads.md), and type `cat-shelf` where this page says `~/cat-shelf/start.sh`.

```bash
sudo apt update
sudo apt install -y git curl bzip2 python3-pygame python3-venv alsa-utils x11-xserver-utils
git clone https://github.com/danvollans/cat-shelf.git ~/cat-shelf
```

Then set the desktop to 1280x720 in its **Display** settings, if the projector can show that. It is lighter for the board than 1920x1080.

## 4. Start the cat

```bash
~/cat-shelf/start.sh --mode cartoon --shelves project
```

All the [options](options.md) work as on a Raspberry Pi. Did you use another board before? Copy your setup files over, so that you don't have to line up again. Put your own names for `USER@OLD-PI`:

```bash
scp 'USER@OLD-PI:cat-shelf/shelves*.json' ~/cat-shelf/
```

## 5. Add voice control

1. Plug the microphone into the **USB 3** port, and check that the board sees it:

   ```bash
   arecord -l
   ```

2. Install the speech recognizer. Don't use `sudo` here:

   ```bash
   ~/cat-shelf/voice_setup.sh
   ```

3. Choose the names in `~/cat-shelf/voice.json`, see [Voice control](voice-control.md).
4. Try the microphone without the picture. Say "hey", the name and a command. **Ctrl+C** ends it:

   ```bash
   ~/cat-shelf/start.sh stop
   ~/cat-shelf/.venv/bin/python ~/cat-shelf/voice.py --mode cartoon
   ```

5. Start the cat with it:

   ```bash
   ~/cat-shelf/start.sh --voice on --mode cartoon --shelves project
   ```

## 6. Start at power-on

Put the options you like after `at-boot`:

```bash
~/cat-shelf/start.sh at-boot --voice on --mode cartoon --shelves project
```

Test it with `sudo reboot`. `start.sh not-at-boot` undoes it.

There is no `raspi-config` on an Orange Pi, and you don't need it: the desktop already logs in by itself, and `start.sh` keeps the screen from going dark. The steps to hide the pointer are for the Raspberry Pi's desktop only.

## 7. Turn the projector off and on without a popup

Each time the projector comes on, the desktop sees a new display. It then opens a window with display settings on top of the cat, and without a mouse you can't close it. Run this once over SSH, as your user and without `sudo`, while the desktop is running:

```bash
export "$(tr '\0' '\n' < /proc/$(pgrep -u $USER -o -x xfce4-session)/environ | grep ^DBUS_SESSION_BUS_ADDRESS=)"
xfconf-query -c displays -p /Notify -n -t int -s 2
xfconf-query -c displays -p /Notify
pkill -f xfce4-display-settings
```

- The first line lets the commands reach the desktop from SSH.
- The second tells the desktop to use a new display without asking. The third should print `2`.
- The last closes the window if it is open now.

The setting survives restarts. To get the window back, run the first two lines again with `1` instead of `2`.

## If something goes wrong

| What happens | Why, and what to do |
| --- | --- |
| "Authorization required" | You are logged in as another user than the desktop. Do step 2. |
| `arecord -l` lists the microphone, but the program finds none | Your user may not use sound. Do step 2, and restart. |
| `arecord -l` doesn't list the microphone | Move it to the USB 3 port |
| "No such device", then "Device or resource busy" | The microphone dropped off its USB port. Stop the cat, move the microphone to the USB 3 port, and start again. This is what helped on the board we used. |
| The projector says there is no HDMI signal | If the cat isn't running, the screen has probably gone to sleep. Start the cat with `start.sh`, which keeps it on. If that doesn't help, connect the projector first and then restart the board. |
| A window with display settings covers the cat | The projector was turned off and on. Do step 7. You don't need to restart. |
| The picture has the wrong size after the projector was off | `xrandr -display :0` shows the size in use. Set 1280x720 with `xrandr -display :0 -s 1280x720`, and start the cat again. |
| Step 2 changed nothing | `sudo grep -r autologin-user /etc/lightdm` shows which user the desktop logs in as |
| Anything else | `cat ~/cat.log`, and [Troubleshooting](troubleshooting.md) |

## What has been tried

The live program and voice control run on a real Orange Pi 3B V2.1 with 4 GB. So does turning the projector off and on while the cat plays, with step 7 done. Starting at power-on has only been tested in simulation.
