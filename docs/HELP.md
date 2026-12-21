# Help

Quick reference for **Drop-Monitor** — a minimal, edge-docked system resource popup
panel for Linux desktops (CPU, RAM, GPU, Network, Disk).

> **Status:** alpha, still in development, **not** yet ready for public release.
> License: MIT. Nothing is installed on your system by default — you run it from the
> source tree (dev-only run).

## Quickest start

**1. Dependencies (Debian/Ubuntu):**

```bash
sudo apt update
sudo apt install python3 python3-gi python3-psutil python3-gi-cairo gir1.2-gtk-3.0 libx11-6
```

Other distros: see [INSTALL](./INSTALL.md).

**2. Clone and run:**

```bash
git clone https://github.com/drop-monitor/drop-monitor.git
cd Drop-Monitor
PYTHONPATH=src python3 -m sysmon_panel
```

**3. Sanity check** (prints `ok` when everything is present):

```bash
python3 -c "import gi, psutil, cairo; print('ok')"
```

## How it behaves

- Hidden by default — only a thin handle on the **right** screen edge is visible.
- Hover the handle or the panel to open it.
- While the mouse is over the panel it stays open indefinitely.
- After the mouse leaves, it closes after **0.8 s** — moving or not.

## Common commands

| Action  | Command |
|---|---|
| Run     | `PYTHONPATH=src python3 -m sysmon_panel` |
| Run (`make`) | `make run` |
| Debug   | `./scripts/dev.sh` (debug on + log tail; `--no-tail` to skip) |
| Debug (manual) | `SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel` then `tail -n 120 /tmp/drop-monitor-debug.log` |
| Stop    | `pkill -f "python3 -m sysmon_panel"` (or Ctrl+C in the running terminal) |
| Test    | `python3 -m pytest` (47 tests) |
| Lint    | `make lint` (needs `pip install ruff`) |
| Types   | `make typecheck` (needs `pip install pyright`) |

After an editable install you can simply run `drop-monitor`;
`make dev` is the same as `./scripts/dev.sh`.

## More docs

- [Install guide](./INSTALL.md)
- [Usage guide](./USAGE.md)
- [Troubleshooting](./TROUBLESHOOTING.md)
- [Architecture](./ARCHITECTURE.md)
- [راهنمای فارسی](./HELP_FA.md)
