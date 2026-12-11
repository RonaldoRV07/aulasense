import pytest

from aulasense import config, db


@pytest.fixture
def tmp_db(tmp_path, monkeypatch):
    """Base de datos temporal para cada test."""
    monkeypatch.setattr(config, "DATA_DIR", tmp_path)
    monkeypatch.setattr(config, "DB_PATH", tmp_path / "test.db")
    monkeypatch.setattr(config, "REPORTS_DIR", tmp_path / "reports")
    monkeypatch.setattr(config, "AI_PROVIDER", "mock")
    db.init_db()
    return tmp_path
