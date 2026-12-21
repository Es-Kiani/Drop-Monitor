# Troubleshooting

Every entry below is **symptom → cause → fix**.
All commands are meant to be copy-pasted from the project root unless noted otherwise.

> Status reminder: Drop-Monitor is **alpha** software, still in development. It is a
> dev-only run — nothing is installed on your system unless you explicitly run
> `./scripts/install.sh`.

---

## 1) Panel does not start / no GUI

### Symptom
The command exits immediately, nothing appears on screen, or you see:

```text
No GUI display available. Run inside a graphical session.
```

### Cause
Either you are not inside a graphical session (pure TTY, SSH shell without X forwarding),
or a Python/GTK dependency is missing, or no display can be reached.

### Fix

1. Run from a real desktop session (X11 or Wayland), not from a text console or a
   bare SSH shell.
2. Check the imports in one shot:

   ```bash
   python3 -c "import gi, psutil, cairo; print('ok')"
   ```

   If that fails, install the distro packages (Debian/Ubuntu example):

   ```bash
   sudo apt install python3 python3-gi python3-psutil python3-gi-cairo gir1.2-gtk-3.0 libx11-6
   ```

   Other distros: see [INSTALL](./INSTALL.md).
3. Read the extra lines printed under `No GUI display available`:
   - `No DISPLAY/WAYLAND_DISPLAY variable was found in this environment ...` →
     you are not in a graphical session (or started the panel from a shell that
     never inherited the session variables).
   - `Native Wayland does not allow client-side window positioning, so Drop-Monitor
     defaults to XWayland (GDK_BACKEND=x11). Make sure XWayland is available.` →
     see section 2 below.
4. Start it again:

   ```bash
   PYTHONPATH=src python3 -m sysmon_panel
   ```

---

## 2) Panel is misplaced, stuck, or cannot slide (Wayland)

### Symptom
The panel opens but is not docked to the right edge, does not slide, or appears in
the wrong place after a monitor change — on a Wayland session.

### Cause
Drop-Monitor positions its window itself (edge docking + slide animation). Native
Wayland **forbids client-side absolute positioning**, so a native Wayland window
cannot be placed at an exact screen coordinate.

### Fix
Use the X11 backend through XWayland — this is already the default
(`gdk_backend = "x11"`), but you can force it explicitly:

