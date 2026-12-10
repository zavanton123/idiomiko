#!/bin/bash
# CI: signs the DMG, has Apple notarize it (with the App Store Connect API key) and staples the ticket to it, so
# macOS opens the app without the "unidentified developer" block, even offline.
#
#   ci-notarize-dmg.sh <file.dmg>
set -euo pipefail
dmg="$1"
: "${IDIOMIKO_MAC_SIGN_IDENTITY:?}" "${IDIOMIKO_MAC_KEYCHAIN:?}" "${RUNNER_TEMP:?}"
: "${APP_STORE_CONNECT_API_KEY_BASE64:?}" "${APP_STORE_CONNECT_KEY_ID:?}" "${APP_STORE_CONNECT_ISSUER_ID:?}"

codesign --force --timestamp --sign "$IDIOMIKO_MAC_SIGN_IDENTITY" --keychain "$IDIOMIKO_MAC_KEYCHAIN" "$dmg"

key="$RUNNER_TEMP/notary-key.p8"
echo "$APP_STORE_CONNECT_API_KEY_BASE64" | base64 --decode > "$key"
trap 'rm -f "$key"' EXIT
auth=(--key "$key" --key-id "$APP_STORE_CONNECT_KEY_ID" --issuer "$APP_STORE_CONNECT_ISSUER_ID")

result=$(xcrun notarytool submit "$dmg" "${auth[@]}" --wait --timeout 60m --output-format json)
echo "$result"
id=$(echo "$result" | python3 -c 'import json,sys; print(json.load(sys.stdin)["id"])')
status=$(echo "$result" | python3 -c 'import json,sys; print(json.load(sys.stdin)["status"])')
if [ "$status" != "Accepted" ]; then
  # Apple's log names every file it refused and why.
  xcrun notarytool log "$id" "${auth[@]}" || true
  echo "Notarization: $status" >&2
  exit 1
fi

xcrun stapler staple "$dmg"
spctl --assess --type open --context context:primary-signature -vv "$dmg"
