#!/usr/bin/env bash
# Install or upgrade the complete theme from a checkout or an extracted release.
set -euo pipefail
cd "$(dirname "$0")"
if [[ ${1:-} == --dragon-ball && -f scripts/collection.py ]]; then
  shift
  exec python3 -I scripts/collection.py install "$@"
fi
exec python3 -I omarchy/installer.py "$@"
