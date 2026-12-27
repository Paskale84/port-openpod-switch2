#!/bin/bash
# Converts the game's films (needs the image built by build.sh).
# Usage: sudo bash convert-videos.sh ["/mnt/c/GOG Games/POD GOLD"]
set -eo pipefail
cd "$(dirname "$0")"
game="${1:-/mnt/c/GOG Games/POD GOLD}"
films="$(find "$game" -maxdepth 3 -type d -iname video -ipath '*binary*' | head -1)"
[ -n "$films" ] || { echo "No DATA/BINARY/Video folder under: $game"; exit 1; }
docker run --rm -v "$films:/films:ro" -v "$PWD:/kit" openpod-switch2 \
  python3 -I /kit/tools/convert_videos.py /films /kit/out/Video
echo "OK: copy out/Video/*.p2v into /switch/openpod/DATA/BINARY/Video on the SD card"
