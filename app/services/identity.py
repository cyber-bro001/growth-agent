import uuid
from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.identity import User, UserIdentity


def get_or_create_telegram_user(
    db: Session,
    telegram_user_id: str,
    username: str | None = None,
    display_name: str | None = None,
) -> User:
    identity = db.scalar(
        select(UserIdentity).where(
            UserIdentity.provider == "telegram",
            UserIdentity.provider_user_id == telegram_user_id,
        )
    )
    if identity is not None:
        identity.last_seen_at = datetime.now(timezone.utc)
        if username:
            identity.username = username
        if display_name:
            identity.display_name = display_name
        db.commit()
        db.refresh(identity.user)
        return identity.user

    user = User(id=uuid.uuid4(), status="active")
    identity = UserIdentity(
        id=uuid.uuid4(),
        user=user,
        provider="telegram",
        provider_user_id=telegram_user_id,
        username=username,
        display_name=display_name,
        verified_at=datetime.now(timezone.utc),
        last_seen_at=datetime.now(timezone.utc),
    )
    db.add(user)
    db.add(identity)
    try:
        db.commit()
    except IntegrityError:
        # A concurrent first message may have created this identity.
        db.rollback()
        identity = db.scalar(
            select(UserIdentity).where(
                UserIdentity.provider == "telegram",
                UserIdentity.provider_user_id == telegram_user_id,
            )
        )
        if identity is None:
            raise
        return identity.user
    db.refresh(user)
    return user
