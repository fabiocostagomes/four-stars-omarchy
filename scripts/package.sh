#!/usr/bin/env bash
# Build the landscape ZIP, the small updater and optionally the complete Dragon Ball edition.
set -euo pipefail
if (( $# != 0 )) && [[ $# != 2 || $1 != --dragon-ball ]]; then
  echo "Usage: bash scripts/package.sh [--dragon-ball ARTWORK_DIR_OR_ZIP]" >&2
  exit 2
fi
source_path=
if (( $# == 2 )); then
  source_path=$(realpath -e -- "$2")
fi
cd "$(dirname "$0")/.."
export LC_ALL=C TZ=UTC
umask 022
mkdir -p dist
out="$PWD/dist"
stage=$(mktemp -d "$out/.package.XXXXXXXX")
trap 'rm -rf -- "$stage"' EXIT
epoch=${SOURCE_DATE_EPOCH:-$(git log -1 --format=%ct 2>/dev/null || echo 315532800)}
common=(LICENSE VERSION install.sh omarchy/{uninstall.sh,installer.py,update.py})
# The landscape package keeps its original contents. The other two use
# scripts/collection.py, which stages only individual, explicitly named files.
bundled=(colors.toml backgrounds/{1-alpenglow,2-ember-dunes,3-night-river}.jpg
         solar/{1-dawn,2-day,3-sunset,4-dusk,5-night}.jpg
         omarchy/{install.sh,solar.py,four-stars-omarchy-solar.service,four-stars-omarchy-solar.timer})
for file in "${common[@]}" "${bundled[@]}"; do
  [[ -f "$file" && ! -L "$file" && -s "$file" ]] || {
    echo "Expected a regular file at $file" >&2
    exit 1
  }
done
mkdir "$stage/bundled"
cp --parents "${common[@]}" "${bundled[@]}" "$stage/bundled/"
python3 -I scripts/collection.py stage "$stage/local"
archives=(Four-Stars-Omarchy.zip Four-Stars-Local.zip)
if [[ -n $source_path ]]; then
  python3 -I scripts/collection.py stage "$stage/dragon" "$source_path"
elif [[ -f $out/Four-Stars-Dragon-Ball-4K.zip ]]; then
  # Rebuild with verified images from a previous build instead of leaving
  # an out-of-date full package beside the new updater.
  python3 -I scripts/collection.py stage "$stage/dragon" "$out/Four-Stars-Dragon-Ball-4K.zip"
fi
cd "$stage"
find . -type f -exec touch -d "@$epoch" {} +
(cd bundled && zip -q -0 -X ../Four-Stars-Omarchy.zip "${common[@]}" "${bundled[@]}")
(cd local && find . -type f -printf '%P\n' | sort | zip -q -X ../Four-Stars-Local.zip -@)
if [[ -d dragon ]]; then
  (cd dragon && find . -type f -printf '%P\n' | sort | zip -q -0 -X ../Four-Stars-Dragon-Ball-4K.zip -@)
  archives+=(Four-Stars-Dragon-Ball-4K.zip)
fi
for archive in "${archives[@]}"; do
  unzip -tq "$archive"
done
unzip -q Four-Stars-Omarchy.zip -d check
HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check/install.sh --dry-run
unzip -q Four-Stars-Local.zip -d check-local
if HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check-local/install.sh --dry-run > local.log 2>&1; then
  echo "The code-only update must not install a new theme." >&2
  exit 1
fi
grep -q 'Four-Stars-Dragon-Ball-4K.zip' local.log
if [[ -d dragon ]]; then
  unzip -q Four-Stars-Dragon-Ball-4K.zip -d check-dragon
  HOME="$stage/fresh" XDG_RUNTIME_DIR="$stage/runtime" bash check-dragon/install.sh --dry-run
  (cd check-dragon && sha256sum --quiet --strict --check JPEG.sha256)
fi
sha256sum "${archives[@]}" > SHA256SUMS.txt
sha256sum --strict --check SHA256SUMS.txt
mv -f -- "${archives[@]}" SHA256SUMS.txt "$out/"
