"""UI package for Drop-Monitor.

Submodules are imported lazily so that pure-logic modules
(:mod:`sysmon_panel.ui.hover`, :mod:`sysmon_panel.ui.cairo_utils`) can be
imported — and unit tested — without pulling in the whole GTK stack.
"""

from __future__ import annotations

from typing import Any

__all__ = ["CircleGauge", "NetGauge"]


def __getattr__(name: str) -> Any:
    """Expose the gauge widgets without importing GTK at package import time."""
    if name in __all__:
        from .gauges import CircleGauge, NetGauge

        return {"CircleGauge": CircleGauge, "NetGauge": NetGauge}[name]
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
