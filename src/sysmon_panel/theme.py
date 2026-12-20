"""Visual theme tokens.

Centralized to keep the UI consistent. Current values represent the locked visual baseline.
"""

from __future__ import annotations

# Base palette
BG = "#0b1214"
BORDER = "#1a2d31"
TRACK = "#18272a"
TEXT = "#f7fbfb"
MUTED = "#d2dcdc"

# Per-metric accent colors: (primary, secondary)
COLORS: dict[str, tuple[str, str]] = {
    "cpu": ("#57d3c8", "#1f8f89"),
    "ram": ("#8aa7ff", "#4f6fe0"),
    "gpu": ("#ff9ad1", "#d35f9f"),
    "net": ("#7ee08a", "#3ea75a"),
    "disk": ("#ffc56d", "#d89235"),
}

# Network upload accent (download uses COLORS["net"]).
NET_UP = ("#7dc7ff", "#3f86d8")
