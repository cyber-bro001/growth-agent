from pydantic import BaseModel, Field


class TelegramCommandRequest(BaseModel):
    telegram_user_id: str = Field(min_length=1, max_length=64)
    chat_id: str = Field(min_length=1, max_length=64)
    command: str = Field(min_length=1, max_length=32, pattern=r"^/[a-zA-Z0-9_]+$")
    args: str = Field(default="", max_length=500)
    username: str | None = Field(default=None, max_length=255)
    first_name: str | None = Field(default=None, max_length=255)
    last_name: str | None = Field(default=None, max_length=255)
    update_id: int | None = None


class TelegramCommandResponse(BaseModel):
    text: str
    mini_app_url: str | None = None
