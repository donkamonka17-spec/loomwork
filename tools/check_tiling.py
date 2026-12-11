#!/usr/bin/env python3
"""check_tiling: run loomwork over sizes x palettes x seeds, measure seam
mismatch when a tile sits next to itself, and check determinism.
Run from anywhere: python3 -I tools/check_tiling.py [path/to/loomwork.py] [--weave NAME] [--periodic] [--progress]
--progress prints one line to stderr every 50 combinations (elapsed, estimated total); stdout and the exit code do not change.
Default generator: ../loomwork.py relative to this file. Exit 0 = pass, 1 = fail.
Demo of failure: python3 -I tools/check_tiling.py tools/fixtures/broken_loomwork.py
Temporary files go in a throwaway directory under TMPDIR if set, else in the current directory (never the system temp location), and are removed.
"""
import os, subprocess, sys, filecmp, tempfile, time
from PIL import Image


def esc(s):
    """Make text taken from a file name or file content safe to print on one line.

    Printable ASCII (space to tilde, backslash included) is kept as is. Every other
    character becomes a backslash escape: \\xNN for code points below 256 (and for the
    bytes Python smuggles into a name as lone surrogates), \\uNNNN above that, \\UNNNNNNNN
    beyond the BMP. Newline, CR, ESC and BEL can no longer start a fake output line or
    drive a terminal. A literal backslash is not doubled, so the mapping is not reversible."""
    out = []
    for ch in str(s):
        o = ord(ch)
        if 0x20 <= o <= 0x7E:
            out.append(ch)
        elif o < 0x100:
            out.append("\\x%02x" % o)
        elif 0xDC80 <= o <= 0xDCFF:
            out.append("\\x%02x" % (o - 0xDC00))
        elif o < 0x10000:
            out.append("\\u%04x" % o)
        else:
            out.append("\\U%08x" % o)
    return "".join(out)


ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARGS = sys.argv[1:]
PERIODIC = "--periodic" in ARGS  # check loomwork --periodic output instead
if PERIODIC:
    ARGS.remove("--periodic")
PROGRESS = "--progress" in ARGS  # progress lines go to stderr only
if PROGRESS:
    ARGS.remove("--progress")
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
        sys.exit("unknown weave: %s (auto, twill, basket or mixed)" % esc(repr(WEAVE)))
if ARGS and ARGS[0].startswith("-"):
    sys.exit("unknown option: %s (see --help)" % esc(ARGS[0]))
GEN = os.path.abspath(ARGS[0]) if ARGS else os.path.join(ROOT, "loomwork.py")
if not os.path.isfile(GEN):
    sys.exit("generator not found: " + esc(ARGS[0] if ARGS else "loomwork.py"))  # name as given, never an absolute path
SIZES = [8, 16, 63, 64, 257, 512]
PALETTES = ["indigo", "madder", "moss", "ember", "slate"]
SEEDS = range(1, 21)


def gen(seed, pal, size, out):
    r = subprocess.run([sys.executable, "-I", GEN, "--seed", str(seed),
                        "--palette", pal, "--size", str(size), "--out", out]
                       + (["--weave", WEAVE] if WEAVE is not None else [])
                       + (["--periodic"] if PERIODIC else []),
                       capture_output=True, text=True)
    return r.returncode == 0, r.stderr.strip()


def seam(a, b, n):
    """count of differing pixels between sequence a and b (lists of RGB)"""
    return sum(1 for p, q in zip(a, b) if p != q)


def main():
    with tempfile.TemporaryDirectory(prefix="tiling_tmp",
                                     dir=os.environ.get("TMPDIR") or os.getcwd()) as TMP:
        return run(TMP)


def run(TMP):
    total = len(SIZES) * len(PALETTES) * len(SEEDS)
    done, t0 = 0, time.monotonic()

    def tick():
        nonlocal done
        done += 1
        if PROGRESS and done % 50 == 0:
            el = time.monotonic() - t0
            print(f"progress: {done}/{total} combinations, elapsed {el:.0f} s, "
                  f"estimated total {el * total / done:.0f} s", file=sys.stderr, flush=True)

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
                    print("  ERROR", size, pal, seed, esc(e1 or e2))
                    tick()
                    continue
                if not filecmp.cmp(f1, f2, shallow=False):
                    nd += 1
                im = Image.open(f1).convert("RGB")
                if im.size != (size, size):
                    errs += 1
                    print("  ERROR wrong size", im.size, size, pal, seed)
                    tick()
                    continue
                px = im.load()
                # mirrored tiles: the last line equals the first. Periodic tiles
                # (--periodic): the last line equals line 1, mirrored about line 0,
                # so the first line is not repeated at the join.
                lo = 1 if PERIODIC else 0
                L = [px[lo, y] for y in range(size)]
                R = [px[size - 1, y] for y in range(size)]
                T = [px[x, lo] for x in range(size)]
                B = [px[x, size - 1] for x in range(size)]
                # tiled next to itself: right edge of tile meets left edge of copy
                lr = seam(R, L, size)
                tb = seam(B, T, size)
                lr_bad += lr > 0
                tb_bad += tb > 0
                lr_max = max(lr_max, lr)
                tb_max = max(tb_max, tb)
                if PERIODIC and size > 2:
                    # the second mirror line: size//2 (even sizes: line m is the
                    # axis, so m-1 == m+1; odd sizes: it lies between m and m+1)
                    m = size // 2
                    a_, b_ = (m - 1, m + 1) if size % 2 == 0 else (m, m + 1)
                    mid = any(px[a_, y] != px[b_, y] for y in range(size)) or \
                        any(px[x, a_] != px[x, b_] for x in range(size))
                    if mid:
                        lr_bad += 1
                        print("  middle line not mirrored", size, pal, seed)
                # reflection about the seam: col size-2 vs col 1 (is seam a mirror line?)
                if size > 2:
                    refl_lr += all(px[size - 2, y] == px[1, y] for y in range(size))
                    refl_tb += all(px[x, size - 2] == px[x, 1] for x in range(size))
                tick()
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
