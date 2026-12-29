"""Platform-neutral connection management. Used by the bot and the Mini App."""
import logging
import uuid

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.core.security import decrypt_token
from app.integrations.youtube import revoke_token
from app.models.analytics import ChannelSnapshot, DailyChannelMetric
from app.models.identity import OAuthState, User, UserIdentity
from app.models.social import ConnectedAccount, OAuthCredential

logger = logging.getLogger(__name__)


def list_connections(db: Session, user_id: uuid.UUID) -> list[ConnectedAccount]:
    return list(db.scalars(
        select(ConnectedAccount)
        .where(ConnectedAccount.user_id == user_id)
        .order_by(ConnectedAccount.connected_at)
    ))


def _revoke(db: Session, account: ConnectedAccount) -> bool:
    credential = db.get(OAuthCredential, account.id)
    if credential is None:
        return True
    try:
        cipher = credential.refresh_token_ciphertext or credential.access_token_ciphertext
        revoke_token(decrypt_token(cipher))
        return True
    except Exception as exc:  # local deletion must still happen
        logger.warning("Token revocation failed (%s).", type(exc).__name__)
        return False


def _delete_account(db: Session, account: ConnectedAccount) -> None:
    for model in (DailyChannelMetric, ChannelSnapshot):
        db.execute(delete(model).where(model.connected_account_id == account.id))
    db.execute(delete(OAuthCredential).where(OAuthCredential.account_id == account.id))
    db.execute(delete(ConnectedAccount).where(ConnectedAccount.id == account.id))


def disconnect(db: Session, user_id: uuid.UUID, account_id: uuid.UUID) -> bool | None:
    """None if not the user's account; otherwise whether the platform confirmed revocation."""
    account = db.get(ConnectedAccount, account_id)
    if account is None or account.user_id != user_id:
        return None
    revoked = _revoke(db, account)
    _delete_account(db, account)
    db.commit()
    return revoked


def delete_user_data(db: Session, user_id: uuid.UUID) -> bool:
    revoked = True
    for account in list_connections(db, user_id):
        revoked = _revoke(db, account) and revoked
        _delete_account(db, account)
    db.execute(delete(OAuthState).where(OAuthState.user_id == user_id))
    db.execute(delete(UserIdentity).where(UserIdentity.user_id == user_id))
    db.execute(delete(User).where(User.id == user_id))
    db.commit()
    return revoked
