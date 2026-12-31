# PyInstaller's recipe for the Mac and Windows apps. release.yml uses it; see release/README.md.
import os
import sys
from pathlib import Path

from PyInstaller.utils.hooks import collect_all

ROOT = Path(SPECPATH).parent
BUILD = ROOT / "build"
MAC = sys.platform == "darwin"
VERSION = os.environ.get("VERSION", "0.0.0")
datas = [(str(BUILD / "pictures"), "."), (str(ROOT / "voice_example.json"), "."), (str(ROOT / "pictures.json"), "."), (str(ROOT / "release/CREDITS.txt"), ".")]
binaries, hidden = [], []
for package in ("sherpa_onnx", "sentencepiece", "sounddevice"):
    d, b, h = collect_all(package)
    datas, binaries, hidden = datas + d, binaries + b, hidden + h

work = Analysis([str(ROOT / "release/app.py")], pathex=[str(ROOT)], datas=datas, binaries=binaries, hiddenimports=hidden,
                excludes=["tkinter", "PIL"])
exe = EXE(PYZ(work.pure), work.scripts, exclude_binaries=True, name="Cat Shelf", console=False, upx=False,
          icon=str(BUILD / ("cat.icns" if MAC else "cat.ico")))
folder = COLLECT(exe, work.binaries, work.datas, name="Cat Shelf", upx=False)
if MAC:
    BUNDLE(folder, name="Cat Shelf.app", icon=str(BUILD / "cat.icns"), bundle_identifier="io.github.danvollans.catshelf",
           version=VERSION,
           info_plist={"LSUIElement": True,             # no icon in the Dock
                       "NSHighResolutionCapable": True,
                       "NSMicrophoneUsageDescription": "The cat listens for its name. Nothing you say leaves this computer."})
