#!/usr/bin/env bash
# Build the bundled edition and the code-only update from the same checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
export LC_ALL=C TZ=UTC
umask 022
mkdir -p dist
out="$PWD/dist"
stage=$(mktemp -d "$out/.package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
epoch=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || echo 315532800)}
common=(LICENSE VERSION install.sh omarchy/{uninstall.sh,installer.py,update.py})
# Only the eight original, public examples may be bundled. Neither package
# needs the README media, personal settings, an installed theme or Git.
bundled=(colors.toml backgrounds/{1-alpenglow,2-ember-dunes,3-night-river}.jpg
         solar/{1-dawn,2-day,3-sunset,4-dusk,5-night}.jpg
         omarchy/{install.sh,solar.py,four-stars-omarchy-solar.service,four-stars-omarchy-solar.timer})
local_units=(omarchy/four-stars-kame.{service,timer})
for file in "${common[@]}" "${bundled[@]}" "${local_units[@]}"; do
  [[ -f "$file" && ! -L "$file" && -s "$file" ]] || {
    echo "Expected a regular file at $file" >&2
    exit 1
  }
done
mkdir "$stage/bundled" "$stage/local"
cp --parents "${common[@]}" "${bundled[@]}" "$stage/bundled/"
cp --parents "${common[@]}" "${local_units[@]}" "$stage/local/"
cp omarchy/solar.py "$stage/local/omarchy/kame.py"
printf '%s\n' 'For existing local collections only. No artwork is bundled.' > "$stage/local/LOCAL_COLLECTION"
cd "$stage"
find bundled local -type f -exec touch -d "@$epoch" {} +
(cd bundled && zip -q -0 -X ../Four-Stars-Omarchy.zip "${common[@]}" "${bundled[@]}")
(cd local && zip -q -X ../Four-Stars-Local.zip "${common[@]}" "${local_units[@]}" omarchy/kame.py LOCAL_COLLECTION)
for archive in Four-Stars-{Omarchy,Local}.zip; do
  unzip -tq "$archive"
done
unzip -q Four-Stars-Omarchy.zip -d check
HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check/install.sh --dry-run
unzip -q Four-Stars-Local.zip -d check-local
if HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check-local/install.sh --dry-run > local.log 2>&1; then
  echo "The code-only update must not install a new theme." >&2
  exit 1
fi
grep -q 'Four-Stars-Omarchy.zip' local.log
sha256sum Four-Stars-{Omarchy,Local}.zip > SHA256SUMS.txt
sha256sum --strict --check SHA256SUMS.txt
mv -f -- Four-Stars-{Omarchy,Local}.zip SHA256SUMS.txt "$out/"
