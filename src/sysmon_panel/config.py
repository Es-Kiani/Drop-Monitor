"""Runtime configuration.

Defaults preserve the current visual/behavior baseline.
Environment variables allow safe tuning without code changes.
"""

from __future__ import annotations

from dataclasses import dataclass
import os


def _env_bool(name: str, default: bool = False) -> bool:
    value = os.environ.get(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True, slots=True)
class Config:
    """Immutable runtime configuration."""

    # Backend / diagnostics
    gdk_backend: str = os.environ.get("SYSMON_GDK_BACKEND", "x11")
    debug: bool = _env_bool("SYSMON_DEBUG", False)
    debug_log_path: str = os.environ.get("SYSMON_DEBUG_LOG", "/tmp/sysmon-panel-debug.log")

    # Timing
    stats_interval_ms: int = 850
    frame_interval_ms: int = 16
    pointer_poll_ms: int = 80

    # Edge dock / reveal
    peek_px: int = 14
    edge_margin_px: int = 0
    reveal_duration_s: float = 0.40
    hide_duration_s: float = 0.34
    hide_grace_s: float = 0.80
    reveal_cooldown_s: float = 0.30
    intro_delay_ms: int = 80
    intro_visible_ms: int = 1600

    # Value smoothing (per frame)
    gauge_ease: float = 0.035
    gauge_snap: float = 0.0004
