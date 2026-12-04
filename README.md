# loomwork

Weaves a small square of woven, quilt-like cloth and saves it as a PNG.

    python3 loomwork.py --seed 7 --palette indigo --size 256 --out cloth.png

- `--seed N`    whole number; same seed and options give the same file, byte for byte
- `--palette`   indigo, madder, moss, ember or slate
- `--size S`    side length in pixels (8 to 4096)
- `--out FILE`  where to write the PNG

The cloth is mirrored left-right and top-bottom, so opposite edges match.
Placed side by side, tiles show a mirrored seam. Files carry only pixels,
nothing else.

Needs python3 and PIL.
