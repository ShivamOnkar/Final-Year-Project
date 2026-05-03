#!/usr/bin/env bash
# macOS/Linux wrapper — delegates to the cross-platform Node launcher.
set -euo pipefail
cd "$(dirname "$0")"
exec node start-all.js "$@"
