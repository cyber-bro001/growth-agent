import secrets

from cryptography.fernet import Fernet, InvalidToken
from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.core.config import settings

bearer_scheme = HTTPBearer(auto_error=False)


def tokens_match(expected: str | None, supplied: str | None) -> bool:
    return bool(expected and supplied and secrets.compare_digest(expected, supplied))


def verify_internal_token(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
) -> None:
    secret = settings.internal_api_token
    expected = secret.get_secret_value() if secret else None
    supplied = credentials.credentials if credentials else None

    if not expected:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Internal API authentication is not configured.",
        )
    if not tokens_match(expected, supplied):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Unauthorized.",
            headers={"WWW-Authenticate": "Bearer"},
        )


def encrypt_token(value: str) -> str:
    configured = settings.token_encryption_key
    if not configured:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not configured.")
    return Fernet(configured.get_secret_value().encode()).encrypt(value.encode()).decode()


def decrypt_token(value: str) -> str:
    configured = settings.token_encryption_key
    if not configured:
        raise RuntimeError("TOKEN_ENCRYPTION_KEY is not configured.")
    try:
        return Fernet(configured.get_secret_value().encode()).decrypt(value.encode()).decode()
    except InvalidToken as exc:
        raise RuntimeError("Stored OAuth credential could not be decrypted.") from exc
