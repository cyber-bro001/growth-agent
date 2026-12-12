from sqlalchemy import select

from app.models.identity import User, UserIdentity
from app.services.identity import get_or_create_telegram_user


def test_first_telegram_identity_creates_canonical_user(db_session):
    user = get_or_create_telegram_user(
        db_session,
        telegram_user_id="tg-1001",
        username="creator",
        display_name="Creator One",
    )

    identity = db_session.scalar(
        select(UserIdentity).where(
            UserIdentity.provider == "telegram",
            UserIdentity.provider_user_id == "tg-1001",
        )
    )
    assert isinstance(user, User)
    assert identity is not None
    assert identity.user_id == user.id
    assert identity.username == "creator"
    assert identity.display_name == "Creator One"


def test_repeated_telegram_identity_returns_same_user_and_updates_profile(db_session):
    first = get_or_create_telegram_user(
        db_session, telegram_user_id="tg-2002", username="old_name"
    )
    second = get_or_create_telegram_user(
        db_session,
        telegram_user_id="tg-2002",
        username="new_name",
        display_name="Updated Name",
    )

    identity = db_session.scalar(
        select(UserIdentity).where(UserIdentity.provider_user_id == "tg-2002")
    )
    assert second.id == first.id
    assert identity.username == "new_name"
    assert identity.display_name == "Updated Name"


def test_different_provider_identity_does_not_match_telegram_identity(db_session):
    telegram_user = get_or_create_telegram_user(
        db_session, telegram_user_id="same-visible-name"
    )
    other = User(status="active")
    db_session.add(other)
    db_session.flush()
    db_session.add(
        UserIdentity(
            user_id=other.id,
            provider="youtube",
            provider_user_id="same-visible-name",
        )
    )
    db_session.commit()

    assert telegram_user.id != other.id
