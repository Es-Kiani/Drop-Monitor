"""Small debug logger (disabled by default).

The panel runs as a desktop widget; logging is opt-in to avoid noisy
stderr/files. Because the default location lives in a *shared* temp
directory and the path can be overridden by an environment variable, this
logger is deliberately paranoid about where it writes:

* **no symlink following** — writes go through ``O_NOFOLLOW`` (where the OS
  provides it), so another local user cannot plant ``/tmp/…log -> ~/.bashrc``
  and have the panel truncate a victim file;
* **private permissions** — new log files are created with ``0600``;
* **refuse to clobber foreign files** — an existing file is only truncated
  when it carries this logger's marker line, so a mistyped
  ``SYSMON_DEBUG_LOG`` cannot wipe an unrelated file;
* **fail soft** — any refusal or I/O error disables logging (with one
  warning on stderr) and never breaks the panel.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
import sys
import time

# First line written into every fresh log; also the "this file is ours"
# marker checked before any truncation.
MARKER = "# drop-monitor debug log"


@dataclass
class DebugLogger:
    """File logger used only when debug mode is enabled."""

    enabled: bool
    path: str
    _warned: bool = field(default=False, init=False, repr=False)

    def __post_init__(self) -> None:
        # Resolve ``~`` once so every write targets the same file.
        self.path = os.path.expanduser(str(self.path))

    # ----- internals ---------------------------------------------------

    def _warn(self, reason: str) -> None:
        """Print one stderr warning per logger instance, then go quiet."""
        if self._warned:
            return
        self._warned = True
        print(f"drop-monitor: debug logging disabled ({reason})", file=sys.stderr, flush=True)

    @staticmethod
    def _open_flags(*, truncate: bool) -> int:
        flags = os.O_WRONLY | os.O_CREAT
        flags |= os.O_TRUNC if truncate else os.O_APPEND
        # Refuse to write *through* a symlink (classic /tmp pre-planting).
        if hasattr(os, "O_NOFOLLOW"):
            flags |= os.O_NOFOLLOW
        return flags

    def _open(self, *, truncate: bool):
        """Open the log file; returns a text handle or ``None`` (and warns)."""
        try:
            fd = os.open(self.path, self._open_flags(truncate=truncate), 0o600)
        except OSError as exc:
            self._warn(f"cannot open {self.path}: {exc.strerror or exc}")
            self.enabled = False
            return None
        return os.fdopen(fd, "w" if truncate else "a", encoding="utf-8")

    def _looks_like_our_log(self) -> bool:
        """True when the existing file is empty or starts with our marker.

        This is what stops ``SYSMON_DEBUG_LOG=/home/me/notes.txt`` from
        silently truncating a file the panel does not own.
        """
        try:
            with open(self.path, "r", encoding="utf-8", errors="replace") as fh:
                head = fh.readline(len(MARKER) + 8)
        except OSError:
            return False
        # Empty file, our marker, or a legacy "START …" first line.
        return head == "" or head.rstrip("\n") == MARKER or head.startswith("START ")

    # ----- public API --------------------------------------------------

    def reset(self) -> None:
        """Start a fresh log — but never at the expense of a foreign file."""
        if not self.enabled:
            return
        if os.path.lexists(self.path) and not self._looks_like_our_log():
            self._warn(f"{self.path} is not a drop-monitor log; refusing to truncate")
            self.enabled = False
            return
        fh = self._open(truncate=True)
        if fh is None:
            return
        try:
            fh.write(f"{MARKER}\nSTART {time.strftime('%H:%M:%S')} pid={os.getpid()}\n")
        finally:
            fh.close()

    def _write(self, line: str) -> None:
        if not self.enabled:
            return
        fh = self._open(truncate=False)
        if fh is None:
            return
        try:
            fh.write(line + "\n")
        except Exception:
            # Logging must never break the panel.
            pass
        finally:
            fh.close()

    def info(self, msg: str) -> None:
        self._write(msg)

    def error(self, where: str, exc: Exception) -> None:
        self._write(f"ERR {where}: {exc!r}")
