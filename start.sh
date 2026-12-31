#!/usr/bin/env bash
# Start the cat on the screen of this Pi, over SSH or at power-on. No keyboard or mouse needed.
#
#   ./start.sh [options]            start it, or start it again with other options
#   ./start.sh video cat.mp4        play a finished video in a loop, for a Pi with little memory
#   ./start.sh stop                 stop it
#   ./start.sh at-boot [options]    start it at every power-on (or: at-boot video cat.mp4)
#   ./start.sh not-at-boot          stop doing that
#
# The options are those of cat_shelf.py, for example: --mode cartoon --shelves project

set -u
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
own=${CAT_SHELF_DATA:-$here}            # your setup and voice control; the Debian package keeps them in your home folder
command=${CAT_SHELF_COMMAND:-$here/start.sh}
log=$HOME/cat.log
labwc_start=${XDG_CONFIG_HOME:-$HOME/.config}/labwc/autostart
other_start=${XDG_CONFIG_HOME:-$HOME/.config}/autostart/cat-shelf.desktop
me=$(id -u)

die() { echo "$*" >&2; exit 1; }

running() {                             # the cats that play now, but not an editor that has the file open
    pgrep -u "$me" -f '^([^ ]*/)?(python[0-9.]* (-u )?([^ ]*/)?cat_shelf\.py( |$)|mpv --title=cat-shelf )'
}

stop() {
    running >/dev/null || return 0
    running | xargs kill 2>/dev/null    # asks nicely: the program saves its setup first
    for _ in $(seq 50); do
        running >/dev/null || return 0
        sleep 0.1
    done
    running | xargs kill -9 2>/dev/null
    sleep 0.5
}

