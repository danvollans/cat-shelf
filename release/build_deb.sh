#!/usr/bin/env bash
# Build the package for Debian, Raspberry Pi OS and other systems like it.
#
#   python3 get_pictures.py && mkdir -p build/pictures && cp -r pictures shelf build/pictures/
#   release/get_models.sh build/pictures/voice
#   release/build_deb.sh 1.0.0 build/pictures build
set -eu
version=$1 pictures=$(realpath "$2") out=$(realpath "$3")
cd "$(dirname "${BASH_SOURCE[0]}")/.."
root=$(mktemp -d)
trap 'rm -rf "$root"' EXIT
app=$root/usr/share/cat-shelf

install -d "$root/DEBIAN" "$app"
cp -r "$pictures/." "$app/"
install -m 644 cat_shelf.py characters.py get_pictures.py pictures.json voice.py voice_example.json shelves_example.json "$app/"
install -m 755 start.sh voice_setup.sh "$app/"
install -D -m 755 release/debian/cat-shelf "$root/usr/bin/cat-shelf"
install -D -m 644 release/debian/cat-shelf.desktop "$root/usr/share/applications/cat-shelf.desktop"
install -D -m 644 release/cat-shelf.svg "$root/usr/share/icons/hicolor/scalable/apps/cat-shelf.svg"
install -D -m 644 release/CREDITS.txt "$root/usr/share/doc/cat-shelf/copyright"
chmod -R u=rwX,go=rX "$root"

cat >"$root/DEBIAN/control" <<END
Package: cat-shelf
Version: $version
Architecture: all
Maintainer: danvollans <danvollans@users.noreply.github.com>
Section: games
Priority: optional
Homepage: https://github.com/danvollans/cat-shelf
Installed-Size: $(du -sk "$root/usr" | cut -f1)
Depends: bash, python3 (>= 3.9), python3-pygame, procps, x11-xserver-utils
Recommends: alsa-utils, curl, mpv, python3-venv
Suggests: ffmpeg, wtype
Description: a cat that lives on your shelves, for a projector
 A projector and a small computer make a cat or a goblin sit, stretch, nap and
 jump from shelf to shelf on your wall. It can listen for its name, too.
END
dpkg-deb --root-owner-group -Znone --build "$root" "$out/cat-shelf.deb"      # the pictures are compressed already
