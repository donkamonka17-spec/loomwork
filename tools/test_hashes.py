#!/usr/bin/env python3
"""Pixel-hash regression test across Pillow versions.
Run: python3 -I -W error::DeprecationWarning tools/test_hashes.py [--update]

Generates a fixed matrix through the CLI (4 weaves x 2 seeds x plain/--periodic, size 64,
each with --normal --roughness --ao --height), hashes the DECODED pixels (mode, size and raw
bytes, sha256) and compares with tools/expected_pixels.json. A mismatch fails and names the
case. It also prints the sha256 of the FILE bytes per case, for information only: the file
bytes may differ between Pillow/zlib versions, the pixels must not.
--update rewrites tools/expected_pixels.json (do this only on purpose).
Temporary files go under TMPDIR (or the system temp location) and are removed."""
import hashlib, json, os, subprocess, sys, tempfile
from PIL import Image
import PIL

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
GEN = os.path.join(ROOT, "loomwork.py")
EXPECTED = os.path.join(ROOT, "tools", "expected_pixels.json")
FILES = ("cloth", "normal", "roughness", "ao", "height")
SIZE = 64


def cases():
    for weave in ("auto", "twill", "basket", "mixed"):
        for seed in (1, 2):
            for per in (False, True):
                yield f"{weave}-s{seed}-{'periodic' if per else 'plain'}", weave, seed, per


def pixel_hash(path):
    with Image.open(path) as im:
        im.load()
        h = hashlib.sha256()
        h.update(f"{im.mode} {im.size[0]}x{im.size[1]}\n".encode())
        h.update(im.tobytes())
    return h.hexdigest()


def main():
    update = "--update" in sys.argv[1:]
    print(f"Pillow {PIL.__version__}, Python {sys.version.split()[0]}")
    got, filebytes = {}, {}
    with tempfile.TemporaryDirectory(prefix="hashes_tmp") as d:
        for name, weave, seed, per in cases():
            paths = {k: os.path.join(d, f"{name}-{k}.png") for k in FILES}
            cmd = [sys.executable, "-W", "error::DeprecationWarning", "-I", GEN,
                   "--seed", str(seed), "--size", str(SIZE), "--weave", weave,
                   "--out", paths["cloth"], "--normal", paths["normal"],
                   "--roughness", paths["roughness"], "--ao", paths["ao"],
                   "--height", paths["height"]]
            if per:
                cmd.append("--periodic")
            r = subprocess.run(cmd, capture_output=True, text=True)
            if r.returncode != 0:
                print(f"FAIL {name}: generator exited {r.returncode}: {r.stderr.strip()}")
                return 1
            for k in FILES:
                key = f"{name}/{k}"
                got[key] = pixel_hash(paths[k])
                with open(paths[k], "rb") as f:
                    filebytes[key] = hashlib.sha256(f.read()).hexdigest()
                print(f"filebytes {key} {filebytes[key]}")
    if update:
        with open(EXPECTED, "w") as f:
            json.dump(got, f, indent=1, sort_keys=True)
            f.write("\n")
        print(f"wrote {len(got)} pixel hashes to tools/expected_pixels.json")
        return 0
    with open(EXPECTED) as f:
        want = json.load(f)
    bad = [k for k in sorted(set(want) | set(got)) if want.get(k) != got.get(k)]
    for k in bad:
        print(f"PIXEL MISMATCH {k}: expected {want.get(k)} got {got.get(k)} (Pillow {PIL.__version__})")
    if bad:
        print(f"FAIL: {len(bad)} of {len(want)} pixel hashes differ on Pillow {PIL.__version__}")
        return 1
    print(f"OK: all {len(got)} pixel hashes match on Pillow {PIL.__version__}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
