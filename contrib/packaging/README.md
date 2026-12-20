# Packaging Drop-Monitor

Drop-Monitor is a pure-Python GTK3 application, so packaging it is
straightforward: build a wheel, install it, and ship the `.desktop` launcher.

This directory contains ready-made recipes plus notes for the platforms that
do not have one.

## What every package needs

| Piece | Source in this repo |
|---|---|
| Python package + `drop-monitor` console script | `pyproject.toml` |
| Desktop launcher | `contrib/desktop/drop-monitor.desktop` |
| Autostart entry (optional) | `contrib/autostart/drop-monitor.desktop` |
| License | `LICENSE` (MIT) |

Build a wheel with:

```bash
python3 -m build          # or: make dist
```

The launcher and autostart files contain the placeholder `@PROJECT_ROOT@`.
When packaging, replace it with the installed location of the source tree
(or point `Exec` at the `drop-monitor` console script instead):

```bash
sed -e "s|@PROJECT_ROOT@|/usr/lib/python3/site-packages|g" \
    contrib/desktop/drop-monitor.desktop > drop-monitor.desktop
```

For an installed package it is simplest to use the entry point directly:

```ini
Exec=drop-monitor
```

## Recipes in this directory

| Distro / format | File |
|---|---|
| Arch Linux (AUR / local) | [`arch/PKGBUILD`](./arch/PKGBUILD) |
| Fedora / RHEL / openSUSE (RPM) | [`rpm/drop-monitor.spec`](./rpm/drop-monitor.spec) |

### Arch Linux

```bash
cd contrib/packaging/arch
makepkg -si
```

### RPM-based distros

```bash
sudo rpmbuild -ba contrib/packaging/rpm/drop-monitor.spec
sudo rpm -i ~/rpmbuild/RPMS/noarch/drop-monitor-*.rpm
```

## Distro without a recipe

### Debian / Ubuntu (`.deb`)

Use [`debhelper`](https://deb.debian.org/debhelper-doc/):

```bash
dh_make --createorig --sourcedrop        # once
# add a `debian/control` with:
#   Depends: python3, python3-gobject, python3-psutil, gir1.2-gtk-3.0, libx11-6
dpkg-buildpackage -us -uc -b
```

The runtime dependencies are exactly those listed in `docs/INSTALL.md`.

### Alpine (APKBUILD)

`apkbuild` follows the same shape as the PKGBUILD: `depends="python3
py3-gobject py3-psutil gtk+3.0 libx11"`, `build()` runs `python -m build`,
`package()` runs `python -m installer`.

### Flatpak / Snap

Not provided yet — see the roadmap in `README.md`. The application needs
X11/XWayland for positioning, which both runtimes support, but the
manifests have not been written.

### Nix

Not provided yet. A straightforward derivation would use
`buildPythonApplication` with `propagatedBuildInputs = [ pygobject3 psutil ]`
and `nativeBuildInputs = [ wrapGAppsHook3 ]`.

## Non-Linux platforms

GTK3 runs on Windows (via MSYS2) and macOS (via Homebrew), and the code base
now guards its Linux-only pieces (Xlib, `/tmp`, override-redirect windows).

### macOS

```bash
brew install python3 gobject-introspection gtk+3 pygobject3 psutil
pip install .
drop-monitor
```

Caveats: the panel still docks to a screen edge using X11-style positioning
logic, and GPU stats require `nvidia-smi` on PATH (so effectively NVIDIA-only).
Treat macOS as *experimental*.

### Windows

The supported route is an [MSYS2](https://www.msys2.org/) shell:

```bash
pacman -S mingw-w64-x86_64-python mingw-w64-x86_64-python-gobject \
          mingw-w64-x86_64-gtk3 mingw-w64-x86_64-python-psutil
pip install .
drop-monitor
```

Caveats: no X11 means hover falls back to GDK coordinates, and edge docking
relies on the window manager honouring `move()`. Treat Windows as
*experimental*.
