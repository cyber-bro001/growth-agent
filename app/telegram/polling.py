from __future__ import annotations

import logging
import re
import time
from typing import Any

import httpx

logger = logging.getLogger(__name__)

COMMAND_PATH = "/api/v1/telegram/command"
MAX_MESSAGE_LENGTH = 4000
MAX_ATTEMPTS = 3


class TelegramPollingAdapter:
    """Long-poll Telegram and forward supported messages to Mori's command API."""

    def __init__(
        self,
        *,
        bot_token: str,
        internal_api_token: str,
        internal_api_base_url: str = "http://127.0.0.1:8000",
        telegram_api_base_url: str = "https://api.telegram.org",
        client: httpx.Client | None = None,
    ) -> None:
        self._bot_token = bot_token
        self._internal_api_token = internal_api_token
        self._internal_api_base_url = internal_api_base_url.rstrip("/")
        self._telegram_api_base_url = telegram_api_base_url.rstrip("/")
        self._client = client or httpx.Client(timeout=httpx.Timeout(35.0, connect=5.0))
        self._owns_client = client is None
        self._offset: int | None = None
        self._failures: dict[int, int] = {}

    def close(self) -> None:
        if self._owns_client:
            self._client.close()

    def _telegram_call(self, method: str, payload: dict[str, Any]) -> Any:
        response = self._client.post(
            f"{self._telegram_api_base_url}/bot{self._bot_token}/{method}",
            json=payload,
        )
        response.raise_for_status()
        result = response.json()
        if not result.get("ok"):
            raise RuntimeError(f"Telegram API rejected {method}.")
        return result.get("result")

    def verify_polling_available(self) -> None:
        webhook = self._telegram_call("getWebhookInfo", {})
        if isinstance(webhook, dict) and webhook.get("url"):
            raise RuntimeError(
                "This bot currently has a webhook configured. Remove that webhook "
                "before using long polling; the adapter will not change it automatically."
            )

    def _send_message(self, chat_id: int | str, text: str, mini_app_url: str | None = None) -> None:
        for chunk in self._split_message(text):
            body = {"chat_id": chat_id, "text": chunk, "link_preview_options": {"is_disabled": True}}
            if mini_app_url:
                button = {"text": "Open Mori Dashboard", "web_app": {"url": mini_app_url}}
                body["reply_markup"] = {"inline_keyboard": [[button]]}
            self._telegram_call("sendMessage", body)

    @staticmethod
    def _split_message(text: str) -> list[str]:
        if len(text) <= MAX_MESSAGE_LENGTH:
            return [text]
        chunks: list[str] = []
        remaining = text
        while len(remaining) > MAX_MESSAGE_LENGTH:
            split_at = remaining.rfind("\n", 0, MAX_MESSAGE_LENGTH)
            if split_at < MAX_MESSAGE_LENGTH // 2:
                split_at = MAX_MESSAGE_LENGTH
            chunks.append(remaining[:split_at])
            remaining = remaining[split_at:].lstrip("\n")
        if remaining:
            chunks.append(remaining)
        return chunks

    def handle_update(self, update: dict[str, Any]) -> None:
        message = update.get("message")
        if not isinstance(message, dict):
            return

        text = message.get("text")
        sender = message.get("from")
        chat = message.get("chat")
        if not isinstance(text, str) or not isinstance(sender, dict) or not isinstance(chat, dict):
            return
        if chat.get("type") != "private":
            return

        parts = text.strip().split(maxsplit=1)
        if not parts:
            return
        command_token = parts[0].split("@", 1)[0]
        if not re.fullmatch(r"/[A-Za-z0-9_]+", command_token):
            return

        payload = {
            "telegram_user_id": str(sender.get("id", "")),
            "chat_id": str(chat.get("id", "")),
            "command": command_token.lower(),
            "args": parts[1] if len(parts) > 1 else "",
            "username": sender.get("username"),
            "first_name": sender.get("first_name"),
            "last_name": sender.get("last_name"),
            "update_id": update.get("update_id"),
        }
        if not payload["telegram_user_id"] or not payload["chat_id"]:
            return

        response = self._client.post(
            f"{self._internal_api_base_url}{COMMAND_PATH}",
            json=payload,
            headers={"Authorization": f"Bearer {self._internal_api_token}"},
        )
        response.raise_for_status()
        reply = response.json().get("text")
        if not isinstance(reply, str) or not reply:
            raise RuntimeError("Mori command API returned an empty response.")
        self._send_message(chat["id"], reply, response.json().get("mini_app_url"))

    def _notify_skipped(self, update: dict[str, Any]) -> None:
        try:
            chat_id = update["message"]["chat"]["id"]
            self._send_message(chat_id, "I could not process that message. Please try again later.")
        except Exception as exc:
            logger.warning("Could not notify user (%s).", type(exc).__name__)

    def poll_once(self) -> int:
        payload: dict[str, Any] = {"timeout": 25, "allowed_updates": ["message"]}
        if self._offset is not None:
            payload["offset"] = self._offset
        updates = self._telegram_call("getUpdates", payload) or []
        for update in updates:
            try:
                self.handle_update(update)
            except Exception as exc:
                key = update.get("update_id")
                self._failures[key] = self._failures.get(key, 0) + 1
                if isinstance(key, int) and self._failures[key] >= MAX_ATTEMPTS:
                    logger.error("Skipping update after %s failures (%s).", MAX_ATTEMPTS, type(exc).__name__)
                    self._offset = key + 1
                    self._notify_skipped(update)
                    continue
                # Keep the failed update unacknowledged. run_forever catches this and backs off
                # before asking Telegram for the same update again.
                logger.warning(
                    "Telegram update processing failed (%s); update will be retried.",
                    type(exc).__name__,
                )
                raise
            update_id = update.get("update_id")
            if isinstance(update_id, int):
                self._offset = update_id + 1
        return len(updates)

    def run_forever(self, retry_delay_seconds: float = 3.0) -> None:
        self.verify_polling_available()
        logger.info("Mori Telegram polling adapter started.")
        while True:
            try:
                self.poll_once()
            except KeyboardInterrupt:
                logger.info("Mori Telegram polling adapter stopped.")
                return
            except Exception as exc:
                logger.warning("Telegram polling request failed (%s).", type(exc).__name__)
                time.sleep(retry_delay_seconds)


def main() -> None:
    from app.core.config import settings

    bot_token = settings.telegram_bot_token
    internal_token = settings.internal_api_token
    if not bot_token:
        raise SystemExit("TELEGRAM_BOT_TOKEN is not configured in .env.")
    if not internal_token:
        raise SystemExit("INTERNAL_API_TOKEN is not configured in .env.")

    adapter = TelegramPollingAdapter(
        bot_token=bot_token.get_secret_value(),
        internal_api_token=internal_token.get_secret_value(),
        internal_api_base_url=settings.internal_api_base_url,
        telegram_api_base_url=settings.telegram_api_base_url,
    )
    try:
        adapter.run_forever()
    finally:
        adapter.close()


if __name__ == "__main__":
    main()
