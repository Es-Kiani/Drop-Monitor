"""Tests for runtime configuration defaults and environment parsing."""

from __future__ import annotations

import pytest

from sysmon_panel.config import Config


def test_defaults_preserve_visual_baseline() -> None:
    """The documented defaults must not drift silently."""
    cfg = Config()
    assert cfg.gdk_backend == "x11"
    assert cfg.stats_interval_ms == 850
    assert cfg.pointer_poll_ms == 80
    assert cfg.peek_px == 14
    assert cfg.hide_grace_s == pytest.approx(0.80)
    assert cfg.reveal_cooldown_s == pytest.approx(0.30)


def test_config_is_immutable() -> None:
    """Config is frozen so runtime code cannot mutate it behind our back."""
    cfg = Config()
    with pytest.raises(Exception):
        cfg.debug = True  # type: ignore[misc]


def test_from_env_reads_known_variables() -> None:
    cfg = Config.from_env(
        {
            "SYSMON_GDK_BACKEND": "wayland",
            "SYSMON_DEBUG": "1",
            "SYSMON_DEBUG_LOG": "/tmp/custom.log",
            "SYSMON_HIDE_GRACE_S": "1.5",
            "SYSMON_PEEK_PX": "20",
            "SYSMON_STATS_INTERVAL_MS": "500",
        }
    )
    assert cfg.gdk_backend == "wayland"
    assert cfg.debug is True
    assert cfg.debug_log_path == "/tmp/custom.log"
    assert cfg.hide_grace_s == pytest.approx(1.5)
    assert cfg.peek_px == 20
    assert cfg.stats_interval_ms == 500


def test_from_env_ignores_malformed_values() -> None:
    """A typo must fall back to the default instead of crashing the panel."""
    cfg = Config.from_env(
        {
            "SYSMON_HIDE_GRACE_S": "not-a-number",
            "SYSMON_PEEK_PX": "",
            "SYSMON_STATS_INTERVAL_MS": "1.5",
        }
    )
    assert cfg.hide_grace_s == pytest.approx(0.80)
    assert cfg.peek_px == 14
    assert cfg.stats_interval_ms == 850


def test_from_env_boolean_spellings() -> None:
    assert Config.from_env({"SYSMON_DEBUG": "on"}).debug is True
    assert Config.from_env({"SYSMON_DEBUG": "no"}).debug is False
    assert Config.from_env({"SYSMON_DEBUG": "TRUE"}).debug is True
    assert Config.from_env({}).debug is False


def test_from_env_defaults_match_plain_constructor() -> None:
    """An empty environment must produce exactly the default config."""
    assert Config.from_env({}) == Config()
