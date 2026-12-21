"""Tests for the hover policy.

These are the rules the panel must honor:

1. trusted pointer over the panel  -> open, forever, no matter the time;
2. pointer leaves                  -> close after ``hide_grace_s``;
3. stale (untrusted) coordinates   -> may not keep the panel open forever.
"""

from __future__ import annotations

import pytest

from sysmon_panel.config import Config
from sysmon_panel.ui.hover import HoverController, PointerSample


def sample(
    ts: float,
    *,
    inside: bool,
    trusted: bool = True,
    source: str = "x11",
) -> PointerSample:
    return PointerSample(
        x=100 if inside else 10,
        y=100 if inside else 10,
        source=source,
        inside=inside,
        trusted=trusted,
        timestamp=ts,
    )


def make_controller() -> HoverController:
    return HoverController(Config(hide_grace_s=1.0, reveal_cooldown_s=0.3))


# ----- rule 1: stays open while the pointer is over the panel ------------


def test_stays_open_while_trusted_pointer_is_inside() -> None:
    ctrl = make_controller()
    # Ten seconds of stationary, non-moving samples: must stay open.
    for i in range(100):
        assert ctrl.update(sample(i * 0.1, inside=True)) is True


def test_intro_hold_forces_open_regardless_of_pointer() -> None:
    ctrl = make_controller()
    ctrl.hold_until(5.0)
    assert ctrl.update(sample(1.0, inside=False, trusted=False)) is True
    ctrl.release_hold()
    assert ctrl.update(sample(5.1, inside=False, trusted=False)) is False


# ----- rule 2: closes after the grace period once the pointer leaves ------


def test_closes_grace_period_after_leave() -> None:
    ctrl = make_controller()
    assert ctrl.update(sample(1.0, inside=True)) is True
    # Pointer leaves at t=1.0; still open during the grace window.
    assert ctrl.update(sample(1.4, inside=False)) is True
    assert ctrl.update(sample(1.7, inside=False)) is True
    # 1.0 s after the last inside evidence -> closed.
    assert ctrl.update(sample(2.05, inside=False)) is False
    assert ctrl.update(sample(5.0, inside=False)) is False


def test_closes_even_when_pointer_keeps_moving_outside() -> None:
    """Motion outside must not postpone the hide (rule 2: moving or not)."""
    ctrl = make_controller()
    assert ctrl.update(sample(1.0, inside=True)) is True
    for i in range(30):
        ts = 1.1 + i * 0.05
        expected_open = (ts - 1.0) < 1.0
        assert ctrl.update(sample(ts, inside=False)) is expected_open


def test_reentering_within_grace_cancels_the_hide() -> None:
    ctrl = make_controller()
    ctrl.update(sample(1.0, inside=True))
    ctrl.update(sample(1.5, inside=False))
    assert ctrl.update(sample(1.7, inside=True)) is True
    # The anchor moved to 1.7, so a later leave gets a fresh grace window.
    assert ctrl.update(sample(2.4, inside=False)) is True
    assert ctrl.update(sample(2.8, inside=False)) is False


def test_never_open_before_any_inside_evidence() -> None:
    ctrl = make_controller()
    assert ctrl.update(sample(10.0, inside=False)) is False


# ----- rule 3: stale coordinates cannot pin the panel open ----------------


def test_untrusted_inside_does_not_pin_open_when_x11_available() -> None:
    """The regression this design exists for: frozen GDK coords + X11 present."""
    ctrl = make_controller()
    # X11 works at first: pointer genuinely inside.
    assert ctrl.update(sample(1.0, inside=True, trusted=True)) is True
    # Now X11 stops answering and GDK freezes claiming "inside".
    for i in range(20):
        ts = 1.1 + i * 0.1
        result = ctrl.update(sample(ts, inside=True, trusted=False, source="gdk"))
        # Open only inside the grace window measured from the last *trusted* inside.
        expected = (ts - 1.0) < 1.0
        assert result is expected, f"ts={ts} expected={expected} got={result}"
    # And it stays closed afterwards, no matter how long the freeze lasts.
    assert ctrl.update(sample(50.0, inside=True, trusted=False, source="gdk")) is False


def test_untrusted_inside_keeps_open_without_any_trusted_source() -> None:
    """Pure-Wayland style session: no X11 ever, hover must still work."""
    ctrl = make_controller()
    assert ctrl.update(sample(1.0, inside=True, trusted=False, source="gdk")) is True
    assert ctrl.update(sample(1.5, inside=True, trusted=False, source="gdk")) is True
    # Leaving still closes after the grace period (measured from 1.5).
    assert ctrl.update(sample(2.2, inside=False, trusted=False, source="gdk")) is True
    assert ctrl.update(sample(2.6, inside=False, trusted=False, source="gdk")) is False


def test_trusted_source_seen_flag() -> None:
    ctrl = make_controller()
    assert ctrl.trusted_source_seen is False
    ctrl.update(sample(1.0, inside=False, trusted=True))
    assert ctrl.trusted_source_seen is True


def test_motion_inside_only_helps_when_no_trusted_source() -> None:
    ctrl = make_controller()
    ctrl.update(sample(1.0, inside=True, trusted=True))
    ctrl.update(sample(5.0, inside=False, trusted=True))  # long gone
    # A motion event must not resurrect it while X11 is trusted.
    ctrl.note_motion_inside(5.1)
    assert ctrl.update(sample(5.2, inside=False, trusted=True)) is False

    bare = HoverController(Config(hide_grace_s=0.8))
    bare.update(sample(1.0, inside=True, trusted=False, source="gdk"))
    bare.note_motion_inside(1.4)
    assert bare.update(sample(1.6, inside=False, trusted=False, source="gdk")) is True


# ----- reveal cooldown ----------------------------------------------------


def test_reveal_blocked_during_cooldown_after_hide() -> None:
    ctrl = make_controller()
    ctrl.note_hide(10.0)
    assert ctrl.reveal_allowed(10.1) is False
    assert ctrl.reveal_allowed(10.3) is True


def test_reveal_allowed_by_default() -> None:
    assert make_controller().reveal_allowed(100.0) is True


# ----- lifecycle ----------------------------------------------------------


def test_reset_forgets_history() -> None:
    ctrl = make_controller()
    ctrl.update(sample(1.0, inside=True))
    ctrl.note_hide(2.0)
    ctrl.reset(3.0)
    assert ctrl.inside is False
    assert ctrl.trusted_source_seen is False
    assert ctrl.last_hide == pytest.approx(3.0)
    assert ctrl.update(sample(3.1, inside=False)) is False
