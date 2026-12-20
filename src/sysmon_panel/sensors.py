"""System metrics collection.

This module isolates everything platform/tooling specific (``psutil``,
``nvidia-smi``, Linux sysfs) from the UI. Each ``sample_*`` method returns a
small immutable dataclass, so the UI never has to know where a number came
from.

Rate-based metrics (network, disk) are computed from counter deltas over the
elapsed time between samples, with an adaptive peak so the gauges stay
readable whether the machine is idle or saturated.
"""

from __future__ import annotations

from dataclasses import dataclass
import glob
import os
import shutil
import subprocess
import time

import psutil


def _clamp01(value: float) -> float:
    """Clamp ``value`` into the 0..1 range."""
    return max(0.0, min(1.0, value))


def format_bytes(num_bytes: float) -> str:
    """Format a byte count using binary units (``B``, ``KB``, ``MB``, ...)."""
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_rate(bytes_per_sec: float) -> str:
    """Format a byte rate, e.g. ``1.2 MB/s``."""
    return f"{format_bytes(bytes_per_sec)}/s"


@dataclass(slots=True)
class CpuSample:
    """CPU usage snapshot."""

    percent: float  # 0..100
    cores: int


@dataclass(slots=True)
class MemorySample:
    """Physical memory snapshot."""

    percent: float  # 0..100
    used_bytes: int
    total_bytes: int


@dataclass(slots=True)
class GpuSample:
    """GPU snapshot; ``available`` is ``False`` when no GPU could be read."""

    available: bool
    percent: float = 0.0  # 0..100
    label: str = "N/A"


@dataclass(slots=True)
class NetworkSample:
    """Network throughput plus the 0..1 fractions used by the split gauge."""

    down_bps: float
    up_bps: float
    down_frac: float  # 0..1, scaled against an adaptive peak
    up_frac: float  # 0..1, scaled against an adaptive peak


@dataclass(slots=True)
class DiskSample:
    """Disk throughput plus an activity fraction and a display label."""

    read_bps: float
    write_bps: float
    activity_frac: float  # 0..1
    label: str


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


class SystemSampler:
    """Stateful sampler that turns raw counters into display-ready samples.

    The sampler owns the previous counter values so callers only have to ask
    for "the current reading" on a fixed interval.
    """

    def __init__(self) -> None:
        self._last_ts = time.monotonic()
        recv, sent = _net_totals()
        self._last_net = (recv, sent)
        read, write, busy = _disk_totals()
        self._last_disk = (read, write, busy)
        self._net_peak_down = 1024.0 * 64.0
        self._net_peak_up = 1024.0 * 64.0
        self._disk_peak = 1024.0 * 256.0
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
        """Physical memory usage."""
        mem = psutil.virtual_memory()
        return MemorySample(
            percent=float(mem.percent),
            used_bytes=int(mem.used),
            total_bytes=int(mem.total),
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
            label=f"{format_bytes(used)}/{format_bytes(total)}",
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
                    label = f"{format_bytes(used)}/{format_bytes(total)}"
                else:
                    label = "active"
                return GpuSample(available=True, percent=util, label=label)
            except Exception:
                continue
        return None

    # ----- rate metrics -----------------------------------------------

    @staticmethod
    def _adapt_peak(current: float, sample: float, *, floor: float) -> float:
        """Track a slowly-decaying peak so the gauge scale stays useful.

        The peak rises instantly to a new maximum and decays gently toward the
        floor, which keeps the bar responsive to bursts without letting one
        spike permanently squash the scale.
        """
        if sample > current:
            return sample
        return max(floor, current * 0.92 + sample * 0.08)

    def sample_disk(self, dt: float) -> DiskSample:
        """Disk read/write rates and an activity fraction over ``dt`` seconds."""
        read_now, write_now, busy_now = _disk_totals()
        last_read, last_write, last_busy = self._last_disk
        self._last_disk = (read_now, write_now, busy_now)

        read_bps = max(0.0, (read_now - last_read) / dt)
        write_bps = max(0.0, (write_now - last_write) / dt)

        busy_ms = max(0.0, busy_now - last_busy)
        busy_frac = _clamp01(busy_ms / (dt * 1000.0))

        current = max(read_bps, write_bps)
        self._disk_peak = self._adapt_peak(self._disk_peak, current, floor=1024.0 * 256.0)
        throughput_frac = _clamp01(current / max(self._disk_peak, 1.0))
        # Busy time is the better signal when the kernel exposes it.
        activity = busy_frac if busy_ms > 0 else throughput_frac

        label = f"R {format_rate(read_bps)}  W {format_rate(write_bps)}"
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
        self._net_peak_down = self._adapt_peak(self._net_peak_down, down, floor=1024.0 * 64.0)
        self._net_peak_up = self._adapt_peak(self._net_peak_up, up, floor=1024.0 * 64.0)

        net_sample = NetworkSample(
            down_bps=down,
            up_bps=up,
            down_frac=_clamp01(down / max(self._net_peak_down, 1.0)),
            up_frac=_clamp01(up / max(self._net_peak_up, 1.0)),
        )
        return net_sample, self.sample_disk(dt)
