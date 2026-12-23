#!/usr/bin/env bash
# scripts/link_assets.sh     run again after every npm install, then restart Workbench
#
# Canvas Workbench 0.15 serves only its own client root, so a project's
# public/media and public/fonts answer 200 with text/html: broken images and
# fallback type in every preview. This links both into Workbench's publicDir.
# Local preview only; nothing here ships.
set -euo pipefail
cd "$(dirname "$0")/.."
W=node_modules/@drupal-canvas/workbench/dist/client/src/client
[ -d "$W" ] || { echo "FAIL $W not found: run npm install. If it is installed, this Workbench is laid out differently - check whether it serves /media/ itself."; exit 1; }
mkdir -p "$W/public"
for n in media fonts; do
  mkdir -p "public/$n"
  if [ -e "$W/public/$n" ] && [ ! -L "$W/public/$n" ]; then echo "FAIL $W/public/$n is a real directory, not a link: left alone"; exit 1; fi
  ln -sfn "$PWD/public/$n" "$W/public/$n"
done
echo "linked public/{media,fonts} into $W/public - restart Workbench"
