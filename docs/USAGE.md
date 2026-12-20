# Usage Guide

## Run

From the project root:

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

Alternative:

```bash
PYTHONPATH=src python3 -m sysmon_panel.app
```

If installed in editable mode:

```bash
drop-monitor
```

## Basic interaction

- **Hidden state:** a slim handle stays on the right screen edge
- **Reveal:** hover the handle/panel area
- **Stay open:** keep mouse over the panel (it stays open)
- **Hide:** move mouse out of the panel; it hides after ~**0.8s**

## What the panel shows

- **CPU**: usage percent + core count
- **RAM**: usage percent + used/total
- **GPU**: usage percent + VRAM used/total (or `N/A`)
- **NET**: live upload/download rates (split gauge)
- **DISK**: read/write rates + activity gauge

## Runtime options (environment variables)

You can tune runtime behavior with environment variables:

### `SYSMON_GDK_BACKEND`
Default: `x11`

Controls GTK backend. Keep `x11` for reliable positioning on X11/XWayland.

```bash
SYSMON_GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

### `SYSMON_DEBUG`
Default: disabled

Enable debug logging:

```bash
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

### `SYSMON_DEBUG_LOG`
Default: `/tmp/sysmon-panel-debug.log`

Custom debug log path:

```bash
SYSMON_DEBUG=1 SYSMON_DEBUG_LOG=/tmp/drop-monitor-debug.log PYTHONPATH=src python3 -m sysmon_panel
```

## Stop / restart

### Stop
```bash
pkill -f "python3 -m sysmon_panel"
```

### Restart
```bash
pkill -f "python3 -m sysmon_panel" 2>/dev/null
PYTHONPATH=src python3 -m sysmon_panel
```

## Notes

- Development status: alpha (visual baseline stable, packaging/integration still evolving)
- No system install is performed by project scripts
- On Wayland sessions, XWayland is used by default for reliable edge positioning
