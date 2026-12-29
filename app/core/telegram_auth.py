"""Verify the signed initData a Telegram Mini App sends."""
import hashlib
import hmac
import json
import time
from urllib.parse import parse_qsl


def verify_init_data(init_data: str, bot_token: str, max_age_seconds: int = 3600) -> dict:
    fields = dict(parse_qsl(init_data, keep_blank_values=True))
    received = fields.pop("hash", "")
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    expected = hmac.new(secret, check.encode(), hashlib.sha256).hexdigest()
    if not hmac.compare_digest(expected.encode(), received.encode()):
        raise ValueError("Bad signature")
    if time.time() - int(fields.get("auth_date", "0")) > max_age_seconds:
        raise ValueError("Expired")
    user = json.loads(fields.get("user", "{}"))
    if not user.get("id"):
        raise ValueError("No user")
    return user
