import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://finance:change-me@localhost:5432/personal_finance_os")
os.environ.setdefault("CORS_ORIGINS", "http://localhost:5173")

from app.core.config import get_settings
from app.main import app
from fastapi.testclient import TestClient

get_settings.cache_clear()
client = TestClient(app)


def test_health_returns_ok() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_ok_when_database_pings(monkeypatch) -> None:
    monkeypatch.setattr("app.api.routes.health.ping_database", lambda: None)
    response = client.get("/health/ready")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok"}


def test_readiness_unavailable_when_database_ping_fails(monkeypatch) -> None:
    def fail() -> None:
        raise RuntimeError("database down")

    monkeypatch.setattr("app.api.routes.health.ping_database", fail)
    response = client.get("/health/ready")
    assert response.status_code == 503
    assert response.json() == {"status": "unavailable", "database": "unavailable"}
