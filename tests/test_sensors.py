"""Tests for fixed display units, the standard RAM ceiling and gauge scales.

Contracts enforced here (see README.md):

* network / disk rates are always rendered as ``MB/s`` with two decimals;
* GPU memory is always rendered as ``GB`` with two decimals (20 MB -> 0.02 GB);
* RAM is shown as ``used/ceiling`` where the ceiling is the real total
  rounded up to a power of two (a ~31.4 GiB machine shows ``/32.0 GB``,
  never an odd ``31.x``), and it follows the machine after an upgrade;
* gauge fractions use fixed scales: net 0..100 MB/s, disk 0..200 MB/s.
"""

from __future__ import annotations

import re

import pytest

from sysmon_panel.sensors import (
    DISK_SATURATION_BPS,
    NET_SATURATION_BPS,
    CpuSample,
    DiskSample,
    MemorySample,
    NetworkSample,
    SystemSampler,
    format_gb,
    format_mbps,
    ram_scale_bytes,
)

MIB = 1024**2
GIB = 1024**3


# ----- fixed units -------------------------------------------------------


def test_network_rate_unit_is_fixed_mb_s() -> None:
    assert format_mbps(0) == "0.00"
    assert format_mbps(1 * MIB) == "1.00"
    assert format_mbps(12.4 * MIB) == "12.40"
    assert format_mbps(-5) == "0.00"  # never renders a negative rate


def test_gpu_unit_is_fixed_gb_two_decimals() -> None:
    # User contract: 20 MB of VRAM must read as 0.02 GB.
    assert format_gb(20 * MIB) == "0.02"
    assert format_gb(0) == "0.00"
    assert format_gb(8 * GIB) == "8.00"


def test_ram_label_uses_one_decimal_and_ceiling() -> None:
    sample = MemorySample(
        percent=50.0,
        used_bytes=16 * GIB,
        total_bytes=int(31.4 * GIB),
        scale_bytes=32 * GIB,
    )
    # Unit shown once at end, two spaces before it.
    assert sample.label == "16.0/32.0  GB"


def test_cpu_label() -> None:
    assert CpuSample(percent=12.5, cores=16).label == "16 cores"


# ----- standard RAM ceiling ----------------------------------------------


def test_ram_ceiling_rounds_up_to_power_of_two() -> None:
    assert ram_scale_bytes(int(31.4 * GIB)) == 32 * GIB  # ~31.4 visible -> 32.0 GB
    assert ram_scale_bytes(32 * GIB) == 32 * GIB  # exact size stays exact
    assert ram_scale_bytes(int(63.7 * GIB)) == 64 * GIB  # 64 GB kit
    assert ram_scale_bytes(int(15.6 * GIB)) == 16 * GIB  # 16 GB kit
    assert ram_scale_bytes(1) == 1
    assert ram_scale_bytes(0) == 1  # degenerate input must not loop/raise


def test_ram_ceiling_is_always_a_power_of_two_and_at_least_total() -> None:
    # RAM comes in powers of two (and two-module combos), so the ceiling can
    # never be an odd value like 31 GB, and it always covers the real total.
    for visible_gb in (8, 16, 24, 32, 48, 64, 128):
        scale = ram_scale_bytes(visible_gb * GIB)
        assert scale >= visible_gb * GIB
        assert scale & (scale - 1) == 0  # power of two


def test_sampler_memory_follows_the_real_machine() -> None:
    mem = SystemSampler().sample_memory()
    assert mem.scale_bytes >= mem.total_bytes
    assert mem.scale_bytes & (mem.scale_bytes - 1) == 0
    expected = min(1.0, mem.used_bytes / max(1, mem.scale_bytes)) * 100.0
    assert mem.percent == pytest.approx(expected)
    assert re.fullmatch(r"\d+\.\d/\d+\.\d  GB", mem.label)


# ----- fixed gauge scales -------------------------------------------------


def test_fixed_gauge_scales() -> None:
    assert NET_SATURATION_BPS == 100 * MIB  # network gauge: 0..100 MB/s
    assert DISK_SATURATION_BPS == 200 * MIB  # disk gauge: 0..200 MB/s


def test_network_sample_rate_strings_and_fracs() -> None:
    sample = NetworkSample(
        down_bps=12.4 * MIB,
        up_bps=0.5 * MIB,
        down_frac=0.124,
        up_frac=0.005,
    )
    assert sample.down_rate == "12.40"
    assert sample.up_rate == "0.50"


def test_sampler_network_frac_uses_fixed_scale() -> None:
    net, disk = SystemSampler().sample_network_and_disk()
    assert net.down_frac == pytest.approx(
        min(1.0, max(0.0, net.down_bps / NET_SATURATION_BPS))
    )
    assert 0.0 <= net.up_frac <= 1.0
    assert 0.0 <= disk.activity_frac <= 1.0


def test_sampler_disk_label_is_fixed_mb_s_numbers_only() -> None:
    sampler = SystemSampler()
    sampler.sample_disk(0.5)  # establish a baseline
    disk = sampler.sample_disk(0.5)
    # Unit once at end, two spaces before it.
    assert re.fullmatch(r"R \d+\.\d{2}  W \d+\.\d{2}  MB/s", disk.label)


def test_disk_sample_label_field_is_prebuilt() -> None:
    """The UI must only render DiskSample.label — never build units itself."""
    sample = DiskSample(
        read_bps=1 * MIB,
        write_bps=0,
        activity_frac=0.5,
        label="R 1.00  W 0.00  MB/s",
    )
    assert sample.label == "R 1.00  W 0.00  MB/s" 
