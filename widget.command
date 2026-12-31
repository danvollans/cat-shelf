#!/usr/bin/env bash
# Start the desktop widget on a Mac: double-click this file, or run it in Terminal, with options if you like.
# The first time it installs what it needs, which takes a minute or two.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
python=.venv/bin/python
[[ -x $python ]] || python3 -m venv .venv || { echo "Python 3 is missing. Get it at https://www.python.org/downloads/" >&2; exit 1; }
$python -c 'import pygame' 2>/dev/null || $python -m pip install pygame-ce
$python -c 'import PySide6.QtWidgets' 2>/dev/null || $python -m pip install PySide6-Essentials
$python get_pictures.py
nohup $python -u widget.py "$@" >widget.log 2>&1 </dev/null &
sleep 3
kill -0 $! 2>/dev/null || { cat widget.log; wait $!; exit; }     # it was there already, or could not start
echo "The cat is on. Its menu is the cat's head in the menu bar at the top. You can close this window."
echo "Next time, open the app Cat Shelf: it is in the Applications folder of your home folder, and in Spotlight."
