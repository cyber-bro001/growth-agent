from pydantic import SecretStr

from app.core.security import settings as security_settings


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
        "first_name": "Kay",
        "last_name": "Smith",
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
    assert "Hi Kay Smith, I'm Mori." in valid.json()["text"]
    assert "Growth Agent commands" in valid.json()["text"]


def test_telegram_start_uses_username_when_display_name_is_missing(client, monkeypatch):
    monkeypatch.setattr(
        security_settings,
        "internal_api_token",
        SecretStr("test-internal-token"),
    )
    response = client.post(
        "/api/v1/telegram/command",
        json={
            "telegram_user_id": "api-user-username-fallback",
            "chat_id": "chat-username-fallback",
            "command": "/start",
            "username": "heiskay",
        },
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert response.status_code == 200
    assert "Hi heiskay, I'm Mori." in response.json()["text"]


def test_telegram_start_uses_generic_greeting_when_profile_is_missing(client, monkeypatch):
    monkeypatch.setattr(
        security_settings,
        "internal_api_token",
        SecretStr("test-internal-token"),
    )
    response = client.post(
        "/api/v1/telegram/command",
        json={
            "telegram_user_id": "api-user-no-profile",
            "chat_id": "chat-no-profile",
            "command": "/start",
        },
        headers={"Authorization": "Bearer test-internal-token"},
    )

    assert response.status_code == 200
    assert "Hi there, I'm Mori." in response.json()["text"]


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
