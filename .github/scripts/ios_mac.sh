#!/usr/bin/env bash
# Readies GitHub's Mac for an iOS build: ios_mac.sh <oldest iOS SDK allowed, for example 27>
# Picks the newest released Xcode on it, stops when that Xcode's SDK is older than the App Store takes, and gives
# Gradle the memory the build needs.
set -euo pipefail
min=$1
xcode=$(for x in /Applications/Xcode_*.app; do
  real=$(basename "$(readlink -f "$x")")
  # Betas and release candidates carry their kind in the name; App Store Connect refuses their builds.
  if [[ "$real" =~ ^Xcode_[0-9.]+\.app$ ]]; then echo "$real"; fi
done | sort -uV | tail -1)
[ -n "$xcode" ] || { echo "::error::No released Xcode on this Mac"; ls -d /Applications/Xcode*; exit 1; }
sudo xcode-select -s "/Applications/$xcode/Contents/Developer"
xcodebuild -version
sdk=$(xcrun --sdk iphoneos --show-sdk-version)
echo "iOS SDK $sdk"
if [ "${sdk%%.*}" -lt "${min%%.*}" ]; then
  echo "::error::This Mac builds with the iOS $sdk SDK, and iOS $min is the oldest allowed. Name a newer Mac in .github/ios-build.env"
  exit 1
fi

# Linking the release framework needs about 10 GB of heap, more than the Mac has: macOS swaps the rest, which takes no
# longer than a Mac with the memory did. Fewer workers leave the link what there is.
mkdir -p ~/.gradle
{
  echo "org.gradle.jvmargs=-Xmx10g -XX:+UseParallelGC -Dfile.encoding=UTF-8"
  echo "org.gradle.workers.max=2"
} >> ~/.gradle/gradle.properties
