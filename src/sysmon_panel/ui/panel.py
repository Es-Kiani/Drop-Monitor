"""Main GTK panel window.

Responsibilities of this module:

* build the widget tree and paint the panel background (visual baseline);
* position the window against the right screen edge;
* drive the reveal/hide slide animation;
* translate pointer samples into :class:`HoverController` decisions.

Hover *policy* lives in :mod:`sysmon_panel.ui.hover`; pointer *acquisition*
lives in :mod:`sysmon_panel.ui.pointer`. This module only wires them to GTK,
which keeps the delicate hover behavior isolated and testable.
"""

from __future__ import annotations

import math
import time

import cairo
import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
from gi.repository import Gdk, GLib, Gtk  # noqa: E402

from ..config import Config
from ..logging_utils import DebugLogger
from ..platform_compat import wants_override_redirect
from ..sensors import SystemSampler
from ..theme import BG, BORDER, MUTED
from .cairo_utils import hex_to_rgba
from .gauges import CircleGauge, NetGauge
from .hover import HoverController, PointerSample
from .pointer import PointerQuery

# Window defaults used before the first real size query succeeds.
_FALLBACK_WIDTH = 146
_FALLBACK_HEIGHT = 740


class SysmonPanel(Gtk.Window):
    """Edge-docked panel that reveals on hover and hides when the pointer leaves."""

    def __init__(self, config: Config, logger: DebugLogger, sampler: SystemSampler) -> None:
        super().__init__(title="drop-monitor")
        self.cfg = config
        self.log = logger
        self.sampler = sampler

        # Pointer acquisition and hover policy are injected, not inline.
        self.pointer = PointerQuery()
        self.hover = HoverController(config)
        # Fresh GTK-local hover hint (enter/leave/motion)
        self._gtk_inside = None
        self._gtk_inside_ts = 0.0

        # Geometry / animation state (see _finish_position for how it is set).
        self.geom: Gdk.Rectangle | None = None
        self.shown_x = 0
        self.hidden_x = 0
        self.y = 0
        self.current_x = 0
        self.target_x = 0
        self.anim_from = 0
        self.anim_t0 = 0.0
        self.anim_dur = config.hide_duration_s
        self.animating = False

        self._configure_window()
        self._build_ui()
        self._start_timers()

    # ----- window / ui setup ------------------------------------------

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

        self.connect("destroy", self._on_destroy)
        self.connect("realize", self._on_realize)
        self.connect("draw", self._on_draw_window)

        # GTK pointer events only *accelerate* the poll; polling stays
        # authoritative (see _on_pointer_event).
        self.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.connect("enter-notify-event", self._on_pointer_event)
        self.connect("leave-notify-event", self._on_pointer_event)
        self.connect("motion-notify-event", self._on_motion)

    def _build_ui(self) -> None:
        self.outer = Gtk.EventBox()
        self.outer.set_visible_window(False)
        self.outer.add_events(
            Gdk.EventMask.ENTER_NOTIFY_MASK
            | Gdk.EventMask.LEAVE_NOTIFY_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
        )
        self.outer.connect("enter-notify-event", self._on_pointer_event)
        self.outer.connect("leave-notify-event", self._on_pointer_event)
        self.outer.connect("motion-notify-event", self._on_motion)
        self.add(self.outer)

        wrap = Gtk.Box(orientation=Gtk.Orientation.HORIZONTAL, spacing=0)
        self.outer.add(wrap)

        # Handle strip (the only thing visible while the panel is collapsed).
        handle_wrap = Gtk.Box(orientation=Gtk.Orientation.VERTICAL)
        handle_wrap.set_size_request(self.cfg.peek_px + 4, -1)
        self.handle_inner = Gtk.Box()
        self.handle_inner.get_style_context().add_class("handle")
        self.handle_inner.set_size_request(3, 84)
        self.handle_inner.set_valign(Gtk.Align.CENTER)
        self.handle_inner.set_halign(Gtk.Align.CENTER)
        handle_wrap.pack_start(self.handle_inner, True, False, 0)
        wrap.pack_start(handle_wrap, False, False, 0)

        # Panel body: clock on top, then the five gauges stacked vertically.
        root = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=4)
        root.set_halign(Gtk.Align.CENTER)
        root.set_valign(Gtk.Align.FILL)
        root.set_margin_top(56)     # clear top droplet lip; clock stays inside background
        root.set_margin_bottom(40)  # clear bottom droplet lip
        root.set_margin_start(6)
        root.set_margin_end(8)
        wrap.pack_start(root, True, True, 0)

        self.clock = Gtk.Label(label="--:--:--")
        self.clock.set_halign(Gtk.Align.CENTER)
        self.clock.set_margin_top(2)
        self.clock.set_margin_bottom(8)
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

    def _start_timers(self) -> None:
        """Kick off sampling, animation and pointer-poll loops."""
        self._refresh_stats()
        GLib.timeout_add(self.cfg.stats_interval_ms, self._refresh_stats)
        GLib.timeout_add(self.cfg.frame_interval_ms, self._animate_tick)
        GLib.timeout_add(self.cfg.pointer_poll_ms, self._poll_pointer)

    # ----- GTK callbacks ----------------------------------------------

    def _on_destroy(self, *_args) -> None:
        """Release native resources, then quit the main loop."""
        self.pointer.close()
        Gtk.main_quit()

    def _on_realize(self, *_args) -> None:
        # override-redirect stops the window manager from interfering with the
        # slide animation. It is an X11/Wayland concept, so it is skipped on
        # platforms without it.
        if not wants_override_redirect():
            return
        try:
            gdk_window = self.get_window()
            if gdk_window is not None:
                gdk_window.set_override_redirect(True)
        except Exception:
            pass

    def _on_draw_window(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        """Paint the panel background: rounded left corners, flush right edge."""
        width = self.get_allocated_width()
        height = self.get_allocated_height()
        x = self.cfg.peek_px + 2
        y = 30  # top inset; droplet lip drawn inside allocation  # top inset; droplet lip drawn inside allocation
        ww = width - x  # flush to right window/screen edge (no gap)
        hh = height - 60
        radius = 18

        # Left corners rounded. Right edge flush to monitor edge.
        # Top/bottom right corners: stretched droplet-like outward lip.
        cr.new_sub_path()
        cr.move_to(x + radius, y)
        cr.line_to(x + ww - 82, y)
        # top-right droplet lip (stretched outward)
        cr.curve_to(x + ww - 18, y, x + ww, y - 10, x + ww, y - 30)
        cr.line_to(x + ww, y + hh + 30)
        # bottom-right droplet lip
        cr.curve_to(x + ww, y + hh + 10, x + ww - 18, y + hh, x + ww - 82, y + hh)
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

    # ----- positioning -------------------------------------------------

    def position_initial(self) -> bool:
        """Show the window, then compute its edge position once it is mapped."""
        self.show_all()
        GLib.timeout_add(60, self._finish_position)
        return False

    def _maybe_reposition(self) -> None:
        """Re-dock when monitor geometry changes (multi-monitor safe)."""
        try:
            geom = self._pick_monitor_geom()
        except Exception:
            return
        if geom is None:
            return
        if self.geom is None:
            return
        if (geom.x, geom.y, geom.width, geom.height) == (self.geom.x, self.geom.y, self.geom.width, self.geom.height):
            return
        # recompute positions
        self.geom = geom
        win_w, win_h = self.get_size()
        if win_w <= 1:
            win_w, win_h = _FALLBACK_WIDTH, _FALLBACK_HEIGHT
        self.shown_x = geom.x + geom.width - win_w - self.cfg.edge_margin_px
        handle_w = self.cfg.peek_px + 6
        self.hidden_x = geom.x + geom.width - handle_w
        self.y = geom.y + max(6, (geom.height - win_h) // 2)
        max_y = geom.y + geom.height - win_h - 4
        if self.y > max_y:
            self.y = max(geom.y + 4, max_y)
        # snap to current target side
        self.current_x = self.shown_x if self.target_x == self.shown_x else self.hidden_x
        self.target_x = self.current_x
        try:
            self.move(self.current_x, self.y)
        except Exception:
            pass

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
            win_w, win_h = _FALLBACK_WIDTH, _FALLBACK_HEIGHT

        # Flush against the right edge of the chosen monitor.
        self.shown_x = geom.x + geom.width - win_w - self.cfg.edge_margin_px
        handle_w = self.cfg.peek_px + 6
        self.hidden_x = geom.x + geom.width - handle_w
        self.y = geom.y + max(6, (geom.height - win_h) // 2)
        max_y = geom.y + geom.height - win_h - 4
        if self.y > max_y:
            self.y = max(geom.y + 4, max_y)

        # Handle height tracks the panel size (1/4) for a compact collapsed state.
        try:
            self.handle_inner.set_size_request(3, max(36, win_h // 4))
        except Exception:
            pass

        # Start fully off-screen, then let the intro animation slide it in.
        off_x = geom.x + geom.width + 50
        self.current_x = off_x
        self.target_x = off_x
        self.hover.reset(time.monotonic())
        self.move(off_x, self.y)
        # Handle visible only while collapsed; starts collapsed/offscreen.
        try:
            self.handle_inner.set_visible(True)
        except Exception:
            pass

        self.log.info(
            f"init geom={geom} size={win_w}x{win_h} "
            f"shown={self.shown_x} hidden={self.hidden_x} y={self.y}"
        )
        GLib.timeout_add(self.cfg.intro_delay_ms, self._slide_in_intro)
        return False

    def _pick_monitor_geom(self) -> Gdk.Rectangle:
        """Work area of monitor chosen by config (multi-monitor aware)."""
        display = Gdk.Display.get_default()
        monitor = None
        choice = (getattr(self.cfg, "monitor", "primary") or "primary").strip().lower()

        def by_index(i: int):
            try:
                if display and hasattr(display, "get_n_monitors") and i < display.get_n_monitors():
                    return display.get_monitor(i)
            except Exception:
                return None
            return None

        if choice.startswith("index:"):
            try:
                monitor = by_index(int(choice.split(":", 1)[1]))
            except Exception:
                monitor = None
        elif choice == "cursor":
            # monitor under pointer
            try:
                if display:
                    seat = display.get_default_seat()
                    ptr = seat.get_pointer() if seat else None
                    if ptr:
                        _scr, x, y = ptr.get_position()
                        if hasattr(display, "get_monitor_at_point"):
                            monitor = display.get_monitor_at_point(x, y)
            except Exception:
                monitor = None

        if monitor is None:
            try:
                win = self.get_window()
                if win is not None and display is not None and hasattr(display, "get_monitor_at_window"):
                    monitor = display.get_monitor_at_window(win)
            except Exception:
                monitor = None
        if monitor is None and display is not None:
            try:
                monitor = display.get_primary_monitor() or display.get_monitor(0)
            except Exception:
                monitor = None
        if monitor is None:
            return Gdk.Rectangle()
        try:
            return monitor.get_workarea()
        except Exception:
            return monitor.get_geometry()

    def _slide_in_intro(self) -> bool:
        """Startup flourish: slide in, stay open briefly, then follow the pointer."""
        self.hover.hold_until(time.monotonic() + self.cfg.intro_visible_ms / 1000.0)
        self._start_anim(self.shown_x, 0.50)
        GLib.timeout_add(self.cfg.intro_visible_ms, self._auto_hide_after_intro)
        return False

    def _auto_hide_after_intro(self) -> bool:
        """Release the intro hold; the next poll applies normal hover rules."""
        self.hover.release_hold()
        self._poll_pointer()
        return False

    # ----- pointer sampling -------------------------------------------

    def _edge_hotzone_contains(self, px: int, py: int) -> bool:
        """True only when pointer touches the very right screen edge."""
        geom = self.geom
        if geom is None:
            return False
        # Reveal only when cursor is glued to right edge (small strip).
        edge_px = 4
        x0 = geom.x + geom.width - edge_px
        x1 = geom.x + geom.width
        # vertical band around panel only
        try:
            _wx, wy = self.get_position()
            _ww, wh = self.get_size()
            y0 = max(geom.y, wy)
            y1 = min(geom.y + geom.height, wy + wh)
        except Exception:
            y0, y1 = geom.y, geom.y + geom.height
        return (x0 <= px <= x1) and (y0 <= py <= y1)

    def _read_pointer_sample(self) -> PointerSample:
        """Build one pointer sample for the hover controller."""
        now = time.monotonic()
        pos = self.pointer.query()
        rel = self._pointer_in_window()

        rel_inside = None
        if rel is not None:
            rel_inside, _rx, _ry = rel

        # Fresh GTK enter/leave/motion hint (most reliable for this window).
        gtk_inside = None
        if self._gtk_inside is not None and (now - self._gtk_inside_ts) <= 2.0:
            gtk_inside = self._gtk_inside

        # When collapsed: reveal only from right-edge hot zone.
        # When open: keep open while pointer is inside panel.
        is_open = (self.target_x == self.shown_x)
        if not is_open:
            edge_hit = False
            if pos.known:
                edge_hit = self._edge_hotzone_contains(pos.x, pos.y)
            # Fallback: collapsed window exposes only peek strip at right edge.
            # Pointer inside that visible strip counts as edge hit.
            if not edge_hit and rel_inside is True:
                # confirm strip is actually at right edge
                try:
                    wx, wy = self.get_position()
                    ww, wh = self.get_size()
                    if self.geom is not None:
                        edge_hit = (wx + ww) >= (self.geom.x + self.geom.width - 2)
                    else:
                        edge_hit = True
                except Exception:
                    edge_hit = True
            return PointerSample(
                x=pos.x if pos.known else None,
                y=pos.y if pos.known else None,
                source=(pos.source if pos.known else "window") + "+edge",
                inside=edge_hit,
                trusted=pos.trusted if pos.known else False,
                timestamp=now,
            )

        # Open state: inside panel keeps it open; outside starts grace timer.
        if gtk_inside is not None:
            return PointerSample(
                x=pos.x if pos.known else None,
                y=pos.y if pos.known else None,
                source=(pos.source if pos.known else "window") + "+gtk",
                inside=gtk_inside,
                trusted=pos.trusted if pos.known else False,
                timestamp=now,
            )

        if rel_inside is not None:
            return PointerSample(
                x=pos.x if pos.known else None,
                y=pos.y if pos.known else None,
                source=(pos.source if pos.known else "window") + "+rel",
                inside=rel_inside,
                trusted=pos.trusted if pos.known else False,
                timestamp=now,
            )

        if pos.known:
            inside = self._window_contains(pos.x, pos.y)
            return PointerSample(
                x=pos.x, y=pos.y, source=pos.source,
                inside=inside, trusted=pos.trusted, timestamp=now,
            )

        return PointerSample(None, None, "none", False, False, now)

    def _pointer_in_window(self) -> tuple[bool, float, float] | None:
        """Window-relative pointer position, or ``None`` when unavailable."""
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
            return bool(inside), float(rx), float(ry)
        except Exception:
            return None

    def _window_contains(self, px: int, py: int) -> bool:
        """Whether a desktop coordinate falls inside the panel window."""
        try:
            wx, wy = self.get_position()
            ww, wh = self.get_size()
        except Exception:
            return False
        return (wx <= px < wx + ww) and (wy <= py < wy + wh)

    # ----- hover / animation sync -------------------------------------

    def _poll_pointer(self) -> bool:
        """Authoritative hover tick: sample the pointer and sync the animation."""
        try:
            if self.geom is None:
                return True
            sample = self._read_pointer_sample()
            should_open = self.hover.update(sample)
            self._sync_animation(should_open)
            if self.cfg.debug:
                self._log_poll(sample, should_open)
            return True
        except Exception as exc:
            self.log.error("poll_pointer", exc)
            return True

    def _sync_animation(self, should_open: bool) -> None:
        """Move the slide target to match the hover decision.

        A running animation is never reversed: the panel finishes its current
        slide and the next poll corrects the target. Reversing mid-flight is
        what used to cause jitter when a reading flickered.
        """
        if self.animating:
            return

        at_shown = self.target_x == self.shown_x
        at_hidden = self.target_x == self.hidden_x

        if should_open and at_hidden:
            if self.hover.reveal_allowed():
                self._begin_reveal()
        elif not should_open and at_shown:
            self._begin_hide()

    def _begin_reveal(self) -> None:
        self.log.info("reveal")
        self._start_anim(self.shown_x, self.cfg.reveal_duration_s)

    def _begin_hide(self) -> None:
        now = time.monotonic()
        self.hover.note_hide(now)
        self.log.info("hide")
        self._start_anim(self.hidden_x, self.cfg.hide_duration_s)

    def _on_pointer_event(self, _widget: Gtk.Widget, event: Gdk.Event) -> bool:
        """Enter/leave events update local hover hint and schedule close check."""
        now = time.monotonic()
        try:
            et = getattr(event, "type", None)
            if et == Gdk.EventType.ENTER_NOTIFY:
                self._gtk_inside = True
                self._gtk_inside_ts = now
            elif et == Gdk.EventType.LEAVE_NOTIFY:
                detail = getattr(event, "detail", None)
                if detail not in (getattr(Gdk.NotifyType, "INFERIOR", None),):
                    self._gtk_inside = False
                    self._gtk_inside_ts = now
                    delay_ms = int(max(200, self.cfg.hide_grace_s * 1000) + 120)
                    GLib.timeout_add(delay_ms, self._force_close_check)
        except Exception:
            pass
        self._poll_pointer()
        return False

    def _force_close_check(self) -> bool:
        """After leave+grace, close if pointer is not inside."""
        try:
            if self.geom is None:
                return False
            sample = self._read_pointer_sample()
            if not sample.inside:
                should_open = self.hover.update(sample)
                if not should_open:
                    self._sync_animation(False)
                    return False
                return True  # grace not elapsed yet; check again
            self._poll_pointer()
            return False
        except Exception:
            return False

    def _on_motion(self, _widget: Gtk.Widget, event: Gdk.EventMotion) -> bool:
        now = time.monotonic()
        try:
            ww, wh = self.get_size()
            if 0 <= event.x < ww and 0 <= event.y < wh:
                self._gtk_inside = True
                self._gtk_inside_ts = now
                self.hover.note_motion_inside(now)
            else:
                self._gtk_inside = False
                self._gtk_inside_ts = now
        except Exception:
            pass
        self._poll_pointer()
        return False

    # ----- animation / stats ------------------------------------------

    def _start_anim(self, target_x: int, duration_s: float) -> None:
        """Start a slide to ``target_x`` (no-op when already there)."""
        target_x = int(target_x)
        if self.target_x == target_x and (self.animating or abs(self.current_x - target_x) < 2):
            return
        # Handle is only the collapsed-state affordance; hide it when opening.
        try:
            self.handle_inner.set_visible(target_x != self.shown_x)
        except Exception:
            pass
        self.anim_from = self.current_x
        self.target_x = target_x
        self.anim_t0 = time.monotonic()
        self.anim_dur = max(0.20, float(duration_s))
        self.animating = True
        self.log.info(
            f"anim from={self.anim_from} to={self.target_x} "
            f"dur={self.anim_dur} cur={self.current_x}"
        )

    def _animate_tick(self) -> bool:
        if self.animating:
            t = (time.monotonic() - self.anim_t0) / max(0.01, self.anim_dur)
            if t >= 1.0:
                t = 1.0
                self.animating = False

            revealing = self.target_x == self.shown_x
            if revealing:
                # Smooth water-like pull out, with a small decaying wobble.
                eased = 1 - pow(1 - t, 3)
                eased += math.sin(t * math.pi) * (1 - t) * 0.015
                if t >= 1.0:
                    eased = 1.0
            else:
                # Smooth return to the edge.
                eased = t * t * (3 - 2 * t)

            self.current_x = int(self.anim_from + (self.target_x - self.anim_from) * eased)
            try:
                self.move(self.current_x, self.y)
            except Exception:
                pass

        # keep docked to selected monitor (multi-monitor / changes)
        self._maybe_reposition()

        # Smooth gauge values every frame.
        for gauge in self.gauges:
            gauge.animate_step()
        return True

    def _refresh_stats(self) -> bool:
        """Sample all metrics and push them into the gauges."""
        self.clock.set_markup(
            f"<span foreground='#FFFFFF' font='13' weight='700'>"
            f"{time.strftime('%H:%M:%S')}</span>"
        )

        # Every label/unit is produced by the sampler; the UI only adds the
        # arrow glyphs for the split network gauge.
        cpu = self.sampler.sample_cpu()
        self.cpu.set_data(cpu.percent / 100.0, cpu.label)

        mem = self.sampler.sample_memory()
        self.ram.set_data(mem.percent / 100.0, mem.label)

        gpu = self.sampler.sample_gpu()
        self.gpu.set_data(gpu.percent / 100.0 if gpu.available else 0.0, gpu.label)

        net, disk = self.sampler.sample_network_and_disk()
        # Unit once per line, two spaces before it. Arrows drawn in-circle.
        self.net.set_data(
            net.down_frac,
            net.up_frac,
            f"{net.down_rate}  MB/s",
            f"{net.up_rate}  MB/s",
        )
        self.disk.set_data(disk.activity_frac, disk.label)
        return True

    # ----- diagnostics -------------------------------------------------

    def _log_poll(self, sample: PointerSample, should_open: bool) -> bool:
        """Throttled debug line describing one hover decision."""
        now = time.monotonic()
        if now - getattr(self, "_last_dbg", 0.0) <= 0.6:
            return False
        self._last_dbg = now
        try:
            wx, wy = self.get_position()
            ww, wh = self.get_size()
        except Exception:
            wx = wy = ww = wh = -1
        self.log.info(
            f"poll gxy={sample.x},{sample.y} src={sample.source} "
            f"trusted={sample.trusted} inside={sample.inside} open={should_open} "
            f"hover_inside={self.hover.inside} win={wx},{wy},{ww},{wh} "
            f"anim={self.animating} tx={self.target_x}"
        )
        return True
