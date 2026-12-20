"""Small Cairo drawing helpers."""

from __future__ import annotations

import math

import cairo


def hex_to_rgba(color: str, alpha: float = 1.0) -> tuple[float, float, float, float]:
    """Convert '#rrggbb' to RGBA floats in 0..1."""
    hex_value = color.lstrip("#")
    r = int(hex_value[0:2], 16) / 255.0
    g = int(hex_value[2:4], 16) / 255.0
    b = int(hex_value[4:6], 16) / 255.0
    return (r, g, b, alpha)


def draw_center_text(
    cr: cairo.Context,
    text: str,
    cx: float,
    y: float,
    max_width: float,
    size: float,
    color: str,
    alpha: float = 1.0,
    *,
    bold: bool = False,
) -> None:
    """Draw centered text, shrinking with ellipsis when needed."""
    cr.set_source_rgba(*hex_to_rgba(color, alpha))
    weight = cairo.FONT_WEIGHT_BOLD if bold else cairo.FONT_WEIGHT_NORMAL
    cr.select_font_face("Sans", cairo.FONT_SLANT_NORMAL, weight)
    cr.set_font_size(size)

    rendered = text
    extents = cr.text_extents(rendered)
    if extents.width > max_width and len(rendered) > 4:
        while len(rendered) > 4 and cr.text_extents(rendered + "…").width > max_width:
            rendered = rendered[:-1]
        rendered += "…"
        extents = cr.text_extents(rendered)

    cr.move_to(cx - extents.width / 2 - extents.x_bearing, y)
    cr.show_text(rendered)


def draw_icon(cr: cairo.Context, kind: str, cx: float, cy: float, size: float, color: str) -> None:
    """Draw a simple symbolic icon for a metric type."""
    cr.save()
    cr.set_source_rgba(*hex_to_rgba(color, 1.0))
    cr.set_line_width(max(1.4, size * 0.095))
    cr.set_line_cap(cairo.LINE_CAP_ROUND)
    cr.set_line_join(cairo.LINE_JOIN_ROUND)

    if kind == "cpu":
        r = size * 0.42
        cr.rectangle(cx - r, cy - r, r * 2, r * 2)
        cr.stroke()
        ir = size * 0.18
        cr.rectangle(cx - ir, cy - ir, ir * 2, ir * 2)
        cr.stroke()
        for dx in (-r, 0, r):
            cr.move_to(cx + dx, cy - r)
            cr.line_to(cx + dx, cy - r - size * 0.18)
            cr.move_to(cx + dx, cy + r)
            cr.line_to(cx + dx, cy + r + size * 0.18)
        for dy in (-r, 0, r):
            cr.move_to(cx - r, cy + dy)
            cr.line_to(cx - r - size * 0.18, cy + dy)
            cr.move_to(cx + r, cy + dy)
            cr.line_to(cx + r + size * 0.18, cy + dy)
        cr.stroke()

    elif kind == "ram":
        w, h = size * 0.95, size * 0.55
        x, y = cx - w / 2, cy - h / 2
        cr.rectangle(x, y, w, h)
        cr.stroke()
        for i in range(3):
            px = x + w * 0.2 + i * w * 0.25
            cr.rectangle(px, y + h * 0.2, w * 0.12, h * 0.35)
        cr.stroke()
        for px in (x + w * 0.2, x + w * 0.5, x + w * 0.8):
            cr.move_to(px, y + h)
            cr.line_to(px, y + h + size * 0.12)
        cr.stroke()

    elif kind == "gpu":
        w, h = size * 0.9, size * 0.62
        x, y = cx - w / 2, cy - h / 2
        cr.rectangle(x, y, w, h)
        cr.stroke()
        cr.arc(cx + w * 0.15, cy, size * 0.16, 0, math.pi * 2)
        cr.stroke()
        cr.move_to(x + w * 0.08, cy - size * 0.12)
        cr.line_to(x + w * 0.32, cy - size * 0.12)
        cr.move_to(x + w * 0.08, cy + size * 0.12)
        cr.line_to(x + w * 0.32, cy + size * 0.12)
        cr.stroke()

    elif kind == "disk":
        w, h = size * 0.72, size * 0.82
        x, y = cx - w / 2, cy - h / 2
        cr.arc(cx, y + size * 0.16, w / 2, math.pi, 2 * math.pi)
        cr.arc(cx, y + h - size * 0.16, w / 2, 0, math.pi)
        cr.close_path()
        cr.stroke()
        cr.arc(cx, y + size * 0.16, w / 2, 0, math.pi * 2)
        cr.stroke()
        cr.move_to(cx - w / 2, y + size * 0.16)
        cr.line_to(cx - w / 2, y + h - size * 0.16)
        cr.move_to(cx + w / 2, y + size * 0.16)
        cr.line_to(cx + w / 2, y + h - size * 0.16)
        cr.stroke()

    cr.restore()
