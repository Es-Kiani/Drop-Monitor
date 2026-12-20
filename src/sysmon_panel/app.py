"""Application entrypoint.

Important: GTK backend selection must happen before importing GTK.
"""

from __future__ import annotations

import os
import signal
import sys


def _configure_backend(backend: str) -> None:
    # X11/XWayland gives reliable window positioning for an edge-docked panel.
    # Native Wayland does not allow client-side absolute positioning.
    if "GDK_BACKEND" not in os.environ:
        os.environ["GDK_BACKEND"] = backend


def _install_css(screen) -> None:
    """Install minimal CSS for handle/clock (panel body is custom-drawn)."""
    if screen is None:
        return

    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk  # noqa: E402

    from .theme import MUTED

    css = f"""
    window {{ background-color: transparent; }}
    .clock {{ color: {MUTED}; font-size: 11px; font-weight: 700; }}
    .handle {{ background-color: rgba(87,211,200,0.25); border-radius: 999px; }}
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(
        screen,
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def main() -> None:
    """Run the sysmon panel."""
    from .config import Config

    cfg = Config()
    _configure_backend(cfg.gdk_backend)

    import gi

    gi.require_version("Gtk", "3.0")
    gi.require_version("Gdk", "3.0")
    from gi.repository import Gdk, GLib, Gtk  # noqa: E402

    from .logging_utils import DebugLogger
    from .sensors import SystemSampler
    from .ui.panel import SysmonPanel

    logger = DebugLogger(enabled=cfg.debug, path=cfg.debug_log_path)
    logger.reset()

    ok, _argv = Gtk.init_check(sys.argv)
    if not ok:
        print("No GUI display available. Run inside a graphical session.", file=sys.stderr)
        print(
            "On Wayland sessions, XWayland is required (default: GDK_BACKEND=x11).",
            file=sys.stderr,
        )
        raise SystemExit(1)

    # Allow Ctrl+C to exit cleanly.
    signal.signal(signal.SIGINT, signal.SIG_DFL)

    sampler = SystemSampler()
    window = SysmonPanel(config=cfg, logger=logger, sampler=sampler)

    screen = Gdk.Screen.get_default()
    visual = screen.get_rgba_visual() if screen else None
    if visual:
        window.set_visual(visual)

    _install_css(screen)
    GLib.idle_add(window.position_initial)
    Gtk.main()
