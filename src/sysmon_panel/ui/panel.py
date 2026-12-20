"""Main GTK panel window.

This module contains window composition and hover/reveal behavior.
Visual/behavior defaults are preserved from the validated prototype.
"""

from __future__ import annotations

import math
import os
import time
from ctypes import CDLL, POINTER, byref, c_char_p, c_int, c_uint, c_ulong, c_void_p

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from ..config import Config
from ..logging_utils import DebugLogger
from ..sensors import SystemSampler, format_bytes, format_rate
from ..theme import BG, BORDER, MUTED
from .cairo_utils import hex_to_rgba
from .gauges import CircleGauge, NetGauge


class _PointerQuery:
    """Best-effort global pointer query.

    X11 XQueryPointer is preferred because it returns fresh desktop coords on
    X11/XWayland. GDK pointer coords can freeze in some cases, which breaks
    leave-detection.
    """

    def __init__(self) -> None:
        self._x11 = None
        self._dpy = None
        self._root = None

    def _open_x11(self):
        x11 = CDLL("libX11.so.6")
        x11.XOpenDisplay.argtypes = [c_char_p]
        x11.XOpenDisplay.restype = c_void_p
        x11.XDefaultRootWindow.argtypes = [c_void_p]
        x11.XDefaultRootWindow.restype = c_ulong
        x11.XQueryPointer.argtypes = [
            c_void_p, c_ulong,
            POINTER(c_ulong), POINTER(c_ulong),
            POINTER(c_int), POINTER(c_int),
            POINTER(c_int), POINTER(c_int),
            POINTER(c_uint),
        ]
        x11.XQueryPointer.restype = c_int
        x11.XCloseDisplay.argtypes = [c_void_p]
        x11.XCloseDisplay.restype = c_int

        # Prefer explicit DISPLAY; then None (Xlib uses env).
        names = []
        env_display = os.environ.get("DISPLAY")
        if env_display:
            names.append(env_display.encode())
        # Common fallback for local XWayland/X11
        names.append(b":0")
        names.append(None)

        seen = set()
        for name in names:
            key = name if name is not None else b"<none>"
            if key in seen:
                continue
            seen.add(key)
            try:
                dpy = x11.XOpenDisplay(name)
            except Exception:
                dpy = None
            if dpy:
                return x11, dpy
        return None, None

    def _ensure_x11(self) -> bool:
        if self._x11 is not None and self._dpy is not None and self._root is not None:
            return True
        try:
            x11, dpy = self._open_x11()
            if not x11 or not dpy:
                return False
            root = c_ulong(x11.XDefaultRootWindow(dpy))
            if not root.value:
                try:
                    x11.XCloseDisplay(dpy)
                except Exception:
                    pass
                return False
            self._x11 = x11
            self._dpy = dpy
            self._root = root
            return True
        except Exception:
            self._x11 = None
            self._dpy = None
            self._root = None
            return False

    def get_global(self) -> tuple[int | None, int | None, str]:
        """Return (x, y, source). source: x11|gdk|none."""
        if self._ensure_x11():
            try:
                rr = c_ulong(); cr = c_ulong()
                rx = c_int(); ry = c_int(); wx = c_int(); wy = c_int(); mask = c_uint()
                ok = self._x11.XQueryPointer(
                    self._dpy, self._root,
                    byref(rr), byref(cr),
                    byref(rx), byref(ry),
                    byref(wx), byref(wy),
                    byref(mask),
                )
                if ok:
                    return int(rx.value), int(ry.value), "x11"
            except Exception:
                self._x11 = None
                self._dpy = None
                self._root = None

        # GDK fallback (may freeze on some XWayland cases).
        try:
            display = Gdk.Display.get_default()
            if display is None:
                return (None, None, "none")
            seat = display.get_default_seat()
            if seat is None:
                return (None, None, "none")
            device = seat.get_pointer()
            if device is None:
                return (None, None, "none")
            _screen, px, py = device.get_position()
            return int(px), int(py), "gdk"
        except Exception:
            return (None, None, "none")

