from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)

PAYLOAD = {
    "conversation_id": "conv-does-not-exist",
    "title": "申请安装 VS Code",
    "description": "用于 Go 开发",
    "category": "software",
    "priority": "normal",
}


def test_tool_create_requires_key() -> None:
    response = client.post("/api/v1/tools/tickets", json=PAYLOAD)
    assert response.status_code == 401


def test_tool_create_rejects_wrong_key() -> None:
    response = client.post("/api/v1/tools/tickets", json=PAYLOAD, headers={"X-Tool-Key": "wrong"})
    assert response.status_code == 401


def test_tool_query_rejects_wrong_key() -> None:
    response = client.get(
        "/api/v1/tools/tickets/IT-1",
        params={"conversation_id": "conv-does-not-exist"},
        headers={"X-Tool-Key": "wrong"},
    )
    assert response.status_code == 401
