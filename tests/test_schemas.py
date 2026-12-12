import pytest
from pydantic import ValidationError

from app.api.v1.schemas import TelegramCommandRequest


def test_telegram_command_request_accepts_supported_command():
    request = TelegramCommandRequest(
        telegram_user_id="12345",
        chat_id="67890",
        command="/insights",
        args="",
    )

    assert request.command == "/insights"


@pytest.mark.parametrize("command", ["insights", "/insights extra", "/", "/bad-command"])
def test_telegram_command_request_rejects_invalid_command(command):
    with pytest.raises(ValidationError):
        TelegramCommandRequest(
            telegram_user_id="12345",
            chat_id="67890",
            command=command,
        )
