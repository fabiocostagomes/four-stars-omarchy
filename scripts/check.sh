#!/usr/bin/env bash
# Run from a checkout. All installation tests use disposable homes.
set -euo pipefail
cd "$(dirname "$0")/.."
for file in install.sh omarchy/*.sh omarchy/four-stars-compat scripts/*.sh tests/*.sh; do
  bash -n "$file"
done
if command -v systemd-analyze >/dev/null && [[ -S ${XDG_RUNTIME_DIR:-/run/user/$UID}/systemd/private ]]; then
  systemd-analyze --user verify "$PWD"/omarchy/four-stars-{omarchy-solar,kame}.{service,timer}
fi
python3 -B -m unittest discover -s tests -v
bash scripts/package.sh "$@"
