#!/usr/bin/env python3
"""check_tiling: run loomwork over sizes x palettes x seeds, measure seam
mismatch when a tile sits next to itself, and check determinism.
Run from anywhere: python3 -I tools/check_tiling.py [path/to/loomwork.py] [--weave NAME]
Default generator: ../loomwork.py relative to this file. Exit 0 = pass, 1 = fail.
Demo of failure: python3 -I tools/check_tiling.py tools/fixtures/broken_loomwork.py
Temporary files go in a throwaway directory under the system temp location (set TMPDIR to change it) and are removed.
"""
import os, subprocess, sys, filecmp, tempfile
from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[1:]
if any(x in ("-h", "--help") for x in ARGS):
    print(__doc__)
    sys.exit(0)
WEAVE = None
if "--weave" in ARGS:  # optional: python3 -I tools/check_tiling.py [GEN] --weave NAME
    k = ARGS.index("--weave")
    if k + 1 >= len(ARGS):
        sys.exit("--weave needs a name")
    WEAVE = ARGS[k + 1]
    del ARGS[k:k + 2]
    if WEAVE not in ("auto", "twill", "basket", "mixed"):
        sys.exit("unknown weave: %r (auto, twill, basket or mixed)" % WEAVE)
if ARGS and ARGS[0].startswith("-"):
    sys.exit("unknown option: %s (see --help)" % ARGS[0])
GEN = os.path.abspath(ARGS[0]) if ARGS else os.path.join(ROOT, "loomwork.py")
if not os.path.isfile(GEN):
    sys.exit("generator not found: " + GEN)
SIZES = [8, 16, 63, 64, 257, 512]
PALETTES = ["indigo", "madder", "moss", "ember", "slate"]
SEEDS = range(1, 21)


def gen(seed, pal, size, out):
    r = subprocess.run([sys.executable, "-I", GEN, "--seed", str(seed),
                        "--palette", pal, "--size", str(size), "--out", out]
                       + (["--weave", WEAVE] if WEAVE is not None else []),
                       capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()


def seam(a, b, n):
    """count of differing pixels between sequence a and b (lists of RGB)"""
    return sum(1 for p, q in zip(a, b) if p != q)


def main():
    with tempfile.TemporaryDirectory(prefix="tiling_tmp") as TMP:
        return run(TMP)


def run(TMP):
    f1, f2 = os.path.join(TMP, "a.png"), os.path.join(TMP, "b.png")
    print("size palette  runs lr_bad tb_bad lr_max_px tb_max_px nondet  "
          "(bad = runs with any seam px differing; px = differing px per seam)")
    fails = 0
    # extra: does seam "mirror" (col size-2 == col 1) i.e. reflection about the seam
    for size in SIZES:
        for pal in PALETTES:
            lr_bad = tb_bad = nd = errs = 0
            lr_max = tb_max = 0
            refl_lr = refl_tb = 0
            for seed in SEEDS:
                ok1, e1 = gen(seed, pal, size, f1)
                ok2, e2 = gen(seed, pal, size, f2)
                if not (ok1 and ok2):
                    errs += 1
                    print("  ERROR", size, pal, seed, e1 or e2)
                    continue
                if not filecmp.cmp(f1, f2, shallow=False):
                    nd += 1
                im = Image.open(f1).convert("RGB")
                if im.size != (size, size):
                    errs += 1
                    print("  ERROR wrong size", im.size, size, pal, seed)
                    continue
                px = im.load()
                L = [px[0, y] for y in range(size)]
                R = [px[size - 1, y] for y in range(size)]
                T = [px[x, 0] for x in range(size)]
                B = [px[x, size - 1] for x in range(size)]
                # tiled next to itself: right edge of tile meets left edge of copy
                lr = seam(R, L, size)
                tb = seam(B, T, size)
                lr_bad += lr > 0
                tb_bad += tb > 0
                lr_max = max(lr_max, lr)
                tb_max = max(tb_max, tb)
                # reflection about the seam: col size-2 vs col 1 (is seam a mirror line?)
                if size > 2:
                    refl_lr += all(px[size - 2, y] == px[1, y] for y in range(size))
                    refl_tb += all(px[x, size - 2] == px[x, 1] for x in range(size))
            n = len(SEEDS)
            fails += lr_bad + tb_bad + nd + errs
            print(f"{size:4d} {pal:7s} {n:5d} {lr_bad:6d} {tb_bad:6d} "
                  f"{lr_max:9d} {tb_max:9d} {nd:6d}  mirror-about-seam lr={refl_lr}/{n} tb={refl_tb}/{n}"
                  + (f" errors={errs}" if errs else ""))
    for f in (f1, f2):
        if os.path.exists(f):
            os.remove(f)
    total = len(SIZES) * len(PALETTES) * len(SEEDS)
    print(f"\ncombinations: {total}  failure count: {fails}")
    print("RESULT:", "PASS" if fails == 0 else "FAIL")
    return 0 if fails == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
