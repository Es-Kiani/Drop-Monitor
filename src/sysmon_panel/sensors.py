"""System metrics collection.

This module isolates everything platform/tooling specific (``psutil``,
``nvidia-smi``, Linux sysfs) from the UI. Each ``sample_*`` method returns a
small immutable dataclass, so the UI never has to know where a number came
from — or what unit it is in. **Every display string is built here**, which
keeps units consistent across the panel:

* network / disk rates -> fixed ``MB/s`` with two decimals (``12.40  MB/s``);
* GPU memory           -> fixed ``GB`` with two decimals (``0.02/6.00  GB``);
* RAM                  -> ``used/ceiling`` in ``GB`` (``19.4/32.0  GB``),
  where the ceiling is the real total rounded up to the next power of two
  (a 32 GB kit reports ~31.4 GiB after firmware reservations, but the ceiling
  stays the standard ``32.0 GB`` and follows the machine after an upgrade or
  downgrade).

Unit is written once at the end of each line (two spaces before it). UI never
builds units.

Rate-based metrics (network, disk) are computed from counter deltas over the
elapsed time between samples. Their gauges use **fixed scales** (not adaptive
ones) so a given number always maps to the same arc: 0..100 MB/s for network
and 0..200 MB/s for disk.
"""

from __future__ import annotations

from dataclasses import dataclass
import glob
import os
import shutil
import subprocess
import time

import psutil

# ---------------------------------------------------------------------------
# Fixed display scales (documented in README.md and docs/CONFIG.md)
# ---------------------------------------------------------------------------

#: Network gauge full scale: 0 .. 100 MB/s (saturates a 1 Gbps link).
NET_SATURATION_BPS = 100 * 1024**2

#: Disk gauge full scale: 0 .. 200 MB/s.
DISK_SATURATION_BPS = 200 * 1024**2

_BYTES_PER_MB = 1024.0**2
_BYTES_PER_GB = 1024.0**3


def _clamp01(value: float) -> float:
    """Clamp ``value`` into the 0..1 range."""
    return max(0.0, min(1.0, value))


# ---------------------------------------------------------------------------
# Unit formatting — the single source of truth for display strings
# ---------------------------------------------------------------------------


def format_mbps(bytes_per_sec: float) -> str:
    """Format a byte rate as a fixed MB/s number (unit not shown in UI).

    Example: 12.4 MiB/s -> ``12.40``.
    """
    return f"{max(0.0, bytes_per_sec) / _BYTES_PER_MB:.2f}"


def format_gb(num_bytes: float) -> str:
    """Format a byte count as a fixed GB number with two decimals.

    Used for GPU memory, where 20 MB must read as ``0.02``.
    """
    return f"{max(0.0, num_bytes) / _BYTES_PER_GB:.2f}"


def ram_scale_bytes(total_bytes: int) -> int:
    """Standard RAM ceiling: the real total rounded up to a power of two.

    RAM is sold in powers of two, so a 32 GB kit often exposes ~31.4 GiB once
    firmware/iGPU reservations are subtracted. Rounding *up* keeps the
    ceiling at the standard ``32.0 GB`` (never an odd ``31.x``) and adapts by
    itself after an upgrade or downgrade — nothing is hard-coded.
    """
    if total_bytes <= 0:
        return 1
    # Smallest power of two >= total_bytes (total=2**n -> 2**n, not 2**(n+1)).
    return 1 << (total_bytes - 1).bit_length()


# ---------------------------------------------------------------------------
# Sample dataclasses
# ---------------------------------------------------------------------------


@dataclass(slots=True)
class CpuSample:
    """CPU usage snapshot."""

    percent: float  # 0..100
    cores: int

    @property
    def label(self) -> str:
        """Detail line shown under the CPU percentage."""
        return f"{self.cores} cores"


@dataclass(slots=True)
class MemorySample:
    """Physical memory snapshot.

    ``scale_bytes`` is the standard ceiling (see :func:`ram_scale_bytes`);
    both the gauge fraction and the label are computed against it so the arc
    and the ``used/ceiling`` text can never disagree.
    """

    percent: float  # 0..100 against scale_bytes
    used_bytes: int
    total_bytes: int  # real total reported by the OS
    scale_bytes: int  # standard power-of-two ceiling

    @property
    def label(self) -> str:
        """``used/ceiling`` in GB with one decimal; unit once at end."""
        return (
            f"{self.used_bytes / _BYTES_PER_GB:.1f}/"
            f"{self.scale_bytes / _BYTES_PER_GB:.1f}  GB"
        )


