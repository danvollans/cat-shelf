#!/usr/bin/env bash
# Try the package on a clean Debian, as root: release/test_deb.sh cat-shelf.deb PICTURE
# Installs it next to an older copy from Git, starts the cat on a pretend screen, and checks what it kept.
set -eu
deb=$(realpath "$1") picture=$(realpath -m "$2")
export DEBIAN_FRONTEND=noninteractive
[[ -n $(command -v Xvfb) && -n $(command -v import) ]] || { apt-get update -qq; apt-get install -y -qq xvfb imagemagick >/dev/null; }
apt-get install -y -qq "$deb" >/dev/null
useradd -m tester
as() { su tester -s /bin/bash -c "$1"; }
check() { if as "$2"; then echo "ok: $1"; else echo "FAILED: $1"; as 'cat ~/cat.log' || true; exit 1; fi; }

# an older copy from Git, with a setup, names and a start at power-on
as 'mkdir -p ~/cat-shelf ~/.config/labwc; touch ~/cat-shelf/cat_shelf.py
    echo "{\"cartoon\": \"gigi\"}" >~/cat-shelf/voice.json
    printf "# mine\n\"$HOME/cat-shelf/start.sh\" \"--mode\" \"cartoon\" &\n" >~/.config/labwc/autostart'
cp /usr/share/cat-shelf/shelves_example.json ~tester/cat-shelf/shelves-left-60.json
mkdir -p /tmp/.X11-unix && chmod 1777 /tmp/.X11-unix
su tester -c 'exec Xvfb :0 -screen 0 1280x720x24' >/dev/null 2>&1 &
sleep 3

! cat-shelf >/dev/null 2>&1 && echo "ok: refuses to run as root"
check "help" 'cat-shelf --help | grep -q "^ *cat-shelf voice-setup"'
check "starts" 'cat-shelf --mode cartoon --shelves project'
check "kept the old setup" 'cd ~/.local/share/cat-shelf && ls && grep -q gigi voice.json && [[ -f shelves-left-60.json ]]'
sleep 20
touch "$picture" && chmod 666 "$picture"
check "takes a picture" "DISPLAY=:0 import -window root png:'$picture'"
check "not an empty screen" "[[ \$(identify -format %k '$picture') -gt 500 ]]"
check "still running" 'pgrep -f "cat_shelf[.]py" >/dev/null && ! grep Traceback ~/cat.log'
check "stops" 'cat-shelf stop && ! pgrep -f "cat_shelf[.]py" >/dev/null'
check "says how to get voice control" '! cat-shelf --voice on 2>&1 | tee ~/out; grep -q "cat-shelf voice-setup" ~/out'
for mode in $(ls /usr/share/cat-shelf/characters 2>/dev/null); do
    check "plays the module $mode" "cat-shelf --mode $mode && sleep 15 && pgrep -f 'cat_shelf[.]py' >/dev/null && ! grep -E 'Traceback|does not work' ~/cat.log && cat-shelf stop"
done
check "installs voice control" 'cat-shelf voice-setup >~/out 2>&1 || { cat ~/out; false; }; tail -1 ~/out'
check "starts with voice control" 'cat-shelf --voice on --mode cartoon && sleep 15 && grep "Voice: .*microphone" ~/cat.log && ! grep Traceback ~/cat.log'
check "stops again" 'cat-shelf stop'
check "at-boot takes the place of the old one" 'cat-shelf at-boot --mode goblin && ! grep start.sh ~/.config/labwc/autostart && grep -q "^# mine" ~/.config/labwc/autostart &&
    grep "Exec=\"/usr/bin/cat-shelf\" \"--mode\" \"goblin\"" ~/.config/autostart/cat-shelf.desktop'
check "not-at-boot" 'cat-shelf not-at-boot && [[ ! -e ~/.config/autostart/cat-shelf.desktop ]]'
apt-get remove -y -qq cat-shelf >/dev/null
check "removing it keeps the setup" '[[ -f ~/.local/share/cat-shelf/voice.json && ! -e /usr/share/cat-shelf/cat_shelf.py ]]'
