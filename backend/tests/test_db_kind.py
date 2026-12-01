import logging

from app.main import app
from app.persistence.database import db_kind


def test_db_kind_returns_only_kind_not_url():
    kind = db_kind()
    assert kind in {"sqlite", "postgresql"}
    assert "://" not in kind


def test_startup_logs_db_kind(caplog):
    from fastapi.testclient import TestClient

    with caplog.at_level(logging.INFO, logger="app.main"):
        with TestClient(app):
            pass
    assert any("사용 DB" in r.getMessage() and db_kind() in r.getMessage() for r in caplog.records)