@dataclass(slots=True)
class GpuSample:
    """GPU snapshot; ``available`` is ``False`` when no GPU could be read."""

    available: bool
    percent: float = 0.0  # 0..100
    label: str = "N/A"  # fixed GB string, built by the sampler


@dataclass(slots=True)
class NetworkSample:
    """Network throughput plus the 0..1 fractions used by the split gauge."""

    down_bps: float
    up_bps: float
    down_frac: float  # 0..1 against NET_SATURATION_BPS
    up_frac: float  # 0..1 against NET_SATURATION_BPS

    @property
    def down_rate(self) -> str:
        """Fixed ``MB/s`` string for the download rate."""
        return format_mbps(self.down_bps)

    @property
    def up_rate(self) -> str:
        """Fixed ``MB/s`` string for the upload rate."""
        return format_mbps(self.up_bps)


@dataclass(slots=True)
class DiskSample:
    """Disk throughput plus an activity fraction and a display label."""

    read_bps: float
    write_bps: float
    activity_frac: float  # 0..1
    label: str  # ``R <MB/s>  W <MB/s>``, built by the sampler


# ---------------------------------------------------------------------------
# Raw counter readers (best-effort, never raise)
# ---------------------------------------------------------------------------


def _net_totals() -> tuple[float, float]:
    """Return ``(bytes_recv, bytes_sent)``; ``(0, 0)`` when unavailable."""
    counters = psutil.net_io_counters()
    if counters is None:
        return 0.0, 0.0
    return float(counters.bytes_recv), float(counters.bytes_sent)


def _disk_totals() -> tuple[float, float, float]:
    """Return ``(read_bytes, write_bytes, busy_ms)``; zeros when unavailable.

    ``busy_time`` is Linux-only, so it is reported as 0 elsewhere and the
    caller falls back to a throughput-based activity estimate.
    """
    counters = psutil.disk_io_counters()
    if counters is None:
        return 0.0, 0.0, 0.0
    busy = float(getattr(counters, "busy_time", 0) or 0)
    return float(counters.read_bytes), float(counters.write_bytes), busy


# ---------------------------------------------------------------------------
# Sampler
# ---------------------------------------------------------------------------


