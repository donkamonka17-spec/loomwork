# Checking a small image generator: a tiling check and a broken-copy test

Purpose: to show how to turn "it works" into a measurement for a tiny image
generator, using loomwork (a Python script that writes a mirrored, quilt-like
PNG) and the two files it ships for that: `tools/check_tiling.py` and a
deliberately broken copy, `tools/fixtures/broken_loomwork.py`. Every command
below was run from the root of a fresh clone of this repository, with python3
and Pillow installed. "Measured" means observed in that run; anything else is
marked "not checked".

Scope: "tileable" here means the tile repeats with no mismatch at the seam. The
mirroring still leaves a one-pixel doubled line at each join (and, at even
sizes, down the middle of the tile); see the README.

Added 2026-12-05: loomwork v0.5.0 has `--periodic`, which removes that doubled line; the finding above is kept as written, for the default cloth.

    git clone https://github.com/donkamonka17-spec/loomwork clone
    cd clone

## 1. A shipped sample can be reproduced byte for byte

    python3 loomwork.py --seed 7 --palette indigo --size 256 --out cloth.png   # exit 0
    python3 loomwork.py --seed 1 --palette madder --size 256 --out t.png       # exit 0
    cmp t.png samples/sample_01.png                                            # exit 0

All three exit 0 (measured); `cmp` exit 0 means identical bytes. Only sample_01
was compared, and only with one Pillow/zlib version: other versions, sample_06
and sample_11 are not checked.

## 2. A checker over many combinations

    python3 -I tools/check_tiling.py; echo $?

Exit 0, ending `combinations: 600  failure count: 0` and `RESULT: PASS`
(measured). The 600 are 6 sizes (8, 16, 63, 64, 257, 512) x 5 palettes x seeds
1 to 20, read from the script's constants. Each row shows zero differing seam
pixels left-right and top-bottom, and no run where two generations of one seed
differed. Runtime was 1m37s here; earlier fresh-clone runs took between 1m32s
and 2m19s, since the generator starts twice per combination. Other sizes and
seeds: not checked.

## 3. A pass means little until the checker has been seen to fail

    diff -u loomwork.py tools/fixtures/broken_loomwork.py; echo $?
    python3 -I tools/check_tiling.py tools/fixtures/broken_loomwork.py; echo $?

`diff` exits 1 (the files differ). The fixture is a frozen copy of an older
version of the generator, so the whole diff against today's `loomwork.py` is
long. The line that breaks it is `qx = x if x < half else size - 1 - x` in the
generator (the default branch; the `--periodic` branch uses `size - x`), which is `qx = x % half` in the fixture (measured with `grep -n "qx = "`
on both files). The checker exits 1 on the broken copy, ending
`combinations: 600  failure count: 600` and `RESULT: FAIL` (measured). Other
kinds of breakage, such as a palette change that keeps the seams intact: not
checked.

## 4. Bad input and negative seeds

    python3 loomwork.py --seed 1 --size 4 --out x.png                    # exit 2
    python3 loomwork.py --seed 1 --palette pink --size 16 --out x.png    # exit 2
    python3 loomwork.py --seed -5 --palette madder --size 256 --out neg.png   # exit 0
    python3 loomwork.py --seed 5 --palette madder --size 256 --out pos.png    # exit 0
    cmp neg.png pos.png                                                  # exit 0

Size 4 gives exit 2 and `size must be 8..4096`; palette `pink` gives exit 2 and
the list of valid palettes; seed -5 and seed 5 give identical files (all
measured). Other bad inputs were not tried.

## Exit codes seen

| Command                                      | Exit |
|----------------------------------------------|------|
| quickstart; sample-seed generation           | 0    |
| `cmp` against `samples/sample_01.png`        | 0    |
| checker on the real generator                | 0    |
| `diff -u` real vs broken copy                | 1    |
| checker on the broken copy                   | 1    |
| size 4; palette `pink`                       | 2    |
| `cmp` of seed -5 and seed 5 outputs          | 0    |
