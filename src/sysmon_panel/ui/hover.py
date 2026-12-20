"""Hover / reveal policy for the edge panel.

Two rules drive the whole design:

1. **While the pointer is over the panel it stays open** — regardless of how
   long it sits there or whether it moves.
2. **Once the pointer leaves the panel it closes after a short grace period**
   (0.8 s by default), whether or not the pointer keeps moving.

Both rules are easy to break when pointer coordinates are stale, so the
controller only extends the "open" window from *credible* evidence that the
pointer is inside:

* **trusted** coordinates (X server) refresh the anchor on every sample;
* **untrusted** coordinates (GDK fallback) refresh it only when no trusted
  source has ever been available (e.g. a pure-Wayland session).

That asymmetry is the fix for a panel that used to stay open forever: frozen
GDK coordinates claiming "inside" can no longer keep it open past the grace
period, while genuine X11 coordinates keep it open indefinitely.

Design notes
------------
* **Pure logic** — no GTK, no timers, no I/O. The panel feeds pointer samples
  in and executes the returned decision, which keeps the behavior
  unit-testable and auditable (see ``tests/test_hover.py``).
* **No animation state** — the controller only answers "should the panel be
  open?". The panel owns sliding; the two are wired together in
  ``SysmonPanel._sync_animation``.
* **No mid-flight reversals** — the panel never reverses a running slide, so
  a transient reading can not cause jitter or an open/close oscillation.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
import time

from ..config import Config


@dataclass(frozen=True, slots=True)
class PointerSample:
    """One pointer reading fed to the controller.

    Attributes:
        x: Desktop X coordinate (``None`` when only window-relative data is
            available).
        y: Desktop Y coordinate (``None`` when only window-relative data is
            available).
        source: Backend that produced the reading (``x11``, ``gdk``,
            ``gdk-root``, ``window``, ``none``).
        inside: Whether the pointer is over the panel window.
        trusted: Whether the coordinates are known to be fresh.
        timestamp: Monotonic timestamp of the reading.
    """

    x: int | None
    y: int | None
    source: str
    inside: bool
    trusted: bool
    timestamp: float


class HoverController:
    """Decides whether the panel should be open, from pointer samples.

    The controller keeps a single "last credible inside" anchor. The panel is
    open while that anchor is younger than ``hide_grace_s``, so:

    * trusted + inside  → anchor refreshed every sample → open forever;
    * trusted + outside → anchor freezes → closes ``hide_grace_s`` later;
    * untrusted + inside (trusted source seen before) → anchor *not*
      refreshed → closes after the grace period instead of sticking open.
    """

    def __init__(self, config: Config, clock: Callable[[], float] = time.monotonic) -> None:
        self._cfg = config
        self._clock = clock

        self._last_inside: float | None = None
        self._last_hide: float = 0.0
        self._hold_until: float = 0.0
        self._trusted_seen = False
        self._inside = False

    # ----- introspection ----------------------------------------------

    @property
    def inside(self) -> bool:
        """Whether the most recent sample reported the pointer over the panel."""
        return self._inside

    @property
    def last_hide(self) -> float:
        """Monotonic timestamp of the last hide request (0.0 before the first)."""
        return self._last_hide

    @property
    def trusted_source_seen(self) -> bool:
        """Whether a trusted (X11) reading has been observed this session."""
        return self._trusted_seen

    # ----- transitions -------------------------------------------------

    def reset(self, now: float | None = None) -> None:
        """Forget all hover history (used when the panel is repositioned)."""
        self._last_inside = None
        self._last_hide = 0.0
        self._hold_until = 0.0
        self._trusted_seen = False
        self._inside = False
        if now is not None:
            self._last_hide = now

    def note_hide(self, now: float) -> None:
        """Record that a hide animation started (starts the reveal cooldown)."""
        self._last_hide = now

    def hold_until(self, until: float) -> None:
        """Keep the panel open at least until ``until`` (used by the intro animation)."""
        self._hold_until = until

    def release_hold(self) -> None:
        """End a :meth:`hold_until` period; normal rules apply from now on."""
        self._hold_until = 0.0

    def note_motion_inside(self, now: float) -> None:
        """Weak "inside" evidence from a GTK motion event.

        Only used when no trusted coordinate source is available. On X11 the
        X server coordinates are authoritative and a motion event must never
        override them — otherwise a stream of stale synthetic events could
        keep the panel open forever.
        """
        if not self._trusted_seen:
            self._last_inside = now

    def reveal_allowed(self, now: float | None = None) -> bool:
        """Whether a reveal may start right now (cooldown guard)."""
        now = self._clock() if now is None else now
        return (now - self._last_hide) >= self._cfg.reveal_cooldown_s

    # ----- main entry point -------------------------------------------

    def update(self, sample: PointerSample) -> bool:
        """Consume one sample and return whether the panel should be open."""
        now = sample.timestamp
        self._inside = sample.inside

        if sample.trusted:
            self._trusted_seen = True
            if sample.inside:
                self._last_inside = now
        elif sample.inside and not self._trusted_seen:
            # No trusted source has ever been available: fall back to the
            # GDK hint so hover still works on pure-Wayland sessions.
            self._last_inside = now
        # NOTE: untrusted "inside" while a trusted source exists deliberately
        # does NOT refresh the anchor. Stale coordinates must not keep the
        # panel open past the grace period.

        # Intro animation: stay open regardless of the pointer.
        if now < self._hold_until:
            return True

        if self._last_inside is None:
            # Never observed the pointer over the panel → stay closed.
            return False
        return (now - self._last_inside) < self._cfg.hide_grace_s
