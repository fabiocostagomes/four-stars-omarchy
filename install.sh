#!/usr/bin/env bash
# Install or upgrade the complete theme from a checkout or an extracted release.
set -euo pipefail
cd "$(dirname "$0")"
exec python3 -I omarchy/installer.py "$@"
