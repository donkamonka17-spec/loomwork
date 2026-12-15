#!/usr/bin/env python3
"""palettecheck: checks loomwork --palette-from on images made here.

Run: python3 -I tools/palettecheck.py   (exit 0 pass, 1 fail)
Checks: flat blocks of 2, 3 and 5 colours give exactly those colours, dark to
light; one colour is refused (exit 2); --palette and --palette-from together
are refused (exit 2); a cloth made with --palette-from is byte-identical to
one made with --palette given the printed colours; a missing file exits 2; an image over 50 million pixels exits 2.
Scratch files: under TMPDIR if set, else the current directory (never the system temp location).
"""
import os
import pathlib
import subprocess
import sys
import tempfile

from PIL import Image

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
bad = []


def read_bytes(path):
    return pathlib.Path(path).read_bytes()


def run(*args):
    return subprocess.run([sys.executable, "-I", GEN] + list(args),
                          capture_output=True, text=True)


def blocks(path, colours):
    im = Image.new("RGB", (60, 60))
    w = 60 // len(colours)
    for i, c in enumerate(colours):
        im.paste(c, (i * w, 0, 60 if i == len(colours) - 1 else (i + 1) * w, 60))
    im.save(path)


with tempfile.TemporaryDirectory(prefix="palettecheck",
                                 dir=os.environ.get("TMPDIR") or os.getcwd()) as tmp:
    cases = {
        2: [(10, 20, 30), (240, 230, 220)],
        3: [(200, 30, 30), (30, 200, 30), (30, 30, 200)],
        5: [(0, 0, 0), (64, 64, 64), (128, 0, 0), (200, 200, 0), (255, 255, 255)],
    }
    for n, cols in cases.items():
        src = os.path.join(tmp, "src%d.png" % n)
        out = os.path.join(tmp, "o%d.png" % n)
        blocks(src, cols)
        r = run("--seed", "1", "--size", "32", "--palette-from", src, "--out", out)
        want = ["#%02x%02x%02x" % c for c in sorted(
            cols, key=lambda c: (0.299 * c[0] + 0.587 * c[1] + 0.114 * c[2], c))]
        line = (r.stdout.strip().splitlines() or [""])[0]
        if r.returncode != 0 or line != "palette: " + ",".join(want):
            bad.append("%d blocks: rc %d, got %r, wanted %r" % (n, r.returncode, line, ",".join(want)))
            continue
        out2 = os.path.join(tmp, "p%d.png" % n)
        r2 = run("--seed", "1", "--size", "32", "--palette", ",".join(want), "--out", out2)
        if r2.returncode != 0 or read_bytes(out) != read_bytes(out2):
            bad.append("%d blocks: --palette-from differs from --palette with the same colours" % n)
    one = os.path.join(tmp, "one.png")
    Image.new("RGB", (20, 20), (5, 6, 7)).save(one)
    if run("--palette-from", one, "--out", os.path.join(tmp, "x.png")).returncode != 2:
        bad.append("one-colour image not refused with exit 2")
    if run("--palette-from", os.path.join(tmp, "missing.png"), "--out",
           os.path.join(tmp, "x.png")).returncode != 2:
        bad.append("missing file not refused with exit 2")
    big = os.path.join(tmp, "big.png")  # 8000x8000 = 64M px, flat, small file
    Image.new("L", (8000, 8000), 7).save(big)
    r = run("--palette-from", big, "--out", os.path.join(tmp, "x.png"))
    if r.returncode != 2 or "at most" not in r.stderr or r.stdout.strip():
        bad.append("image over the pixel cap not refused with exit 2 and a message")
    if run("--palette", "moss", "--palette-from", os.path.join(tmp, "src3.png"), "--out",
           os.path.join(tmp, "x.png")).returncode != 2:
        bad.append("both options not refused with exit 2")
    if run("--palette-from", os.path.join(tmp, "src3.png"), "--size", "5", "--out",
           os.path.join(tmp, "x.png")).stdout.strip():
        bad.append("a run refused for its size still printed a palette line")
    if os.path.exists(os.path.join(tmp, "x.png")):
        bad.append("a refused run left an output file")
    pic = os.path.join(tmp, "pic.png")
    link = os.path.join(tmp, "pic_link.png")
    before = read_bytes(os.path.join(tmp, "src3.png"))
    with open(pic, "wb") as f:
        f.write(before)
    os.link(pic, link)
    for flag, name in (("--out", pic), ("--out", link), ("--preview", pic)):
        extra = ["--out", os.path.join(tmp, "y.png")] if flag == "--preview" else []
        if run("--palette-from", pic, flag, name, *extra).returncode != 2:
            bad.append("--palette-from and %s on the same file not refused with exit 2" % flag)
    if read_bytes(pic) != before:
        bad.append("--palette-from with the same file as output changed the input")

    # non-regular palette sources are refused, not waited on (FIFO, device)
    for label, src in (("FIFO", os.path.join(tmp, "fifo.png")), ("device", os.devnull)):
        if label == "FIFO":
            if not hasattr(os, "mkfifo"):
                continue
            os.mkfifo(src)
        elif not os.path.exists(src):
            continue
        try:
            r = subprocess.run([sys.executable, "-I", GEN, "--palette-from", src,
                                "--out", os.path.join(tmp, "nr.png")],
                               capture_output=True, text=True, timeout=10,
                               stdin=subprocess.DEVNULL)
        except subprocess.TimeoutExpired:
            bad.append("--palette-from a %s hung" % label)
            continue
        if r.returncode != 2 or "not a regular file" not in r.stderr \
                or len(r.stderr.strip().splitlines()) != 1:
            bad.append("--palette-from a %s not refused with one line and exit 2: rc %d %r"
                       % (label, r.returncode, r.stderr))
    if hasattr(os, "symlink"):
        lnk = os.path.join(tmp, "src3_link.png")
        os.symlink(os.path.join(tmp, "src3.png"), lnk)
        ra = run("--seed", "1", "--size", "32", "--palette-from", lnk,
                 "--out", os.path.join(tmp, "la.png"))
        rb = run("--seed", "1", "--size", "32", "--palette-from",
                 os.path.join(tmp, "src3.png"), "--out", os.path.join(tmp, "lb.png"))
        if ra.returncode != 0 or read_bytes(os.path.join(tmp, "la.png")) != \
                read_bytes(os.path.join(tmp, "lb.png")):
            bad.append("--palette-from a link to a regular file differs from the file")

for b in bad:
    print("FAIL:", b)
print("PASS" if not bad else "FAILED: %d problem(s)" % len(bad))
sys.exit(1 if bad else 0)
