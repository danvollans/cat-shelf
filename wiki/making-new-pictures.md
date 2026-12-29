---
title: Making new pictures
description: Render the cat and the goblin again in Blender
published: true
editor: markdown
---

You only need this to change how the characters look or move. The finished pictures are already in the project.

The `render/` folder holds the scripts that pose and render everything. They need the 3D models, which are licensed separately and **not included**. Never add a model file to this project.

## The black cat

With Blender 5.3 and the cat model:

```bash
blender -b --disable-autoexec --python-exit-code 1 --python render/make_clips.py -- Cat1.blend frames --gpu HIP
python3 render/pack_clips.py frames cat_clips
```

`--gpu HIP` is for AMD graphics cards and `--gpu OPTIX` for NVIDIA. Leave it out to render without one. `--draft` makes smaller pictures for a quick look.

## The cartoon cat

The same model and moves, in flat colours. It needs no graphics card:

```bash
blender -b --disable-autoexec --python-exit-code 1 --python render/make_toon_clips.py -- Cat1.blend frames-cartoon
python3 render/pack_clips.py frames-cartoon cat_clips_cartoon --no-shadow
```

`render/toon_rig.py` turns the model into the cartoon cat, and `render/draw_face.py render/face` paints the eyes and mouths.

## The white cats

For `--look inverted`. Add `--white` to the same scripts:

```bash
blender -b --disable-autoexec --python-exit-code 1 --python render/make_clips.py -- Cat1.blend frames-white --white
python3 render/pack_clips.py frames-white cat_clips_white --no-shadow
blender -b --disable-autoexec --python-exit-code 1 --python render/make_toon_clips.py -- Cat1.blend frames-cartoon-white --white
python3 render/pack_clips.py frames-cartoon-white cat_clips_cartoon_white --no-shadow
```

`render/draw_face.py render/face_white --white` paints the white cartoon cat's eyes and mouths.

## The goblin

These scripts need Blender's Python module, and the model linked under [Credits](credits.md), unpacked:

```bash
pip install bpy opencv-python-headless
python render/make_goblin_clips.py goblin.fbx textures frames-goblin
python render/draw_portal.py frames-portal
python render/pack_goblin.py frames-goblin frames-portal goblin_clips
```

## The drawn shelves

The wood and the brackets for `--shelves project`. This needs no model, only `pip install bpy`:

```bash
python render/draw_shelf.py shelf
```
