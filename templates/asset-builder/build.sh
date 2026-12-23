#!/bin/bash
# Renders the example pack (a fictional speaker) into ./pack. Run from the builder dir after setup.py.
# path = path traced still (~1.5 min each at 1800x2400 on a laptop GPU), raster = still or clip in seconds.
# No GPU: render only raster shots, or path stills at 600x800 with samples 16, and expect noise.
set -u
export HYPERFRAMES_NO_TELEMETRY=1 DO_NOT_TRACK=1 PRODUCER_PAGE_UNRESPONSIVE_TIMEOUT_MS=900000
HERE=$(cd "$(dirname "$0")" && pwd); SETUP="${SETUP:-$HERE/setup.py}"; PY=$(command -v python3 || command -v python)
mkdir -p pack
still() { # name shot w h raster|path colorway
  "$PY" "$SETUP" . comp "$1" "$2" "$3" "$4" 1 "$6" >/dev/null
  local v='{}'; [ "$5" = path ] && v='{"renderer":"path","samples":"128","bounces":"5"}'
  npx hyperframes render -c "comp-$1.html" --format png-sequence --start 0 --end 0.04 --variables "$v" \
    --player-ready-timeout 180000 -o "out/s-$1" 2>&1 | grep -E "rendered|rror"
  cp "out/s-$1/frame_000001.png" "pack/$1.png"
}
clip() { # name shot seconds
  "$PY" "$SETUP" . comp "$1" "$2" 1080 1920 "$3" >/dev/null
  npx hyperframes render -c "comp-$1.html" --fps 60 --quality delivery -o "pack/$1.mp4" 2>&1 | grep -E "rendered|rror"
}
still detail-b macro-cap 1800 2400 raster graphite
still top top 2000 2000 raster graphite
clip clip-a ring-on 3
still hero hero 1800 2400 path graphite
still detail-a macro-fabric 1800 2400 path graphite
still silhouette silhouette 1800 2400 path graphite
