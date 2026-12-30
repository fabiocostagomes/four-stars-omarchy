#!/usr/bin/env bash
# Add solar mode to an existing installation of the theme.
set -euo pipefail
cd "$(dirname "$0")/.."
exec python3 -I omarchy/installer.py --solar-only "$@"
