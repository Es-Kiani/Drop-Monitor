#!/usr/bin/env bash
# Isolated local build (no system install). Uses project-local cargo/venv dirs.
set -euo pipefail
ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

export CARGO_HOME="$ROOT/.cargo-home"
export CARGO_TARGET_DIR="$ROOT/.cargo-target"
mkdir -p "$CARGO_HOME" "$CARGO_TARGET_DIR"

echo "== Rust core tests =="
cargo test -p drop-core || CARGO_NET_OFFLINE=true cargo test -p drop-core

echo "== Rust core release build =="
cargo build -p drop-core --release || CARGO_NET_OFFLINE=true cargo build -p drop-core --release

echo "== Python tests (legacy UI) =="
if [ -x "$ROOT/.venv/bin/python" ]; then
  "$ROOT/.venv/bin/python" -m pytest -q
else
  PYTHONPATH="$ROOT/src" python3 -m pytest -q
fi

echo "== Artifact =="
ls -lh "$CARGO_TARGET_DIR/release/drop-dump" "$CARGO_TARGET_DIR/release/libdrop_core.rlib" 2>/dev/null || true
