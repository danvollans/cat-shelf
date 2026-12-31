"""Makes the desktop widget start like any other app: from Applications on a Mac, or the Start menu on Windows.

The app is only a starter. The program and the pictures stay in this folder, so updating works as before.
widget.py calls this by itself; nothing here needs to be run by hand.
"""
import os
import plistlib
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
MAC, WINDOWS = sys.platform == "darwin", sys.platform == "win32"
NAME = "Cat Shelf"
PACKED = getattr(sys, "frozen", False)      # the finished app from the download: it is installed already
MADE = f"1 {HERE}"              # a new number makes everyone's app anew, and then the Mac asks for the microphone again
if WINDOWS:
    MENU = Path(os.environ.get("APPDATA", Path.home())) / "Microsoft/Windows/Start Menu/Programs"
    APP, AT_LOGIN = MENU / f"{NAME}.lnk", MENU / "Startup" / f"{NAME}.lnk"
else:
    APP = Path.home() / "Applications" / f"{NAME}.app"
    AT_LOGIN = Path.home() / "Library/LaunchAgents/io.github.danvollans.cat-shelf.plist"

# It stays open, unseen, for as long as the cat is there: the Mac gives the microphone to this app, not to Python.
# Opening it again starts widget.py again, which only shows the menu of the one that is running.
SCRIPT = '''
property cat : ""

on begin()
    set home to HOME_FOLDER
    try
        do shell script "test -f " & quoted form of (home & "/widget.py")
    on error
        activate
        display alert "The cat-shelf folder can't be opened" message "It should be at " & home & ". If you moved it, open widget.command in the new place once. If macOS asked about the Documents folder, allow it in System Settings > Privacy & Security > Files and Folders."
        return ""
    end try
    return do shell script "cd " & quoted form of home & " && { nohup .venv/bin/python -u widget.py >>widget.log 2>&1 </dev/null & echo $!; }"
end begin

on alive()
    if cat is "" then return false
    try
        do shell script "kill -0 " & cat
        return true
    end try
    return false
end alive

on run
    set cat to begin()
end run

on reopen
    if alive() then
        begin()
    else
        set cat to begin()
    end if
end reopen

on idle
    if not alive() then quit
    return 2
end idle

on quit
    if alive() then do shell script "kill " & cat
    set cat to ""
    continue quit
end quit
'''


def possible():
    return MAC or WINDOWS


def install(icon):
    """Make the app, unless it is there already. icon: writes the cat's picture to a path. Returns True if it is new."""
    if PACKED:
        return False
    if WINDOWS:
        picture = HERE / ".venv" / "cat.ico"
        new = not APP.exists()
        icon(picture)
        shortcut(APP, picture)              # again each time, in case this folder was moved
        if AT_LOGIN.exists():
            shortcut(AT_LOGIN, picture)
        return new
    if not MAC:
        return False
    note = APP / "Contents/Resources/made-for.txt"
    if note.exists() and note.read_text(encoding="utf-8") == MADE:
        return False
    if APP.exists() and not note.exists():
        raise OSError(f"{APP} is something else, so it was left alone")
    with tempfile.TemporaryDirectory() as folder:
        app = Path(folder) / APP.name
        where = '"' + str(HERE).replace("\\", "\\\\").replace('"', '\\"') + '"'
        subprocess.run(["osacompile", "-s", "-o", str(app), "-e", SCRIPT.replace("HOME_FOLDER", where)], check=True)
        inside = app / "Contents"
        about = plistlib.loads((inside / "Info.plist").read_bytes())
        about.pop("CFBundleIconName", None)
        (inside / "Resources/Assets.car").unlink(missing_ok=True)
        about.update({"CFBundleIdentifier": "io.github.danvollans.cat-shelf", "CFBundleName": NAME, "CFBundleIconFile": "cat",
                      "LSUIElement": True,                  # no icon in the Dock
                      "NSMicrophoneUsageDescription": "The cat listens for its name. Nothing you say leaves this computer.",
                      "NSDocumentsFolderUsageDescription": "The cat and its pictures are in the cat-shelf folder."})
        (inside / "Info.plist").write_bytes(plistlib.dumps(about))
        icon(inside / "Resources/cat.icns")
        (inside / "Resources/made-for.txt").write_text(MADE, encoding="utf-8")
        subprocess.run(["codesign", "--force", "--sign", "-", str(app)], check=True)
        APP.parent.mkdir(exist_ok=True)
        if APP.exists():
            shutil.rmtree(APP)
        shutil.move(app, APP)
    return True


def shortcut(path, picture):
    program, what, home = Path(sys.executable).with_name("pythonw.exe"), "widget.py", HERE
    if PACKED:
        program, what, home = Path(sys.executable), "", Path(sys.executable).parent
    path.parent.mkdir(parents=True, exist_ok=True)
    script = ("$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:CAT_LINK); $s.TargetPath = $env:CAT_PYTHON;"
              " $s.Arguments = $env:CAT_WHAT; $s.WorkingDirectory = $env:CAT_HOME; $s.IconLocation = $env:CAT_ICON;"
              " $s.Description = 'The cat on your desktop'; $s.Save()")
    subprocess.run(["powershell", "-NoProfile", "-Command", script], check=True, creationflags=subprocess.CREATE_NO_WINDOW,
                   stdin=subprocess.DEVNULL, env={**os.environ, "CAT_LINK": str(path), "CAT_HOME": str(home), "CAT_WHAT": what, "CAT_ICON": str(picture),
                                                  "CAT_PYTHON": str(program)})


def at_login():
    return AT_LOGIN.exists()


def set_at_login(on, icon):
    if not on:
        AT_LOGIN.unlink(missing_ok=True)
        return
    install(icon)
    if WINDOWS:
        shortcut(AT_LOGIN, sys.executable if PACKED else HERE / ".venv" / "cat.ico")
    else:
        app = Path(sys.executable).parents[2] if PACKED else APP
        if PACKED and str(app).startswith(("/Volumes/", "/private/var/folders/")):      # the .dmg, or a copy macOS made
            raise OSError("first move Cat Shelf to the Applications folder, and open it there.")
        AT_LOGIN.parent.mkdir(exist_ok=True)
        AT_LOGIN.write_bytes(plistlib.dumps({"Label": AT_LOGIN.stem, "RunAtLoad": True,
                                             "ProgramArguments": ["/usr/bin/open", str(app)]}))
