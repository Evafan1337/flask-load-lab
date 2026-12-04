#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

# Fix Java Swing HiDPI scaling
export JAVA_TOOL_OPTIONS="${JAVA_TOOL_OPTIONS:-} -Dsun.java2d.uiScale=1.0"

exec python3 "$root/scripts/run_profile.py" --gui "$@"
