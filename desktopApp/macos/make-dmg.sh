#!/bin/bash
# Packs a signed Idiomiko.app into a DMG as it is, with the Applications link to drag it onto.
# (jpackage's own DMG re-signs the app ad hoc, which would undo the Developer ID signature.)
#
#   make-dmg.sh <Idiomiko.app> <out.dmg>
set -euo pipefail
app="$1"
out="$2"
stage=$(mktemp -d)
trap 'rm -rf "$stage"' EXIT
ditto "$app" "$stage/$(basename "$app")"
ln -s /Applications "$stage/Applications"
rm -f "$out"
hdiutil create -volname "Idiomiko" -srcfolder "$stage" -fs HFS+ -format UDZO -imagekey zlib-level=9 "$out"
