# Drop-Monitor

Minimal edge-docked system resource panel for Linux desktops.

A small GTK3 popup panel that sits on the right edge of the screen, stays hidden as a thin handle, and slides out on hover. It shows live:

- CPU
- RAM
- GPU
- Network (upload/download)
- Disk (read/write activity)

> Status: **early development / local prototype**. Visual baseline is stable; packaging and desktop integration are still in progress.

## Highlights

- Right-edge docked popup (not a normal floating window workflow)
- Smooth reveal/hide animation
- Compact vertical layout
- Circular gauges + icon-based minimal UI
- Live sampling (CPU/RAM/GPU/NET/DISK)
- Linux-first, lightweight Python + GTK3

## Current platform notes

- Target desktop: Linux (tested during development on KDE/X11 session behavior via XWayland positioning)
- **Wayland note:** native Wayland does not allow client-side absolute window positioning. The app defaults to `GDK_BACKEND=x11` for reliable edge docking/slide animation (XWayland).
- GPU stats:
  - NVIDIA: via `nvidia-smi` (if available)
  - AMD: best-effort via `/sys/class/drm/...` sysfs
  - otherwise shows `N/A`

## Requirements

System packages (names vary by distro):

- Python 3.10+
- GTK3 + PyGObject (`python3-gi`, GIR GTK 3.0)
- `psutil`

Example (Debian/Ubuntu):

```bash
sudo apt install python3 python3-gi python3-psutil gir1.2-gtk-3.0
```

## Run (development, no install)

From the project root:

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

Or:

```bash
PYTHONPATH=src python3 -m sysmon_panel.app
```

## Debug hover/positioning

```bash
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
# then inspect:
tail -n 120 /tmp/sysmon-panel-debug.log
```

## Configuration (env vars)

- `SYSMON_GDK_BACKEND` (default: `x11`)
- `SYSMON_DEBUG` (`1` enables debug logging)
- `SYSMON_DEBUG_LOG` (default: `/tmp/sysmon-panel-debug.log`)

## Project structure

```text
src/sysmon_panel/
  app.py            # entrypoint/bootstrap
  config.py         # runtime config (defaults preserve visual baseline)
  logging_utils.py  # optional debug logger
  sensors.py        # CPU/RAM/GPU/NET/DISK sampling
  theme.py          # visual tokens/colors
  ui/
    cairo_utils.py  # drawing helpers
    gauges.py       # gauge widgets
    panel.py        # window + reveal/hide behavior
```

## Roadmap (short)

- Packaging/install flow
- Autostart desktop entry
- Better Wayland-native strategy (KDE Plasma plasmoid / layer-shell path)
- Config file (colors/position/metrics)
- More metrics and optional modules

## License

MIT (see `LICENSE`).
