<div align="center">

# Drop-Monitor

**A minimal, edge-docked system monitor for Linux desktops**

Drop-Monitor sits quietly on the right edge of your screen as a thin handle.
Hover it, and a clean dark panel slides out with live system stats — then
fades back out of the way the moment you leave.

`CPU` • `RAM` • `GPU` • `Network` • `Disk`

<br/>

![Platform](https://img.shields.io/badge/platform-Linux-1f6feb)
![UI](https://img.shields.io/badge/UI-GTK3-57d3c8)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![License](https://img.shields.io/badge/license-MIT-ffc56d)
![Status](https://img.shields.io/badge/status-alpha-8aa7ff)

[Installation](#-installation) ·
[Usage](#-usage) ·
[Configuration](#%EF%B8%8F-configuration) ·
[Architecture](./docs/ARCHITECTURE.md) ·
[راهنمای فارسی](./README_FA.md)

</div>

---

## Table of contents

- [What it is](#-what-it-is)
- [Highlights](#-highlights)
- [UI behavior](#-ui-behavior)
- [Metrics](#-metrics)
- [Requirements](#-requirements)
- [Installation](#-installation)
- [Usage](#-usage)
- [Configuration](#%EF%B8%8F-configuration)
- [Troubleshooting](#%EF%B8%8F-troubleshooting)
- [Project structure](#-project-structure)
- [Architecture](#-architecture)
- [Development](#-development)
- [Roadmap](#-roadmap)
- [Contributing](#-contributing)
- [License](#-license)

## ✨ What it is

Most system monitors are either a permanent chunk of screen real estate or a
full dashboard window you have to open. Drop-Monitor takes a third route: a
**popup that lives on the edge of the screen**.

- **Hidden by default** — only a slim handle is visible on the right edge.
- **Reveals on hover** — slide over the handle and the panel comes out.
- **Stays while you look** — as long as the pointer is on the panel, it stays
  open. No timers, no twitching.
- **Leaves when you do** — 0.8 s after the pointer leaves, it slides back.

It is deliberately small: one window, five gauges, no configuration file, no
daemon, no tray icon.

## 🎯 Highlights

- **Edge-docked popup** flush against the right edge of the active monitor.
- **Smooth droplet-like slide** animation in both directions.
- **Fixed, minimal dark UI** — black background, one accent colour per metric,
  circular gauges, clock on top.
- **Live metrics** sampled on a single timer: CPU, RAM, GPU, network, disk.
- **Trustworthy hover** — open/close decisions come from X11 pointer
  coordinates polled every 80 ms, so frozen or synthetic GTK events cannot
  trap the panel open or shut it early.
- **Lightweight stack** — Python + GTK3 + Cairo + `psutil`. No Qt, no Electron,
  no background service.
- **Testable core** — the hover policy is pure logic with 47 unit tests that
  run without a display.
- **Cross-distro installer** — Debian, Fedora, Arch, openSUSE and Alpine from
  a single script, plus packaging recipes.

## 📸 UI behavior

| State | What you see |
|---|---|
| Collapsed (default) | A thin vertical handle on the right edge |
| Hovering the handle/panel | Panel slides out to the left |
| Pointer on the panel | Stays open indefinitely |
| Pointer left the panel | Slides back after **0.8 s** |

Details:

- Panel is flush to the right edge; left corners are rounded.
- Clock format is `HH:MM:SS` (no title bar, no close button).
- Gauges are stacked vertically below the clock.
- The visual baseline is **locked** while the project is in development —
  colours, spacing and layout are not user-configurable yet.

> The current visual baseline is intentionally preserved while the project is
> still in active development.

## 📊 Metrics

| Gauge | Shows | Source |
|---|---|---|
| **CPU** | Usage % + logical core count | `psutil.cpu_percent()` / `cpu_count()` |
| **RAM** | Usage % + `used/standard ceiling` | `psutil.virtual_memory()` |
| **GPU** | Usage % + `used/total` VRAM, or `N/A` | `nvidia-smi`, then AMD sysfs |
| **Network** | `↓`/`↑` rates (split gauge) | `psutil.net_io_counters()` delta, 0–100 MB/s scale |
| **Disk** | `R`/`W` rates + activity | `psutil.disk_io_counters()` delta, 0–200 MB/s scale |

Notes:

- **Fixed units, written once per line.** Network and disk are always `MB/s`
  (two decimals, e.g. `12.40  MB/s`), GPU and RAM are always `GB` (GPU
  `used/total  GB` two decimals, e.g. `0.02/6.00  GB`; RAM `used/ceiling  GB`
  one decimal, e.g. `19.4/32.0  GB`). The unit appears once at the end of the
  line (two spaces before it); unit logic lives only in `sensors.py`.
- **Standard RAM ceiling.** The ceiling is the *real* total rounded up to the
  next power of two: a 32 GB kit that exposes ~31.4 GiB after firmware
  reservations still shows `32.0` ceiling (never an odd `31.x`), and the
  ceiling follows the machine by itself after an upgrade or downgrade —
  nothing is hard-coded.
- **Fixed gauge scales.** Network fills 0–100 MB/s and disk 0–200 MB/s, so a
  given number always maps to the same arc.
- **GPU**: NVIDIA is read through `nvidia-smi`; AMD falls back to
  `/sys/class/drm/card*/device/gpu_busy_percent` (+ VRAM when exposed). If
  neither works the gauge shows `N/A` and the panel keeps running.
- **Gauge-style fill.** Every arc — including the split network gauge —
  grows from 12 o'clock toward 6 o'clock with a round cap, so values read as
  a gauge filling a circular tube.

## 🧩 Requirements

### System

- A Linux desktop session (KDE, GNOME, Xfce, …)
- Python **3.10+**
- GTK3 + PyGObject
- `psutil` + `pycairo`
- `libX11` (for reliable pointer queries and edge positioning)
- *Optional* — `nvidia-smi` for NVIDIA GPU statistics

### Also runs (experimentally) on

- **macOS** via Homebrew GTK — see [`docs/INSTALL.md`](./docs/INSTALL.md)
- **Windows** via MSYS2 GTK — see [`docs/INSTALL.md`](./docs/INSTALL.md)

Both are untested in daily use; Linux is the supported platform.

## 📦 Installation

### Option A — Run from source (recommended, no install)

**1. Install system dependencies**

Debian / Ubuntu / Linux Mint:
```bash
sudo apt update
sudo apt install python3 python3-gi python3-psutil python3-gi-cairo \
                 gir1.2-gtk-3.0 libx11-6 git
```

Fedora:
```bash
sudo dnf install -y python3 python3-gobject python3-psutil \
                    python3-gobject-gdk gtk3 libX11 git
```

Arch Linux / Manjaro:
```bash
sudo pacman -S --needed python python-gobject python-psutil gtk3 libx11 git
```

openSUSE:
```bash
sudo zypper install python3 python3-gobject python3-gobject-Gdk \
                     python3-psutil typelib-1_0-Gtk-3_0 libX11 git
```

Alpine:
```bash
sudo apk add python3 py3-gobject py3-psutil gtk+3.0 libx11 git
```

**2. Clone and run**

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
PYTHONPATH=src python3 -m sysmon_panel
```

Or use the wrapper: `./scripts/run.sh`

### Option B — One command installer

```bash
./scripts/install.sh              # deps + desktop launcher
./scripts/install.sh --help       # all flags
```

The installer detects your distribution, installs dependencies, and drops a
launcher into `$XDG_DATA_HOME/applications/`. Add `--autostart` to start the
panel on login, `--pip` for a user-level `pip install`, and `--uninstall` to
remove everything it added. It never touches system directories on its own.

### Option C — Editable install (development)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e ".[dev]"
drop-monitor
```

> **Note:** PyGObject/GTK bindings are best provided by your distro's
> packages rather than pip. If `pip install -e .` fails on PyGObject build
> dependencies, use Option A.

### Distro packaging

Ready-made recipes live in [`contrib/packaging/`](./contrib/packaging/README.md)
(Arch `PKGBUILD`, RPM spec, plus Debian/Alpine/Flatpak/Nix notes).

## 🚀 Usage

### Start

```bash
PYTHONPATH=src python3 -m sysmon_panel   # from source
./scripts/run.sh                         # wrapper
drop-monitor                             # after an editable/pip install
make run                                 # Makefile shortcut
```

### Stop

Press `Ctrl+C` in the terminal where it runs, or:

```bash
pkill -f "python3 -m sysmon_panel"
```

### Restart quickly

```bash
pkill -f "python3 -m sysmon_panel" 2>/dev/null
PYTHONPATH=src python3 -m sysmon_panel
```

### Debug run (follows the log)

```bash
./scripts/dev.sh          # debug on + tail the log
./scripts/dev.sh --no-tail
make dev
```

### Desktop behavior

1. Move the mouse to the **right screen edge** (the handle area) → panel opens.
2. Keep the mouse on the panel → it stays open, however long you sit there.
3. Move the mouse out of the panel → it hides after **0.8 seconds**.

## ⚙️ Configuration

Drop-Monitor has **no config file yet** — everything is tuned through
environment variables. Malformed values silently fall back to the defaults,
so a typo can never stop the panel from starting.

| Variable | Default | Description |
|---|---:|---|
| `SYSMON_GDK_BACKEND` | `x11` | GTK backend. Applied only if `GDK_BACKEND` is not already set; nothing is forced on non-Linux. |
| `SYSMON_DEBUG` | off | `1`/`true`/`yes`/`on` enables debug logging. |
| `SYSMON_DEBUG_LOG` | `$TMPDIR/drop-monitor-debug.log` | Debug log path (portable temp dir). |
| `SYSMON_STATS_INTERVAL_MS` | `850` | Metrics sampling interval. |
| `SYSMON_POINTER_POLL_MS` | `80` | Hover polling interval. |
| `SYSMON_PEEK_PX` | `14` | Visible width of the collapsed handle. |
| `SYSMON_EDGE_MARGIN_PX` | `0` | Gap between the panel and the screen edge. |
| `SYSMON_HIDE_GRACE_S` | `0.8` | Delay after the pointer leaves before closing. |
| `SYSMON_REVEAL_COOLDOWN_S` | `0.3` | Minimum time between a hide and the next reveal. |

Example:

```bash
SYSMON_DEBUG=1 SYSMON_HIDE_GRACE_S=1.2 PYTHONPATH=src python3 -m sysmon_panel
```

Full reference: [`docs/CONFIG.md`](./docs/CONFIG.md).

## 🛠️ Troubleshooting

### Panel does not start / no GUI

Run inside a graphical session, then verify the Python side:

```bash
python3 -c "import gi, psutil, cairo; print('ok')"
```

### Wayland positioning issues

Native Wayland does not allow client-side absolute window positioning, so
Drop-Monitor defaults to the X11 backend (XWayland on Wayland sessions):

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

### GPU shows `N/A`

- NVIDIA: make sure `nvidia-smi` is installed and works.
- AMD: sysfs GPU stats are not exposed on all systems.
- Hybrid GPU setups may need extra platform handling (planned).

### Panel does not close (or does not open)

Capture a debug log and share it with your distro/session details:

```bash
./scripts/dev.sh
# in another terminal
tail -n 120 /tmp/drop-monitor-debug.log
```

A healthy log shows `src=x11 trusted=True` on each poll and a `hide now`
line roughly 0.8 s after you move the mouse away.

Full guide: [`docs/TROUBLESHOOTING.md`](./docs/TROUBLESHOOTING.md).

## 🧱 Project structure

```text
Drop-Monitor/
├── LICENSE
├── README.md
├── README_FA.md
├── CHANGELOG.md
├── CONTRIBUTING.md
├── Makefile
├── pyproject.toml
├── scripts/
│   ├── install.sh          # cross-distro installer
│   ├── run.sh              # run from source
│   └── dev.sh              # run with debug logging + log tail
├── contrib/
│   ├── desktop/            # application launcher (.desktop)
│   ├── autostart/          # start-on-login entry (.desktop)
│   └── packaging/          # PKGBUILD, RPM spec, packaging notes
├── docs/
│   ├── ARCHITECTURE.md     # how the code is put together
│   ├── CONFIG.md           # environment-variable reference
│   ├── HELP.md / HELP_FA.md
│   ├── INSTALL.md
│   ├── TROUBLESHOOTING.md
│   └── USAGE.md
├── src/sysmon_panel/
│   ├── __main__.py         # python -m sysmon_panel
│   ├── app.py              # bootstrap: backend choice, CSS, main loop
│   ├── config.py           # frozen Config + Config.from_env()
│   ├── platform_compat.py  # OS detection, backend, portable temp paths
│   ├── logging_utils.py    # opt-in debug file logger
│   ├── sensors.py          # CPU/RAM/GPU/NET/DISK sampling
│   ├── theme.py            # colour tokens (locked visual baseline)
│   └── ui/
│       ├── panel.py        # GTK window, positioning, slide animation
│       ├── hover.py        # HoverController (pure hover policy)
│       ├── pointer.py      # PointerQuery (X11 + GDK fallback)
│       ├── gauges.py       # CircleGauge, NetGauge
│       └── cairo_utils.py  # drawing helpers
└── tests/
    ├── test_config.py      # defaults + env parsing
    ├── test_hover.py       # the hover contract, display-free
    └── test_platform.py    # formatting + platform helpers
```

## 🏗️ Architecture

In one paragraph: a single GTK main loop runs three timers — pointer polling
(80 ms), animation frames (16 ms) and metric sampling (850 ms). Each pointer
tick reads the cursor through `PointerQuery` (X11 first, GDK as fallback),
wraps it in a `PointerSample`, and hands it to `HoverController`, which
returns a plain *should the panel be open?* answer. `SysmonPanel` converts
that answer into a slide animation, and never reverses a running slide.
Metrics flow the other way: `SystemSampler` → gauges → Cairo.

The important design decision is **trust**: only X11 coordinates count as
authoritative, so stale GDK coordinates can neither keep the panel open
forever nor shut it while the mouse is genuinely on it.

Details: [`docs/ARCHITECTURE.md`](./docs/ARCHITECTURE.md).

## 🧪 Development

```bash
make help          # list all targets
make run           # start the panel
make dev           # start with debug logging + log tail
make test          # run the unit tests (47, no display needed)
make lint          # ruff          (pip install ruff)
make typecheck     # pyright       (pip install pyright)
make dist          # build sdist + wheel
make clean         # remove build artifacts
```

Project conventions:

- **Visual baseline is locked.** Do not change colours, spacing or layout
  without an explicit decision.
- **Hover logic stays pure.** `ui/hover.py` must not import GTK or GLib —
  that is what makes it testable.
- **Polling is authoritative.** GTK pointer events only *accelerate* a poll;
  they never decide the outcome alone.
- **Fail soft.** Sensors, logging and pointer queries must degrade (return
  `N/A`, skip, fall back) rather than raise.

## 🗺️ Roadmap

- [ ] Config file (colors, margins, refresh rate, metrics) + settings UI
- [ ] Autostart `.desktop` entry installer flag (`--autostart` already exists)
- [ ] Packaging for major distros (Arch/RPM recipes exist; Debian, Flatpak, Nix)
- [ ] Native Wayland strategy (KDE plasmoid / layer-shell path)
- [ ] More sensors: temperatures, battery, per-core CPU, top processes
- [ ] Multi-monitor selection / position choice (right/left/top/bottom)
- [ ] Windows and macOS polish beyond "it starts"

## 🤝 Contributing

Contributions are welcome — bug reports, testing on other desktops and
compositors, packaging, and docs. See
[`CONTRIBUTING.md`](./CONTRIBUTING.md) for the workflow.

When opening an issue, please include:

- distro + desktop environment (KDE / GNOME / Xfce / …)
- session type (X11 / Wayland) and whether XWayland is in use
- GPU vendor/model
- Python and GTK versions
- a debug log from `SYSMON_DEBUG=1` if the issue involves hover or rendering

## 📄 License

This project is licensed under the **MIT License**.
See [LICENSE](./LICENSE) for details.
