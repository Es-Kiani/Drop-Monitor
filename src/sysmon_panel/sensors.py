"""System metrics collection.

This module isolates platform/tooling specifics (psutil, nvidia-smi, sysfs) from UI code.
"""

from __future__ import annotations

from dataclasses import dataclass
import glob
import os
import subprocess
import time

import psutil


def _clamp01(value: float) -> float:
    return max(0.0, min(1.0, value))


def format_bytes(num_bytes: float) -> str:
    """Format bytes using binary units."""
    value = float(max(0, num_bytes))
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if value < 1024 or unit == "TB":
            if unit == "B":
                return f"{int(value)} B"
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def format_rate(bytes_per_sec: float) -> str:
    """Format a byte rate as B/s, KB/s, etc."""
    return f"{format_bytes(bytes_per_sec)}/s"


@dataclass(slots=True)
class CpuSample:
    percent: float  # 0..100
    cores: int


@dataclass(slots=True)
class MemorySample:
    percent: float  # 0..100
    used_bytes: int
    total_bytes: int


@dataclass(slots=True)
class GpuSample:
    available: bool
    percent: float = 0.0  # 0..100
    label: str = "N/A"


@dataclass(slots=True)
class NetworkSample:
    down_bps: float
    up_bps: float
    down_frac: float  # 0..1 (adaptive scale)
    up_frac: float    # 0..1 (adaptive scale)


@dataclass(slots=True)
class DiskSample:
    read_bps: float
    write_bps: float
    activity_frac: float  # 0..1
    label: str


class SystemSampler:
    """Stateful sampler that computes rates from psutil counters."""

    def __init__(self) -> None:
        self._last_ts = time.monotonic()
        self._last_net = psutil.net_io_counters()
        self._last_disk = psutil.disk_io_counters()
        self._net_peak_down = 1024.0 * 64.0
        self._net_peak_up = 1024.0 * 64.0
        self._disk_peak = 1024.0 * 256.0
        # Prime CPU percent so first real sample is meaningful.
        psutil.cpu_percent(interval=None)

    def sample_cpu(self) -> CpuSample:
        return CpuSample(percent=float(psutil.cpu_percent(interval=None)), cores=psutil.cpu_count(logical=True) or 0)

    def sample_memory(self) -> MemorySample:
        mem = psutil.virtual_memory()
        return MemorySample(percent=float(mem.percent), used_bytes=int(mem.used), total_bytes=int(mem.total))

    def sample_gpu(self) -> GpuSample:
        # NVIDIA (preferred when available)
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
            if result.returncode == 0 and result.stdout.strip():
                first = result.stdout.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(",")]
                if len(parts) >= 3:
                    util = max(0.0, min(100.0, float(parts[0])))
                    used = float(parts[1]) * 1024 * 1024
                    total = float(parts[2]) * 1024 * 1024
                    return GpuSample(
                        available=True,
                        percent=util,
                        label=f"{format_bytes(used)}/{format_bytes(total)}",
                    )
        except Exception:
            pass

        # AMD (best-effort via sysfs)
        for card in sorted(glob.glob("/sys/class/drm/card*/device")):
            busy_path = os.path.join(card, "gpu_busy_percent")
            try:
                if not os.path.exists(busy_path):
                    continue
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

        return GpuSample(available=False, percent=0.0, label="N/A")


    @staticmethod
    def _adapt_peak(current: float, sample: float, *, floor: float) -> float:
        if sample > current:
            return sample
        return max(floor, current * 0.92 + sample * 0.08)

    def sample_disk(self, dt: float) -> DiskSample:
        counters = psutil.disk_io_counters()
        read_bps = max(0.0, (counters.read_bytes - self._last_disk.read_bytes) / dt)
        write_bps = max(0.0, (counters.write_bytes - self._last_disk.write_bytes) / dt)

        busy_ms = max(
            0.0,
            float(getattr(counters, "busy_time", 0) - getattr(self._last_disk, "busy_time", 0)),
        )
        busy_frac = _clamp01(busy_ms / (dt * 1000.0))

        self._last_disk = counters

        current = max(read_bps, write_bps)
        self._disk_peak = self._adapt_peak(self._disk_peak, current, floor=1024.0 * 256.0)
        throughput_frac = _clamp01(current / max(self._disk_peak, 1.0))
        activity = busy_frac if busy_ms > 0 else throughput_frac

        label = f"R {format_rate(read_bps)}  W {format_rate(write_bps)}"
        return DiskSample(read_bps=read_bps, write_bps=write_bps, activity_frac=activity, label=label)

    def sample_network_and_disk(self) -> tuple[NetworkSample, DiskSample]:
        """Sample network + disk together (shared dt)."""
        now = time.monotonic()
        dt = max(0.2, now - self._last_ts)

        net = psutil.net_io_counters()
        down = max(0.0, (net.bytes_recv - self._last_net.bytes_recv) / dt)
        up = max(0.0, (net.bytes_sent - self._last_net.bytes_sent) / dt)
        self._last_net = net
        self._net_peak_down = self._adapt_peak(self._net_peak_down, down, floor=1024.0 * 64.0)
        self._net_peak_up = self._adapt_peak(self._net_peak_up, up, floor=1024.0 * 64.0)
        net_sample = NetworkSample(
            down_bps=down,
            up_bps=up,
            down_frac=_clamp01(down / max(self._net_peak_down, 1.0)),
            up_frac=_clamp01(up / max(self._net_peak_up, 1.0)),
        )

        disk_sample = self.sample_disk(dt)
        self._last_ts = now
        return net_sample, disk_sample
