"""Small debug logger (disabled by default).

The panel runs as a desktop widget; logging is opt-in to avoid noisy stderr/files.
"""

from __future__ import annotations

from dataclasses import dataclass
import os
import time


@dataclass
class DebugLogger:
    """File logger used only when debug mode is enabled."""

    enabled: bool
    path: str

    def _write(self, line: str) -> None:
        if not self.enabled:
            return
        try:
            with open(self.path, "a", encoding="utf-8") as fh:
                fh.write(line + "\n")
        except Exception:
            # Logging must never break the panel.
            pass

    def reset(self) -> None:
        if not self.enabled:
            return
        try:
            with open(self.path, "w", encoding="utf-8") as fh:
                fh.write(f"START {time.strftime('%H:%M:%S')} pid={os.getpid()}\n")
        except Exception:
            pass

    def info(self, msg: str) -> None:
        self._write(msg)

    def error(self, where: str, exc: Exception) -> None:
        self._write(f"ERR {where}: {exc!r}")
