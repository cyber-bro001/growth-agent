import hashlib
import hmac
import json
import time
from urllib.parse import urlencode

import pytest
from sqlalchemy import select

from app.core.telegram_auth import verify_init_data
from app.models.identity import User
from app.models.social import ConnectedAccount
from app.services.connections import delete_user_data, disconnect
from app.services.identity import get_or_create_telegram_user


def signed(token="t", age=0):
    fields = {"auth_date": str(int(time.time()) - age), "user": json.dumps({"id": 7})}
    check = "\n".join(f"{k}={v}" for k, v in sorted(fields.items()))
    key = hmac.new(b"WebAppData", token.encode(), hashlib.sha256).digest()
    fields["hash"] = hmac.new(key, check.encode(), hashlib.sha256).hexdigest()
    return urlencode(fields)


def test_init_data_checks_signature_and_age():
    assert verify_init_data(signed(), "t")["id"] == 7
    with pytest.raises(ValueError):
        verify_init_data(signed("other"), "t")
    with pytest.raises(ValueError):
        verify_init_data(signed(age=7200), "t")


def test_only_owner_can_disconnect_and_data_is_deleted(db_session):
    owner = get_or_create_telegram_user(db_session, "1")
    other = get_or_create_telegram_user(db_session, "2")
    account = ConnectedAccount(user_id=owner.id, platform="youtube", platform_account_id="c", account_name="C")
    db_session.add(account)
    db_session.commit()
    account_id, owner_id = account.id, owner.id
    assert disconnect(db_session, other.id, account_id) is None
    assert disconnect(db_session, owner_id, account_id) is True
    assert db_session.scalar(select(ConnectedAccount)) is None
    delete_user_data(db_session, owner_id)
    assert db_session.scalar(select(User).where(User.id == owner_id)) is None


def test_miniapp_routes(client, monkeypatch):
    from pydantic import SecretStr
    from app.core.config import settings

    monkeypatch.setattr(settings, "telegram_bot_token", SecretStr("t"))
    assert client.get("/api/v1/miniapp").status_code == 200
    assert client.get("/api/v1/miniapp/connections").status_code == 401
    ok = client.get("/api/v1/miniapp/connections", headers={"Authorization": "tma " + signed()})
    assert ok.status_code == 200 and ok.json() == []
