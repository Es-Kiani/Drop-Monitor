# Architecture

Contributor guide to how Drop-Monitor is put together. For running it, see
[INSTALL](./INSTALL.md) and [USAGE](./USAGE.md); for failure modes, see
[TROUBLESHOOTING](./TROUBLESHOOTING.md).

## 1) Design goals

1. **Small.** One package, ~a dozen modules, no framework beyond GTK3 itself.
2. **Dependency-light.** Python 3.10+, PyGObject (GTK3), Cairo, psutil. GPU stats go
   through `nvidia-smi` or sysfs — no extra Python libraries.
3. **Testable hover logic.** The open/close decision is pure Python
   (`ui/hover.py`): no GTK, no timers, no I/O, injectable clock — so it can be unit
   tested without a display.
4. **Fixed visual/behavior baseline.** Thin handle on the **right** screen edge, dark
   minimal panel, vertical stack of `HH:MM:SS` clock + CPU/RAM/GPU/Network/Disk
   gauges. The look and the hover contract are deliberately *not* open for changes
   while the project is in alpha.

## 2) Repository layout

```text
Drop-Monitor/
├── README.md                     # project overview, screenshots, quick start
├── LICENSE                       # MIT
├── Makefile                      # developer commands: run, dev, test, lint, typecheck
├── pyproject.toml                # packaging; console script `drop-monitor`
├── docs/                         # this documentation
│   ├── HELP.md                   #   quick help (English)
│   ├── HELP_FA.md                #   quick help (Persian)
│   ├── INSTALL.md                #   distro dependencies + installer flags
│   ├── USAGE.md                  #   run/interaction/env-var reference
│   ├── TROUBLESHOOTING.md        #   symptom → cause → fix
│   └── ARCHITECTURE.md           #   this file
├── scripts/
│   ├── run.sh                    # run the panel from the source tree
│   ├── dev.sh                    # run with SYSMON_DEBUG=1 and tail the log
│   └── install.sh                # deps / launcher / autostart / uninstall
├── contrib/                      # optional community extras (not imported at runtime)
├── src/sysmon_panel/             # the package
│   ├── __main__.py               # `python3 -m sysmon_panel`
│   ├── __init__.py               # package metadata
│   ├── app.py                    # entrypoint: backend selection, CSS, Gtk.init_check, main loop
│   ├── config.py                 # frozen `Config` dataclass + `Config.from_env()`
│   ├── platform_compat.py        # OS/backend/display/session helpers
│   ├── logging_utils.py          # opt-in `DebugLogger` (file only when SYSMON_DEBUG is on)
│   ├── sensors.py                # `SystemSampler`: CPU/RAM/GPU/network/disk sampling
│   ├── theme.py                  # color tokens (BG, BORDER, per-metric accents)
│   └── ui/
│       ├── __init__.py           # lazy gauges import so hover/cairo_utils test without GTK
│       ├── panel.py              # `SysmonPanel(Gtk.Window)`: widgets, positioning, animation
│       ├── hover.py              # `HoverController`: pure open/close decision logic
│       ├── pointer.py            # `PointerQuery` → `PointerPosition` (Xlib first, GDK fallback)
│       ├── gauges.py             # `CircleGauge` / `NetGauge` Cairo widgets
│       └── cairo_utils.py        # `hex_to_rgba()`, `draw_center_text()`, `draw_icon()`
└── tests/                        # pytest suite (47 tests)
    ├── test_hover.py             #   hover state machine + trust rules
    ├── test_config.py            #   defaults and env overrides
    └── test_platform.py          #   backend/session detection helpers
```

## 3) Module responsibilities

