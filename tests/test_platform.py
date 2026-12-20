"""Tests for platform compatibility helpers."""

from __future__ import annotations

import os

from sysmon_panel.config import Config
from sysmon_panel.platform_compat import (
    configure_gdk_backend,
    default_debug_log_path,
    host_os,
)


def test_host_os_is_one_of_the_known_values() -> None:
    assert host_os() in {"linux", "darwin", "windows", "other"}


def test_default_debug_log_path_lives_in_temp_dir() -> None:
    path = default_debug_log_path()
    assert path.name == "drop-monitor-debug.log"
    assert str(path.parent) in {"/tmp", "/var/tmp", os.environ.get("TMPDIR", "/tmp")}


def test_configure_gdk_backend_respects_existing_value(monkeypatch) -> None:
    monkeypatch.setenv("GDK_BACKEND", "wayland")
    assert configure_gdk_backend("x11") == "wayland"
    assert os.environ["GDK_BACKEND"] == "wayland"


def test_configure_gdk_backend_applies_default_when_unset(monkeypatch) -> None:
    monkeypatch.delenv("GDK_BACKEND", raising=False)
    if host_os() == "linux":
        assert configure_gdk_backend("x11") == "x11"
        assert os.environ["GDK_BACKEND"] == "x11"
    else:
        # Non-Linux platforms keep GTK's own backend choice.
        assert configure_gdk_backend("x11") == ""


def test_config_debug_log_path_is_portable() -> None:
    """No hard-coded /tmp: the path must come from the system temp dir."""
    assert not Config().debug_log_path.startswith("/tmp/sysmon-panel")
