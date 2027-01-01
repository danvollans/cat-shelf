#!/usr/bin/env bash
# Build the character in this folder, make it do every move, and make its poster: build.sh [--draft] [--only MOVE,MOVE]
# A character's own build.sh gets the newest cat shelf and then starts this one.
#
#   --draft     half the size: a few minutes on 4 cores. Full size takes about four times as long.
#   --only      draw only these moves again, and keep the others from the last time
#
# Needs Python 3.13.
set -eu
kit=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
[[ -f module/character.json ]] || { echo "Start this in the folder of a character." >&2; exit 1; }
size=full only=
while (($#)); do
    case $1 in
        --draft) size=draft ;;
        --only) only=${2:?"--only needs a move, such as dance"}; shift ;;
        *) sed -n '2,8s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exit 1 ;;
    esac
    shift
done
[[ -x .venv/bin/python ]] || python3 -m venv .venv
python=$PWD/.venv/bin/python
"$python" -m pip install -q --disable-pip-version-check -r requirements.txt pygame-ce
mode=$("$python" -c 'import json; print(json.load(open("module/character.json"))["mode"])')
mkdir -p build
if [[ -n $only ]]; then
    [[ $(cat build/size 2>/dev/null) == "$size" ]] || { echo "There are no $size pictures of the other moves yet: build without --only first." >&2; exit 1; }
    for move in ${only//,/ }; do
        compgen -G "build/frames/${move}_[0-9]*.png" >/dev/null || { echo "There is no move $move in build/frames." >&2; exit 1; }
    done
    for move in ${only//,/ }; do rm build/frames/"$move"_[0-9]*.png; done
else
    rm -rf build/frames
    echo $size >build/size
fi
rm -rf build/module
options=(${only:+--only "$only"})
[[ $size == draft ]] || options+=(--full)
parts=${PARTS:-$(getconf _NPROCESSORS_ONLN)}
jobs=()
for ((i = 0; i < parts; i++)); do
    "$python" render/make_*.py build/frames ${options[@]+"${options[@]}"} --part "$i/$parts" >"build/part-$i.log" 2>&1 &
    jobs+=($!)
done
for job in "${jobs[@]}"; do wait "$job" || { tail -20 build/part-*.log; exit 1; }; done
"$python" render/pack_*.py build/frames build/module
"$python" "$kit/pack.py" build/module "build/$mode.character"
export SDL_VIDEODRIVER=dummy PYGAME_HIDE_SUPPORT_PROMPT=1 CAT_SHELF_DATA=$PWD/build/try
mkdir -p "$CAT_SHELF_DATA"
"$python" "$kit/../characters.py" add "build/$mode.character"
"$python" "$kit/try_moves.py"
rm -f "build/$mode-poster.html"
# Without a browser it leaves the page as HTML, and says so. Then the character is still good.
"$python" "$kit/poster.py" build/module "build/$mode-poster.pdf" || [[ -f build/$mode-poster.html ]]
