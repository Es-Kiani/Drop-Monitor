from __future__ import annotations

from pathlib import Path

from sysmon_panel.config import Config, load_dotenv


def test_load_dotenv_sets_missing_only(tmp_path: Path, monkeypatch) -> None:
    envfile = tmp_path / ".env"
    envfile.write_text("SYSMON_HIDE_GRACE_S=1.5\nSYSMON_DEBUG=1\n", encoding="utf-8")
    monkeypatch.delenv("SYSMON_HIDE_GRACE_S", raising=False)
    monkeypatch.setenv("SYSMON_DEBUG", "0")  # real env wins
    load_dotenv(envfile)
    assert __import__("os").environ["SYSMON_HIDE_GRACE_S"] == "1.5"
    assert __import__("os").environ["SYSMON_DEBUG"] == "0"


def test_config_reads_dotenv_values(tmp_path: Path, monkeypatch) -> None:
    envfile = tmp_path / ".env"
    envfile.write_text("SYSMON_PEEK_PX=22\nSYSMON_STATS_INTERVAL_MS=1200\n", encoding="utf-8")
    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("SYSMON_PEEK_PX", raising=False)
    monkeypatch.delenv("SYSMON_STATS_INTERVAL_MS", raising=False)
    load_dotenv()  # cwd .env
    cfg = Config.from_env()
    assert cfg.peek_px == 22
    assert cfg.stats_interval_ms == 1200
