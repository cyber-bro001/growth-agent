from pydantic import SecretStr

from app.core.security import settings as security_settings
from app.models.identity import UserIdentity


def test_telegram_command_requires_internal_bearer_token(client, monkeypatch):
    monkeypatch.setattr(
        security_settings,
        "internal_api_token",
        SecretStr("test-internal-token"),
    )
    payload = {
        "telegram_user_id": "api-user-1",
        "chat_id": "chat-1",
        "command": "/start",
    }

    missing = client.post("/api/v1/telegram/command", json=payload)
    invalid = client.post(
        "/api/v1/telegram/command",
        json=payload,
        headers={"Authorization": "Bearer incorrect"},
    )
    valid = client.post(
        "/api/v1/telegram/command",
        json=payload,
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert missing.status_code == 401
    assert invalid.status_code == 401
    assert valid.status_code == 200
    assert "Growth Agent commands" in valid.json()["text"]


def test_telegram_command_validates_command_format(client, monkeypatch):
    monkeypatch.setattr(
        security_settings,
        "internal_api_token",
        SecretStr("test-internal-token"),
    )
    response = client.post(
        "/api/v1/telegram/command",
        json={
            "telegram_user_id": "api-user-2",
            "chat_id": "chat-2",
            "command": "start",
        },
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert response.status_code == 422
