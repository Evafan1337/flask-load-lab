#!/usr/bin/env bash
set -euo pipefail

root=$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)

if [[ ${1:-} == --help || ${1:-} == -h ]]; then
    printf '%s\n' \
        'Usage: ./scripts/run-jmeter.sh [path/to/plan.jmx]' \
        'Opens JMeter GUI for uc01_browse.jmx by default. For all UC plans use ./scripts/run-profile.sh.'
    exit 0
fi

if [[ $# -gt 0 && $1 != -* ]]; then
    plan=$1
    shift
    exec "$root/scripts/start-jmeter.sh" --plan "$plan" "$@"
fi

exec "$root/scripts/start-jmeter.sh" "$@"
