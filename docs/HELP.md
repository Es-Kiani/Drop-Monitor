# Help

Quick help for Drop-Monitor.

## Quick start

```bash
git clone https://github.com/Es-Kiani/Drop-Monitor.git
cd Drop-Monitor
sudo apt install python3 python3-gi python3-psutil gir1.2-gtk-3.0   # Debian/Ubuntu example
PYTHONPATH=src python3 -m sysmon_panel
```

## How it behaves

- Hidden on the right edge (thin handle visible)
- Hover to reveal
- Stays open while mouse is on the panel
- Hides 0.8s after mouse leaves

## Common commands

Run:
```bash
PYTHONPATH=src python3 -m sysmon_panel
```

Debug:
```bash
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

Stop:
```bash
pkill -f "python3 -m sysmon_panel"
```

## More docs

- [Install guide](./INSTALL.md)
- [Usage guide](./USAGE.md)
- [Troubleshooting](./TROUBLESHOOTING.md)
- [راهنمای فارسی](./HELP_FA.md)
