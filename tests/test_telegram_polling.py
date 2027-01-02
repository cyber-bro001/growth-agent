import json

import httpx
import pytest

from app.telegram.polling import TelegramPollingAdapter


def test_polling_adapter_routes_command_and_sends_response():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/getUpdates"):
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": [
                        {
                            "update_id": 101,
                            "message": {
                                "text": "/start",
                                "from": {
                                    "id": 1234,
                                    "username": "creator",
                                    "first_name": "Ada",
                                    "last_name": "Lovelace",
                                },
                                "chat": {"id": 5678, "type": "private"},
                            },
                        }
                    ],
                },
            )
        if request.url.path == "/api/v1/telegram/command":
            return httpx.Response(200, json={"text": "Welcome to Mori."})
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 1}})
        raise AssertionError(f"Unexpected request: {request.url.path}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        internal_api_base_url="http://mori.test",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    assert adapter.poll_once() == 1

    command_request = next(r for r in requests if r.url.path == "/api/v1/telegram/command")
    assert command_request.headers["Authorization"] == "Bearer test-internal-token"
    assert json.loads(command_request.content) == {
        "telegram_user_id": "1234",
        "chat_id": "5678",
        "command": "/start",
        "args": "",
        "username": "creator",
        "first_name": "Ada",
        "last_name": "Lovelace",
        "update_id": 101,
    }
    send_request = next(r for r in requests if r.url.path.endswith("/sendMessage"))
    assert json.loads(send_request.content) == {
        "chat_id": 5678,
        "text": "Welcome to Mori.",
        "link_preview_options": {"is_disabled": True},
    }
    client.close()


def test_polling_adapter_ignores_non_command_messages():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": [
                    {
                        "update_id": 102,
                        "message": {
                            "text": "Hello Mori",
                            "from": {"id": 1234},
                            "chat": {"id": 5678, "type": "private"},
                        },
                    }
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    assert adapter.poll_once() == 1
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/getUpdates")
    client.close()


def test_polling_adapter_handles_commands_mentioning_bot_name():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/v1/telegram/command":
            return httpx.Response(200, json={"text": "Overview"})
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(200, json={"ok": True, "result": {}})
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": [
                    {
                        "update_id": 103,
                        "message": {
                            "text": "/overview@MoriBot",
                            "from": {"id": 1234},
                            "chat": {"id": 5678, "type": "private"},
                        },
                    }
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    assert adapter.poll_once() == 1
    command_request = next(r for r in requests if r.url.path == "/api/v1/telegram/command")
    assert json.loads(command_request.content)["command"] == "/overview"
    client.close()


def test_polling_adapter_ignores_group_chats():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(
            200,
            json={
                "ok": True,
                "result": [
                    {
                        "update_id": 104,
                        "message": {
                            "text": "/insights",
                            "from": {"id": 1234},
                            "chat": {"id": -100123, "type": "supergroup"},
                        },
                    }
                ],
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    assert adapter.poll_once() == 1
    assert len(requests) == 1
    assert requests[0].url.path.endswith("/getUpdates")
    client.close()


def test_polling_adapter_refuses_to_start_when_webhook_is_configured():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path.endswith("/getWebhookInfo")
        return httpx.Response(
            200,
            json={"ok": True, "result": {"url": "https://example.test/telegram-webhook"}},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    with pytest.raises(RuntimeError, match="webhook configured"):
        adapter.verify_polling_available()
    client.close()


def test_polling_adapter_does_not_acknowledge_failed_update_and_raises_for_backoff():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/getUpdates"):
            return httpx.Response(
                200,
                json={
                    "ok": True,
                    "result": [
                        {
                            "update_id": 105,
                            "message": {
                                "text": "/overview",
                                "from": {"id": 1234},
                                "chat": {"id": 5678, "type": "private"},
                            },
                        }
                    ],
                },
            )
        if request.url.path == "/api/v1/telegram/command":
            return httpx.Response(503, json={"detail": "Database unavailable"})
        raise AssertionError(f"Unexpected request: {request.url.path}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        internal_api_base_url="http://mori.test",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    with pytest.raises(httpx.HTTPStatusError):
        adapter.poll_once()

    assert adapter._offset is None
    assert len(requests) == 2
    client.close()



def test_polling_adapter_sends_mini_app_web_app_button():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(200, json={"ok": True, "result": {"message_id": 2}})
        raise AssertionError(f"Unexpected request: {request.url.path}")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    adapter = TelegramPollingAdapter(
        bot_token="test-bot-token",
        internal_api_token="test-internal-token",
        telegram_api_base_url="https://telegram.test",
        client=client,
    )

    adapter._send_message(
        5678,
        "Hi, I'm Mori.",
        "https://mori.example/api/v1/miniapp",
    )

    body = json.loads(requests[0].content)
    assert body["reply_markup"]["inline_keyboard"][0][0] == {
        "text": "Open Mori Dashboard",
        "web_app": {"url": "https://mori.example/api/v1/miniapp"},
    }
    client.close()
