# The downloads

The [Release workflow](../.github/workflows/release.yml) builds and tries out a Windows installer, a Mac app and a
Debian package. To publish a new version:

1. Merge everything into `main`.
2. On GitHub, go to **Actions > Release > Run workflow**, and type a version number, such as `1.1.0`.

If all the checks pass, it makes a release with the text in `notes.md`.

## Characters from modules

The downloads hold the program's own characters: the two cats and the goblin. Individual characters, such as Zap, are
built and published in repositories of their own, and people [load them](../wiki/modules.md) themselves. So
`modules.json` is empty.

It can name finished `.character` files that do go into the downloads, by the address of a published file and its
checksum:

```json
[{"name": "robot", "url": "https://github.com/OWNER/REPOSITORY/releases/download/v1.0.0/robot.character", "sha256": "..."}]
```

A module that you add yourself goes before one that came with the program.

## The files here

- `get_characters.py` gets the modules in `modules.json`.
- Individual characters are built by [build-character.yml](../.github/workflows/build-character.yml) and `character-kit/`, from their own repositories.
- `get_models.sh` gets the speech recognizer's models.
- `build_deb.sh` and `debian/` make the Debian package; `test_deb.sh` tries it on a clean system.
- `app.py`, `app.spec` and `windows.iss` make the Mac and Windows apps.
