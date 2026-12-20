# Troubleshooting

## Panel does not start

### Symptom
Nothing appears, or you get GTK/display errors.

### Check
- Run inside a graphical desktop session (not pure TTY/SSH shell without GUI)
- Confirm GTK3/PyGObject is installed
- Confirm `psutil` is installed

### Quick test
```bash
python3 -c "import gi, psutil; print('ok')"
```

## Panel appears but positioning/hover is weird (Wayland)

Drop-Monitor uses client-side positioning for edge docking/slide animation.
Native Wayland restricts this.

### Fix
Use X11/XWayland backend (default):

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

## GPU shows `N/A`

This can be normal depending on hardware/drivers.

### NVIDIA
Check:
```bash
nvidia-smi
```
If `nvidia-smi` is missing/broken, GPU stats may show `N/A`.

### AMD / Hybrid
Drop-Monitor tries a best-effort sysfs read. Some systems do not expose the same fields.

## Panel opens but does not hide

Enable debug logs and capture hover behavior:

```bash
pkill -f "python3 -m sysmon_panel" 2>/dev/null
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

Then in another terminal:
```bash
tail -n 120 /tmp/sysmon-panel-debug.log
```

Share the log when reporting the issue.

## High CPU usage / performance concerns

The panel uses lightweight polling/animation loops. If you suspect high usage:
- check with `top` / `htop`
- capture debug log
- report your distro, GPU, session type (X11/Wayland), and refresh behavior

## Permission / `git` safe.directory warning (dev environments)

If you see a Git `dubious ownership` warning in unusual environments, run Git with:

```bash
git -c safe.directory=/path/to/Drop-Monitor -C /path/to/Drop-Monitor status
```

(Only use this for repositories you trust.)
