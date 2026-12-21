# Installation

Drop-Monitor is a minimal, edge-docked system resource popup panel for Linux
desktops. It is **alpha software, still in development and not yet ready for
public release**. Nothing is installed on your system unless you explicitly run
an install command (see [No system install by default](#no-system-install-by-default)).

- License: MIT
- Repository: <https://github.com/drop-monitor/drop-monitor>

## System requirements

| Requirement | Notes |
|---|---|
| Python | 3.10 or newer |
| GTK | GTK 3 via PyGObject (`python3-gi`, `gir1.2-gtk-3.0`) |
| Cairo | `python3-gi-cairo` (usually pulled in with PyGObject) |
| psutil | `python3-psutil` |
| X11 | `libx11-6` — trusted pointer coordinates via `XQueryPointer` |
| NVIDIA GPU stats (optional) | `nvidia-smi` must be on `PATH`; otherwise GPU shows `N/A` or falls back to AMD sysfs |

## System dependencies

Replace `git` with anything already installed; you only need it to clone the
repository.

### Debian / Ubuntu / Linux Mint

```bash
sudo apt update && sudo apt install python3 python3-gi python3-psutil python3-gi-cairo gir1.2-gtk-3.0 libx11-6 git
```

### Fedora

```bash
sudo dnf install -y python3 python3-gobject python3-psutil python3-gobject-gdk gtk3 libX11 git
```

### Arch / Manjaro

```bash
sudo pacman -S --needed python python-gobject python-psutil gtk3 libx11 git
```

### openSUSE

```bash
sudo zypper install python3 python3-gobject python3-gobject-Gdk python3-psutil typelib-1_0-Gtk-3_0 libX11 git
```

### Alpine

```bash
sudo apk add python3 py3-gobject py3-psutil gtk+3.0 libx11 git
```

### NVIDIA GPU stats (optional)

```bash
nvidia-smi --version   # must be on PATH for GPU % / VRAM readings
```

Without it, the GPU gauge reports `N/A` (AMD GPUs use a sysfs fallback).

## Three ways to run

### 1. From source (no installation at all)

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
PYTHONPATH=src python3 -m sysmon_panel
```

or simply:

```bash
./scripts/run.sh
```

### 2. `scripts/install.sh` (cross-distro installer)

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
./scripts/install.sh
```

The installer detects your distribution, installs the system dependencies
above, and creates desktop integration files. See
[Installer flags](#installer-flags) for what each flag does and where files go.

### 3. Editable / pip install

```bash
pip install --user -e .       # editable install (or: pip install --user .)
drop-monitor                  # run via the console script
```

Editable installs need `git` (for the backend used by pip) and the system
dependencies from the table above.

## Installer flags

| Flag | Effect |
|---|---|
| `--deps-only` | Install only the system dependencies; skip the launcher |
| `--no-deps` | Skip dependency installation (assumes deps are present) |
| `--no-launcher` | Skip creating the desktop launcher file |
| `--autostart` | Also install the autostart entry (start at login) |
| `--pip` | Also run `pip install --user .` and provide the `drop-monitor` command |
| `--uninstall` | Remove the entries this script added |
| `--help` | Show usage |

Combined examples:

```bash
./scripts/install.sh --no-deps --autostart  # launcher + autostart, no packages
./scripts/install.sh --pip --autostart      # full setup including pip command
```

### What gets installed where

| Item | Source | Destination |
|---|---|---|
| Launcher | `contrib/desktop/drop-monitor.desktop` | `$XDG_DATA_HOME/applications/drop-monitor.desktop` (default `~/.local/share/applications/drop-monitor.desktop`) |
| Autostart | `contrib/autostart/drop-monitor.desktop` | `$XDG_CONFIG_HOME/autostart/drop-monitor.desktop` (default `~/.config/autostart/drop-monitor.desktop`) |
| Console script | `pyproject.toml` (`--pip` only) | Python user base (`~/.local/bin/drop-monitor` on most distros) |

Both `.desktop` files contain the placeholder `@PROJECT_ROOT@`, which the
installer substitutes with the absolute path of your checkout before copying.
No system-wide directories (`/usr`, `/etc`) are written to by default.

## Uninstall

```bash
./scripts/install.sh --uninstall
```

This removes the launcher and autostart files it created. If you also used
`--pip`, remove the Python package as well:

```bash
pip uninstall drop-monitor
```

## Autostart / start at login

```bash
./scripts/install.sh --no-deps --autostart
```

This writes `~/.config/autostart/drop-monitor.desktop`, which desktop shells
honour to launch the panel when you log in. To stop autostarting, either run
`./scripts/install.sh --uninstall` or delete that file:

```bash
rm "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/drop-monitor.desktop"
```

## Verifying it works

```bash
./scripts/run.sh
```

Expected result: a thin dark handle on the **right** screen edge; hovering it
slides open a dark panel with an `HH:MM:SS` clock and live CPU / RAM / GPU /
Network / Disk gauges; the panel stays open while the mouse is on it and
closes 0.8 s after the mouse leaves (full contract in [USAGE](./USAGE.md)).

For a verbose run with log tail:

```bash
./scripts/dev.sh
```

See [USAGE](./USAGE.md) for the interaction contract and
[TROUBLESHOOTING](./TROUBLESHOOTING.md) if anything looks wrong.

## macOS (experimental)

```bash
brew install python3 gobject-introspection gtk+3 pygobject3 psutil
pip install .
drop-monitor
```

macOS support is experimental; edge-docking behavior is designed for X11.

## Windows (experimental, MSYS2)

```bash
pacman -S mingw-w64-x86_64-python mingw-w64-x86_64-python-gobject mingw-w64-x86_64-gtk3 mingw-w64-x86_64-python-psutil
pip install .
drop-monitor
```

Windows support is experimental and untested for daily use.

## No system install by default

Running from source touches nothing outside the repository. The installer only
writes into your home directory (`$XDG_DATA_HOME`, `$XDG_CONFIG_HOME`, and
optionally your Python user site). There is no daemon, no service, and no
root-level file unless dependency installation requests `sudo`.

## Distro packaging

Recipes for Arch, RPM-based systems, Debian, Alpine, Flatpak, Nix, macOS and
Windows live in
[`contrib/packaging/README.md`](../contrib/packaging/README.md), with
[`contrib/packaging/arch/PKGBUILD`](../contrib/packaging/arch/PKGBUILD) and
[`contrib/packaging/rpm/drop-monitor.spec`](../contrib/packaging/rpm/drop-monitor.spec)
as working starting points.

## Next steps

[USAGE](./USAGE.md) · [CONFIG](./CONFIG.md) · [TROUBLESHOOTING](./TROUBLESHOOTING.md) · [HELP](./HELP.md)
