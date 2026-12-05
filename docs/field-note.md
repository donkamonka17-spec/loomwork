# What a tiling check and a broken-copy test taught about a small image tool

The tool is loomwork, a Python script that writes a small mirrored, quilt-like
PNG. Its repository ships a tiling checker (`tools/check_tiling.py`) and a
deliberately broken copy of the generator (`tools/fixtures/broken_loomwork.py`).
Every command below was run in a fresh clone of the public repository, from the
repository root, with python3 and Pillow installed. Each claim is labelled
"measured" (observed in that run) or "not checked".

Why: I wanted a tiny generator whose output could be checked exactly, so that
"it works" could be a measurement rather than a feeling.

Caveat from the README: the mirroring leaves a one-pixel doubled line at each
join and, at even sizes, also down the middle of the tile. "Tileable" here
means the tile repeats with no mismatch at the seam; it does not mean the
doubled line is absent.

Setup:

    gh repo clone donkamonka17-spec/loomwork clone
    cd clone

## 1. The README quickstart works, and a sample file can be reproduced exactly

    python3 loomwork.py --seed 7 --palette indigo --size 256 --out cloth.png
    python3 loomwork.py --seed 1 --palette madder --size 256 --out t.png
    cmp t.png samples/sample_01.png

Observed:

- Quickstart command: exit code 0 (measured).
- Generating the sample's seed and options: exit code 0 (measured).
- `cmp` against the shipped sample: exit code 0, so the bytes are identical
  (measured).
- Same result on other Pillow or zlib versions: not checked. The README says
  output bytes can differ between versions and that this was not tested.
- Only sample_01 was compared. sample_06 and sample_11: not checked.

Lesson: a byte-for-byte claim is cheap to verify when a reference file is
shipped, and the check is one line. It held only with the library versions used here (not recorded), so other versions are untested.

## 2. A checker over many combinations gives a pass that means something

    python3 -I tools/check_tiling.py
    echo $?

Observed:

- Exit code 0 (measured).
- The last lines read `combinations: 600  failure count: 0` and
  `RESULT: PASS` (measured).
- The 600 combinations are 6 sizes (8, 16, 63, 64, 257, 512), 5 palettes and
  seeds 1 to 20 (measured, from the script's constants and output rows).
- Each row reports zero differing seam pixels left-right and top-bottom, and
  zero runs where two generations of the same seed differed (measured).
- Sizes or seeds outside that grid: not checked.
- Fresh-clone runs took between about 1m32s and 2m19s (several runs, timed with `time`; it varies by machine), because it starts the generator twice per
  combination.

Lesson: sweeping odd and even sizes plus every palette is what makes "no seam
mismatch" a statement about this 600-combination grid and not about one lucky picture.

## 3. A pass proves little until the checker has been seen to fail

    diff -u loomwork.py tools/fixtures/broken_loomwork.py
    python3 -I tools/check_tiling.py tools/fixtures/broken_loomwork.py
    echo $?

Observed:

- The diff changes one line of logic (plus its docstring): the left-right mirror index
  `x if x < half else size - 1 - x` became `x % half` (measured).
- The checker exit code on the broken copy: 1 (measured).
- Output ended `combinations: 600  failure count: 600` and `RESULT: FAIL`
  (measured).
- Per-size seam pixel counts: not checked in this run (only the aggregate line was read).
- Whether the checker catches other kinds of breakage, such as a palette
  colour change that leaves seams intact: not checked.

Lesson: the broken copy shows the checker can fail. One single-line mutation was flagged in all 600 combinations; other kinds of breakage are untested.

## 4. Bad input is rejected with a usage error, not a crash

    python3 loomwork.py --seed 1 --size 4 --out x.png; echo $?
    python3 loomwork.py --seed 1 --palette pink --size 16 --out x.png; echo $?

Observed:

- Size 4: exit code 2, message `loomwork.py: error: size must be 8..4096`
  (measured).
- Palette `pink`: exit code 2, message listing the five valid palettes
  (measured).
- Size above 4096 and missing `--out`: not checked. Negative seeds: `--seed -5` and `--seed 5` produced byte-identical files (measured once, `cmp` exit 0).

Lesson: the checker only exercises valid input, so range handling had to be
tried by hand. Both bad inputs tried here fail cleanly with exit code 2; other bad inputs were not tried.

## Exit codes seen

| Command                                           | Exit code |
|---------------------------------------------------|-----------|
| quickstart generation                             | 0         |
| sample-seed generation                            | 0         |
| `cmp` against `samples/sample_01.png`             | 0         |
| `check_tiling.py` on the real generator           | 0         |
| `check_tiling.py` on the broken fixture           | 1         |
| generator with size 4                             | 2         |
| generator with palette `pink`                     | 2         |
