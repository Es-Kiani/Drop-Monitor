# Changelog

All notable changes to Drop-Monitor are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added

- **Cross-platform foundations** — new `src/sysmon_panel/platform_compat.py`
  centralises OS detection, GTK backend selection, portable temp paths and
  display checks. Linux-only concepts (Xlib, override-redirect windows,
  `/tmp`) are now guarded so the code also starts on Windows (MSYS2) and
  macOS (Homebrew), marked experimental.
- **Environment-driven configuration** — `Config.from_env()` reads
  `SYSMON_GDK_BACKEND`, `SYSMON_DEBUG`, `SYSMON_DEBUG_LOG`,
  `SYSMON_STATS_INTERVAL_MS`, `SYSMON_POINTER_POLL_MS`, `SYSMON_PEEK_PX`,
  `SYSMON_EDGE_MARGIN_PX`, `SYSMON_HIDE_GRACE_S` and
  `SYSMON_REVEAL_COOLDOWN_S`. Malformed values silently fall back to the
  defaults. See `docs/CONFIG.md`.
- **Installers and desktop integration** — `scripts/install.sh` detects
  Debian/Fedora/Arch/openSUSE/Alpine, installs system dependencies and
  optionally the application launcher, a start-on-login autostart entry and a
  user-level pip install; `--uninstall` removes everything it added.
  Launcher templates live in `contrib/desktop/` and `contrib/autostart/`.
- **Distro packaging recipes** — `contrib/packaging/arch/PKGBUILD`,
  `contrib/packaging/rpm/drop-monitor.spec` and
  `contrib/packaging/README.md` with Debian/Alpine/Flatpak/Nix/macOS/Windows
  notes.
- **Developer workflow** — `Makefile` (`run`, `dev`, `test`, `lint`,
  `typecheck`, `install`, `uninstall`, `dist`, `clean`), `scripts/run.sh`,
  `scripts/dev.sh` (debug run + log tail).
- **Test suite** — 47 unit tests in `tests/` covering the hover contract,
  configuration parsing, formatting and platform helpers. All run without a
  display; `pythonpath = ["src"]` is configured in `pyproject.toml`.
- **Documentation** — rewritten `README.md` and a Persian `README_FA.md`,
  plus `docs/ARCHITECTURE.md`, `docs/CONFIG.md`, `docs/INSTALL.md`,
  `docs/USAGE.md`, `docs/TROUBLESHOOTING.md`, `docs/HELP.md`,
  `docs/HELP_FA.md`, `CONTRIBUTING.md` and this changelog.

### Changed

- **Hover policy extracted** into `src/sysmon_panel/ui/hover.py` as a pure,
  GTK-free `HoverController`. It keeps a single "last credible inside" anchor:
  trusted X11 coordinates refresh it every sample (the panel stays open while
  the mouse is on it, regardless of time or motion), while untrusted GDK
  coordinates do not — so frozen coordinates can no longer pin the panel open
  past the 0.8 s grace period.
- **Pointer acquisition extracted** into `src/sysmon_panel/ui/pointer.py`.
  `PointerQuery` keeps one long-lived X display connection, tries
  `libX11.so.6` / `libX11.so` / `libX11.dylib` (never on Windows), and reports
  an explicit `trusted` flag with every reading. `PointerPosition.trusted` is
  derived from `source`, so exactly one place decides which backend is
  authoritative.
- **`ui/panel.py` slimmed** to window composition, positioning, the slide
  animation and the wiring between pointer samples and the hover controller.
  GTK `enter`/`leave`/`motion` handlers now only trigger an immediate poll —
  polling stays authoritative.
- **Never reverse a running slide.** The animation target is corrected on the
  next tick instead, removing jitter when a reading flickers.
- **Sensors hardened** — `psutil.net_io_counters()` / `disk_io_counters()`
  returning `None`, a missing `nvidia-smi`, absent sysfs files and
  `ValueError` while parsing GPU output all degrade to `N/A` instead of
  raising.
- **Debug log path is portable** — `$TMPDIR/drop-monitor-debug.log` instead of
  a hard-coded `/tmp` path.
- **Lazy UI package imports** — `ui/__init__.py` no longer imports GTK at
  package import time, so `hover` and `cairo_utils` can be unit-tested alone.

### Fixed

- Panel could stay open after the mouse left the panel: stale/frozen GDK
  pointer coordinates (seen on XWayland) kept refreshing the hover timers.
  Untrusted coordinates are no longer allowed to extend the open window.
- Restored `_poll_pointer`, which had been accidentally dropped during a
  refactor and caused `AttributeError: 'SysmonPanel' object has no attribute
  '_poll_pointer'`.
- Reveal now requires a real outside→inside transition plus a 0.3 s cooldown,
  so a panel sliding under a stationary cursor no longer re-opens itself.

## [0.1.0] — unreleased

### Added

- Initial GTK3 edge-docked panel: right-edge handle, hover reveal, 0.8 s
  hide grace, droplet slide animation.
- Gauges for CPU, RAM, GPU, network (split ↓/↑) and disk.
- Fixed units with no unit text in UI (net/disk MB/s, RAM/GPU GB); RAM ceiling
  rounded up to power-of-two standard size; fixed net/disk gauge scales.
- Network gauge fill changed to gauge-style arc (round cap) instead of flat
  liquid surface.
- Debug logger hardened (O_NOFOLLOW, private 0600, refuse to truncate foreign
  files, fail-soft).
- `HH:MM:SS` clock, fixed dark visual baseline.
- Modular layout under `src/sysmon_panel/` with `pyproject.toml` and the
  `drop-monitor` console script.
- MIT license.

[Unreleased]: https://github.com/drop-monitor/drop-monitor/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/drop-monitor/drop-monitor/releases/tag/v0.1.0
