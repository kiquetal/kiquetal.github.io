#!/usr/bin/env bash
# Export superdesign/drawio/<name>.drawio to PNG, same command as <private-aws-repo>/docs/README.md.
# Usage: superdesign/export_drawio.sh <name> <blog-slug>      (name without .drawio, e.g. hybrid-architecture-en)
set -euo pipefail
NAME="$1"; SLUG="$2"
ROOT="$(cd "$(dirname "$0")/.." && pwd)"
T=$(mktemp -d)
cp "$ROOT/superdesign/drawio/$NAME.drawio" "$T/"
docker run --rm -v "$T":/data rlespinasse/drawio-export:v4.5.0 --format png --scale 1.5 --border 20 --output /data/out /data
mkdir -p "$ROOT/public/blog/$SLUG"
cp "$T"/out/*.png "$ROOT/public/blog/$SLUG/$NAME.png"
echo "wrote public/blog/$SLUG/$NAME.png"
