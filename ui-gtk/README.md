# ui-gtk (scaffold)

GTK4 + Cairo frontend for `drop-core`.

Status: scaffolded (drawing/sampling wired). **Not built in this environment** because GTK4 dev packages are missing.

Build (on a machine with GTK4 dev libs):
```sh
# Debian/Ubuntu
sudo apt install libgtk-4-dev pkg-config build-essential
# Fedora
sudo dnf install gtk4-devel pkgconf-pkg-config

cd /path/to/Drop-Monitor
cargo run -p drop-monitor-gtk
```

Notes:
- Logic/units/hover source of truth: `../core`.
- Legacy Python GTK3 app remains in `../src` as reference/rollback.
