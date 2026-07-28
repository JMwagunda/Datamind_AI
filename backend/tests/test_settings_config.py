import sys
from pathlib import Path


def test_settings_load_from_backend_env(monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(backend_dir)
    sys.modules.pop("core.config", None)

    import core.config as config

    settings = config.get_settings()

    assert settings.database_url == "sqlite+aiosqlite:///./test.db"
    assert settings.secret_key == "supersecretkey12345!"


def test_settings_load_from_repo_root(monkeypatch):
    backend_dir = Path(__file__).resolve().parents[1]
    monkeypatch.chdir(backend_dir.parent)
    sys.modules.pop("core.config", None)

    import core.config as config

    settings = config.get_settings()

    assert settings.database_url == "sqlite+aiosqlite:///./test.db"
    assert settings.secret_key == "supersecretkey12345!"


def test_admin_bootstrap_settings_from_env(monkeypatch):
    monkeypatch.setenv("INITIAL_ADMIN_EMAIL", "ops@datamind.local")
    monkeypatch.setenv("INITIAL_ADMIN_PASSWORD", "SuperSecurePassword123!")
    monkeypatch.setenv("INITIAL_ADMIN_FULL_NAME", "Ops Admin")
    sys.modules.pop("core.config", None)

    import core.config as config

    settings = config.get_settings()

    assert settings.initial_admin_email == "ops@datamind.local"
    assert settings.initial_admin_password == "SuperSecurePassword123!"
    assert settings.initial_admin_full_name == "Ops Admin"
