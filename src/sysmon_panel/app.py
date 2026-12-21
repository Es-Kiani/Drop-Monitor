"""Application entrypoint.

Important: the GTK backend must be chosen *before* GTK is imported, which is
why backend configuration is the very first thing :func:`main` does.
"""

from __future__ import annotations

import signal
import sys

from .config import Config, load_dotenv
from .platform_compat import (
    configure_gdk_backend,
    has_display,
    host_os,
    session_type,
)


def _install_css(screen) -> None:
    """Install the minimal CSS used by the handle and clock.

    The panel body itself is custom-drawn with Cairo; only these two small
    widgets need style-provider CSS.
    """
    if screen is None:
        return

    import gi

    gi.require_version("Gtk", "3.0")
    from gi.repository import Gtk  # noqa: E402

    from .theme import MUTED

    css = f"""
    window {{ background-color: transparent; }}
    .clock {{ color: #ffffff; font-size: 13px; font-weight: 700; }}
    .handle {{ background-color: rgba(87,211,200,0.25); border-radius: 999px; }}
    """
    provider = Gtk.CssProvider()
    provider.load_from_data(css.encode("utf-8"))
    Gtk.StyleContext.add_provider_for_screen(
        screen,
        provider,
        Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION,
    )


def _report_missing_display() -> None:
    """Print an actionable error when no graphical session is reachable."""
    print("No GUI display available. Run inside a graphical session.", file=sys.stderr)
    if not has_display():
        print(
            "No DISPLAY/WAYLAND_DISPLAY variable was found in this "
            f"environment (detected OS: {host_os()}).",
            file=sys.stderr,
        )
    if session_type() == "wayland":
        print(
            "Native Wayland does not allow client-side window positioning, "
            "so Drop-Monitor defaults to XWayland (GDK_BACKEND=x11). "
            "Make sure XWayland is available.",
            file=sys.stderr,
        )
    print(
        "See docs/TROUBLESHOOTING.md for per-distro instructions.",
        file=sys.stderr,
    )


def main() -> None:
    """Bootstrap configuration, GTK and the panel window, then run the main loop."""
    # .env is optional; real env vars always win (override=False).
    load_dotenv()
    cfg = Config.from_env()
    configure_gdk_backend(cfg.gdk_backend)

    if "--settings" in sys.argv:
        from .ui.settings import main as settings_main
        settings_main()
        return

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
        _report_missing_display()
        raise SystemExit(1)

    # Allow Ctrl+C to exit cleanly instead of raising KeyboardInterrupt
    # inside the GLib main loop.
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


if __name__ == "__main__":  # pragma: no cover - convenience entry
    main()