class SysmonPanel(Gtk.Window):
    """Edge-docked panel that reveals on hover and hides when pointer leaves."""

    def __init__(self, config: Config, logger: DebugLogger, sampler: SystemSampler) -> None:
        super().__init__(title="sysmon-panel")
        self.cfg = config
        self.log = logger
        self.sampler = sampler

        self._configure_window()
        self._build_ui()

        # Geometry / animation state
        self.geom: Gdk.Rectangle | None = None
        self.shown_x = 0
        self.hidden_x = 0
        self.y = 0
        self.current_x = 0
        self.target_x = 0
        self.anim_from = 0
        self.anim_t0 = 0.0
        self.anim_dur = self.cfg.hide_duration_s
        self.animating = False
        self.anim_mode = "droplet"
        self.hovering = False
        self.pointer_inside = False
        self._last_inside_ts = 0.0
        self._last_hide_ts = 0.0
        self._hide_delay_id: int | None = None
        # Prevent hide->reveal loop when window slides under a stationary pointer.
        self._reveal_armed = False
        self._last_outside_ts = 0.0
        self._last_global_pos: tuple[int, int] | None = None
        self._last_global_move_ts = time.monotonic()
        self._last_pointer_motion_ts = time.monotonic()
        self._pointer_stale = False
        self._pointer_query = _PointerQuery()

        self._refresh_stats()
        GLib.timeout_add(self.cfg.stats_interval_ms, self._refresh_stats)
        GLib.timeout_add(self.cfg.frame_interval_ms, self._animate_tick)
        GLib.timeout_add(self.cfg.pointer_poll_ms, self._poll_pointer)

    # ----- window/ui setup -----

    def _configure_window(self) -> None:
        self.set_decorated(False)
        self.set_app_paintable(True)
        self.set_keep_above(True)
        self.set_skip_taskbar_hint(True)
        self.set_skip_pager_hint(True)
        self.set_type_hint(Gdk.WindowTypeHint.UTILITY)
        self.set_accept_focus(False)
        self.stick()
        self.set_resizable(False)

        screen = self.get_screen()
        visual = screen.get_rgba_visual() if screen else None
        if visual:
            self.set_visual(visual)

        self.connect("destroy", Gtk.main_quit)
        self.connect("realize", self._on_realize)
        self.connect("draw", self._on_draw_window)

        # Event hooks are defensive; polling is authoritative for hover state.
        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("enter-notify-event", self._on_enter)
        self.connect("leave-notify-event", self._on_leave)
        self.connect("motion-notify-event", self._on_motion)

    def _build_ui(self) -> None:
        self.outer = Gtk.EventBox()
        self.outer.set_visible_window(False)
        self.outer.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.outer.connect("enter-notify-event", self._on_enter)
        self.outer.connect("leave-notify-event", self._on_leave)
        self.outer.connect("motion-notify-event", self._on_motion)
        self.add(self.outer)

        wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.outer.add(wrap)

        # Handle strip (visible when panel is hidden)
        handle_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        handle_wrap.set_size_request(self.cfg.peek_px + 4, -1)
        self.handle_inner = Gtk.Box()
        self.handle_inner.get_style_context().add_class("handle")
        self.handle_inner.set_size_request(3, 84)
        self.handle_inner.set_valign(Gtk.Align.CENTER)
        self.handle_inner.set_halign(Gtk.Align.CENTER)
        handle_wrap.pack_start(self.handle_inner, True, False, 0)
        wrap.pack_start(handle_wrap, False, False, 0)

        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=2)
        root.set_halign(Gtk.Align.CENTER)
        root.set_valign(Gtk.Align.FILL)
        root.set_margin_top(8)
        root.set_margin_bottom(14)
        root.set_margin_start(6)
        root.set_margin_end(6)
        wrap.pack_start(root, True, True, 0)

        self.clock = Gtk.Label(label="--:--:--")
        self.clock.set_halign(Gtk.Align.CENTER)
        self.clock.set_margin_top(4)
        self.clock.set_margin_bottom(6)
        self.clock.get_style_context().add_class("clock")
        root.pack_start(self.clock, False, False, 0)

        self.cpu = CircleGauge("cpu", "cpu", self.cfg)
        self.ram = CircleGauge("ram", "ram", self.cfg)
        self.gpu = CircleGauge("gpu", "gpu", self.cfg)
        self.net = NetGauge(self.cfg)
        self.disk = CircleGauge("disk", "disk", self.cfg)
        self.gauges = [self.cpu, self.ram, self.gpu, self.net, self.disk]
        for gauge in self.gauges:
            gauge.set_halign(Gtk.Align.CENTER)
            root.pack_start(gauge, False, False, 0)

    # ----- GTK callbacks -----

    def _on_realize(self, *_args) -> None:
        # override-redirect avoids WM move/resize interference for the slide animation.
        try:
            gdk_window = self.get_window()
            if gdk_window is not None:
                gdk_window.set_override_redirect(True)
        except Exception:
            pass

    def _on_draw_window(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        x = self.cfg.peek_px + 2
        y = 8
        ww = width - x
        hh = height - 16
        radius = 18

        # Left corners rounded. Right edge flush to monitor, with small outward bulges
        # for a droplet/adhesion feel.
        cr.new_sub_path()
        cr.move_to(x + radius, y)
        cr.line_to(x + ww - 18, y)
        cr.curve_to(x + ww - 8, y, x + ww - 2, y - 2, x + ww, y - 8)
        cr.line_to(x + ww, y + hh + 8)
        cr.curve_to(x + ww - 2, y + hh + 2, x + ww - 8, y + hh, x + ww - 18, y + hh)
        cr.line_to(x + radius, y + hh)
        cr.arc(x + radius, y + hh - radius, radius, math.pi / 2, math.pi)
        cr.line_to(x, y + radius)
        cr.arc(x + radius, y + radius, radius, math.pi, 3 * math.pi / 2)
        cr.close_path()

        cr.set_source_rgba(*hex_to_rgba(BG, 1.0))
        cr.fill_preserve()
        cr.set_source_rgba(*hex_to_rgba(BORDER, 1.0))
        cr.set_line_width(1)
        cr.stroke()
        return False

    # ----- positioning -----

    def position_initial(self) -> bool:
        self.show_all()
        GLib.timeout_add(60, self._finish_position)
        return False

    def _finish_position(self) -> bool:
        geom = self._pick_monitor_geom()
        self.geom = geom

        try:
            win = self.get_window()
            if win is not None:
                win.process_all_updates()
        except Exception as exc:
            self.log.error("process_all_updates", exc)

        win_w, win_h = self.get_size()
        if win_w <= 1:
            win_w, win_h = 144, 620

        self.shown_x = geom.x + geom.width - win_w - self.cfg.edge_margin_px
        handle_w = self.cfg.peek_px + 6
        self.hidden_x = geom.x + geom.width - handle_w
        self.y = geom.y + max(6, (geom.height - win_h) // 2)
        max_y = geom.y + geom.height - win_h - 4
        if self.y > max_y:
            self.y = max(geom.y + 4, max_y)

        # Handle height tracks panel size (1/4) for a compact collapsed state.
        try:
            self.handle_inner.set_size_request(3, max(36, win_h // 4))
        except Exception:
            pass

        off_x = geom.x + geom.width + 50
        self.current_x = off_x
        self.target_x = off_x
        self.hovering = False
        self.pointer_inside = False
        self._reveal_armed = False
        self._last_inside_ts = 0.0
        self._last_outside_ts = time.monotonic()
        self.move(off_x, self.y)

        self.log.info(
            f"init geom={geom} size={win_w}x{win_h} shown={self.shown_x} hidden={self.hidden_x} y={self.y}"
        )
        GLib.timeout_add(self.cfg.intro_delay_ms, self._slide_in_intro)
        return False

    def _pick_monitor_geom(self) -> Gdk.Rectangle:
        display = Gdk.Display.get_default()
        monitor = None
        try:
            win = self.get_window()
            if win is not None and display is not None and hasattr(display, "get_monitor_at_window"):
                monitor = display.get_monitor_at_window(win)
        except Exception:
            monitor = None
        if monitor is None and display is not None:
            monitor = display.get_primary_monitor() or display.get_monitor(0)
        if monitor is None:
            # Fallback for unusual environments.
            return Gdk.Rectangle()
        return monitor.get_workarea()

    def _slide_in_intro(self) -> bool:
        # Intro reveal should not trigger sticky hover state by itself.
        self._last_inside_ts = 0.0
        self._last_outside_ts = time.monotonic()
        self._reveal_armed = not self._pointer_is_over_window()
        self._start_anim(self.shown_x, 0.50, mode="droplet")
        GLib.timeout_add(self.cfg.intro_visible_ms, self._auto_hide_after_intro)
        return False

    def _auto_hide_after_intro(self) -> bool:
        # After intro, only stay open when pointer is actually over panel.
        if not self._pointer_is_over_window():
            self.hovering = False
            self._reveal_armed = True
            self.hide_panel()
        return False

    # ----- pointer / hover -----

    def _pointer_global(self) -> tuple[int | None, int | None, str]:
        """Best-effort global pointer position (desktop coords)."""
        try:
            px, py, src = self._pointer_query.get_global()
            if px is not None:
                return int(px), int(py), str(src)
        except Exception:
            pass

        # Fallback: GDK root pointer.
        try:
            screen = Gdk.Screen.get_default()
            if screen is not None:
                root = screen.get_root_window()
                if root is not None:
                    _win, x, y, _mask = root.get_pointer()
                    return int(x), int(y), "gdk-root"
        except Exception:
            pass
        return (None, None, "none")

    def _pointer_in_window(self) -> tuple[bool, float, float, int, int] | None:
        """Window-relative pointer state. Most reliable for hover hit-testing."""
        try:
            win = self.get_window()
            display = Gdk.Display.get_default()
            if win is None or display is None:
                return None
            seat = display.get_default_seat()
            if seat is None:
                return None
            device = seat.get_pointer()
            if device is None:
                return None
            try:
                _wnd, rx, ry, _state = win.get_device_position_double(device)
            except Exception:
                _wnd, rx, ry, _state = win.get_device_position(device)
            ww, wh = self.get_size()
            inside = (0 <= rx < ww) and (0 <= ry < wh)
            return inside, float(rx), float(ry), ww, wh
        except Exception:
            return None

    def _window_contains_global(self, px: int, py: int) -> bool:
        try:
            wx, wy = self.get_position()
            ww, wh = self.get_size()
        except Exception:
            return False
        return (wx <= px < wx + ww) and (wy <= py < wy + wh)

    def _pointer_is_over_window(self) -> bool:
        """Robust hover test."""
        px, py, src = self._pointer_global()
        if px is not None:
            inside = self._window_contains_global(px, py)
            # Fresh X11 coords are trusted.
            if src == "x11":
                return inside
            # Fallback coords can freeze under XWayland; don't trust frozen "inside".
            if inside and self._pointer_stale:
                return False
            return inside

        rel = self._pointer_in_window()
        if rel is not None:
            return bool(rel[0])
        return False

    def _poll_pointer(self) -> bool:
        """Authoritative hover detection (polling)."""
        try:
            if self.geom is None:
                return True

            now = time.monotonic()
            is_hidden = (self.target_x == self.hidden_x and not self.animating)
            is_hiding = (self.target_x == self.hidden_x and self.animating)
            is_fully_shown = (self.target_x == self.shown_x and not self.animating)

            px, py, psrc = self._pointer_global()
            try:
                wx, wy = self.get_position()
                ww, wh = self.get_size()
            except Exception:
                wx, wy = int(self.current_x), int(self.y)
                ww, wh = self.get_size()

            inside = False
            rx = ry = -1.0
            pointer_source = "none"
            if px is not None:
                pos = (int(px), int(py))
                if self._last_global_pos != pos:
                    self._last_global_pos = pos
                    self._last_global_move_ts = now
                inside = (wx <= px < wx + ww) and (wy <= py < wy + wh)
                rx = float(px - wx)
                ry = float(py - wy)
                pointer_source = str(psrc)
            else:
                rel = self._pointer_in_window()
                if rel is not None:
                    inside, rx, ry, ww, wh = rel
                    pointer_source = "window"

            global_age = now - self._last_global_move_ts
            motion_age = now - self._last_pointer_motion_ts
            # X11 coords are trusted/fresh even when stationary (no movement => same coords).
            # GDK coords can freeze while pointer actually moved (untrusted).
            if pointer_source == "x11":
                self._pointer_stale = False
            elif pointer_source == "window":
                self._pointer_stale = False
            else:
                self._pointer_stale = (global_age > 0.8 and motion_age > 0.8)

            stale_inside = bool(inside and self._pointer_stale)
            hidden_stale_block = bool(is_hidden and stale_inside)

            # Untrusted frozen coords (GDK fallback can freeze). Cannot prove pointer left;
            # close after grace when no fresh motion instead of staying stuck open.
            if stale_inside and is_hidden:
                inside = False
                pointer_source = f"{pointer_source}-hiding"
                self._last_inside_ts = min(self._last_inside_ts, now - self.cfg.hide_grace_s - 0.1)
            elif stale_inside and self.target_x == self.shown_x:
                if motion_age >= self.cfg.hide_grace_s and (now - max(self.anim_t0, self._last_hide_ts)) >= 0.4:
                    inside = False
                    pointer_source = f"{pointer_source}-stale-timeout"
                    self._last_inside_ts = min(self._last_inside_ts, now - self.cfg.hide_grace_s - 0.1)
                else:
                    pointer_source = f"{pointer_source}-stale-grace"

            self.pointer_inside = bool(inside)
            if inside:
                self._last_inside_ts = now
            else:
                self._last_outside_ts = now
                # Arm reveal only after pointer was truly outside for a moment.
                if (now - self._last_hide_ts) >= self.cfg.reveal_cooldown_s and (
                    now - max(self._last_inside_ts, self._last_hide_ts)
                ) >= 0.12:
                    self._reveal_armed = True

            if self.cfg.debug and (now - getattr(self, "_last_dbg", 0.0) > 0.6):
                self._last_dbg = now
                self.log.info(
                    f"poll gxy={px},{py} rel={rx:.0f},{ry:.0f} win={wx},{wy},{ww},{wh} "
                    f"inside={inside} hidden={is_hidden} shown={is_fully_shown} tx={self.target_x} "
                    f"anim={self.animating} hover={self.hovering} armed={self._reveal_armed} "
                    f"src={pointer_source} gage={global_age:.2f} mage={motion_age:.2f} "
                    f"stale={self._pointer_stale}"
                )

            # Hidden: reveal only on a fresh hover (pointer came from outside).
            if is_hidden:
                can_reveal = (
                    inside
                    and self._reveal_armed
                    and (now - self._last_hide_ts) >= self.cfg.reveal_cooldown_s
                )
                trusted_reveal = can_reveal and (
                    pointer_source == "x11" or not hidden_stale_block
                )
                if trusted_reveal:
                    self.hovering = True
                    self._last_inside_ts = now
                    if pointer_source == "x11":
                        self._last_pointer_motion_ts = now
                    self._reveal_armed = False
                    self.log.info(
                        f"reveal trigger rel={rx:.0f},{ry:.0f} gxy={px},{py} "
                        f"win={wx},{wy} src={pointer_source}"
                    )
                    self._start_anim(self.shown_x, self.cfg.reveal_duration_s, mode="droplet")
                elif not inside:
                    self.hovering = False
                    if (now - self._last_hide_ts) >= 0.05:
                        self._reveal_armed = True
                return True

            # Hiding: never re-open because panel slid under a stationary cursor.
            if is_hiding:
                if not inside:
                    self.hovering = False
                return True

            # While revealing/opening: keep open only while pointer is inside.
            if self.animating:
                if inside:
                    self.hovering = True
                    self._last_inside_ts = now
                elif (now - self._last_inside_ts) >= 0.08:
                    self.hovering = False
                    self.hide_panel()
                return True

            if inside:
                self.hovering = True
                return True

            # Fully shown but pointer outside: hide after grace period.
            self.hovering = False
            outside_for = now - self._last_inside_ts
            if is_fully_shown and outside_for >= self.cfg.hide_grace_s:
                self.log.info(
                    f"hide now rel={rx:.0f},{ry:.0f} gxy={px},{py} win={wx},{wy},{ww},{wh} "
                    f"dt={outside_for:.2f} src={pointer_source}"
                )
                self.hide_panel()
            return True
        except Exception as exc:
            self.log.error("poll_pointer", exc)
            return True

    def _on_enter(self, _widget: Gtk.Widget, _event: Gdk.EventCrossing) -> bool:
        """Defensive enter handler; polling remains authoritative."""
        now = time.monotonic()
        if (now - self._last_hide_ts) < 0.25:
            return False

        is_hidden = (self.target_x == self.hidden_x and not self.animating)
        px, py, src = self._pointer_global()
        real_inside = (px is not None and self._window_contains_global(px, py))
        trusted_inside = bool(real_inside and src == "x11")

        if is_hidden:
            # Reveal only on fresh hover with trusted inside evidence.
            if self._reveal_armed and trusted_inside:
                self.hovering = True
                self._last_inside_ts = now
                self._last_pointer_motion_ts = now
                self._reveal_armed = False
                self.log.info(f"enter reveal src={src} gxy={px},{py}")
                self._start_anim(self.shown_x, self.cfg.reveal_duration_s, mode="droplet")
            return False

        # Visible panel: only X11-confirmed inside refreshes keep-open state.
        if trusted_inside:
            self.hovering = True
            self._last_inside_ts = now
            self._last_pointer_motion_ts = now
            self._cancel_hide_delay()
            if self.target_x != self.shown_x and not self.animating:
                self._start_anim(self.shown_x, 0.30, mode="droplet")
            self.log.info(f"enter-notify trusted src={src}")
        else:
            # Do not refresh hover timers from stale/untrusted enter events.
            self.log.info(f"enter-notify ignored src={src} inside={real_inside} gxy={px},{py}")
        return False

    def _on_motion(self, _widget: Gtk.Widget, event: Gdk.EventMotion) -> bool:
        now = time.monotonic()
        px, py, src = self._pointer_global()
        if px is not None and src == "x11":
            if not self._window_contains_global(px, py):
                # Pointer is actually outside (stale GTK motion event). Start hide.
                self.hovering = False
                self.pointer_inside = False
                self._last_outside_ts = now
                self._last_inside_ts = min(self._last_inside_ts, now)
                if not self._hide_delay_id and self.target_x != self.hidden_x:
                    self._hide_delay_id = GLib.timeout_add(80, self._delayed_hide)
                return False
            # Trusted inside.
            self._last_pointer_motion_ts = now
            self._last_inside_ts = now
            self.pointer_inside = True
            self.hovering = True
            self._last_global_pos = (int(px), int(py))
            self._last_global_move_ts = now
            return False

        # Fallback (no trusted X11 coords): accept motion only as weak signal.
        # Do not refresh timestamps if global coords look frozen/stale.
        if not self._pointer_stale:
            self._last_pointer_motion_ts = now
            self._last_inside_ts = now
            self.pointer_inside = True
            self.hovering = True
            try:
                wx, wy = self.get_position()
                self._last_global_pos = (int(wx + event.x), int(wy + event.y))
                self._last_global_move_ts = now
            except Exception:
                pass
        return False

    def _on_leave(self, _widget: Gtk.Widget, _event: Gdk.EventCrossing) -> bool:
        """Defensive leave handler."""
        if self.target_x == self.hidden_x:
            return False

        now = time.monotonic()
        px, py, src = self._pointer_global()
        if px is not None and src == "x11":
            if self._window_contains_global(px, py):
                # Fresh real coords: still inside.
                self._last_inside_ts = now
                self.hovering = True
                self.pointer_inside = True
                return False
            # Fresh real coords: definitely outside.
            self.hovering = False
            self.pointer_inside = False
            self._last_outside_ts = now
            self._last_inside_ts = min(self._last_inside_ts, now)
            if not self._hide_delay_id:
                self.log.info(f"leave-notify -> schedule hide (x11 outside gxy={px},{py})")
                self._hide_delay_id = GLib.timeout_add(80, self._delayed_hide)
            self.hide_panel()
            return False

        # Fallback path (untrusted coords): do not keep open forever.
        self.hovering = False
        self.pointer_inside = False
        self._last_outside_ts = now
        self._last_inside_ts = min(self._last_inside_ts, now)
        if not self._hide_delay_id:
            self.log.info("leave-notify -> schedule hide (fallback)")
            self._hide_delay_id = GLib.timeout_add(80, self._delayed_hide)
        self.hide_panel()
        return False

    def _delayed_hide(self) -> bool:
        self._hide_delay_id = None
        try:
            if self._pointer_is_over_window():
                self.hovering = True
                self._last_inside_ts = time.monotonic()
                if self.target_x != self.shown_x and not self.animating:
                    self._start_anim(self.shown_x, 0.24, mode="droplet")
                self.log.info("delayed hide cancelled: pointer inside window")
                return False
        except Exception as exc:
            self.log.error("delayed_hide", exc)

        now = time.monotonic()
        px, py, src = self._pointer_global()
        if px is not None and src == "x11":
            if self._window_contains_global(px, py):
                self.hovering = True
                self._last_inside_ts = now
                return False
            # definitely outside by fresh X11 coords
        else:
            # Fallback untrusted coords: only cancel hide on very recent real motion.
            motion_age = now - self._last_pointer_motion_ts
            if (not self._pointer_stale) and motion_age < 0.2 and self._pointer_is_over_window():
                self.hovering = True
                self._last_inside_ts = now
                return False

        outside_for = now - self._last_inside_ts
        if outside_for >= self.cfg.hide_grace_s:
            self.hovering = False
            self.log.info(f"delayed hide -> hide_panel dt={outside_for:.2f} stale={self._pointer_stale} src={src}")
            self.hide_panel()
        else:
            wait_ms = max(40, int((self.cfg.hide_grace_s - outside_for) * 1000))
            self._hide_delay_id = GLib.timeout_add(wait_ms, self._delayed_hide)
        return False

    # ----- animation / stats -----

    def _cancel_hide_delay(self) -> None:
        if self._hide_delay_id:
            GLib.source_remove(self._hide_delay_id)
            self._hide_delay_id = None

    def _start_anim(self, target_x: int, duration_s: float, mode: str = "droplet") -> None:
        target_x = int(target_x)
        if self.target_x == target_x and (self.animating or abs(self.current_x - target_x) < 2):
            return
        if target_x == self.shown_x:
            self._cancel_hide_delay()
        self.anim_from = self.current_x
        self.target_x = target_x
        self.anim_t0 = time.monotonic()
        self.anim_dur = max(0.14, float(duration_s))
        self.anim_mode = mode
        self.animating = True
        self.log.info(
            f"anim from={self.anim_from} to={self.target_x} dur={self.anim_dur} mode={mode} cur={self.current_x}"
        )

    def hide_panel(self) -> None:
        if self.hovering and not self._pointer_stale:
            return
        if self.target_x == self.hidden_x and (self.animating or abs(self.current_x - self.hidden_x) < 2):
            return
        self._last_hide_ts = time.monotonic()
        # Require a real outside->inside transition before next reveal.
        over = self._pointer_is_over_window()
        self._reveal_armed = not (over and not self._pointer_stale)
        if over and self._pointer_stale:
            # Frozen pointer under hidden/shrinking panel: don't auto-reopen.
            self.hovering = False
        self._start_anim(self.hidden_x, self.cfg.hide_duration_s, mode="droplet")

    def _animate_tick(self) -> bool:
        if self.animating:
            t = (time.monotonic() - self.anim_t0) / max(0.01, self.anim_dur)
            if t >= 1.0:
                t = 1.0
                self.animating = False

            revealing = self.target_x == self.shown_x
            if self.anim_mode == "droplet":
                if revealing:
                    # Smooth water-like pull out.
                    eased = 1 - pow(1 - t, 3)
                    wobble = math.sin(t * math.pi) * (1 - t) * 0.015
                    eased = eased + wobble
                    if t >= 1.0:
                        eased = 1.0
                else:
                    # Smooth return to edge.
                    eased = t * t * (3 - 2 * t)
            else:
                eased = 1 - pow(1 - t, 3)

            self.current_x = int(self.anim_from + (self.target_x - self.anim_from) * eased)
            try:
                self.move(self.current_x, self.y)
            except Exception:
                pass

        # Smooth gauge values every frame.
        for gauge in self.gauges:
            gauge.animate_step()
        return True

    def _refresh_stats(self) -> bool:
        # Clock
        self.clock.set_markup(
            f"<span foreground='{MUTED}' font='10.5' weight='700'>{time.strftime('%H:%M:%S')}</span>"
        )

        cpu = self.sampler.sample_cpu()
        self.cpu.set_data(cpu.percent / 100.0, f"{cpu.cores} cores")

        mem = self.sampler.sample_memory()
        self.ram.set_data(
            mem.percent / 100.0,
            f"{format_bytes(mem.used_bytes)}/{format_bytes(mem.total_bytes)}",
        )

        gpu = self.sampler.sample_gpu()
        if not gpu.available:
            self.gpu.set_data(0.0, "N/A")
        else:
            self.gpu.set_data(gpu.percent / 100.0, gpu.label)

        net, disk = self.sampler.sample_network_and_disk()
        self.net.set_data(
            net.down_frac,
            net.up_frac,
            f"↓ {format_rate(net.down_bps)}",
            f"↑ {format_rate(net.up_bps)}",
        )
        self.disk.set_data(disk.activity_frac, disk.label)
        return True
