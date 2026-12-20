"""Custom Cairo gauges used by the panel.

Widgets are intentionally small and self-contained:
- no business logic
- no polling
- only drawing + local animation smoothing
"""

from __future__ import annotations

import math

import cairo
import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..config import Config
from ..theme import BG, COLORS, NET_UP, TEXT, TRACK
from .cairo_utils import draw_center_text, draw_icon, hex_to_rgba


class CircleGauge(Gtk.DrawingArea):
    """Circular gauge with icon, percentage, and one detail line."""

    def __init__(self, kind: str, color_key: str, config: Config | None = None) -> None:
        super().__init__()
        self.kind = kind
        self.color_key = color_key
        self._config = config or Config()

        self.frac = 0.0
        self.target = 0.0
        self.value_text = ""

        self.set_size_request(128, 124)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def set_data(self, frac: float, value_text: str = "") -> None:
        self.target = max(0.0, min(1.0, float(frac)))
        self.value_text = value_text

    def animate_step(self) -> None:
        delta = self.target - self.frac
        if abs(delta) < self._config.gauge_snap:
            self.frac = self.target
        else:
            self.frac += delta * self._config.gauge_ease
        self.queue_draw()

    def _on_draw(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        width = self.get_allocated_width()
        cx = width / 2
        cy = 32
        radius = 27
        line_w = 6.0
        c1, c2 = COLORS[self.color_key]

        # Track
        cr.set_line_width(line_w)
        cr.set_source_rgba(*hex_to_rgba(TRACK))
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.stroke()

        # Progress
        frac = max(0.0, min(1.0, self.frac))
        start = -math.pi / 2
        end = start + (2 * math.pi * frac)
        if frac > 0.001:
            cr.set_line_width(line_w + 2.2)
            cr.set_source_rgba(*hex_to_rgba(c1, 0.10))
            cr.arc(cx, cy, radius, start, end)
            cr.stroke()

            grad = cairo.LinearGradient(cx - radius, cy - radius, cx + radius, cy + radius)
            r1, g1, b1, _ = hex_to_rgba(c2)
            r2, g2, b2, _ = hex_to_rgba(c1)
            grad.add_color_stop_rgba(0.0, r1, g1, b1, 1)
            grad.add_color_stop_rgba(1.0, r2, g2, b2, 1)
            cr.set_source(grad)
            cr.set_line_width(line_w)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            cr.arc(cx, cy, radius, start, end)
            cr.stroke()

        # Icon
        draw_icon(cr, self.kind, cx, cy, 14.0, c1)

        # Percentage (smoothed for visual continuity)
        pct_val = int(round(self.frac * 100))
        if abs(self.frac - self.target) < 0.01:
            pct_val = int(round(self.target * 100))
        pct = f"{pct_val}%"
        cr.set_source_rgba(*hex_to_rgba(c1, 1.0))
        cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, cairo.FONT_WEIGHT_BOLD)
        cr.set_font_size(9.8)
        ext = cr.text_extents(pct)
        cr.move_to(cx - ext.width / 2 - ext.x_bearing, cy + radius + 24)
        cr.show_text(pct)

        # Value line
        draw_center_text(
            cr,
            self.value_text or "",
            cx,
            cy + radius + 36,
            width - 2,
            9.8,
            c1,
            0.98,
            bold=True,
        )
        return False


