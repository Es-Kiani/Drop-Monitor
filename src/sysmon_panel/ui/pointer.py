"""Global pointer position queries.

Hover detection needs *fresh* pointer coordinates. On X11/XWayland the GDK
pointer-device coordinates can freeze while the physical pointer keeps
moving, which makes leave-detection unreliable (a panel that never closes).
Xlib's ``XQueryPointer`` talks straight to the X server and returns the
current desktop coordinates, so it is preferred whenever an X display is
reachable.

Every result is reported together with a ``trusted`` flag:

* ``x11``  — coordinates come from the X server and are always current.
* anything else — coordinates come from GDK and may be stale.

Callers must treat untrusted coordinates as a hint only; see
:mod:`sysmon_panel.ui.hover` for how that becomes an open/close decision.
"""

from __future__ import annotations

import os
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_uint, c_ulong, c_void_p
from dataclasses import dataclass

import gi

gi.require_version("Gdk", "3.0")
from gi.repository import Gdk  # noqa: E402

from ..platform_compat import supports_x11

# Candidate Xlib sonames, most specific first. macOS/XQuartz uses a dylib;
# the failure is caught and reported as "no X11" by the caller.
_X11_LIBRARIES = ("libX11.so.6", "libX11.so", "libX11.dylib")

# Sources whose coordinates we consider authoritative.
_TRUSTED_SOURCES = frozenset({"x11"})


@dataclass(frozen=True, slots=True)
class PointerPosition:
    """A single global pointer reading.

    Attributes:
        x: Desktop X coordinate, or ``None`` when unknown.
        y: Desktop Y coordinate, or ``None`` when unknown.
        source: Which backend produced the reading (``x11``, ``gdk``,
            ``gdk-root``, ``window`` or ``none``).
        trusted: ``True`` only when the coordinates are known to be fresh.
    """

    x: int | None
    y: int | None
    source: str

    @property
    def known(self) -> bool:
        """True when both coordinates are available."""
        return self.x is not None and self.y is not None

    @property
    def trusted(self) -> bool:
        """True when the coordinates are known to be fresh.

        Derived from ``source`` so there is exactly one place deciding which
        backend is authoritative.
        """
        return source_is_trusted(self.source)


class PointerQuery:
    """Best-effort global pointer query with a trusted/untrusted distinction.

    The query keeps one long-lived X display connection open (opening a
    display per poll would be needlessly expensive) and transparently falls
    back to GDK when X11 is unavailable.
    """

    def __init__(self) -> None:
        self._x11 = None
        self._display = None
        self._root = None
        # Never attempt to load Xlib on platforms without it (e.g. Windows).
        self._x11_enabled = supports_x11()

    # ----- public API -------------------------------------------------

    def query(self) -> PointerPosition:
        """Return the current global pointer position."""
        if self._x11_enabled:
            pos = self._query_x11()
            if pos is not None:
                return pos
        return self._query_gdk()

    def close(self) -> None:
        """Release the X display connection (safe to call more than once)."""
        if self._x11 is not None and self._display is not None:
            try:
                self._x11.XCloseDisplay(self._display)
            except Exception:
                pass
        self._x11 = None
        self._display = None
        self._root = None

    def __enter__(self) -> "PointerQuery":
        return self

    def __exit__(self, *_exc) -> None:
        self.close()

    # ----- X11 backend ------------------------------------------------

    def _load_x11(self):
        """Load Xlib and declare the signatures we use. Returns the library or ``None``."""
        last_error: Exception | None = None
        for name in _X11_LIBRARIES:
            try:
                x11 = CDLL(name)
            except OSError as exc:  # library missing on this system
                last_error = exc
                continue

            x11.XOpenDisplay.argtypes = [c_char_p]
            x11.XOpenDisplay.restype = c_void_p
            x11.XDefaultRootWindow.argtypes = [c_void_p]
            x11.XDefaultRootWindow.restype = c_ulong
            x11.XCloseDisplay.argtypes = [c_void_p]
            x11.XCloseDisplay.restype = c_int
            x11.XQueryPointer.argtypes = [
                c_void_p,  # display
                c_ulong,  # window (root)
                POINTER(c_ulong),  # root_return
                POINTER(c_ulong),  # child_return
                POINTER(c_int),  # root_x
                POINTER(c_int),  # root_y
                POINTER(c_int),  # win_x
                POINTER(c_int),  # win_y
                POINTER(c_uint),  # mask
            ]
            x11.XQueryPointer.restype = c_int
            return x11

        # Nothing loadable; remember so we do not retry on every poll.
        if last_error is not None:
            self._x11_enabled = False
        return None

    def _open_display(self, x11):
        """Open an X display, preferring ``DISPLAY`` and falling back to common names."""
        candidates: list[bytes | None] = []
        env_display = os.environ.get("DISPLAY")
        if env_display:
            candidates.append(env_display.encode())
        # Common local X11 / XWayland displays.
        candidates.append(b":0")
        candidates.append(None)  # let Xlib read the environment itself

        seen: set[object] = set()
        for name in candidates:
            key = name if name is not None else b"<none>"
            if key in seen:
                continue
            seen.add(key)
            try:
                display = x11.XOpenDisplay(name)
            except Exception:
                display = None
            if display:
                return display
        return None

    def _ensure_x11(self) -> bool:
        """Open (or reuse) the X display connection."""
        if self._x11 is not None and self._display is not None and self._root is not None:
            return True
        try:
            x11 = self._load_x11()
            if x11 is None:
                return False
            display = self._open_display(x11)
            if display is None:
                return False
            root = c_ulong(x11.XDefaultRootWindow(display))
            if not root.value:
                try:
                    x11.XCloseDisplay(display)
                except Exception:
                    pass
                return False
            self._x11 = x11
            self._display = display
            self._root = root
            return True
        except Exception:
            self._x11 = None
            self._display = None
            self._root = None
            return False

    def _query_x11(self) -> PointerPosition | None:
        """Query the X server; returns ``None`` when X11 is unusable."""
        if not self._ensure_x11():
            return None
        try:
            root_return = c_ulong()
            child_return = c_ulong()
            root_x = c_int()
            root_y = c_int()
            win_x = c_int()
            win_y = c_int()
            mask = c_uint()
            ok = self._x11.XQueryPointer(
                self._display,
                self._root,
                byref(root_return),
                byref(child_return),
                byref(root_x),
                byref(root_y),
                byref(win_x),
                byref(win_y),
                byref(mask),
            )
            if ok:
                return PointerPosition(int(root_x.value), int(root_y.value), "x11")
        except Exception:
            # The connection broke; drop it so the next poll re-opens it.
            self.close()
        return None

    # ----- GDK fallback ------------------------------------------------

    def _query_gdk(self) -> PointerPosition:
        """Read the pointer through GDK (may be stale on XWayland)."""
        try:
            display = Gdk.Display.get_default()
            if display is None:
                return PointerPosition(None, None, "none")
            seat = display.get_default_seat()
            if seat is None:
                return PointerPosition(None, None, "none")
            device = seat.get_pointer()
            if device is None:
                return PointerPosition(None, None, "none")
            _screen, x, y = device.get_position()
            return PointerPosition(int(x), int(y), "gdk")
        except Exception:
            return PointerPosition(None, None, "none")


def source_is_trusted(source: str) -> bool:
    """True when coordinates from ``source`` may be treated as authoritative."""
    return source in _TRUSTED_SOURCES
