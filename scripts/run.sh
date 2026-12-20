#!/usr/bin/env bash
# Run Drop-Monitor from the source tree (no installation required).
#
# Usage:
#   ./scripts/run.sh
#   SYSMON_DEBUG=1 ./scripts/run.sh

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

cd "$PROJECT_ROOT"
export PYTHONPATH="${PROJECT_ROOT}/src${PYTHONPATH:+:${PYTHONPATH}}"

exec python3 -m sysmon_panel "$@"
