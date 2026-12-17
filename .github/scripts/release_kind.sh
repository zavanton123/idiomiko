#!/usr/bin/env bash
# Says what publishing a release does: release_kind.sh <tag> <true when GitHub has it marked as a pre-release>
#   release  vX.Y.Z          every platform, the App Store and Google Play
#   beta     vX.Y.Z-beta.N   Android testers: Firebase App Distribution and Google Play's open testing. Any other suffix,
#                            or the pre-release mark alone, makes one, so a forgotten mark never reaches the stores.
#   quick    vX.Y.Z-quick.N  the APK for Firebase App Distribution, and nothing else
#   data     anything else   course, book and dictionary packs, with no app in them
set -euo pipefail
tag=$1 prerelease=${2:-false}
if [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+$ ]]; then
  if [ "$prerelease" = true ]; then echo beta; else echo release; fi
elif [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+-quick[0-9A-Za-z.-]*$ ]]; then
  echo quick
elif [[ "$tag" =~ ^v[0-9]+\.[0-9]+\.[0-9]+-[0-9A-Za-z.-]+$ ]]; then
  echo beta
elif [[ "$tag" =~ ^v[0-9] ]]; then
  echo "Not a release tag: $tag (vX.Y.Z, vX.Y.Z-beta.N or vX.Y.Z-quick.N)" >&2; exit 1
else
  echo data
fi
