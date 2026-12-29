#!/usr/bin/env bash
# Start the cat on the screen of this Pi, over SSH or at power-on. No keyboard or mouse needed.
#
#   ./start.sh [options]            start it, or start it again with other options
#   ./start.sh stop                 stop it
#   ./start.sh at-boot [options]    start it at every power-on
#   ./start.sh not-at-boot          stop doing that
#
# The options are those of cat_shelf.py, for example: --mode cartoon --shelves project

set -u
here=$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)
log=$HOME/cat.log
labwc_start=${XDG_CONFIG_HOME:-$HOME/.config}/labwc/autostart
other_start=${XDG_CONFIG_HOME:-$HOME/.config}/autostart/cat-shelf.desktop
me=$(id -u)

die() { echo "$*" >&2; exit 1; }

running() {                             # the cats that play now, but not an editor that has the file open
    pgrep -u "$me" -f '^([^ ]*/)?python[0-9.]* (-u )?([^ ]*/)?cat_shelf\.py( |$)'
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

hide_pointer() {
    # The program hides the pointer itself. Only the Raspberry Pi's desktop, labwc, may keep drawing
    # it, until the shortcut from the README (step 5) is pressed.
    local s rc=${XDG_CONFIG_HOME:-$HOME/.config}/labwc/rc.xml
    pgrep -u "$me" -x labwc >/dev/null || return 0
    if ! command -v wtype >/dev/null || ! grep -qs HideCursor "$rc"; then
        echo "If the mouse pointer shows, do the one-time step in the README under 'Hide the pointer'."
        return 0
    fi
    export XDG_RUNTIME_DIR=${XDG_RUNTIME_DIR:-/run/user/$me}
    for s in "$XDG_RUNTIME_DIR"/wayland-*; do
        [[ -S $s ]] && WAYLAND_DISPLAY=${s##*/} wtype -M alt -M logo h -m alt -m logo 2>/dev/null && return 0
    done
    echo "Could not hide the mouse pointer." >&2
}

start() {
    local python=python3 pid
    [[ -x $here/.venv/bin/python ]] && python=$here/.venv/bin/python
    find_screen || die "No desktop found. Log in to the desktop on the Pi itself, as $(id -un), and try again."
    stop
    # Keep an X11 desktop, such as the Orange Pi's, from going dark.
    pgrep -u "$me" -x labwc >/dev/null || xset s off -dpms >/dev/null 2>&1
    nohup "$python" -u "$here/cat_shelf.py" "$@" >"$log" 2>&1 </dev/null &
    pid=$!
    for _ in $(seq 8); do
        sleep 1
        kill -0 "$pid" 2>/dev/null && continue
        tail -n 15 "$log" >&2
        die "The cat did not start. The lines above are from $log."
    done
    hide_pointer
    echo "The cat is on. It may take a minute to appear. Messages go to $log."
}

not_at_boot() {
    rm -f "$other_start"
    if grep -qs 'cat-shelf/\(start\.sh\|cat_shelf\.py\)' "$labwc_start"; then
        sed -i.bak '/^[^#]*cat-shelf\/\(start\.sh\|cat_shelf\.py\)/d' "$labwc_start"
    fi
}

at_boot() {
    local line
    [[ "$here$*" == *[\"\$\`\\%]* ]] && die "These characters can't be used here: \" \$ \` \\ %"
    not_at_boot                         # never two of them
    line=$(printf '"%s" ' "$here/start.sh" "$@")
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
    -h | --help) sed -n '2,/^$/s/^# \{0,1\}//p' "${BASH_SOURCE[0]}"; exec python3 "$here/cat_shelf.py" --help ;;
    *) start "$@" ;;
esac
