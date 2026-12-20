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

## Migration steps
1. ✅ Checkpoint tag `checkpoint-pre-rewrite` (current stable).
2. ✅ `core/` Rust crate: units + hover + config (tests pass).
3. Move sensor sampling to `core/` (sysinfo/nvml/sysfs) with same output schema.
4. Build `ui-gtk/` (gtk4-rs) reusing Cairo draw code 1:1; wire to core.
5. Parity check (visual + hover + units) on X11/Wayland.
6. Package (cargo-dist / .deb / .rpm / AppImage).

## Rollback
- Code: `git checkout checkpoint-pre-rewrite`
- Visual baseline: `git checkout visual-baseline -- .`
