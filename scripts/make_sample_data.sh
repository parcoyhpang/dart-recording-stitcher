#!/usr/bin/env bash
# Generate synthetic DART-style recordings (sine tones) for demos and screenshots.
set -euo pipefail
OUT="${1:-/tmp/Sample Hearings}"
mkdir -p "$OUT/Court 23" "$OUT/Court 7"
mk() { ffmpeg -loglevel error -y -f lavfi -i "sine=f=330:d=$3" -ac 1 -ar 16000 -b:a 32k "$OUT/$1/$1_$2.mp3"; }
for s in 20261214-0932_1a2f 20261214-0933_1a30 20261214-0934_1a31 20261214-1105_1b02 \
         20261214-1106_1b03 20261214-1430_1c7e 20261214-1431_1c7f; do mk "Court 23" "$s" 60; done
mk "Court 7" 20261215-1000_2d01 60
mk "Court 7" 20261215-1001_2d02 60
mk "Court 7" 20261215-1002_2d03 37
echo "Sample data written to $OUT"
