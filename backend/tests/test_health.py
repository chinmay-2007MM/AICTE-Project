from unittest.mock import patch


def test_root_index(client):
    """Test root endpoint provides operational status and docs link."""
    response = client.get("/")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "operational"
    assert "portal" in data
    assert data["docs_url"] == "/docs"


def test_liveness_health_check(client):
    """Test /health returns 200 and expected payload."""
    response = client.get("/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"
    assert "version" in data
    assert "app" in data


def test_liveness_health_check_api_v1(client):
    """Test /api/v1/health versioned endpoint returns 200."""
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.json()
    assert data["status"] == "ok"


def test_readiness_healthy_database(client):
    """Test /health/ready returns 200 when database ping succeeds."""
    with patch("app.api.v1.health.check_db_connection", return_value=(True, "connected")):
        response = client.get("/health/ready")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "ready"
        assert data["database"] == "connected"


def test_readiness_unhealthy_database(client):
    """Test /health/ready returns 503 when database ping fails."""
    with patch("app.api.v1.health.check_db_connection", return_value=(False, "Connection refused")):
        response = client.get("/health/ready")
        assert response.status_code == 503
        data = response.json()
        assert data["status"] == "not_ready"
        assert data["database"] == "disconnected"
        assert "Connection refused" in data["detail"]
