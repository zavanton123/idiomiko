#!/bin/bash
# CI: puts the Developer ID certificate (MACOS_DEVID_P12_BASE64 + MACOS_DEVID_P12_PASSWORD) into a keychain of its own
# and hands its identity to the Gradle build (IDIOMIKO_MAC_SIGN_IDENTITY, IDIOMIKO_MAC_KEYCHAIN), which then signs
# the app with macos/sign-app.sh.
set -euo pipefail
: "${MACOS_DEVID_P12_BASE64:?}" "${MACOS_DEVID_P12_PASSWORD:?}" "${RUNNER_TEMP:?}" "${GITHUB_ENV:?}"

keychain="$RUNNER_TEMP/devid.keychain-db"
password=$(openssl rand -hex 16)
security create-keychain -p "$password" "$keychain"
security set-keychain-settings -lut 21600 "$keychain"
security unlock-keychain -p "$password" "$keychain"

echo "$MACOS_DEVID_P12_BASE64" | base64 --decode > "$RUNNER_TEMP/devid.p12"
security import "$RUNNER_TEMP/devid.p12" -k "$keychain" -P "$MACOS_DEVID_P12_PASSWORD" -T /usr/bin/codesign
rm -f "$RUNNER_TEMP/devid.p12"
# The certificate's issuer, or codesign cannot build the chain to Apple's root.
curl -fsSL https://www.apple.com/certificateauthority/DeveloperIDG2CA.cer -o "$RUNNER_TEMP/DeveloperIDG2CA.cer"
security import "$RUNNER_TEMP/DeveloperIDG2CA.cer" -k "$keychain"
security set-key-partition-list -S apple-tool:,apple: -s -k "$password" "$keychain" >/dev/null
# shellcheck disable=SC2046
security list-keychains -d user -s "$keychain" $(security list-keychains -d user | tr -d '"')

identity=$(security find-identity -v -p codesigning "$keychain" | sed -n 's/.*"\(Developer ID Application: [^"]*\)".*/\1/p' | head -1)
[ -n "$identity" ] || { echo "No Developer ID Application identity in the certificate" >&2; exit 1; }
echo "Signing as: $identity"
echo "IDIOMIKO_MAC_SIGN_IDENTITY=$identity" >> "$GITHUB_ENV"
echo "IDIOMIKO_MAC_KEYCHAIN=$keychain" >> "$GITHUB_ENV"
