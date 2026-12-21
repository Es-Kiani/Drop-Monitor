# Rewrite plan (checkpoint: `checkpoint-pre-rewrite`)

## Goal
Cross-platform, lightweight, pixel-stable UI, easy visual feature work.

## Recommended architecture (best combo)
- `core/` (Rust, `drop-core`) — **source of truth**
  - units/format (MB/s, GB, RAM power-of-two ceiling)
  - gauge scales (net 0..100 MB/s, disk 0..200 MB/s)
  - hover policy (pure, tested)
  - config defaults/env parsing
  - sampling/math (sysinfo) behind feature; no GUI deps
- `ui/` frontends (thin, render only; no business logic)
  - `ui-gtk/` (Rust, `gtk4-rs` + Cairo) — Linux primary, preserves exact Cairo drawing
  - later: `ui-macos` / `ui-windows` native shell or shared wgpu/iced skin using same `drop-core`
- `legacy-python/` (current GTK3 Python) — reference/rollback only until GTK4-rs parity

Why this combo:
- Rust core: fast, small, safe, one logic for every OS.
- GTK4-rs + Cairo: keeps current custom look/animation/edge-dock behavior; GTK4 improves Wayland/cross-platform over GTK3.
- No Flutter/Electron: lower RAM/size; better for always-on tray/edge widget.
- Go/Gio: light binaries but higher cost to re-implement exact Cairo look/edge behavior.

## Status
1. ✅ Checkpoint tag `checkpoint-pre-rewrite` (`573bf40`).
2. ✅ `core/` Rust crate: units + hover + config + sensor sampler + JSON probe (`drop-dump`).
   - Tests: `cargo test -p drop-core` => 12 passed.
   - Real probe verified: RAM ceiling power-of-two (`19.2/32.0  GB`, scale 32GiB), units once at line end.
3. ✅ `ui-gtk/` scaffold wired to core (Cairo draw, bottom->up net fill, colored arrows, handle hide when open).
4. ⏳ Pending on machine with GTK4 dev + GUI: build/run `ui-gtk`, port icon drawing 1:1, edge-dock/layer-shell positioning, X11/Wayland hover parity.
5. ⏳ Package (cargo-dist / .deb / .rpm / AppImage).

## Rollback
- Code: `git checkout checkpoint-pre-rewrite`
- Visual baseline: `git checkout visual-baseline -- .`
