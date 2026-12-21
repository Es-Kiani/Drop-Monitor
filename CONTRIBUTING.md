# Contributing to Drop-Monitor

Thanks for considering a contribution. This document covers the workflow and
the handful of conventions that keep the code base small and predictable.

## Ground rules

- **The visual baseline is locked.** Colours, spacing, layout and the
  `HH:MM:SS` clock format are fixed while the project is in development.
  Open an issue before proposing any visual change.
- **The project is not ready for public release.** No system-wide install is
  performed by project scripts unless you explicitly ask for it.
- **Keep it dependency-light.** Python + GTK3 + Cairo + `psutil`. A new
  runtime dependency needs a good justification.
- Be kind in issues and pull requests.

## Getting set up

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
./scripts/install.sh --deps-only     # distro packages
python3 -m venv .venv && source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
```

Check that everything is healthy:

```bash
make test        # 47 unit tests, no display required
make lint        # ruff
make typecheck   # pyright
./scripts/run.sh # the panel itself
```

If `pip install -e .` fails on PyGObject build dependencies, skip the editable
install and run from source instead — GTK bindings come from your distro.

## Project layout

See the [project structure section of the README](./README.md#-project-structure)
and the full [architecture guide](./docs/ARCHITECTURE.md).

The short version:

| Area | Module | Rule |
|---|---|---|
| Bootstrap | `src/sysmon_panel/app.py` | Backend must be chosen before GTK is imported. |
| Configuration | `src/sysmon_panel/config.py` | `Config` is frozen; add knobs via `from_env()`. |
| Platform quirks | `src/sysmon_panel/platform_compat.py` | All OS-specific detection lives here. |
| Metrics | `src/sysmon_panel/sensors.py` | Never raise — degrade to `N/A`. |
| Hover policy | `src/sysmon_panel/ui/hover.py` | **Pure logic. No GTK, no GLib.** |
| Pointer reads | `src/sysmon_panel/ui/pointer.py` | X11 first, GDK fallback, always report `trusted`. |
| Window/animation | `src/sysmon_panel/ui/panel.py` | Wires things together; polling is authoritative. |

## Coding conventions

- **Python 3.10+**, type hints on public functions, `from __future__ import
  annotations` at the top of every module.
- Line length 100 (`ruff` is configured in `pyproject.toml`).
- Docstrings explain *why*, not just *what*. Public API and non-obvious
  logic always get one.
- **Fail soft.** Sensors, logging and pointer queries must return a fallback
  (`N/A`, `None`, skip) instead of raising — the panel is a long-lived
  desktop widget and must not die because one reading failed.
- **Polling is authoritative** for hover. GTK `enter`/`leave`/`motion` events
  may trigger an immediate poll, but they must never decide the outcome on
  their own; synthetic and stale events are a real hazard on XWayland.
- **Never reverse a running slide animation.** Transient readings would cause
  jitter. Finish the current slide, then correct on the next tick.

## Tests

Tests live in `tests/` and run without a display:

```bash
python3 -m pytest
```

- `tests/test_hover.py` encodes the hover contract. Any change to
  `ui/hover.py` must keep these green, and new behavior needs a new test.
- `tests/test_config.py` guards the defaults — if a default changes, the
  visual/behavior baseline changed too.
- `tests/test_platform.py` covers formatting and platform helpers.

Add a test with every behavior change. Pure-logic modules are preferred
precisely because they are testable.

## Making a change

1. Fork and create a branch from `main`.
2. Make the change, keeping commits focused and messages in the
   `Add` / `Fix` / `Update` / `Remove` style used in the history.
3. Run `make test`, `make lint` and `make typecheck`.
4. Update documentation if behavior, config or commands changed.
5. Open a pull request describing *what* changed and *why*.

## Reporting bugs

Include:

- distro + version, desktop environment (KDE / GNOME / Xfce / …)
- session type (X11 / Wayland) and whether XWayland is involved
- GPU vendor/model
- Python and GTK versions (`python3 --version`, `python3 -c "import gi; print(gi.__version__)"`)
- exact steps to reproduce
- a debug log when the issue involves hover or rendering:

  ```bash
  ./scripts/dev.sh
  tail -n 120 /tmp/drop-monitor-debug.log
  ```

## Release checklist (maintainers)

1. Bump `version` in `pyproject.toml` and `src/sysmon_panel/__init__.py`.
2. Update `CHANGELOG.md`.
3. `make test && make lint && make typecheck`.
4. `make dist` and smoke-test the wheel in a clean venv.
5. Tag `vX.Y.Z` and push.

## License

By contributing you agree that your contributions are licensed under the
[MIT License](./LICENSE), the same license as the project.
