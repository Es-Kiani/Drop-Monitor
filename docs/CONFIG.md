# Configuration reference

Drop-Monitor is configured entirely through **environment variables**. There
is no config file yet.

## Design

- Configuration is an immutable `Config` dataclass
  (`@dataclass(frozen=True, slots=True)`) defined in
  `src/sysmon_panel/config.py`. Once constructed it can never be mutated, so
  it can be passed freely through the application.
- `Config.from_env()` builds it from `os.environ` (or any mapping you pass).
- **Unset or malformed values silently fall back to defaults.** A typo in an
  environment variable can never stop the panel from starting — you just get
  the default value instead of an error.
- Defaults preserve the fixed visual/behavior baseline: a thin handle on the
  right screen edge, a dark minimal panel, and the vertical stack of clock +
  gauges.

## Environment variables

| Name | Default | Type | Description |
|---|---|---|---|
| `SYSMON_GDK_BACKEND` | `x11` | string | GTK backend. Applied only if `GDK_BACKEND` is not already set in the environment; on non-Linux nothing is forced. |
| `SYSMON_DEBUG` | disabled | bool | Enables the debug file logger. Accepted truthy values: `1`, `true`, `yes`, `on` (case-insensitive). |
| `SYSMON_DEBUG_LOG` | `$TMPDIR/drop-monitor-debug.log` | path | Debug log file path. `$TMPDIR` is a portable temp dir — `/tmp/drop-monitor-debug.log` on Linux. |
| `SYSMON_STATS_INTERVAL_MS` | `850` | int (ms) | Interval between metrics samples (CPU/RAM/GPU/NET/DISK). |
| `SYSMON_POINTER_POLL_MS` | `80` | int (ms) | Hover polling interval; X11 `XQueryPointer` coordinates are the trusted source for open/close decisions. |
| `SYSMON_PEEK_PX` | `14` | int (px) | Visible width of the collapsed handle on the right edge. |
| `SYSMON_EDGE_MARGIN_PX` | `0` | int (px) | Gap between the panel and the screen edge. |
| `SYSMON_MONITOR` | `primary` | string | Target monitor: `primary`, `cursor`, or `index:N` (0-based). |
| `SYSMON_HIDE_GRACE_S` | `1.0` | float (s) | Delay after the mouse leaves the panel before it closes. |
| `SYSMON_REVEAL_DURATION_S` | `0.55` | float (s) | Reveal slide duration. |
| `SYSMON_HIDE_DURATION_S` | `0.50` | float (s) | Hide slide duration. |
| `SYSMON_REVEAL_COOLDOWN_S` | `0.3` | float (s) | Minimum time between a hide and the next reveal. |

Optional local config file: copy `.env.example` to `.env` (project) or
`~/.config/drop-monitor/drop-monitor.env` (user service/settings). Real
environment variables override file values.

## Worked examples

Set variables inline for a single run:

### Faster sampling

```bash
SYSMON_STATS_INTERVAL_MS=250 ./scripts/run.sh
```

### Different edge margin and handle width

```bash
SYSMON_EDGE_MARGIN_PX=8 SYSMON_PEEK_PX=20 ./scripts/run.sh
```

### Debug logging to a custom path

```bash
SYSMON_DEBUG=1 SYSMON_DEBUG_LOG=$HOME/drop-monitor.log ./scripts/run.sh
tail -n 120 ~/drop-monitor.log
```

### Slower hover close (more forgiving)

```bash
SYSMON_HIDE_GRACE_S=1.5 ./scripts/run.sh
```

### Force a specific GTK backend

```bash
SYSMON_GDK_BACKEND=x11 ./scripts/run.sh
# an existing GDK_BACKEND always wins over SYSMON_GDK_BACKEND
GDK_BACKEND=x11 ./scripts/run.sh
```

### Persist a setting

Export it in your shell profile or in the autostart entry
(`~/.config/autostart/drop-monitor.desktop`):

```ini
[Desktop Entry]
Type=Application
Name=Drop-Monitor
Exec=env SYSMON_STATS_INTERVAL_MS=400 /path/to/Drop-Monitor/scripts/run.sh
X-GNOME-Autostart-enabled=true
```

### About a "custom port"

Drop-Monitor is a local popup panel: it opens **no network sockets and
serves no port**, so there is nothing to configure there. The only
network-related knob is the Network gauge itself, which reports download and
upload rates on a fixed 0–100 MB/s scale (unit shown once at end of line).

## Roadmap: config file + settings UI

Planned, not implemented yet:

- A config file (e.g. `~/.config/drop-monitor/config.ini`) layered over the
  environment: file < environment < built-in defaults resolution is still
  under discussion.
- A small settings UI for the knobs in this table.

Until then, environment variables are the only supported mechanism, and the
table above is the complete list.

## Adding a new knob

To add a configuration option:

1. Add a field with a default to `Config` in
   `src/sysmon_panel/config.py` (keep it frozen — no mutable defaults):

   ```python
   @dataclass(frozen=True, slots=True)
   class Config:
       ...
       my_knob: int = 42
   ```

2. Read it in `Config.from_env()` using the matching parser
   (`_env_bool`, `_env_int`, `_env_float`, or a plain `env.get`), taking the
   default from a fresh `base = cls()` instance:

   ```python
   base = cls()
   return cls(
       ...
       my_knob=_env_int(env.get("SYSMON_MY_KNOB"), base.my_knob),
   )
   ```

3. Document it in the table above with its name, default, type and meaning.

4. Add a test in `tests/test_config.py` covering the default and an override.
   Run the suite with `python3 -m pytest` (pytest `pythonpath = ["src"]` is
   already configured in `pyproject.toml`).

Malformed values fall back to the default automatically — keep it that way so
a bad environment never prevents startup.

## See also

- [USAGE](./USAGE.md) — running the panel and the hover contract
- [INSTALL](./INSTALL.md) — installing and autostart
- [TROUBLESHOOTING](./TROUBLESHOOTING.md) — common problems
