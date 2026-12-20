# Installation Guide

This guide covers the safest way to run Drop-Monitor while it is still in development.

## 1) System requirements

- Linux desktop session (KDE/GNOME/Xfce/etc.)
- Python **3.10+**
- GTK3 + PyGObject
- `psutil`
- Optional (NVIDIA GPU stats): `nvidia-smi`

## 2) Install dependencies

### Debian / Ubuntu / Linux Mint
```bash
sudo apt update
sudo apt install python3 python3-gi python3-psutil gir1.2-gtk-3.0
```

### Fedora
```bash
sudo dnf install python3 python3-gobject python3-psutil gtk3
```

### Arch Linux / Manjaro
```bash
sudo pacman -S python python-gobject python-psutil gtk3
```

### openSUSE (Tumbleweed/Leap)
```bash
sudo zypper install python3 python3-gobject python3-gobject-Gdk typelib-1_0-Gtk-3_0 python3-psutil
```

> Package names can vary slightly by distro/release.

## 3) Get the source

```bash
git clone https://github.com/Es-Kiani/Drop-Monitor.git
cd Drop-Monitor
```

## 4) Run (no system install)

```bash
PYTHONPATH=src python3 -m sysmon_panel
```

This is the recommended method during development.

## 5) Optional: editable install (developer mode)

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
pip install -e .
drop-monitor
```

### Notes
- GTK/PyGObject is usually best installed from your distro packages (not pip).
- If `pip install -e .` fails because of PyGObject build deps, use Option 4 (run from source).

## 6) Verify it works

When running, you should see:
- a thin handle on the right edge of the screen
- panel slides out on hover
- panel hides after mouse leaves

If not, see [`TROUBLESHOOTING.md`](./TROUBLESHOOTING.md).
