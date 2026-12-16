import httpx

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
                                "chat": {"id": 5678},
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
    assert command_request.read() == (
        b'{"telegram_user_id":"1234","chat_id":"5678","command":"/start",'
        b'"args":"","username":"creator","first_name":"Ada","last_name":"Lovelace",'
        b'"update_id":101}'
    )
    send_request = next(r for r in requests if r.url.path.endswith("/sendMessage"))
    assert send_request.read() == (
        b'{"chat_id":5678,"text":"Welcome to Mori.",'
        b'"link_preview_options":{"is_disabled":true}}'
    )
    client.close()


def test_polling_adapter_ignores_non_command_messages():
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path.endswith("/sendMessage"):
            return httpx.Response(200, json={"ok": True, "result": {}})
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
                            "chat": {"id": 5678},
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
                            "chat": {"id": 5678},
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
    assert b'"/overview"' in command_request.read()
    client.close()