| Module | Responsibility | Depends on GTK? |
|---|---|---|
| `app.py` | Chooses the GTK backend **before** GTK is imported, installs minimal CSS, checks `Gtk.init_check`, runs `Gtk.main()` | yes (late import) |
| `config.py` | Frozen `@dataclass Config` + `Config.from_env()`; defaults are the locked baseline | no |
| `platform_compat.py` | `host_os()`, `configure_gdk_backend()`, `default_debug_log_path()`, `has_display()`, `session_type()`, `wants_override_redirect()` | no |
| `logging_utils.py` | `DebugLogger`: writes a file only when `SYSMON_DEBUG` is on; logging never breaks the panel | no |
| `sensors.py` | `SystemSampler.sample_cpu/memory/gpu/network_and_disk`; all system I/O lives here | no |
| `theme.py` | Color tokens: BG `#0b1214`, BORDER `#1a2d31`, accent per metric | no |
| `ui/panel.py` | `SysmonPanel(Gtk.Window)`: widget tree, right-edge positioning, slide animation, wiring pointer samples into the hover controller | yes |
| `ui/hover.py` | `HoverController`: "should the panel be open?" from pointer samples; `hold_until()`, `reveal_allowed()`, `note_hide()`, `note_motion_inside()`, `reset()` | no |
| `ui/pointer.py` | `PointerQuery.query()` → `PointerPosition(x, y, source, trusted)`; Xlib `XQueryPointer` via ctypes with a long-lived display connection, GDK seat fallback | GDK (fallback only) |
| `ui/gauges.py` | `CircleGauge` / `NetGauge` custom Cairo widgets with per-frame smoothing (`gauge_ease`, `gauge_snap`) | yes |
| `ui/cairo_utils.py` | `hex_to_rgba()`, `draw_center_text()` (auto-shrinks with ellipsis), `draw_icon()` | no |

## 4) Runtime data flow

Two independent flows share the single GTK main loop.

### Flow A — pointer → hover decision → slide

```text
GLib.timeout_add(80 ms)
  → SysmonPanel._poll_pointer()
      → PointerQuery.query()            # Xlib XQueryPointer (trusted) or GDK seat (untrusted)
      → PointerSample(x, y, source, inside, trusted, timestamp)
      → HoverController.update(sample)  # pure logic → bool: should the panel be open?
      → SysmonPanel._sync_animation(should_open)
          → reveal_allowed() cooldown guard
          → _begin_reveal() / _begin_hide()   # starts a slide, never reverses one
  → GLib.timeout_add(16 ms) → _animate_tick()  # eases current_x, calls window.move()
```

GTK enter/leave/motion handlers exist only to trigger an **immediate** extra poll;
**polling is authoritative**. A synthetic or stale event can never change the
outcome on its own.

### Flow B — system stats → gauges → pixels

```text
GLib.timeout_add(850 ms)
  → SysmonPanel._refresh_stats()
      → SystemSampler.sample_cpu() / sample_memory() / sample_gpu()
        / sample_network_and_disk()
      → gauge.set_data(...)            # target values pushed into the widgets
  → GLib.timeout_add(16 ms) → _animate_tick()
      → gauge.animate_step()           # per-frame smoothing (gauge_ease / gauge_snap)
      → Gtk draw → Cairo render        # CircleGauge / NetGauge draw themselves
```

GPU resolution order: `nvidia-smi` → AMD sysfs (`gpu_busy_percent`) → unavailable
(`N/A`). Network and disk rates are computed from counter deltas and mapped to
fixed gauge scales (net 0–100 MB/s, disk 0–200 MB/s). Units are fixed in
`sensors.py` (MB/s for rates, GB for memory) and rendered once at the end of
each line (two spaces before the unit); RAM ceiling is the real total rounded
up to a power of two.

## 5) Threading and timing model

- **One thread: the GTK main loop.** No worker threads, no asyncio.
- **Three `GLib.timeout_add` timers**, all registered in `ui/panel.py`:

  | Timer | Interval | Callback | Purpose |
  |---|---|---|---|
  | pointer poll | 80 ms (`SYSMON_POINTER_POLL_MS`) | `_poll_pointer` | authoritative hover decision |
  | animation frame | 16 ms (`frame_interval_ms`) | `_animate_tick` | slide easing + gauge smoothing |
  | stats sample | 850 ms (`SYSMON_STATS_INTERVAL_MS`) | `_refresh_stats` | CPU/RAM/GPU/net/disk readings |

  The intervals come from `Config` (`pointer_poll_ms`, `frame_interval_ms`,
  `stats_interval_ms`); the pointer and stats intervals are overridable through the
  environment, the frame interval is fixed.

- **All I/O is short-lived**: a `nvidia-smi` subprocess call, `psutil` reads, small
  sysfs/counter reads. Nothing blocks for long, so nothing needs a background thread.