```bash
GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

Or set it through the project config env var:

```bash
SYSMON_GDK_BACKEND=x11 PYTHONPATH=src python3 -m sysmon_panel
```

Make sure XWayland is actually installed (it is on most Wayland desktops; the
session must provide a `DISPLAY` variable). If there is no XWayland at all, the
panel cannot be positioned and will report `No GUI display available`.

---

## 3) GPU gauge shows `N/A`

### Symptom
The GPU gauge reads `N/A` instead of a percentage + VRAM.

### Cause
Drop-Monitor tries sources in a fixed order: **`nvidia-smi` first, then AMD sysfs**
(`/sys/class/drm/card*/device/gpu_busy_percent`), otherwise the metric is reported
as unavailable. `N/A` means none of the sources worked — this is a normal, expected
fallback and not a crash.

### Fix

**NVIDIA** — check that `nvidia-smi` exists and runs:

```bash
command -v nvidia-smi
nvidia-smi
```

If it is missing or errors out (driver/toolkit mismatch, broken PATH in the desktop
session), install/repair the NVIDIA driver tools. Drop-Monitor never installs drivers.

**AMD** — check that the sysfs fields are exposed:

```bash
cat /sys/class/drm/card*/device/gpu_busy_percent
cat /sys/class/drm/card*/device/mem_info_vram_used
```

If those files do not exist, the kernel/driver does not expose them and `N/A` is
correct behavior.

**Hybrid GPU (iGPU + dGPU) setups** — the discrete card may be powered off or not
exposed by the current profile (e.g. a power-saving mode). Switch to the profile
that exposes the dGPU, or accept `N/A` while it is off.

---

## 4) Panel opens but does not hide / hover behaves wrongly

### Symptom
The panel stays open after the mouse has left it, or closes/open at seemingly random
times.

### Cause
Hover decisions come from pointer polling, and stale coordinates are the usual
suspect. The debug log settles it.

### Fix — exact debug procedure

Stop any running instance, then start with debug on (either way):

```bash
pkill -f "python3 -m sysmon_panel"
./scripts/dev.sh
```

or, manually:

```bash
pkill -f "python3 -m sysmon_panel"
SYSMON_DEBUG=1 PYTHONPATH=src python3 -m sysmon_panel
```

Then, in a second terminal:

```bash
tail -n 120 /tmp/drop-monitor-debug.log
```

(`./scripts/dev.sh` already tails the log; use `./scripts/dev.sh --no-tail` to skip.
`make dev` does the same thing. You can point the log elsewhere with `SYSMON_DEBUG_LOG`.)

### What a healthy log looks like

```text
poll gxy=1842,512 src=x11 trusted=True inside=True open=True hover_inside=True win=1828,0,172,600 anim=False tx=1828
reveal
poll gxy=2100,512 src=x11 trusted=True inside=False open=True hover_inside=False win=1828,0,172,600 anim=False tx=1828
hide
```

Reading it:

- `src=x11 trusted=True` → the trusted X11 pointer source is working. With the mouse
  on the panel this keeps `open=True` indefinitely.
- `hide` appears **about 0.8 s** after the mouse leaves (`SYSMON_HIDE_GRACE_S`), moving
  or not — that is the panel hiding now, and it is correct.
- `src=gdk trusted=False` → the X11 query failed and the GDK fallback is in use; hover
  then relies on the grace period only.
- No `poll ...` lines at all, or repeated `poll_pointer` error lines → the timer is not
  reaching the panel; include the whole log in your report.

### What to include in a bug report

- Distro + version
- Desktop environment (KDE/GNOME/Xfce/…)
- Session type: **X11 or Wayland** (and whether `GDK_BACKEND=x11` was set)
- GPU + driver (NVIDIA/AMD/Intel, hybrid or not)
- The command you used to run it
- The log excerpt (`tail -n 120 /tmp/drop-monitor-debug.log`) around the problem

---

## 5) Panel does not open on hover

### Symptom
Moving the mouse to the right edge does nothing; the handle is visible but no slide
happens.

### Cause / Fix

- **Mouse is not close enough to the handle.** The handle strip is only
  `SYSMON_PEEK_PX` pixels wide (default **14 px**). Park the pointer right against
  the right edge, inside the strip — or widen it:

  ```bash
  SYSMON_PEEK_PX=24 PYTHONPATH=src python3 -m sysmon_panel
  ```

- **Reveal cooldown.** After a hide starts, a new reveal is blocked for 0.3 s
  (`SYSMON_REVEAL_COOLDOWN_S`). Rapid in/out wiggle therefore does nothing for
  ~0.3 s. Wait a beat, or relax it:

  ```bash
  SYSMON_REVEAL_COOLDOWN_S=0.1 PYTHONPATH=src python3 -m sysmon_panel
  ```

- **Panel already mid-slide.** A running animation is never reversed; the next
  pointer poll corrects the target. Wait for the slide to finish (~0.4 s).

- **Still nothing?** Run the debug procedure from section 4 and check whether any
  `poll ... inside=True` line appears when the mouse is on the handle. If `src=gdk`
  and `inside` never becomes `True`, the pointer query cannot see your cursor —
  include the log in a bug report.

---

## 6) High CPU usage

### Symptom
`top`/`htop` shows the panel process eating more CPU than expected.

### Cause
The expected overhead is tiny: an 80 ms pointer poll, a 16 ms animation frame and an
850 ms stats sample, all on a single GTK main loop with no worker threads. Sustained
high usage is therefore abnormal.

### Fix

1. Measure it properly (leave it idle with the panel hidden):

   ```bash
   top -p "$(pgrep -f 'python3 -m sysmon_panel' | head -n 1)"
   ```

   or just `htop` and search for `sysmon_panel`.
2. Make sure only **one** instance is running (see section 7).
3. Check for error spam in the debug log:

   ```bash
   ./scripts/dev.sh
   tail -n 120 /tmp/drop-monitor-debug.log
   ```

   Repeated exceptions every tick are a bug — report them with the log excerpt,
   your distro, DE, session type and GPU.

---

## 7) Multiple instances running

### Symptom
Two handles, flickering panel, doubled CPU usage, or a debug log that mixes two runs.

### Cause
Several `python3 -m sysmon_panel` processes at once (e.g. a leftover from an earlier
manual start plus a new one).

### Fix

```bash
pkill -f "python3 -m sysmon_panel"
```

Verify afterwards:

```bash
pgrep -af sysmon_panel
```

`./scripts/dev.sh` kills previous instances for you before starting.

---

## 8) Git `dubious ownership` warning

### Symptom
Any `git` command in the repo prints:

```text
warning: detected dubious ownership in repository ...
```

### Cause
Unusual environments (NTFS/FAT mounts, containers, some network shares) report a
repository owner UID that git does not trust.

### Fix

```bash
git -c safe.directory=/path/to/Drop-Monitor -C /path/to/Drop-Monitor status
```

Replace `/path/to/Drop-Monitor` with the real path. Only do this for repositories
you trust — `safe.directory` bypasses an ownership check on purpose.

---

## Reporting bugs

Checklist — attach everything before opening an issue at
<https://github.com/drop-monitor/drop-monitor/issues>:

- [ ] You are on a current checkout of the repo (`git log -1 --oneline`)
- [ ] Distro + version, desktop environment, session type (X11/Wayland)
- [ ] GPU + driver (and whether `nvidia-smi` works)
- [ ] Output of `python3 -c "import gi, psutil, cairo; print('ok')"`
- [ ] The exact command used to run the panel
- [ ] Debug log excerpt around the failure
      (`tail -n 120 /tmp/drop-monitor-debug.log`, captured with `./scripts/dev.sh`)
- [ ] Steps to reproduce, expected vs. actual behavior
- [ ] Confirmation that only one instance was running (`pgrep -af sysmon_panel`)

More docs: [INSTALL](./INSTALL.md) · [USAGE](./USAGE.md) ·
[ARCHITECTURE](./ARCHITECTURE.md) · [HELP](./HELP.md)
