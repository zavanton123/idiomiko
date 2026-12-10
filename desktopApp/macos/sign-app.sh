#!/bin/bash
# Signs the packaged Idiomiko.app with a Developer ID, inside out, for Apple's notarization:
# every native library and program gets the hardened runtime and a secure timestamp, including the ones
# packed inside the app's jars and the JetBrains Runtime's Chromium.
#
#   sign-app.sh <Idiomiko.app> <signing identity> [keychain]
set -euo pipefail

app="$1"
identity="$2"
keychain="${3:-}"
here="$(cd "$(dirname "$0")" && pwd)"
app_entitlements="$here/app.entitlements"
helper_entitlements="$here/helper.entitlements"

sign() { # sign <path> [entitlements]
  local args=(--force --timestamp --options runtime --sign "$identity")
  if [ -n "$keychain" ]; then args+=(--keychain "$keychain"); fi
  if [ -n "${2:-}" ]; then args+=(--entitlements "$2"); fi
  codesign "${args[@]}" "$1"
}
is_macho() { file -b "$1" | grep -q 'Mach-O'; }

# Native libraries inside the jars: unpacked, signed and put back under the same names.
for jar in "$app"/Contents/app/*.jar; do
  # Libraries, and programs such as Tesseract's, which have no extension at all.
  entries=$(unzip -Z1 "$jar" | grep -v '/$' | grep -E '\.(dylib|jnilib)$|(^|/)[^./]+$' || true)
  [ -z "$entries" ] && continue
  work=$(mktemp -d)
  echo "$entries" | while IFS= read -r entry; do
    unzip -q -o "$jar" "$entry" -d "$work"
    if is_macho "$work/$entry"; then
      sign "$work/$entry"
      (cd "$work" && zip -q "$jar" "$entry")
    fi
  done
  rm -rf "$work"
done

# Loose libraries and programs, deepest first; bundles are sealed after their contents.
find "$app/Contents" -type f -print0 | while IFS= read -r -d '' f; do
  case "$f" in */_CodeSignature/*) continue ;; esac
  is_macho "$f" || continue
  if [ -x "$f" ] && [[ "$f" != *.dylib ]]; then
    # Programs: the JVM's own get what the app gets; Chromium's helpers what JetBrains gave them.
    case "$f" in
      *"/Contents/Frameworks/"*.app/Contents/MacOS/*) sign "$f" "$helper_entitlements" ;;
      *) sign "$f" "$app_entitlements" ;;
    esac
  else
    sign "$f"
  fi
done

frameworks="$app/Contents/runtime/Contents/Frameworks"
if [ -d "$frameworks" ]; then
  for fw in "$frameworks"/*.framework; do [ -d "$fw" ] && sign "$fw"; done
  for helper in "$frameworks"/*.app; do [ -d "$helper" ] && sign "$helper" "$helper_entitlements"; done
fi
sign "$app/Contents/runtime"
for launcher in "$app"/Contents/MacOS/*; do sign "$launcher" "$app_entitlements"; done
sign "$app" "$app_entitlements"

codesign --verify --deep --strict --verbose=1 "$app"