- Failures inside a timer callback are caught and logged; a timer returning `True`
  keeps running, so a transient error never kills the loop.

## 6) Hover state model (plain language)

`HoverController` keeps exactly one anchor: **"last time we had credible evidence
that the pointer was inside the panel."** The panel is open while that anchor is
younger than the grace period (`hide_grace_s`, default **0.8 s**).

Three trust rules:

1. **Trusted coordinates refresh the anchor on every sample.**
   X11 `XQueryPointer` readings are fresh by construction (`trusted=True`), so with
   the mouse on the panel the anchor keeps being refreshed and the panel stays open
   indefinitely — moving or not.
2. **Untrusted coordinates do not refresh the anchor once a trusted source has been
   seen.** The GDK fallback reports `trusted=False`; frozen GDK coordinates claiming
   "inside" therefore cannot pin the panel open past the 0.8 s grace period. This
   asymmetry is the fix for the old "panel never closes" bug.
3. **Untrusted coordinates refresh the anchor only when no trusted source has ever
   been available** (e.g. a pure-Wayland session). Without this rule, hover would not
   work at all when X11 is absent. GTK motion events follow the same rule through
   `note_motion_inside()`.

Supporting transitions: `hold_until()` keeps the panel open during the intro
animation, `reveal_allowed()` enforces the 0.3 s reveal cooldown after a hide,
`note_hide()` records the hide, `reset()` forgets all history when the panel is
repositioned.

Decisions are one-way per slide: **a running animation is never reversed**, the next
poll just corrects the target — that is what prevents jitter.

## 7) Why this window type

The panel is an **override-redirect, no-focus, skip-taskbar, sticky** window:

- **override-redirect** — bypasses normal window-manager placement, so the panel can
  sit at an exact right-edge coordinate and slide pixel by pixel without the WM
  fighting it (`wants_override_redirect()`; not forced on Windows).
- **no-focus** (`set_accept_focus(False)`) — hovering must never steal keyboard focus
  from the application you are using.
- **skip-taskbar** — it is a widget, not an app; it stays out of the taskbar/pager.
- **sticky** — it remains on the same edge across all workspaces/spaces.

On Wayland none of this is client-controllable, which is why the default backend is
`GDK_BACKEND=x11` (XWayland): native Wayland forbids client-side absolute
positioning.

## 8) Extension points

- **Add a new gauge:** subclass or reuse `CircleGauge`/`NetGauge` in
  `ui/gauges.py`, add a theme accent in `theme.py`, instantiate it in the
  `SysmonPanel` widget tree (`ui/panel.py`), push data in `_refresh_stats()`, and
  append it to the `self.gauges` list so `_animate_tick()` smooths it.
- **Add a new metric:** add a `sample_*()` method to `SystemSampler` in `sensors.py`
  returning a small frozen sample dataclass (keep all I/O there), then wire it into
  `_refresh_stats()`. Keep it cheap: it runs on the main loop every 850 ms.
- **Add a config knob:** add a field with its default to the frozen `Config` in
  `config.py`, read it in `Config.from_env()` (malformed values must fall back to the
  default), and consume it from the panel/sampler. Document it in
  [USAGE](./USAGE.md). Visual defaults belong to the locked baseline — new knobs
  should change *behavior*, not the look.

## 9) Testing strategy

```bash
python3 -m pytest          # 47 tests in tests/
make lint                   # ruff  (pip install ruff)
make typecheck              # pyright (pip install pyright)
```

- **Pure-logic modules are tested without a display.** `ui/__init__.py` imports
  `gauges` lazily, so `hover` and `cairo_utils` can be imported and tested on a
  headless machine — no X server, no GTK init.
- `tests/test_hover.py` drives `HoverController` with an injected clock and covers
  the three trust rules, the 0.8 s grace period and the reveal cooldown.
- `tests/test_config.py` locks the baseline defaults and env overrides;
  `tests/test_platform.py` covers backend/session detection.
- Anything that needs a real window (positioning, animation, Cairo rendering) is
  covered manually — see [TROUBLESHOOTING](./TROUBLESHOOTING.md) §4 for the debug-log
  procedure.

More docs: [INSTALL](./INSTALL.md) · [USAGE](./USAGE.md) · [HELP](./HELP.md) ·
[HELP_FA](./HELP_FA.md)
