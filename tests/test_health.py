def test_root_returns_service_status(client):
    response = client.get("/")

    assert response.status_code == 200
    payload = response.json()
    assert payload["status"] == "running"
    assert payload["health"] == "/api/v1/health/live"


def test_liveness_endpoint(client):
    response = client.get("/api/v1/health/live")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_readiness_endpoint_checks_database(client):
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 200
    assert response.json() == {"status": "ready"}


def test_readiness_returns_service_unavailable_when_database_fails(client, db_session, monkeypatch):
    from sqlalchemy.exc import OperationalError

    def fail_query(*args, **kwargs):
        raise OperationalError("SELECT 1", {}, OSError("database offline"))

    monkeypatch.setattr(db_session, "execute", fail_query)
    response = client.get("/api/v1/health/ready")

    assert response.status_code == 503
    assert response.json()["detail"] == "Database is unavailable."
