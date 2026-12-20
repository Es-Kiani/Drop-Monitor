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
from ..theme import BG, COLORS, MUTED, NET_UP, TEXT, TRACK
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
        self.sub_text = ""

        self.set_size_request(128, 124)
        self.set_halign(Gtk.Align.CENTER)
        self.connect("draw", self._on_draw)

    def set_data(self, frac: float, value_text: str = "", sub_text: str = "") -> None:
        self.target = max(0.0, min(1.0, float(frac)))
        self.value_text = value_text
        self.sub_text = sub_text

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
    """Split circular gauge for network up/down with liquid-style fill."""

    def __init__(self, config: Config | None = None) -> None:
        super().__init__()
        self._config = config or Config()
        self.down_frac = 0.0
        self.up_frac = 0.0
        self.down_target = 0.0
        self.up_target = 0.0
        self.down_text = "↓ 0 B/s"
        self.up_text = "↑ 0 B/s"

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

        # Track
        cr.set_line_width(line_w)
        cr.set_line_cap(cairo.LINE_CAP_BUTT)
        cr.set_source_rgba(*hex_to_rgba(TRACK))
        cr.arc(cx, cy, radius, 0, 2 * math.pi)
        cr.stroke()

        pad = line_w / 2 + 1.5

        def draw_half(fill_frac: float, *, left: bool, color_a: str, color_b: str) -> None:
            fill = max(0.0, min(1.0, float(fill_frac)))
            cr.save()
            if left:
                cr.rectangle(cx - radius - pad, cy - radius - pad, radius + pad, (radius + pad) * 2)
                arc_a1, arc_a2 = math.pi / 2, 3 * math.pi / 2
            else:
                cr.rectangle(cx, cy - radius - pad, radius + pad, (radius + pad) * 2)
                arc_a1, arc_a2 = -math.pi / 2, math.pi / 2
            cr.clip()

            # Base tint
            cr.set_source_rgba(*hex_to_rgba(color_a, 0.10))
            cr.set_line_width(line_w)
            cr.set_line_cap(cairo.LINE_CAP_BUTT)
            cr.arc(cx, cy, radius, arc_a1, arc_a2)
            cr.stroke()

            if fill > 0.001:
                bottom = cy + radius + pad
                top = (cy + radius) - (2 * radius * fill)
                # Small liquid surface wave, disabled near empty/full to avoid clipping artifacts.
                wave = 1.8 * math.sin(fill * math.pi) * (1.0 - abs(fill - 0.5) * 0.3)
                if fill >= 0.995:
                    top = cy - radius - pad
                    wave = 0.0
                if fill <= 0.01:
                    wave = 0.0

                cr.save()
                x0 = cx - radius - pad - 2
                x1 = cx + radius + pad + 2
                mid = (x0 + x1) / 2
                cr.new_path()
                cr.move_to(x0, bottom)
                cr.line_to(x0, top)
                cr.curve_to(x0 + (mid - x0) * 0.45, top - wave, mid - (mid - x0) * 0.15, top + wave * 0.6, mid, top)
                cr.curve_to(mid + (x1 - mid) * 0.15, top - wave * 0.6, x1 - (x1 - mid) * 0.45, top + wave, x1, top)
                cr.line_to(x1, bottom)
                cr.close_path()
                cr.clip()

                grad = cairo.LinearGradient(cx, cy + radius, cx, cy - radius)
                grad.add_color_stop_rgba(0.0, *hex_to_rgba(color_b, 1.0))
                grad.add_color_stop_rgba(1.0, *hex_to_rgba(color_a, 1.0))
                cr.set_source(grad)
                cr.set_line_width(line_w)
                cr.set_line_cap(cairo.LINE_CAP_BUTT)
                cr.arc(cx, cy, radius, arc_a1, arc_a2)
                cr.stroke()
                cr.restore()
            cr.restore()

        # Left = upload, right = download (as requested).
        draw_half(self.up_frac, left=True, color_a=c_up, color_b=c_up2)
        draw_half(self.down_frac, left=False, color_a=c_down, color_b=c_down2)

        # Divider
        cr.set_source_rgba(*hex_to_rgba(BG, 1.0))
        cr.set_line_width(1.8)
        cr.move_to(cx, cy - radius - line_w / 2)
        cr.line_to(cx, cy + radius + line_w / 2)
        cr.stroke()

        # Center arrows
        cr.set_line_cap(cairo.LINE_CAP_ROUND)
        cr.set_line_width(1.8)
        cr.set_source_rgba(*hex_to_rgba(TEXT, 0.92))

        # Up arrow (left)
        ax = cx - 7
        cr.move_to(ax, cy + 6.5)
        cr.line_to(ax, cy - 6.5)
        cr.stroke()
        cr.move_to(ax - 3.2, cy - 2.5)
        cr.line_to(ax, cy - 6.5)
        cr.line_to(ax + 3.2, cy - 2.5)
        cr.stroke()

        # Down arrow (right)
        ax = cx + 7
        cr.move_to(ax, cy - 6.5)
        cr.line_to(ax, cy + 6.5)
        cr.stroke()
        cr.move_to(ax - 3.2, cy + 2.5)
        cr.line_to(ax, cy + 6.5)
        cr.line_to(ax + 3.2, cy + 2.5)
        cr.stroke()

        # Labels
        up_txt = f"↑ {self.up_text.replace('↑', '').strip()}"
        dn_txt = f"↓ {self.down_text.replace('↓', '').strip()}"
        text_y = cy + radius + 24
        draw_center_text(cr, up_txt, cx, text_y, width - 2, 9.8, c_up, 0.98, bold=True)
        draw_center_text(cr, dn_txt, cx, text_y + 12, width - 2, 9.8, c_down, 0.98, bold=True)
        return False
