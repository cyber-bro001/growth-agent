import pytest
from cryptography.fernet import Fernet
from fastapi import HTTPException
from pydantic import SecretStr

from app.core import security


def test_tokens_match_requires_both_values():
    assert security.tokens_match("same", "same")
    assert not security.tokens_match("expected", "wrong")
    assert not security.tokens_match(None, "value")
    assert not security.tokens_match("value", None)


def test_encrypt_decrypt_round_trip(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setattr(security.settings, "token_encryption_key", SecretStr(key))

    encrypted = security.encrypt_token("sensitive-oauth-token")

    assert encrypted != "sensitive-oauth-token"
    assert security.decrypt_token(encrypted) == "sensitive-oauth-token"


def test_encryption_requires_key(monkeypatch):
    monkeypatch.setattr(security.settings, "token_encryption_key", None)

    with pytest.raises(RuntimeError, match="TOKEN_ENCRYPTION_KEY"):
        security.encrypt_token("token")


def test_decryption_rejects_invalid_ciphertext(monkeypatch):
    key = Fernet.generate_key().decode()
    monkeypatch.setattr(security.settings, "token_encryption_key", SecretStr(key))

    with pytest.raises(RuntimeError, match="could not be decrypted"):
        security.decrypt_token("not-a-fernet-token")


def test_internal_auth_fails_closed_when_token_not_configured(monkeypatch):
    monkeypatch.setattr(security.settings, "internal_api_token", None)

    with pytest.raises(HTTPException) as error:
        security.verify_internal_token(None)

    assert error.value.status_code == 503