class NetGauge(Gtk.DrawingArea):
    """Split circular gauge for network up/down with a gauge-style fill.

    Each half fills exactly like :class:`CircleGauge` does: an arc that grows
    from 12 o'clock toward 6 o'clock with a round cap, so the value reads as
    a gauge filling a circular tube — not as a liquid surface cut flat at the
    top. Left half = upload, right half = download.
    """

    def __init__(self, config: Config | None = None) -> None:
        super().__init__()
        self._config = config or Config()
        self.down_frac = 0.0
        self.up_frac = 0.0
        self.down_target = 0.0
        self.up_target = 0.0
        # Numbers come from the sampler (fixed MB/s). UI shows no unit.
        self.down_text = "↓ 0.00"
        self.up_text = "↑ 0.00"

        self.set_size_request(128, 124)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def set_data(self, down_frac: float, up_frac: float, down_text: str, up_text: str) -> None:
        self.down_target = max(0.0, min(1.0, float(down_frac)))
        self.up_target = max(0.0, min(1.0, float(up_frac)))
        self.down_text = down_text
        self.up_text = up_text

    def animate_step(self) -> None:
        for attr, target in (("down_frac", self.down_target), ("up_frac", self.up_target)):
            current = getattr(self, attr)
            delta = target - current
            if abs(delta) < self._config.gauge_snap:
                setattr(self, attr, target)
            else:
                setattr(self, attr, current + delta * self._config.gauge_ease)
        self.queue_draw()

    def _on_draw(self, _widget: Gtk.Widget, cr: cairo.Context) -> bool:
        width = self.get_allocated_width()
        cx = width / 2
        cy = 32
        radius = 27
        line_w = 6.0
        c_down, c_down2 = COLORS["net"]
        c_up, c_up2 = NET_UP

        # Track (the empty tube)
        cr.set_line_width(line_w)
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_source_rgba(*hex_to_rgba(TRACK))
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.stroke()

        bottom = math.pi / 2  # 6 o'clock: fill grows upward (bottom -> top)

        def draw_half(fill_frac: float, *, side: str, color_a: str, color_b: str) -> None:
            """Fill one half of the split gauge from 6 o'clock toward 12 o'clock.

            Arc + round cap = circular tube fill (not a flat liquid surface).
            side='left' uses the left semicircle, side='right' the right one.
            """
            fill = max(0.0, min(1.0, float(fill_frac)))
            # left side: bottom -> top goes clockwise (positive angle delta)
            # right side: bottom -> top goes counterclockwise (negative angle delta)
            clockwise = side == "left"
            half = math.pi * fill if clockwise else -math.pi * fill
            full = math.pi if clockwise else -math.pi

            def sweep(angle_end: float) -> None:
                if clockwise:
                    cr.arc(cx, cy, radius, bottom, angle_end)
                else:
                    cr.arc_negative(cx, cy, radius, bottom, angle_end)

            # Base tint over the whole half (the "empty" part of the tube).
            cr.set_source_rgba(*hex_to_rgba(color_a, 0.10))
            cr.set_line_width(line_w)
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
            sweep(bottom + full)
            cr.stroke()

            if fill <= 0.001:
                return

            # Soft halo around the filled part (same as CircleGauge).
            cr.set_line_width(line_w + 2.2)
            cr.set_source_rgba(*hex_to_rgba(color_a, 0.10))
            sweep(bottom + half)
            cr.stroke()

            # Gradient body with a round leading cap.
            grad = cairo.LinearGradient(cx, cy + radius, cx, cy - radius)
            grad.add_color_stop_rgba(0.0, *hex_to_rgba(color_b, 1.0))
            grad.add_color_stop_rgba(1.0, *hex_to_rgba(color_a, 1.0))
            cr.set_source(grad)
            cr.set_line_width(line_w)
            cr.set_line_cap(cairo.LINE_CAP_ROUND)
            sweep(bottom + half)
            cr.stroke()

        # Left = upload, right = download (as requested). Fill bottom -> top.
        draw_half(self.up_frac, side="left", color_a=c_up, color_b=c_up2)
        draw_half(self.down_frac, side="right", color_a=c_down, color_b=c_down2)

        # Divider
        cr.set_source_rgba(*hex_to_rgba(BG, 1.0))
        cr.set_line_width(1.8)
        cr.move_to(cx, cy - radius - line_w / 2)
        cr.line_to(cx, cy + radius + line_w / 2)
        cr.stroke()

        # Center arrows (colored to match each side's data)
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(1.8)

        # Up arrow (left = upload)
        cr.set_source_rgba(*hex_to_rgba(c_up, 0.98))
        ax = cx - 7
        cr.move_to(ax, cy + 6.5)
        cr.line_to(ax, cy - 6.5)
        cr.stroke()
        cr.move_to(ax - 3.2, cy - 2.5)
        cr.line_to(ax, cy - 6.5)
        cr.line_to(ax + 3.2, cy - 2.5)
        cr.stroke()

        # Down arrow (right = download)
        cr.set_source_rgba(*hex_to_rgba(c_down, 0.98))
        ax = cx + 7
        cr.move_to(ax, cy - 6.5)
        cr.line_to(ax, cy + 6.5)
        cr.stroke()
        cr.move_to(ax - 3.2, cy + 2.5)
        cr.line_to(ax, cy + 6.5)
        cr.line_to(ax + 3.2, cy + 2.5)
        cr.stroke()

        # Labels: numbers only (unit appended by panel once, at end of line)
        text_y = cy + radius + 24
        draw_center_text(cr, self.up_text, cx, text_y, width - 2, 9.8, c_up, 0.98, bold=True)
        draw_center_text(cr, self.down_text, cx, text_y + 12, width - 2, 9.8, c_down, 0.98, bold=True)
        return False
