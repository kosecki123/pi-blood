#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
v=0.0.30
case $(uname -s)-$(uname -m) in
 Darwin-arm64) target=macos-arm64; sha=302e8fa1c7cdf15822870f8c4577eb7fd1f4796f06beedba6f545f2ac55007ed ;;
 Linux-x86_64) target=linux-x86_64; sha=634709a5df3dcea0b6922ad6d48c426cfe92987f1457c4a13e678ab4915cf1ab ;;
 Linux-aarch64) target=linux-arm64; sha=db755c912a1de54152ba1cb7bebcc0cf7266356416df4f29e650df3bae96a387 ;;
 *) echo "Unsupported platform" >&2; exit 1 ;;
esac
mkdir -p .local bin
cd .local
f=blood-$v-$target.tar.gz
if [ ! -f "$f" ]; then
  curl -fLsS --retry 3 "https://github.com/anomalyco/blood/releases/download/v$v/$f" -o "$f.part"
  mv "$f.part" "$f"
fi
printf '%s  %s\n' "$sha" "$f" | shasum -a 256 -c -
tar -xzf "$f"
./blood --version
