#!/usr/bin/env bash
# build.sh — the default build for sites without extra steps: fill the page
# from template.html/content.md, then add cache-busting hashes.
#
# Sites with their own scripts/build.py keep that file; a simple site's
# scripts/build.sh can just execute this script so the pipeline lives in one
# place (like update.sh does for the preview step).
set -euo pipefail
cd "$(dirname "$0")/.."

python3 _shared/pagebuild.py
python3 _shared/cache-bust.py dist
