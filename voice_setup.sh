#!/usr/bin/env bash
# Install what --voice on needs: the speech recognizer and its English model. Run it once, without sudo.
# Works on a Raspberry Pi, an Orange Pi and other Linux computers, and on a Mac.
set -eu
cd "$(dirname "${BASH_SOURCE[0]}")"
model=sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01
sum=f170013b4716e41b62b9bfd809687c207cef798ef9bc6534d524e17af9b6561a

python3 -c 'import ensurepip' 2>/dev/null || { echo "Run this first: sudo apt install -y python3-venv" >&2; exit 1; }
[[ -x .venv/bin/python ]] || python3 -m venv --system-site-packages .venv     # keeps the pygame you have
.venv/bin/python -c 'import pygame' 2>/dev/null || .venv/bin/python -m pip install pygame-ce
packages=('sherpa-onnx>=1.12,<3' sentencepiece numpy)
[[ $(uname) == Linux ]] || packages+=(sounddevice)                            # records from the microphone on a Mac
.venv/bin/python -m pip install "${packages[@]}"

if [[ ! -f voice/$model/tokens.txt ]]; then
    mkdir -p voice
    curl -fL --retry 3 -o voice/model.tar.bz2 \
        "https://github.com/k2-fsa/sherpa-onnx/releases/download/kws-models/$model.tar.bz2"
    got=$(python3 -c 'import hashlib, sys; print(hashlib.sha256(open(sys.argv[1], "rb").read()).hexdigest())' voice/model.tar.bz2)
    [[ $got == "$sum" ]] || { rm voice/model.tar.bz2; echo "The download is damaged. Please try again." >&2; exit 1; }
    tar -xjf voice/model.tar.bz2 -C voice
    rm voice/model.tar.bz2
fi
[[ -f voice.json ]] || cp voice_example.json voice.json
[[ $(uname) != Linux ]] || command -v arecord >/dev/null || echo "One thing is missing. Run: sudo apt install -y alsa-utils"
echo "Done. Put the names in voice.json, and try the microphone with: .venv/bin/python voice.py"
