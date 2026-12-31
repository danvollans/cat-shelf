#!/usr/bin/env bash
# Install what --voice on needs: the speech recognizer and its models. Run it once, without sudo.
# Works on a Raspberry Pi, an Orange Pi and other Linux computers, and on a Mac.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
own=${CAT_SHELF_DATA:-$PWD}             # where your names and the recognizer go
python=$own/.venv/bin/python

python3 -c 'import ensurepip' 2>/dev/null || { echo "Run this first: sudo apt install -y python3-venv" >&2; exit 1; }
[[ -x $python ]] || python3 -m venv --system-site-packages "$own/.venv"     # keeps the pygame you have
"$python" -c 'import pygame' 2>/dev/null || "$python" -m pip install pygame-ce
"$python" voice.py --install
[[ $(uname) != Linux ]] || command -v arecord >/dev/null || echo "One thing is missing. Run: sudo apt install -y alsa-utils"
try=".venv/bin/python voice.py"
[[ -z ${CAT_SHELF_COMMAND:-} ]] || try="$CAT_SHELF_COMMAND voice-test"
echo "Done. Put the names in ${CAT_SHELF_DATA:+$own/}voice.json, and try the microphone with: $try"
