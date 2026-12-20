"""Platform compatibility helpers.

Drop-Monitor is developed and tested on Linux desktops, but GTK3 itself also
runs on Windows and macOS. This module isolates every place where the code
needs to know *what kind of system it is running on*:

* which GTK backend to request (X11 / Wayland / native)
* whether a graphical session looks reachable at all
* portable temp-file locations (``/tmp`` does not exist on Windows)
* whether X11-only concepts (Xlib, override-redirect windows) apply

Keeping this in one module lets the rest of the code base stay
platform-agnostic and easy to reason about.
"""

from __future__ import annotations

import os
import platform
import tempfile
from pathlib import Path

# `platform.system()` is cheap but constant for the process lifetime.
_SYSTEM = platform.system().lower()


def host_os() -> str:
    """Return a normalized OS name: ``linux``, ``darwin``, ``windows`` or ``other``."""
    if _SYSTEM.startswith("linux"):
        return "linux"
    if _SYSTEM.startswith("darwin") or _SYSTEM == "mac":
        return "darwin"
    if _SYSTEM.startswith("win"):
        return "windows"
    return "other"


def is_linux() -> bool:
    """True on Linux (the primary, best-tested target)."""
    return host_os() == "linux"


def is_windows() -> bool:
    """True on Windows."""
    return host_os() == "windows"


def supports_x11() -> bool:
    """True when attempting to load Xlib is worthwhile.

    Xlib only exists on Unix-like systems. On Windows we never try; on macOS
    it only exists when XQuartz is installed, and the loader failure is
    handled gracefully by the caller anyway.
    """
    return host_os() in {"linux", "other"}


def configure_gdk_backend(preferred: str) -> str:
    """Choose the GTK backend, honouring an explicit user choice.

    ``GDK_BACKEND`` is only set when the user has not already exported it, so
    an explicit ``GDK_BACKEND=wayland`` (or a desktop-provided value) always
    wins over the application default.

    On Linux the default is the *preferred* value passed in (``x11`` by
    default). Forcing X11 on Linux is what makes reliable edge positioning and
    the slide animation work on Wayland sessions too, because it routes the
    panel through XWayland.

    On Windows/macOS no backend is forced: GTK picks its native one.

    Returns the backend that will be used (empty string when left to GTK).
    """
    existing = os.environ.get("GDK_BACKEND")
    if existing:
        return existing
    if preferred and is_linux():
        os.environ["GDK_BACKEND"] = preferred
        return preferred
    return ""


def default_debug_log_path() -> Path:
    """Portable debug-log location.

    ``/tmp`` is hard-coded nowhere else in the project; using the system temp
    directory keeps the same command working on Windows and macOS.
    """
    return Path(tempfile.gettempdir()) / "drop-monitor-debug.log"


def has_display() -> bool:
    """Best-effort check that a graphical session is reachable.

    This is only used to print a friendlier error message; the authoritative
    test is ``Gtk.init_check``.
    """
    if host_os() in {"windows", "darwin"}:
        # Both platforms always have a desktop session when a GUI can run.
        return True
    return bool(os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY"))


def session_type() -> str:
    """Human-readable session type: ``x11``, ``wayland`` or ``unknown``."""
    if os.environ.get("WAYLAND_DISPLAY") and not os.environ.get("DISPLAY"):
        return "wayland"
    if os.environ.get("DISPLAY"):
        return "x11"
    return "unknown"


def wants_override_redirect() -> bool:
    """Whether the panel should use an override-redirect window.

    Override-redirect keeps the window manager from interfering with the slide
    animation. It is an X11/Wayland concept; on Windows/macOS the window
    manager behaves differently and the hint is skipped.
    """
    return host_os() in {"linux", "other"}
