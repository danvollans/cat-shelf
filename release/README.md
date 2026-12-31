# The downloads

The [Release workflow](../.github/workflows/release.yml) builds and tries out a Windows installer, a Mac app and a
Debian package. To publish a new version:

1. Merge everything into `main`.
2. On GitHub, go to **Actions > Release > Run workflow**, and type a version number, such as `1.1.0`.

If all the checks pass, it makes a release with the text in `notes.md`.

- `pack_pictures.py` makes the pictures smaller without changing them.
- `get_models.sh` gets the speech recognizer's models.
- `build_deb.sh` and `debian/` make the Debian package; `test_deb.sh` tries it on a clean system.
- `app.py`, `app.spec` and `windows.iss` make the Mac and Windows apps.
