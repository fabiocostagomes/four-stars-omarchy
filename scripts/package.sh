#!/usr/bin/env bash
# Build the user installation archive without repository metadata or preview media.
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C TZ=UTC
umask 022
mkdir -p dist
out="$PWD/dist"
stage=$(mktemp -d "$out/.package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
epoch=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || echo 315532800)}
files=(LICENSE VERSION install.sh colors.toml backgrounds/*.jpg solar/*.jpg
       omarchy/{install.sh,uninstall.sh,installer.py,solar.py,update.py}
       omarchy/four-stars-omarchy-solar.{service,timer})
for file in "${files[@]}"; do
  [[ -f "$file" && ! -L "$file" && -s "$file" ]] || {
    echo "Expected a regular file at $file" >&2
    exit 1
  }
done
cp --parents "${files[@]}" "$stage/"
cd "$stage"
find . -type f -exec touch -d "@$epoch" {} +
zip -q -0 -X Four-Stars-Omarchy.zip "${files[@]}"
unzip -tq Four-Stars-Omarchy.zip
unzip -q Four-Stars-Omarchy.zip -d check
HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check/install.sh --dry-run
sha256sum Four-Stars-Omarchy.zip > SHA256SUMS.txt
sha256sum --strict --check SHA256SUMS.txt
mv -f Four-Stars-Omarchy.zip SHA256SUMS.txt "$out/"
