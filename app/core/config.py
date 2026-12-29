from pydantic import SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Growth Agent API"
    environment: str = "development"
    api_prefix: str = "/api/v1"
    # Deliberately required: never silently connect to a developer's local database.
    database_url: str
    internal_api_token: SecretStr | None = None
    telegram_bot_token: SecretStr | None = None
    internal_api_base_url: str = "http://127.0.0.1:8000"
    telegram_api_base_url: str = "https://api.telegram.org"
    google_client_id: str | None = None
    google_client_secret: SecretStr | None = None
    google_redirect_uri: str = "http://localhost:8000/api/v1/youtube/oauth/callback"
    token_encryption_key: SecretStr | None = None
    # Public HTTPS address of /api/v1/miniapp. Telegram refuses plain HTTP.
    mini_app_url: str | None = None
    log_level: str = "INFO"

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )


settings = Settings()
