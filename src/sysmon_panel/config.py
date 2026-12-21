"""Runtime configuration.

``Config`` is a frozen dataclass: once constructed it can never be mutated, so
it can be passed freely through the application without state changing under
anyone's feet.

Defaults preserve the validated visual/behavior baseline. Every interesting
knob can be overridden through an environment variable (see
:meth:`Config.from_env`), which keeps runtime tuning possible without editing
or reinstalling code. See ``docs/CONFIG.md`` for the full list.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
import os
from pathlib import Path

from .platform_compat import default_debug_log_path


def _env_bool(raw: str | None, default: bool) -> bool:
    """Parse a boolean environment value; fall back to ``default`` when unset/invalid."""
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def _env_int(raw: str | None, default: int) -> int:
    """Parse an integer environment value; fall back to ``default`` when unset/invalid."""
    if raw is None:
        return default
    try:
        return int(raw.strip())
    except (ValueError, AttributeError):
        return default


def _env_float(raw: str | None, default: float) -> float:
    """Parse a float environment value; fall back to ``default`` when unset/invalid."""
    if raw is None:
        return default
    try:
        return float(raw.strip())
    except (ValueError, AttributeError):
        return default

def _parse_dotenv(text: str) -> dict[str, str]:
    data: dict[str, str] = {}
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.lower().startswith("export "):
            line = line[7:].strip()
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ('"', "'"):
            value = value[1:-1]
        if key:
            data[key] = value
    return data


def load_dotenv(path: str | os.PathLike[str] | None = None, *, override: bool = False) -> dict[str, str]:
    """Load KEY=VALUE pairs from a .env file into os.environ.

    - Does not override existing env vars unless override=True.
    - Missing/unreadable file is ignored (safe default).
    """
    target = Path(path) if path is not None else Path.cwd() / ".env"
    try:
        text = target.read_text(encoding="utf-8")
    except Exception:
        return {}
    data = _parse_dotenv(text)
    for k, v in data.items():
        if override or k not in os.environ:
            os.environ[k] = v
    return data



@dataclass(frozen=True, slots=True)
class Config:
    """Immutable runtime configuration."""

    # --- GTK backend / diagnostics -------------------------------------
    gdk_backend: str = "x11"
    debug: bool = False
    debug_log_path: str = field(default_factory=lambda: str(default_debug_log_path()))

    # --- Timing (milliseconds unless the name says otherwise) -----------
    stats_interval_ms: int = 850
    frame_interval_ms: int = 16
    pointer_poll_ms: int = 80

    # --- Edge dock / reveal --------------------------------------------
    peek_px: int = 14
    edge_margin_px: int = 0
    monitor: str = "primary"  # primary|cursor|index:N
    reveal_duration_s: float = 0.55
    hide_duration_s: float = 0.50
    hide_grace_s: float = 1.00
    reveal_cooldown_s: float = 0.30
    reveal_abort_s: float = 0.12
    intro_delay_ms: int = 80
    intro_visible_ms: int = 1600

    # --- Gauge value smoothing (applied once per frame) ----------------
    gauge_ease: float = 0.035
    gauge_snap: float = 0.0004

    # --- Construction ---------------------------------------------------

    @classmethod
    def from_env(cls, environ: Mapping[str, str] | None = None) -> "Config":
        """Build a config from environment variables.

        Unset or malformed values silently fall back to the defaults, so a
        typo in an environment variable can never stop the panel from
        starting.

        Args:
            environ: Mapping to read from. Defaults to ``os.environ``.
        """
        env = os.environ if environ is None else environ
        # NOTE: a fresh instance supplies the defaults. Reading them off the
        # class does not work with ``slots=True``, where class attributes are
        # replaced by member descriptors.
        base = cls()
        return cls(
            gdk_backend=env.get("SYSMON_GDK_BACKEND", base.gdk_backend),
            debug=_env_bool(env.get("SYSMON_DEBUG"), base.debug),
            debug_log_path=env.get("SYSMON_DEBUG_LOG", base.debug_log_path),
            stats_interval_ms=_env_int(
                env.get("SYSMON_STATS_INTERVAL_MS"), base.stats_interval_ms
            ),
            frame_interval_ms=_env_int(env.get("SYSMON_FRAME_INTERVAL_MS"), base.frame_interval_ms),
            pointer_poll_ms=_env_int(env.get("SYSMON_POINTER_POLL_MS"), base.pointer_poll_ms),
            peek_px=_env_int(env.get("SYSMON_PEEK_PX"), base.peek_px),
            edge_margin_px=_env_int(env.get("SYSMON_EDGE_MARGIN_PX"), base.edge_margin_px),
            monitor=env.get("SYSMON_MONITOR", base.monitor),
            reveal_duration_s=_env_float(env.get("SYSMON_REVEAL_DURATION_S"), base.reveal_duration_s),
            hide_duration_s=_env_float(env.get("SYSMON_HIDE_DURATION_S"), base.hide_duration_s),
            hide_grace_s=_env_float(env.get("SYSMON_HIDE_GRACE_S"), base.hide_grace_s),
            reveal_cooldown_s=_env_float(
                env.get("SYSMON_REVEAL_COOLDOWN_S"), base.reveal_cooldown_s
            ),
        )
