"""
Integration tests for API endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from apps.api.main import app


@pytest.fixture
def client():
    """Create a TestClient with lifespan events enabled."""
    with TestClient(app) as c:
        yield c


def test_health_endpoint(client):
    """Health endpoint should work without auth."""
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_ask_without_api_key(client):
    """Request without API key should fail."""
    response = client.post("/ask", json={
        "question": "What do orcas eat?",
        "mode": "vector"
    })
    assert response.status_code == 401
    assert "Missing API key" in response.json()["error"]


def test_ask_with_invalid_api_key(client):
    """Request with invalid API key should fail."""
    response = client.post(
        "/ask",
        json={"question": "Test", "mode": "vector"},
        headers={"X-API-Key": "invalid_key"}
    )
    assert response.status_code == 401
    assert "Invalid API key" in response.json()["error"]


def test_ask_with_valid_api_key(client):
    """Valid request should return answer."""
    response = client.post(
        "/ask",
        json={
            "question": "What do orcas eat?",
            "mode": "vector",
            "k": 5
        },
        headers={"X-API-Key": "sk_dev_12345"}
    )

    assert response.status_code == 200
    data = response.json()

    # Check response structure
    assert "answer" in data
    assert "citations" in data
    assert "metrics" in data
    assert "mode" in data

    # Check types
    assert isinstance(data["answer"], str)
    assert isinstance(data["citations"], list)
    assert len(data["citations"]) > 0

    # Check metrics
    assert "latency_ms" in data["metrics"]
    assert "cost_usd" in data["metrics"]
    assert data["metrics"]["latency_ms"] > 0


def test_ask_with_empty_question(client):
    """Empty question should fail validation."""
    response = client.post(
        "/ask",
        json={"question": "", "mode": "vector"},
        headers={"X-API-Key": "sk_dev_12345"}
    )
    assert response.status_code == 422  # Validation error


def test_metrics_endpoint(client):
    """Metrics endpoint should return aggregated stats."""
    # First, ask a question to generate metrics
    client.post(
        "/ask",
        json={"question": "Test", "mode": "vector"},
        headers={"X-API-Key": "sk_dev_12345"}
    )

    # Then fetch metrics (use 24 hours to capture test metrics across runs)
    response = client.get(
        "/metrics?hours=24",
        headers={"X-API-Key": "sk_dev_12345"}
    )

    assert response.status_code == 200
    data = response.json()

    assert "total_queries" in data
    assert data["total_queries"] > 0