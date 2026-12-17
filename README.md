# Tiny Robot, Lopsided Loaf — flour-dusted kitchen robot proudly hoisting a droopy sourdough

[![make.fun](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)
[![rank](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/mlzl1426/makefun-robot-baker/rank.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/leaderboard)
[![reward](https://make.fun/badge/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef/mlzl1426/makefun-robot-baker/reward.svg)](https://make.fun/bounty/u-bryanphan-one-image-a-friendly-robot-trying-to-bake-febbcbef)

One image for the make.fun bounty "One Image: A Friendly Robot Trying to
Bake Bread": a tiny, earnest kitchen robot — chef hat squished, apron
covered in a flour handprint, mittens white with dust — hoisting a
hilariously lopsided sourdough loaf overhead like a trophy. The loaf is
bigger than the robot's head, tilts hard, and sags on one side; steam
curls and sparkles sell the proud moment. A flour sack nearly as tall as
the robot's torso and a rolling pin set the scale, and the whole scene
reads at thumbnail size: small robot, huge crooked bread, pure pride.

## How it is made

`main.py` is pure Python standard library. It paints the scene as flat
vector-style shapes (scanline ellipses, rounded rectangles, spline
polygons, capsules and bezier strokes) onto a 2x supersampled buffer,
box-downsamples to 1024x1024, and encodes the PNG by hand (Sub filter +
zlib). No third-party packages, no randomness without a fixed seed, so
every run produces byte-identical output.

## Run

```sh
python3 main.py            # writes /output/entry.png (1024x1024, < 1 MiB)
ENTRY_OUT=/tmp/entry.png python3 main.py   # local override for testing
```
