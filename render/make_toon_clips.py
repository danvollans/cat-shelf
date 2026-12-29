"""Render every clip of the cartoon cat. Same options as make_clips.py:

    python make_toon_clips.py CAT.blend OUT [--part i/n] [--only a,b] [--draft]
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
for d in (os.path.join(HERE, "..", "render"), HERE):
    sys.path.insert(0, d)
import cat_rig
import make_clips
import toon_rig

plain_clips = make_clips.clips


def cat(path, res, samples, scale):
    return toon_rig.Toon(path, res=res, samples=max(8, samples // 2), scale=scale)     # flat colours need few


def dump(meta, f, **kw):
    back = (2.0 - toon_rig.FRAME_BACK) / meta["units_per_px"]       # the cat stands elsewhere in the frame
    meta["anchor"][0] -= back
    json.dump(meta, f, **kw)


class Json:
    dump = staticmethod(dump)


cat_rig.Cat = cat
make_clips.json = Json
make_clips.clips = lambda c: toon_rig.clips(c, plain_clips)
make_clips.RES, make_clips.SCALE = (900, 690), 20       # same size of cat, more room for the ears
make_clips.main()
