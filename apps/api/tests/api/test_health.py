from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health_endpoint_returns_ok_and_request_id() -> None:
    response = client.get("/health")
    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["service"] == "cognify-api"
    assert body["version"] == "0.1.0"
    assert "X-Request-ID" in response.headers


def test_v1_agents_catalog_returns_versioned_agents() -> None:
    response = client.get("/v1/agents")
    assert response.status_code == 200
    agents = response.json()
    keys = [a["key"] for a in agents]
    assert keys == [
        "planner",
        "research",
        "financial",
        "strategist",
        "devils_advocate",
        "judge",
        "verifier",
    ]


def test_unknown_route_uses_shared_error_envelope() -> None:
    response = client.get("/v1/does-not-exist")
    assert response.status_code == 404
    body = response.json()
    assert body["code"] == "http_404"
    assert "message" in body
    assert "request_id" in body

