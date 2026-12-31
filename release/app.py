"""What the finished Mac and Windows apps start. It is widget.py, with your settings in a folder of your own.

It also starts itself a second time to listen, because the app has no separate Python to run voice.py with.
"""
import os
import sys
from pathlib import Path

if sys.platform == "win32":
    data = Path(os.environ["LOCALAPPDATA"]) / "Cat Shelf Settings"
else:
    data = Path.home() / "Library/Application Support/Cat Shelf"
data = Path(os.environ.setdefault("CAT_SHELF_DATA", str(data)))
data.mkdir(parents=True, exist_ok=True)


def check(sound):
    """For checking a new version: write down what it hears in a sound file, and switch on "Start when I log in"."""
    import wave

    import numpy as np

    import voice
    import widget_app
    sound = np.frombuffer(wave.open(sound).readframes(10**7), np.int16).astype(np.float32) / 32768
    sound = np.concatenate([np.zeros(8000, np.float32), sound, np.zeros(16000, np.float32)])
    ears = voice.Hearing(voice.keywords("cartoon", dict(voice.DEFAULTS)))
    (data / "heard.txt").write_text(" ".join(w for i in range(0, len(sound) - 1600, 1600) for w in ears.feed(sound[i:i + 1600])))
    widget_app.set_at_login(True, None)


if __name__ == "__main__":
    if sys.argv[1:2] == ["--listen"]:
        del sys.argv[1]
        sys.stdout.reconfigure(encoding="utf-8", line_buffering=True)
        import voice
        voice.main()
    else:
        log = data / "widget.log"
        fresh = not log.exists() or log.stat().st_size > 1_000_000
        sys.stdout = sys.stderr = open(log, "w" if fresh else "a", encoding="utf-8", buffering=1)
        if sys.argv[1:2] == ["--check"]:
            check(sys.argv[2])
        else:
            import widget
            sys.exit(widget.main())