find_screen() {                         # over SSH, nothing says which screen the desktop is on
    local try s
    for try in $(seq 60); do            # at power-on the desktop may still be starting
        [[ -z ${SSH_CONNECTION:-} && ${DISPLAY:-} == :* ]] && return 0
        for s in /tmp/.X11-unix/X*; do
            [[ -S $s ]] && export DISPLAY=:${s##*X} && return 0
        done
        [[ $try == 1 ]] && echo "Waiting for the desktop..."
        sleep 1
    done
    return 1
}

find_wayland() {                        # the Raspberry Pi's desktop, labwc; fails on others
    local s
    pgrep -u "$me" -x labwc >/dev/null || return 1
    export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$me}
    for s in "$XDG_RUNTIME_DIR"/wayland-*; do
        [[ -S $s ]] && wayland=${s##*/} && return 0
    done
    return 1
}

hide_pointer() {
    # The players hide the pointer themselves. Only labwc may keep drawing it, until the
    # shortcut from wiki/start-script.md is pressed.
    find_wayland || return 0
    if ! command -v wtype >/dev/null || ! grep -qs HideCursor "${XDG_CONFIG_HOME:-$HOME/.config}/labwc/rc.xml"; then
        echo "If the mouse pointer shows, do the one-time step in wiki/start-script.md under 'Hide the pointer'."
        return 0
    fi
    WAYLAND_DISPLAY=$wayland wtype -M alt -M logo h -m alt -m logo 2>/dev/null || echo "Could not hide the mouse pointer." >&2
}

launch() {                              # run it in the background, and see if it stays on
    local pid
    nohup "$@" >"$log" 2>&1 </dev/null &
    pid=$!
    for _ in $(seq 8); do
        sleep 1
        kill -0 "$pid" 2>/dev/null || return 1
    done
}

play() {                                # try one way of showing the video; fails if no picture comes
    local pid code from
    echo "== $*" >>"$log"
    from=$(wc -l <"$log")
    nohup "$@" >>"$log" 2>&1 </dev/null &
    pid=$!
    for _ in $(seq 60); do              # a small Pi can need a long time to open the player
        sleep 1
        if ! kill -0 "$pid" 2>/dev/null; then
            wait "$pid"
            code=$?
            [[ $code == 4 || $code == 143 ]] && exit 0      # someone ran "start.sh stop" meanwhile
            return 1
        fi
        if tail -n "+$from" "$log" | grep -q '^VO: \['; then
            sleep 3
            kill -0 "$pid" 2>/dev/null && return 0
        fi
    done
    kill "$pid" 2>/dev/null
    sleep 1
    kill -9 "$pid" 2>/dev/null
    return 1
}

play_video() {
    local chip=auto mpv
    [[ -e /dev/video10 ]] && chip=v4l2m2m-copy              # the Raspberry Pi's own video chip
    mpv=(mpv --title=cat-shelf --fullscreen --loop-file=inf --no-audio --no-osc --cursor-autohide=always
         --msg-level=statusline=no --scale=bilinear --cscale=bilinear --dscale=bilinear)
    find_wayland && export WAYLAND_DISPLAY=$wayland
    : >"$log"
    # CAT_MPV holds extra options for mpv, and wins over the ones here.
    # shellcheck disable=SC2086
    play "${mpv[@]}" --vo=gpu --hwdec=$chip ${CAT_MPV:-} -- "$1" ||
        play "${mpv[@]}" --hwdec=no ${CAT_MPV:-} -- "$1"    # let mpv choose, without the video chip
}

start() {
    local python=python3 wayland='' run
    [[ -x $own/.venv/bin/python ]] && python=$own/.venv/bin/python
    run=("$python" -u "$here/cat_shelf.py" "$@")
    if [[ ${1:-} == video ]]; then
        command -v mpv >/dev/null || die "The video player is missing. Install it with: sudo apt install -y mpv"
        [[ -r ${2:-} ]] || die "Say which video to play, for example: ${command##*/} video ~/cat.mp4"
    fi
    if [[ ${1:-} != video ]]; then      # a video needs no pictures; the old cat plays on while new ones download
        "$python" -u "$here/get_pictures.py" || die "The cat can't start without its pictures. Check the internet connection and try again."
    fi
    find_screen || die "No desktop found. Log in to the desktop on the Pi itself, as $(id -un), and try again."
    stop
    # Keep an X11 desktop, such as the Orange Pi's, from going dark.
    pgrep -u "$me" -x labwc >/dev/null || xset s off -dpms >/dev/null 2>&1
    if [[ ${1:-} == video ]]; then
        echo "Starting the video. This can take a minute on a small Pi."
        play_video "$2"
    else
        launch "${run[@]}"
    fi || { tail -n 25 "$log" >&2; die "The cat did not start. The lines above are from $log."; }
    hide_pointer
    echo "The cat is on. It may take a minute to appear. Messages go to $log."
}

not_at_boot() {
    rm -f "$other_start"
    [[ -f $labwc_start ]] || return 0
    cp "$labwc_start" "$labwc_start.bak"
    grep -vF "$command" "$labwc_start.bak" |            # also one of the other kind: a copy from Git, or the package
        grep -vE '^[^#]*(cat-shelf/(cat_shelf\.py|start\.sh)|/usr/bin/cat-shelf)' >"$labwc_start"
    return 0
}

at_boot() {
    local line
    [[ "$command$*" == *[\"\$\`\\%]* ]] && die "These characters can't be used here: \" \$ \` \\ %"
    if [[ ${1:-} == video ]]; then
        [[ -r ${2:-} ]] || die "Say which video to play, for example: ${command##*/} at-boot video ~/cat.mp4"
        set -- video "$(realpath "$2")"
    fi
    not_at_boot                         # never two of them
    line=$(printf '"%s" ' "$command" "$@")
    line=${line% }
    if pgrep -u "$me" -x labwc >/dev/null || command -v labwc >/dev/null; then
        mkdir -p "$(dirname "$labwc_start")"
        [[ -s $labwc_start && -n $(tail -c 1 "$labwc_start") ]] && echo >>"$labwc_start"
        echo "$line &" >>"$labwc_start"
    else
        mkdir -p "$(dirname "$other_start")"
        printf '[Desktop Entry]\nType=Application\nName=Cat shelf\nExec=%s\n' "$line" >"$other_start"
    fi
    echo "The cat will start at every power-on, as soon as $(id -un) is logged in to the desktop."
}

[[ $me == 0 ]] && die "Run this without sudo, as the user who is logged in to the desktop."
case ${1:-} in
    stop) stop; echo "The cat is off." ;;
    at-boot) shift; at_boot "$@" ;;
    not-at-boot) not_at_boot; echo "The cat no longer starts at power-on." ;;
    -h | --help) sed -n '2,/^$/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}" | sed "s#\./start\.sh#${CAT_SHELF_COMMAND:-./start.sh}#"; exec python3 "$here/cat_shelf.py" --help ;;
    *) start "$@" ;;
esac
