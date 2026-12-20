"""Configuration from environment variables."""

import pytest

from smartlogistics.config import Config


def test_production_requires_a_long_secret(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SL_ENV", "production")
    monkeypatch.delenv("SL_SECRET_KEY", raising=False)
    with pytest.raises(RuntimeError):
        Config.from_env()
    monkeypatch.setenv("SL_SECRET_KEY", "too-short")
    with pytest.raises(RuntimeError):
        Config.from_env()
    monkeypatch.setenv("SL_SECRET_KEY", "x" * 32)
    config = Config.from_env()
    assert config.cookie_secure is True and config.demo_mode is False and config.auto_migrate is False


def test_development_defaults(monkeypatch: pytest.MonkeyPatch) -> None:
    for name in ("SL_ENV", "SL_SECRET_KEY", "SL_COOKIE_SECURE", "SL_DEMO_MODE", "SL_DATABASE_PATH"):
        monkeypatch.delenv(name, raising=False)
    config = Config.from_env()
    assert config.env == "development"
    assert len(config.secret_key) >= 32  # random per process
    assert config.cookie_secure is False and config.demo_mode is True
    assert config.database_path.endswith("var/smartlogistics.db")


def test_booleans_and_relative_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("SL_ENV", "development")
    monkeypatch.setenv("SL_DEMO_MODE", "no")
    monkeypatch.setenv("SL_COOKIE_SECURE", "1")
    monkeypatch.setenv("SL_DATABASE_PATH", "var/other.db")
    config = Config.from_env()
    assert config.demo_mode is False and config.cookie_secure is True
    assert config.database_path.endswith("var/other.db") and config.database_path.startswith("/")
