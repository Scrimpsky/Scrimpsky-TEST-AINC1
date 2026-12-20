#!/bin/sh
# Build the room server's static files (worker/dist) from the site folder. Run from the site root:  sh tools/mp_build.sh
set -e
cd "$(dirname "$0")/.."
rm -rf worker/dist && mkdir -p worker/dist
cp index.html worker/dist/ && cp -r css js worker/dist/
cp -rl img worker/dist/img 2>/dev/null || cp -r img worker/dist/img
echo "worker/dist ready: $(find worker/dist -type f | wc -l) files"
