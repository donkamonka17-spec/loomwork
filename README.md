# loomwork

Weaves a small square of woven, quilt-like cloth and saves it as a PNG.

    python3 loomwork.py --seed 7 --palette indigo --size 256 --out cloth.png

- `--seed N`    whole number (default 0); same seed and options give the same file, byte for byte; a negative seed is treated as its absolute value (checked only for -5 against 5)
- `--palette`   indigo (default), madder, moss, ember or slate
- `--size S`    side length in pixels, 8 to 4096 (default 256)
- `--out FILE`  where to write the PNG (required)

The cloth is mirrored left-right and top-bottom, so opposite edges are
identical. Placed side by side, tiles join without a colour jump, but the
mirroring leaves a one-pixel doubled line at each join (and, at even sizes,
down the middle of each tile). Files carry only pixels, nothing else.

`samples/sample_NN.png` were made with `--seed NN --palette madder --size 256`.
To check one:

    python3 loomwork.py --seed 1 --palette madder --size 256 --out t.png
    cmp t.png samples/sample_01.png

Needs python3 and Pillow (`pip install Pillow`). Output bytes can differ
between Pillow/zlib versions; this has not been tested across versions.

To check the tiling over 600 size/palette/seed combinations (takes about 2 minutes):

    python3 -I tools/check_tiling.py

It exits 0 on a pass. `tools/fixtures/broken_loomwork.py` is a deliberately broken
copy that it should fail on (exit 1).

Field note: [docs/field-note.md](docs/field-note.md)
