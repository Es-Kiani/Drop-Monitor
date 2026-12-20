<div align="center">

# Drop-Monitor

**A minimal, edge-docked system monitor for Linux desktops**

Drop-Monitor sits quietly on the right edge of your screen as a thin handle.  
Hover it, and a clean dark panel slides out with live system stats.

`CPU` • `RAM` • `GPU` • `Network` • `Disk`

<br/>

![Platform](https://img.shields.io/badge/platform-Linux-1f6feb)
![UI](https://img.shields.io/badge/UI-GTK3-57d3c8)
![Python](https://img.shields.io/badge/python-3.10%2B-3776AB)
![License](https://img.shields.io/badge/license-MIT-ffc56d)
![Status](https://img.shields.io/badge/status-alpha-8aa7ff)

</div>

---

## ✨ What it is

Drop-Monitor is a lightweight desktop popup panel for quick resource monitoring.

Instead of a full dashboard window, it behaves like a subtle edge widget:

- hidden by default (only a slim handle is visible)
- reveals on hover
- hides automatically after you leave it
- stays out of your way while you work

## 🎯 Highlights

- **Edge-docked popup** on the right side of the screen
- **Smooth reveal/hide animation** (droplet-like slide feel)
- **Minimal dark UI** with circular gauges and clear colors
- **Live metrics**
  - CPU usage + core count
  - RAM usage + used/total
  - GPU usage + VRAM (when available)
  - Network upload/download speed (live)
  - Disk read/write activity (live)
- **Lightweight stack:** Python + GTK3 + Cairo + psutil
- **Linux-first** (tested on KDE; XWayland/X11 positioning path)

## 📸 UI behavior (current)

- Panel is flush to the right edge
- Thin handle stays visible when collapsed
- Hover over handle/panel to reveal
- Move mouse away to hide (default delay: **0.8s**)
- While mouse is over the panel, it stays open

> The current visual baseline is intentionally preserved while the project is still in active development.

## 🧩 Requirements

### System
- Linux desktop session
- Python **3.10+**
- GTK3 / PyGObject
- `psutil`
- (Optional, for NVIDIA GPU stats) `nvidia-smi`

### Python / GTK packages
- `PyGObject>=3.42`
- `psutil>=5.9`

## 📦 Installation

### Option A — Run from source (recommended for now)

#### 1) Install system dependencies

**Debian / Ubuntu**
```bash
sudo apt install python3 python3-gi python3-psutil gir1.2-gtk-3.0
```

**Fedora**
```bash
sudo dnf install python3 python3-gobject python3-psutil gtk3
```

**Arch Linux**
```bash
sudo pacman -S python python-gobject python-psutil gtk3
```

#### 2) Clone the repository

```bash
git clone https://github.com/Es-Kiani/Drop-Monitor.git
cd Drop-Monitor
```

#### 3) Run

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

### Option B — Editable install (dev)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
drop-monitor
```

> Note: PyGObject/GTK bindings are usually provided by system packages on Linux distros.

## 🚀 Usage

### Start the panel

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

### Stop the panel

Press `Ctrl+C` in the terminal where it is running, or close the process:

```bash
pkill -f "python3 -m sysmon_panel"
```

### Desktop behavior

- Move mouse to the **right screen edge** (handle area) → panel opens
- Keep mouse on panel → panel stays open
- Move mouse out of panel → panel hides after **0.8 seconds**

## ⚙️ Configuration

Drop-Monitor currently uses environment variables for runtime tuning (no config file yet).

> For full usage examples and debug steps, see [`docs/USAGE.md`](./docs/USAGE.md) and [`docs/HELP.md`](./docs/HELP.md).

| Variable | Default | Description |
|---|---:|---|
| `SYSMON_GDK_BACKEND` | `x11` | GTK backend. `x11` is recommended for reliable edge positioning (works on XWayland too). |
| `SYSMON_DEBUG` | `0` | Enable debug logs (`1` to enable). |
| `SYSMON_DEBUG_LOG` | `/tmp/sysmon-panel-debug.log` | Debug log file path. |

Example:

```bash
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

## 🛠️ Troubleshooting

### Panel does not appear / no GUI
Run inside a graphical desktop session.

### Wayland positioning issues
Native Wayland does not allow client-side absolute window positioning.  
Use the default X11/XWayland backend:

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

### GPU shows `N/A`
- NVIDIA: make sure `nvidia-smi` is installed and working
- AMD: sysfs GPU stats may not be exposed on all systems
- Some hybrid GPU setups may need extra platform-specific handling (planned improvement)

### Hover debug

```bash
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
# in another terminal:
tail -n 120 /tmp/sysmon-panel-debug.log
```

## 🧱 Project structure

```text
.
├── LICENSE
├── README.md
├── pyproject.toml
├── docs/
│   ├── INSTALL.md
│   ├── USAGE.md
│   └── TROUBLESHOOTING.md
└── src/
    └── sysmon_panel/
        ├── app.py            # App bootstrap / GTK startup
        ├── config.py         # Runtime config (defaults)
        ├── logging_utils.py  # Optional debug logger
        ├── sensors.py        # CPU/RAM/GPU/NET/DISK sampling
        ├── theme.py          # Colors and visual tokens
        └── ui/
            ├── cairo_utils.py
            ├── gauges.py
            └── panel.py      # Main panel window + hover/animation logic
```

## 📚 Docs

- [Quick Help](./docs/HELP.md)
- [Install Guide](./docs/INSTALL.md)
- [Usage Guide](./docs/USAGE.md)
- [Troubleshooting](./docs/TROUBLESHOOTING.md)
- [راهنمای فارسی](./docs/HELP_FA.md)

## 🗺️ Roadmap

- [ ] Config file (colors, margins, refresh rate, metrics)
- [ ] Autostart `.desktop` entry
- [ ] Packaging for major distros
- [ ] Better native Wayland strategy (KDE Plasma plasmoid / layer-shell path)
- [ ] More sensors/modules (temps, battery, per-core, process summary, etc.)
- [ ] Settings UI

## 🤝 Contributing

Contributions are welcome (bug reports, testing on different DEs/compositors, packaging help, docs).

If you open an issue, please include:
- distro + desktop environment (KDE/GNOME/etc.)
- session type (X11 / Wayland)
- GPU vendor/model
- logs from `SYSMON_DEBUG=1` (if relevant)

## 📄 License

This project is licensed under the **MIT License**.  
See [LICENSE](./LICENSE) for details.
