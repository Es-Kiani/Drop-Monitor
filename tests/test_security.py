"""Tests for the debug logger's write-safety guarantees.

The debug log lives in a shared temp directory and its path can be
overridden by an environment variable, so the logger must never:

* follow a planted symlink (classic ``/tmp`` pre-planting attack);
* truncate a file it does not own (a mistyped ``SYSMON_DEBUG_LOG``);
* create world-readable logs;
* raise — logging must never break the panel.
"""

from __future__ import annotations

import os
from pathlib import Path

import pytest

from sysmon_panel.logging_utils import MARKER, DebugLogger


def test_reset_writes_marker_and_start(tmp_path: Path) -> None:
    log = tmp_path / "debug.log"
    logger = DebugLogger(enabled=True, path=str(log))
    logger.reset()
    logger.info("hello")
    lines = log.read_text(encoding="utf-8").splitlines()
    assert lines[0] == MARKER
    assert lines[1].startswith("START ")
    assert "hello" in lines


def test_reset_truncates_its_own_previous_log(tmp_path: Path) -> None:
    log = tmp_path / "debug.log"
    first = DebugLogger(enabled=True, path=str(log))
    first.reset()
    first.info("old-run-line")

    second = DebugLogger(enabled=True, path=str(log))
    second.reset()
    text = log.read_text(encoding="utf-8")
    assert text.startswith(MARKER)
    assert "old-run-line" not in text


def test_legacy_start_first_line_is_accepted(tmp_path: Path) -> None:
    """Logs written by older versions start with ``START …`` — keep them re-runnable."""
    log = tmp_path / "debug.log"
    log.write_text("START 12:00:00 pid=1\nold\n", encoding="utf-8")
    logger = DebugLogger(enabled=True, path=str(log))
    logger.reset()
    assert logger.enabled is True
    assert "old" not in log.read_text(encoding="utf-8")


def test_reset_refuses_foreign_file(tmp_path: Path) -> None:
    """A mistyped SYSMON_DEBUG_LOG must not wipe an unrelated file."""
    victim = tmp_path / "notes.txt"
    victim.write_text("precious data\n", encoding="utf-8")

    logger = DebugLogger(enabled=True, path=str(victim))
    logger.reset()
    assert logger.enabled is False
    assert victim.read_text(encoding="utf-8") == "precious data\n"

    # And a disabled logger must not append either.
    logger.info("attack")
    assert victim.read_text(encoding="utf-8") == "precious data\n"


@pytest.mark.skipif(not hasattr(os, "O_NOFOLLOW"), reason="OS has no O_NOFOLLOW")
def test_append_does_not_follow_symlink(tmp_path: Path) -> None:
    """Another local user plants a symlink in /tmp; we must not write through it."""
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched\n", encoding="utf-8")
    link = tmp_path / "planted.log"
    link.symlink_to(victim)

    logger = DebugLogger(enabled=True, path=str(link))
    logger.info("attack")
    assert victim.read_text(encoding="utf-8") == "untouched\n"
    assert logger.enabled is False


def test_reset_does_not_follow_symlink(tmp_path: Path) -> None:
    victim = tmp_path / "victim.txt"
    victim.write_text("untouched\n", encoding="utf-8")
    link = tmp_path / "planted.log"
    link.symlink_to(victim)

    logger = DebugLogger(enabled=True, path=str(link))
    logger.reset()
    assert victim.read_text(encoding="utf-8") == "untouched\n"


@pytest.mark.skipif(os.name == "nt", reason="POSIX permission bits only")
def test_new_log_file_is_private(tmp_path: Path) -> None:
    log = tmp_path / "debug.log"
    DebugLogger(enabled=True, path=str(log)).reset()
    assert (log.stat().st_mode & 0o777) == 0o600


def test_disabled_logger_writes_nothing(tmp_path: Path) -> None:
    log = tmp_path / "debug.log"
    logger = DebugLogger(enabled=False, path=str(log))
    logger.reset()
    logger.info("x")
    assert not log.exists()


def test_missing_directory_disables_instead_of_raising(tmp_path: Path) -> None:
    logger = DebugLogger(enabled=True, path=str(tmp_path / "no" / "such" / "d.log"))
    logger.reset()  # must not raise
    logger.info("x")  # must not raise
    assert logger.enabled is False


def test_tilde_is_expanded_once(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setenv("HOME", str(tmp_path))
    logger = DebugLogger(enabled=True, path="~/x.log")
    assert logger.path == str(tmp_path / "x.log")


def test_warns_only_once(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    logger = DebugLogger(enabled=True, path=str(tmp_path / "no" / "d.log"))
    logger.reset()
    logger.info("a")
    logger.info("b")
    assert capsys.readouterr().err.count("debug logging disabled") == 1