class SystemSampler:
    """Stateful sampler that turns raw counters into display-ready samples.

    The sampler owns the previous counter values so callers only have to ask
    for "the current reading" on a fixed interval. All display strings and
    gauge fractions are produced here — the UI only renders them.
    """

    def __init__(self) -> None:
        self._last_ts = time.monotonic()
        recv, sent = _net_totals()
        self._last_net = (recv, sent)
        read, write, busy = _disk_totals()
        self._last_disk = (read, write, busy)
        # Prime CPU percent so the first real sample is meaningful.
        psutil.cpu_percent(interval=None)

    # ----- instantaneous metrics --------------------------------------

    def sample_cpu(self) -> CpuSample:
        """CPU usage since the previous call plus the logical core count."""
        return CpuSample(
            percent=float(psutil.cpu_percent(interval=None)),
            cores=psutil.cpu_count(logical=True) or 0,
        )

    def sample_memory(self) -> MemorySample:
        """Physical memory usage against the standard power-of-two ceiling."""
        mem = psutil.virtual_memory()
        scale = ram_scale_bytes(int(mem.total))
        used = int(mem.used)
        return MemorySample(
            percent=_clamp01(used / max(1, scale)) * 100.0,
            used_bytes=used,
            total_bytes=int(mem.total),
            scale_bytes=scale,
        )

    # ----- GPU --------------------------------------------------------

    def sample_gpu(self) -> GpuSample:
        """GPU usage/VRAM via ``nvidia-smi`` first, then AMD sysfs.

        Both paths are best-effort: a missing tool, a missing sysfs file or a
        permission problem simply yields ``available=False`` rather than
        raising, because the panel must keep running without GPU stats.
        """
        return self._sample_nvidia() or self._sample_amd() or GpuSample(available=False)

    @staticmethod
    def _sample_nvidia() -> GpuSample | None:
        """Read NVIDIA stats through ``nvidia-smi`` (works on Linux and Windows)."""
        if shutil.which("nvidia-smi") is None:
            return None
        try:
            result = subprocess.run(
                [
                    "nvidia-smi",
                    "--query-gpu=utilization.gpu,memory.used,memory.total,name",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True,
                text=True,
                timeout=1.5,
                check=False,
            )
        except Exception:
            return None
        if result.returncode != 0 or not result.stdout.strip():
            return None
        parts = [p.strip() for p in result.stdout.strip().splitlines()[0].split(",")]
        if len(parts) < 3:
            return None
        try:
            util = max(0.0, min(100.0, float(parts[0])))
            used = float(parts[1]) * 1024 * 1024
            total = float(parts[2]) * 1024 * 1024
        except ValueError:
            return None
        return GpuSample(
            available=True,
            percent=util,
            label=f"{format_gb(used)}/{format_gb(total)}  GB",
        )

    @staticmethod
    def _sample_amd() -> GpuSample | None:
        """Read AMD GPU stats from sysfs (Linux only, best-effort)."""
        for card in sorted(glob.glob("/sys/class/drm/card*/device")):
            busy_path = os.path.join(card, "gpu_busy_percent")
            if not os.path.exists(busy_path):
                continue
            try:
                with open(busy_path, "r", encoding="utf-8") as fh:
                    util = max(0.0, min(100.0, float(fh.read().strip())))
                used_path = os.path.join(card, "mem_info_vram_used")
                total_path = os.path.join(card, "mem_info_vram_total")
                if os.path.exists(used_path) and os.path.exists(total_path):
                    with open(used_path, "r", encoding="utf-8") as fh:
                        used = int(fh.read().strip())
                    with open(total_path, "r", encoding="utf-8") as fh:
                        total = int(fh.read().strip())
                    label = f"{format_gb(used)}/{format_gb(total)}  GB"
                else:
                    label = "active"
                return GpuSample(available=True, percent=util, label=label)
            except Exception:
                continue
        return None

    # ----- rate metrics -----------------------------------------------

    def sample_disk(self, dt: float) -> DiskSample:
        """Disk read/write rates and an activity fraction over ``dt`` seconds.

        The throughput fraction uses the fixed ``DISK_SATURATION_BPS`` scale;
        when the kernel exposes busy time it is the better activity signal.
        """
        read_now, write_now, busy_now = _disk_totals()
        last_read, last_write, last_busy = self._last_disk
        self._last_disk = (read_now, write_now, busy_now)

        read_bps = max(0.0, (read_now - last_read) / dt)
        write_bps = max(0.0, (write_now - last_write) / dt)

        busy_ms = max(0.0, busy_now - last_busy)
        busy_frac = _clamp01(busy_ms / (dt * 1000.0))

        current = max(read_bps, write_bps)
        throughput_frac = _clamp01(current / DISK_SATURATION_BPS)
        activity = busy_frac if busy_ms > 0 else throughput_frac

        label = f"R {format_mbps(read_bps)}  W {format_mbps(write_bps)}  MB/s"
        return DiskSample(
            read_bps=read_bps,
            write_bps=write_bps,
            activity_frac=activity,
            label=label,
        )

    def sample_network_and_disk(self) -> tuple[NetworkSample, DiskSample]:
        """Sample network and disk together so they share one elapsed-time delta."""
        now = time.monotonic()
        dt = max(0.2, now - self._last_ts)
        self._last_ts = now

        recv_now, sent_now = _net_totals()
        last_recv, last_sent = self._last_net
        self._last_net = (recv_now, sent_now)

        down = max(0.0, (recv_now - last_recv) / dt)
        up = max(0.0, (sent_now - last_sent) / dt)

        net_sample = NetworkSample(
            down_bps=down,
            up_bps=up,
            down_frac=_clamp01(down / NET_SATURATION_BPS),
            up_frac=_clamp01(up / NET_SATURATION_BPS),
        )
        return net_sample, self.sample_disk(dt)
