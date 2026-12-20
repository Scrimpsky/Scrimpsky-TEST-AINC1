#!/bin/sh
# Pull Dev Notes from NEXT: tools/pull_devnotes.sh [--date YYYY-MM-DD] [--all] [--url URL] [--out DIR]
exec python3 "$(dirname "$0")/pull_devnotes.py" "$@"
