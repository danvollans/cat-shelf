#!/usr/bin/env bash
# Try a new character on a Mac: double-click this file, or run it in Terminal, with a .character file if you like.
# Then drag .character files onto the window. The cats and the goblin are not needed, and not touched.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
python=.venv/bin/python
[[ -x $python ]] || python3 -m venv .venv || { echo "Python 3 is missing. Get it at https://www.python.org/downloads/" >&2; exit 1; }
$python -c 'import pygame' 2>/dev/null || $python -m pip install pygame-ce
exec $python -u tryout.py "$@"
