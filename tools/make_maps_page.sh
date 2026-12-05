#!/bin/sh
# Regenerates the PNGs shown on docs/maps.html: 4 weaves x (cloth, height, normal, roughness, ao),
# seed 4, moss palette, 128 px. Output: docs/maps/<weave>_<map>.png
# Usage: tools/make_maps_page.sh        (needs python3 and Pillow)
cd "$(dirname "$0")/.." || exit 2
mkdir -p docs/maps || exit 2
for w in twill basket mixed auto; do
  python3 -I loomwork.py --seed 4 --palette moss --size 128 --weave "$w" \
    --out "docs/maps/${w}_cloth.png" --height "docs/maps/${w}_height.png" \
    --normal "docs/maps/${w}_normal.png" --roughness "docs/maps/${w}_roughness.png" \
    --ao "docs/maps/${w}_ao.png" || exit 1
done
