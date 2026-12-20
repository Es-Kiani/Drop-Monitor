#!/usr/bin/env bash
# Run Drop-Monitor with debug logging enabled and follow the log.
#
# Usage:
#   ./scripts/dev.sh              # start panel + tail the debug log
#   ./scripts/dev.sh --no-tail    # start panel only

set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_ROOT="$(cd "${SCRIPT_DIR}/.." && pwd)"

DEBUG_LOG="${SYSMON_DEBUG_LOG:-${TMPDIR:-/tmp}/drop-monitor-debug.log}"
export SYSMON_DEBUG=1
export SYSMON_DEBUG_LOG="$DEBUG_LOG"

# Stop any previous instance so the log describes exactly one run.
pkill -f "python3 -m sysmon_panel" 2>/dev/null || true
# Only remove a regular file, and pass `--` so a weird path can never be
# parsed as an option (or expand into multiple operands).
if [[ -n "${DEBUG_LOG:-}" && -f "$DEBUG_LOG" ]]; then
  rm -f -- "$DEBUG_LOG"
fi

echo "Debug log: $DEBUG_LOG"

if [[ "${1:-}" == "--no-tail" ]]; then
  exec ./scripts/run.sh
fi

./scripts/run.sh &
PANEL_PID=$!

sleep 1
if [[ -f "$DEBUG_LOG" ]]; then
  tail -n 120 -f "$DEBUG_LOG" &
  TAIL_PID=$!
  trap 'kill "$TAIL_PID" "$PANEL_PID" 2>/dev/null || true' EXIT INT TERM
else
  trap 'kill "$PANEL_PID" 2>/dev/null || true' EXIT INT TERM
fi

wait "$PANEL_PID"
