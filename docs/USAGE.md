# Usage

Drop-Monitor is a minimal, edge-docked system resource popup panel: a thin
handle on the **right** screen edge that opens a dark panel with a `HH:MM:SS`
clock and CPU / RAM / GPU / Network / Disk gauges.

## Starting and stopping

Any of these start the panel (pick one):

```bash
./scripts/run.sh                       # run from source, no install
PYTHONPATH=src python3 -m sysmon_panel # same, explicit
drop-monitor                           # console script (after pip/`--pip` install)
make run                               # Makefile target
./scripts/dev.sh                       # debug run + log tail
make dev                               # same as ./scripts/dev.sh
```

Other entry points that work identically:

```bash
PYTHONPATH=src python3 -m sysmon_panel.app
python3 -m sysmon_panel                # when `src` is on PYTHONPATH
```

**Stop** the panel with `Ctrl-C` in the terminal that launched it, or:

```bash
pkill -f "python3 -m sysmon_panel"
```

**Restart** after a change to `src/`:

```bash
pkill -f "python3 -m sysmon_panel" && ./scripts/run.sh
```

`./scripts/dev.sh --no-tail` runs the debug logger but does not follow the log
file.

## Interaction contract

The behavior is fixed by design; it is not configurable:

1. **Hidden by default.** Only a slim handle (14 px, `SYSMON_PEEK_PX`) is
   visible on the right edge of the screen.
2. **Hover to open.** Hovering either the handle or the panel opens it.
3. **Stays open while hovered.** As long as the mouse is over the panel, it
   stays open indefinitely — no timeout, no motion required.
4. **Closes 1.0 s after leaving.** Once the mouse leaves the panel, it closes
   after a grace period of **1.0 s** (`hide_grace_s`), whether or not the mouse
   keeps moving.

Open/close decisions come from **polling** every **80 ms**
(`SYSMON_POINTER_POLL_MS`) using X11 `XQueryPointer` coordinates as the
trusted source. GTK enter/leave/motion events only accelerate the poll; they
never decide on their own. See [CONFIG](./CONFIG.md) for the related knobs.

## What the gauges show

| Gauge | Shows | Data source |
|---|---|---|
| Clock | Current time, `HH:MM:SS` | System clock |
| CPU | Usage % and core count | `psutil` |
| RAM | Usage % and used/standard ceiling (numbers only) | `psutil` |
| GPU | Usage % and VRAM used/total (numbers only), or `N/A` | `nvidia-smi` first, then AMD sysfs fallback |
| Network | Split gauge: ↓/↑ rates (numbers only) | `psutil` network counters, fixed 0–100 MB/s scale |
| Disk | Read/write rates (numbers only) and an activity gauge | `psutil` disk I/O counters, fixed 0–200 MB/s scale |

Units are fixed in code (net/disk `MB/s`, RAM/GPU `GB`) and shown **once at the end of each line** (two spaces before the unit).
RAM ceiling is the real total rounded up to a power of two (e.g. 31.4 GiB visible -> 32.0).

Sampling happens every **850 ms** (`SYSMON_STATS_INTERVAL_MS`); values are
smoothed for display.

## Environment variables

All tuning is done through environment variables. Full reference:
[CONFIG](./CONFIG.md).

| Variable | Default | Meaning |
|---|---|---|
| `SYSMON_GDK_BACKEND` | `x11` | GTK backend; applied only if `GDK_BACKEND` is not already set. On non-Linux nothing is forced. |
| `SYSMON_DEBUG` | disabled | `1`/`true`/`yes`/`on` enables debug logging. |
| `SYSMON_DEBUG_LOG` | `$TMPDIR/drop-monitor-debug.log` | Debug log path (e.g. `/tmp/drop-monitor-debug.log` on Linux). |
| `SYSMON_STATS_INTERVAL_MS` | `850` | Metrics sampling interval. |
| `SYSMON_POINTER_POLL_MS` | `80` | Hover polling interval. |
| `SYSMON_PEEK_PX` | `14` | Visible width of the collapsed handle. |
| `SYSMON_EDGE_MARGIN_PX` | `0` | Gap between panel and screen edge. |
| `SYSMON_HIDE_GRACE_S` | `1.0` | Delay after the mouse leaves before closing. |
| `SYSMON_REVEAL_COOLDOWN_S` | `0.3` | Minimum time between a hide and the next reveal. |

Example — run with debug logging and faster sampling:

```bash
SYSMON_DEBUG=1 SYSMON_STATS_INTERVAL_MS=400 ./scripts/run.sh
```

## Debugging hover behavior

```bash
./scripts/dev.sh
```

then, in another terminal:

```bash
tail -n 120 /tmp/drop-monitor-debug.log
```

The log records poll results and reveal/hide decisions, which is the fastest
way to see why the panel did or did not open. To log somewhere else:

```bash
SYSMON_DEBUG=1 SYSMON_DEBUG_LOG=$HOME/drop-monitor.log ./scripts/run.sh
tail -n 120 ~/drop-monitor.log
```

## Notes

- **Alpha status:** Drop-Monitor is in development, not yet ready for public
  release, and not installed on your system unless you ran
  [INSTALL](./INSTALL.md).
- **Wayland:** native Wayland forbids client-side absolute positioning, so on
  Linux the app defaults to `GDK_BACKEND=x11` (XWayland). If `GDK_BACKEND` is
  already set in your environment, that value wins.
- **Force-quit:** if the panel misbehaves, `pkill -f "python3 -m sysmon_panel"`
  stops it; the console-script form is stopped the same way with
  `pkill -f drop-monitor`.
- See [TROUBLESHOOTING](./TROUBLESHOOTING.md) for common problems and
  [HELP](./HELP.md) for a quick reference.
