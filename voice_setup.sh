#!/usr/bin/env bash
# Install what --voice on needs: the speech recognizer and its models. Run it once, without sudo.
# Works on a Raspberry Pi, an Orange Pi and other Linux computers, and on a Mac.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"

python3 -c 'import ensurepip' 2>/dev/null || { echo "Run this first: sudo apt install -y python3-venv" >&2; exit 1; }
[[ -x .venv/bin/python ]] || python3 -m venv --system-site-packages .venv     # keeps the pygame you have
.venv/bin/python -c 'import pygame' 2>/dev/null || .venv/bin/python -m pip install pygame-ce
.venv/bin/python voice.py --install
[[ $(uname) != Linux ]] || command -v arecord >/dev/null || echo "One thing is missing. Run: sudo apt install -y alsa-utils"
echo "Done. Put the names in voice.json, and try the microphone with: .venv/bin/python voice.py"
