"""Simple settings window for Drop-Monitor.

Edits the user config env file (~/.config/drop-monitor/drop-monitor.env).
Real environment variables still override file values.
"""

from __future__ import annotations

import os
from pathlib import Path

import gi

gi.require_version("Gtk", "3.0")
from gi.repository import Gtk  # noqa: E402

from ..config import load_dotenv, _parse_dotenv  # type: ignore[attr-defined]

CONFIG_DIR = Path(os.environ.get("XDG_CONFIG_HOME", str(Path.home() / ".config"))) / "drop-monitor"
CONFIG_ENV = CONFIG_DIR / "drop-monitor.env"

FIELDS = [
    ("SYSMON_MONITOR", "Monitor (primary|cursor|index:0)", "primary"),
    ("SYSMON_HIDE_GRACE_S", "Hide delay seconds (after hover leaves)", "1.0"),
    ("SYSMON_REVEAL_DURATION_S", "Reveal animation seconds", "0.55"),
    ("SYSMON_HIDE_DURATION_S", "Hide animation seconds", "0.50"),
    ("SYSMON_PEEK_PX", "Visible edge strip px", "14"),
    ("SYSMON_EDGE_MARGIN_PX", "Edge margin px", "0"),
    ("SYSMON_STATS_INTERVAL_MS", "Stats interval ms", "850"),
    ("SYSMON_POINTER_POLL_MS", "Pointer poll ms", "80"),
    ("SYSMON_GDK_BACKEND", "GTK backend (x11/wayland)", "x11"),
    ("SYSMON_DEBUG", "Debug (0/1)", "0"),
]


def _read_values() -> dict[str, str]:
    vals = {k: d for k, _l, d in FIELDS}
    try:
        text = CONFIG_ENV.read_text(encoding="utf-8")
        vals.update(_parse_dotenv(text))
    except Exception:
        pass
    # env overrides shown as current effective? keep file values; env wins at runtime.
    return vals


def _write_values(values: dict[str, str]) -> None:
    CONFIG_DIR.mkdir(parents=True, exist_ok=True)
    lines = [
        "# Drop-Monitor user settings",
        "# Real environment variables override these values.",
        "",
    ]
    for key, _label, _default in FIELDS:
        v = str(values.get(key, "")).strip()
        if v == "":
            continue
        lines.append(f"{key}={v}")
    CONFIG_ENV.write_text("\n".join(lines) + "\n", encoding="utf-8")


class SettingsWindow(Gtk.Window):
    def __init__(self) -> None:
        super().__init__(title="Drop-Monitor Settings")
        self.set_default_size(520, 420)
        self.set_border_width(12)
        self.entries: dict[str, Gtk.Entry] = {}

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=10)
        self.add(box)

        grid = Gtk.Grid(column_spacing=10, row_spacing=8)
        box.pack_start(grid, True, True, 0)

        values = _read_values()
        for row, (key, label, _default) in enumerate(FIELDS):
            lbl = Gtk.Label(label=label, xalign=0)
            ent = Gtk.Entry()
            ent.set_text(values.get(key, ""))
            ent.set_hexpand(True)
            grid.attach(lbl, 0, row, 1, 1)
            grid.attach(ent, 1, row, 1, 1)
            self.entries[key] = ent

        note = Gtk.Label(
            label=f"Config file: {CONFIG_ENV}\n"
                  "Real environment variables override file values.\n"
                  "Restart panel after save: systemctl --user restart drop-monitor.service",
            xalign=0,
        )
        note.set_line_wrap(True)
        box.pack_start(note, False, False, 0)

        btns = Gtk.Box(spacing=8)
        box.pack_start(btns, False, False, 0)
        save = Gtk.Button(label="Save")
        save.connect("clicked", self._on_save)
        close = Gtk.Button(label="Close")
        close.connect("clicked", lambda *_: self.destroy())
        btns.pack_end(close, False, False, 0)
        btns.pack_end(save, False, False, 0)

        self.status = Gtk.Label(label="", xalign=0)
        box.pack_start(self.status, False, False, 0)

    def _on_save(self, *_args) -> None:
        values = {k: e.get_text().strip() for k, e in self.entries.items()}
        try:
            _write_values(values)
            self.status.set_text("Saved.")
        except Exception as exc:
            self.status.set_text(f"Save failed: {exc}")


def main() -> None:
    load_dotenv()
    win = SettingsWindow()
    win.connect("destroy", Gtk.main_quit)
    win.show_all()
    Gtk.main()
