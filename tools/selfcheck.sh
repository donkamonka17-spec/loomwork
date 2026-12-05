#!/bin/sh
# One-command self check: gallery pixels + a reduced tiling check.
# Usage: tools/selfcheck.sh [generator.py]   (default: loomwork.py in the repo root)
# Prints PASS or FAIL. Exit 0 = good, 1 = check failed, 2 = cannot run.
# Try it on the broken copy: tools/selfcheck.sh tools/fixtures/broken_loomwork.py
# Scratch files: under TMPDIR if set, else the current directory (never the system temp location).
cd "$(dirname "$0")/.." || exit 2
GEN=${1:-loomwork.py}
[ -f "$GEN" ] || { echo "ERROR: generator not found: $GEN" >&2; exit 2; }
command -v python3 >/dev/null 2>&1 || { echo "ERROR: python3 not found" >&2; exit 2; }
python3 -I -c "import PIL" 2>/dev/null || {
  echo "ERROR: Pillow is not installed. Install it with: python3 -m pip install Pillow" >&2
  exit 2; }
exec python3 -I - "$GEN" <<'PY'
import os, subprocess, sys, tempfile
from PIL import Image

gen = os.path.abspath(sys.argv[1])
PAL = ["indigo", "madder", "moss", "ember", "slate"]
bad = []

def pixels(path):
    # Decoded content, so different Pillow/zlib PNG encoding does not matter.
    with Image.open(path) as im:
        im.load()
        return im.mode, im.size, im.tobytes()

def run(seed, pal, size, out):
    if os.path.exists(out):
        os.remove(out)
    r = subprocess.run([sys.executable, "-I", gen, "--seed", str(seed), "--palette", pal,
                        "--size", str(size), "--out", out], capture_output=True, text=True)
    tag = "seed %s %s %s" % (seed, pal, size)
    if r.returncode != 0:
        lines = r.stderr.strip().splitlines()
        first = lines[0][:120] if lines else "(no message)"
        bad.append("generator failed (%s): %s" % (tag, first))
        return False
    if not os.path.isfile(out):
        bad.append("generator wrote no output file (%s): t.png" % tag)
        return False
    return True

with tempfile.TemporaryDirectory(prefix="selfcheck",
                                 dir=os.environ.get("TMPDIR") or os.getcwd()) as tmp:
    out = os.path.join(tmp, "t.png")
    # 1. gallery: seeds 1..12, palettes in rotation, 256 px (as in the README table)
    n = 0
    for s in range(1, 13):
        pal = PAL[(s - 1) % 5]
        ref = "gallery/cloth_%02d.png" % s
        if not os.path.isfile(ref):
            bad.append("missing " + ref); continue
        if run(s, pal, 256, out):
            n += 1
            try:
                same = pixels(out) == pixels(ref)
            except Exception:
                bad.append("gallery file unreadable: " + ref); continue
            if not same:
                bad.append("gallery differs: " + ref)
    print("gallery: %d of 12 regenerated, %d problem(s) so far" % (n, len(bad)))
    # 2. reduced tiling: 4 sizes x 5 palettes = 20 combos, one seed each
    k = 0
    for size in (8, 63, 64, 257):
        for pal in PAL:
            if not run(3, pal, size, out):
                continue
            k += 1
            try:
                im = Image.open(out).convert("RGB"); px = im.load()
            except Exception:
                bad.append("output not a readable image: %s %d" % (pal, size)); k -= 1; continue
            if im.size != (size, size):
                bad.append("wrong size %s for %s" % (im.size, size)); continue
            if any(px[0, y] != px[size - 1, y] for y in range(size)):
                bad.append("left-right seam differs: %s %d" % (pal, size))
            if any(px[x, 0] != px[x, size - 1] for x in range(size)):
                bad.append("top-bottom seam differs: %s %d" % (pal, size))
    print("tiling: %d of 20 combinations checked" % k)
    # 3. contact sheet: deterministic, and each tile matches its single cloth
    sh1, sh2 = os.path.join(tmp, "s1.png"), os.path.join(tmp, "s2.png")
    sargs = ["--seed", "1", "--palette", "madder", "--size", "64", "--sheet", "4"]
    ok = True
    for o in (sh1, sh2):
        r = subprocess.run([sys.executable, "-I", gen] + sargs + ["--out", o],
                           capture_output=True, text=True)
        ok = ok and r.returncode == 0 and os.path.isfile(o)
    if not ok:
        bad.append("sheet: generator failed or wrote no file")
    elif open(sh1, "rb").read() != open(sh2, "rb").read():
        bad.append("sheet: same flags gave different bytes")
    else:
        sheet = Image.open(sh1).convert("RGB")
        # layout: 2 columns, 8 px gap, cells 64 wide and 80 tall (see loomwork.py)
        for i in range(4):
            if not run(1 + i, "madder", 64, out):
                break
            x, y = 8 + (i % 2) * 72 + 0, 8 + (i // 2) * 88
            if sheet.crop((x, y, x + 64, y + 64)).tobytes() != pixels(out)[2]:
                bad.append("sheet: tile for seed %d differs" % (1 + i))
    print("sheet: checked")
    # 4. SVG output (loomwork.py only): reruns identical, rects rasterise to the PNG
    if os.path.basename(gen) == "loomwork.py":
        r = subprocess.run([sys.executable, "-I", os.path.join("tools", "svgcheck.py")],
                           capture_output=True, text=True)
        print("svg: " + ("checked" if r.returncode == 0 else "FAILED"))
        if r.returncode != 0:
            bad.append("svg check failed (run tools/svgcheck.py)")

for b in bad[:10]:
    print("  -", b)
if len(bad) > 10:
    print("  ... and %d more" % (len(bad) - 10))
print("FAIL" if bad else "PASS")
sys.exit(1 if bad else 0)
PY
