#!/usr/bin/env bash
# Get the speech recognizer's models for a download: only the files that voice.py uses.
#   release/get_models.sh FOLDER
set -eu
mkdir -p "$1"
out=$(cd "$1" && pwd)
cd "$(dirname "${BASH_SOURCE[0]}")/.."
python=$(command -v python3 || command -v python)
from=$(sed -n 's/^DOWNLOADS = "\(.*\)"/\1/p' voice.py | tr -d '\r')
work=$(mktemp -d)
trap 'rm -rf "$work"' EXIT
for model in $(sed -n 's/^BY_[A-Z]* = MODELS \/ "\([^"]*\)".*/\1/p' voice.py); do
    curl -fL --retry 3 -sS -o "$work/$model.tar.bz2" "$from/$model.tar.bz2"
    sum=$("$python" -c 'import hashlib, sys; print(hashlib.sha256(sys.stdin.buffer.read()).hexdigest())' <"$work/$model.tar.bz2" | tr -d '\r')
    grep -q "$sum" voice.py || { echo "$model: wrong checksum" >&2; exit 1; }
    tar -xjf "$work/$model.tar.bz2" -C "$work"
    mkdir -p "$out/$model"
    for f in "$work/$model"/{tokens.txt,en.phone,bpe.model,LICENSE,README.md,encoder-*chunk-16-left-64.int8.onnx}; do
        [[ ! -f $f ]] || cp "$f" "$out/$model/"
    done
    for part in decoder joiner; do      # the small one if there is one, as voice.py does
        small=$(ls "$work/$model/$part"-*chunk-16-left-64.int8.onnx 2>/dev/null || true)
        cp "${small:-$(ls "$work/$model/$part"-*chunk-16-left-64.onnx)}" "$out/$model/"
    done
done
